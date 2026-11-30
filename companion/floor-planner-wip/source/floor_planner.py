"""Planning-only persistence; no game, actor or command imports."""
from pathlib import Path
import hashlib, json, math, os, re, threading
MAX_BYTES=2*1024*1024
CATEGORIES={'room','asset','protected','no-touch','muster','cqc','shooting','circle','staff','duty'}
ID=re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.:-]{0,119}$')
class PlannerError(ValueError):
    def __init__(self,message,status=400):
        super().__init__(message); self.status=status

def exact(v,keys,required=None):
    if not isinstance(v,dict) or set(v)-set(keys) or not set(keys if required is None else required)<=set(v):
        raise PlannerError('Invalid planning object fields')
def text(v,limit,identifier=False):
    if not isinstance(v,str) or len(v)>limit or any(ord(c)<32 and c not in '\n\t' for c in v) or (identifier and not ID.fullmatch(v)):
        raise PlannerError('Invalid planning text or identifier')
    return v
def num(v,nullable=False,bound=1000000):
    if nullable and v is None: return None
    if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or abs(v)>bound:
        raise PlannerError('Coordinates must be finite and within planning bounds')
    return v
def decode(raw):
    if len(raw)>MAX_BYTES: raise PlannerError('Plan exceeds 2 MiB',413)
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out: raise PlannerError('Duplicate JSON field')
            out[k]=v
        return out
    def nonfinite(_): raise PlannerError('Non-finite JSON')
    try: return json.loads(raw.decode('utf-8-sig'),object_pairs_hook=unique,parse_constant=nonfinite)
    except (UnicodeError,json.JSONDecodeError,RecursionError) as e: raise PlannerError('Invalid plan JSON') from e

def redacted_geometry(value):
    """HTTP/export provenance keeps IDs/hashes, not private filesystem locators."""
    if isinstance(value,dict): return {k:redacted_geometry(v) for k,v in value.items()}
    if isinstance(value,list): return [redacted_geometry(v) for v in value]
    if isinstance(value,str) and (re.match(r'^[A-Za-z]:[\\/]',value) or value.startswith('\\\\') or value.startswith('/')):
        return '[private source locator]'
    return value

def local_point(m,p):
    a,b,c,d,tx,tz=m; det=a*d-b*c
    if abs(det)<1e-9: raise PlannerError('Singular platform transform')
    x,z=p['x']-tx,p['z']-tz
    return {'x':(d*x-c*z)/det,'z':(-b*x+a*z)/det}
def geometry_index(g):
    if g.get('schema')!=1 or not isinstance(g.get('layouts'),list): raise PlannerError('Invalid floor geometry',503)
    out={}
    for layout in g['layouts']:
        for p in layout['platforms']:
            key=(str(layout['id']),p['id'])
            if key in out or len(p['matrix'])!=6: raise PlannerError('Duplicate/invalid platform geometry',503)
            for v in p['matrix']: num(v)
            local_point(p['matrix'],{'x':0,'z':0}); out[key]=p
    return out

def validate_draft(d,g,revision):
    exact(d,{'schema','title','geometryRevision','customFloors','annotations','floorLabels'},{'schema','title','geometryRevision','customFloors','annotations'})
    if type(d['schema']) is not int or d['schema']!=1 or d['geometryRevision']!=revision: raise PlannerError('Geometry revision changed; export then reload',409)
    platforms=geometry_index(g); floors={}; custom=[]
    if not isinstance(d['customFloors'],list) or len(d['customFloors'])>256: raise PlannerError('Too many custom floors')
    for f in d['customFloors']:
        exact(f,{'id','layoutId','platformId','label','worldY'})
        key=(text(f['layoutId'],120,True),text(f['platformId'],120,True)); fid=text(f['id'],120,True)
        if key not in platforms or (key,fid) in floors or any(x['id']==fid for x in platforms[key]['floors']): raise PlannerError('Unknown platform/duplicate floor')
        value=dict(f,label=text(f['label'],120),worldY=num(f['worldY'],True)); floors[(key,fid)]=value; custom.append(value)
    labels=[]; label_keys=set()
    if not isinstance(d.get('floorLabels',[]),list) or len(d.get('floorLabels',[]))>2048: raise PlannerError('Too many floor names')
    for item in d.get('floorLabels',[]):
        exact(item,{'layoutId','platformId','floorId','label'})
        key=(text(item['layoutId'],120,True),text(item['platformId'],120,True)); fid=text(item['floorId'],120,True)
        if key not in platforms or not any(f['id']==fid for f in platforms[key]['floors']) or (key,fid) in label_keys: raise PlannerError('Unknown/duplicate named floor')
        label_keys.add((key,fid)); labels.append(dict(item,label=text(item['label'],120)))
    if not isinstance(d['annotations'],list) or len(d['annotations'])>2000: raise PlannerError('Too many annotations')
    rows=[]; ids=set()
    required={'id','layoutId','platformId','floorId','kind','category','label','notes','heading','worldY','vertices','radius'}
    for row in d['annotations']:
        exact(row,required|{'binding'},required)
        oid=text(row['id'],120,True)
        if oid in ids: raise PlannerError('Duplicate annotation ID')
        ids.add(oid); key=(text(row['layoutId'],120,True),text(row['platformId'],120,True)); fid=text(row['floorId'],120,True)
        p=platforms.get(key); f=next((x for x in p['floors'] if x['id']==fid),None) if p else None
        f=f or floors.get((key,fid))
        if not p or not f: raise PlannerError('Unknown platform/floor; create a custom floor first')
        kind=row['kind']; vertices=row['vertices']
        if kind not in {'point','polygon','circle'} or row['category'] not in CATEGORIES: raise PlannerError('Unknown kind/category')
        if not isinstance(vertices,list) or not (3<=len(vertices)<=128 if kind=='polygon' else len(vertices)==1): raise PlannerError('Polygon needs 3-128 vertices; point/circle needs one')
        y=num(row['worldY'],True); points=[]
        for q in vertices:
            exact(q,{'x','y','z'}); v={k:num(q[k],k=='y') for k in ('x','y','z')}
            if v['y']!=y: raise PlannerError('Vertices must share the explicit planning height')
            points.append(v)
        radius=num(row['radius'],bound=10000)
        if (kind=='circle' and radius<=0) or (kind!='circle' and radius!=0): raise PlannerError('Only circles have a positive radius')
        binding={'geometryRevision':revision,'matrix':p['matrix'],'localVertices':[local_point(p['matrix'],q) for q in points],
                 'floorStatus':f.get('status','user-defined'),'floorWorldY':f.get('worldY'),'floorLocalY':f.get('localY'),'platformAnchorWorldY':p.get('worldY'),'sourceRefs':redacted_geometry(f.get('sourceRefs',[]))}
        rows.append({**{k:row[k] for k in ('id','layoutId','platformId','floorId','kind','category')},'label':text(row['label'],160),
                     'notes':text(row['notes'],4000),'heading':num(row['heading'],bound=360),'worldY':y,'vertices':points,'radius':radius,'binding':binding})
    return {'schema':1,'title':text(d['title'],160),'geometryRevision':revision,'customFloors':custom,'annotations':rows,'floorLabels':labels}

class PlannerStore:
    def __init__(self,directory,geometry_path):
        self.directory=Path(directory); self.geometry_path=Path(geometry_path); self.lock=threading.RLock()
    def geometry(self):
        try:
            if self.geometry_path.stat().st_size>16*1024*1024: raise PlannerError('Geometry exceeds 16 MiB',503)
            raw=self.geometry_path.read_bytes(); g=json.loads(raw); geometry_index(g)
            return g,hashlib.sha256(raw).hexdigest()
        except (OSError,ValueError,KeyError,TypeError) as e:
            if isinstance(e,PlannerError): raise
            raise PlannerError('Floor geometry is not installed or invalid',503) from e
    def read(self):
        with self.lock:
            g,revision=self.geometry(); p=self.directory/'floor-planner-draft.json'
            if not p.exists(): return {'revision':0,'draft':{'schema':1,'title':'Mother Base floor plan','geometryRevision':revision,'customFloors':[],'annotations':[],'floorLabels':[]}}
            if p.is_symlink() or p.stat().st_size>MAX_BYTES: raise PlannerError('Stored draft is not a bounded regular file',503)
            v=decode(p.read_bytes()); exact(v,{'revision','draft'})
            if type(v['revision']) is not int or v['revision']<1: raise PlannerError('Invalid stored revision',503)
            return v  # Old geometry remains readable/exportable; save refuses silent rebinding.
    def save(self,raw):
        v=decode(raw); exact(v,{'expectedRevision','draft'})
        if type(v['expectedRevision']) is not int or v['expectedRevision']<0: raise PlannerError('Invalid expected revision')
        with self.lock:
            old=self.read()
            if v['expectedRevision']!=old['revision']: raise PlannerError('Another tab saved; export your work and reload',409)
            g,revision=self.geometry(); draft=validate_draft(v['draft'],g,revision)
            data=json.dumps({'revision':old['revision']+1,'draft':draft},ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf-8')
            if len(data)>MAX_BYTES: raise PlannerError('Plan with bindings exceeds 2 MiB',413)
            if self.directory.is_symlink(): raise PlannerError('Draft directory must not be a link',503)
            self.directory.mkdir(parents=True,exist_ok=True); p=self.directory/'floor-planner-draft.json'; temp=self.directory/'floor-planner-draft.tmp'
            if temp.is_symlink(): raise PlannerError('Invalid temporary path',503)
            try:
                with temp.open('xb') as stream: stream.write(data); stream.flush(); os.fsync(stream.fileno())
                os.replace(temp,p)
            except FileExistsError as e: raise PlannerError('Interrupted draft save needs review; original retained',409) from e
            return json.loads(data)
