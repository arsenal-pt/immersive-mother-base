"""Small CPU-only two-view stock-mesh diagnostic, never a native capture.
No Blender, GPU, game, modified motion, placement or external animation.
"""
from pathlib import Path
from bisect import bisect_right
import hashlib,importlib.util,json,math,struct,sys,time
H=Path(__file__).resolve().parent;C=H.parent
A=C/'motherbase-scene-asset-identification-20261118';P=A/'010040-dd-pair-qualification'
DEC=C/'asset-tool-stable-execution-20261026/prepared-shared233-r2/public/tools/asset-reference-pipeline/decoder'
def mod(name,path):
 s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
M=mod('measured_math',H/'Measure-Blade-Hands.py')
def main():
 from PIL import Image,ImageDraw,ImageFont
 sys.path.insert(0,str(DEC));import FmdlReader
 out=H/'visual-r4';out.mkdir();clean=out/'clean';clean.mkdir();titled=out/'titled';titled.mkdir()
 d=json.loads((H/'INPUT-DISCOVERY.PRIVATE.json').read_bytes());bind={b['boneIndex']:b for b in d['rig']['fmdlBoneHierarchy']}
 bh={int(b['nameHash32'],16):i for i,b in bind.items()};source_targets={t['name']:t for t in d['targets']}
 worlds=json.loads((H/'HAND-PROP-FRAMES.PRIVATE.json').read_bytes())['frames']
 reader=mod('retained_scene_reader',P/'measure_dd_move_r2.py');reader.CAP=4*1024**2
 qmath=mod('retained_quat_math',A/'gani-compatibility-check/compare_gani_layout.py')
 names=['HM_dds3_main0_demo1','HM_dds3_main0_demo10'];actors=[source_targets[n]for n in names]
 clips=[('DD10-right-hand-follow',[2712+12*k for k in range(11)]+[2839]),('DD10-blade-separation-marked',[3099+12*k for k in range(7)]),('DD1-distinct-blade-marked',[3307+10*k for k in range(10)])]
 allframes=sorted({f for _,frames in clips for f in frames});packets=[];ranges=[]
 specs={c['id']:c for a in actors for track in [a['sandSkel'],a['sandMove']]for u in track['units']for c in u['segments']}
 scene=A/'r2/p51_010040_000_final.fsm';before=scene.stat();start=time.monotonic()
 with scene.open('rb')as f:
  for desc in d['selectedPackets']:
   if not any(desc['startFrame']<=fr<desc['startFrame']+desc['frameCount']for fr in allframes):continue
   offsets,flags,bounds,base,hs=reader.parse_packet(f,desc);channels={}
   for sid,c in specs.items():
    g=flags[sid];ch={'type':c['type'],'flags':g,'keys':None}
    if not g&2:
     off=offsets[sid];end=bounds[bisect_right(bounds,off)];raw=reader.read_at(f,desc['offset']+off,end-off)
     ch['keys']=reader.q_keys(qmath,raw,g,desc['frameCount'])if c['type']==0 else reader.decode_vec(raw,g,desc['frameCount'])
     ranges.append({'offset':desc['offset']+off,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'segment':sid})
    channels[sid]=ch
   packets.append({'start':desc['startFrame'],'count':desc['frameCount'],'base':base,'channels':channels,'headerSHA256':hs})
 after=scene.stat();assert(before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)
 def evaluate(segs,ch,t,base=None):
  q=p=None
  for c in segs:
   v=M.curve(ch[c['id']],t,qmath)
   if c['type']==0:q=v
   elif c['type']==3:
    p=v
    if p is not None and base is not None and ch[c['id']]['flags']&4:p=M.add(p,base)
  return p,q
 poses={}
 for frame in allframes:
  packet=next(p for p in packets if p['start']<=frame<p['start']+p['count']);t=frame-packet['start'];ch=packet['channels']
  for a in actors:
   rp,rq=evaluate(a['sandMove']['units'][0]['segments'],ch,t,packet['base']);assert rp is not None and rq is not None
   us={bh[u['nameHash']]:u['segments']for u in a['sandSkel']['units']};memo={}
   def calc(i):
    if i in memo:return memo[i]
    b=bind[i];parent=b['parentIndex'];pp,pq=(rp,rq)if parent<0 else calc(parent)
    local=tuple(b['modelPosition4f'][j]-(bind[parent]['modelPosition4f'][j]if parent>=0 else 0)for j in range(3));q=(0.,0.,0.,1.)
    if i in us:
     xyz,q=evaluate(us[i],ch,t);assert q is not None,(frame,a['name'],i)
     if len(us[i])>1:assert xyz is not None;local=xyz if parent<0 else M.add(local,xyz)
    memo[i]=(M.add(pp,M.rotate(pq,local)),M.mul(pq,q));return memo[i]
   for i in bind:calc(i)
   poses[(frame,a['name'])]=memo
   # Independent comparison with the first pass, at all actual named hand controls.
   for side,i in [('right',bh[0x38b1433c]),('left',bh[0x3e2d77e5])]:
    old=worlds[str(frame)]['hands'][a['name']+':'+side];new=memo[i]
    assert math.dist(old[0],new[0])<1e-12 and M.angle(old[1],new[1])<1e-5
 model_pins=[]
 def load_model(path):
  m=FmdlReader.read_fmdl(path);raw=path.read_bytes();model_pins.append({'path':str(path),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
  table=struct.unpack_from('<Q',raw,8)[0];nf,_,base,_,_,_=struct.unpack_from('<6I',raw,32)
  f={}
  for j in range(nf):typ,over,n,off=struct.unpack_from('<BBHI',raw,table+8*j);f[typ]=(base+off,n+(over<<16))
  bo,nb=f[0];ho,nh=f[22];pal=[];rest=[]
  for j in range(nb):
   ni=struct.unpack_from('<H',raw,bo+48*j)[0];code=struct.unpack_from('<Q',raw,ho+8*ni)[0]&0xffffffff
   pal.append(bh.get(code));rest.append(struct.unpack_from('<3f',raw,bo+48*j+32))
  groups=[]
  if 5 in f:
   off,n=f[5]
   for j in range(n):_,count=struct.unpack_from('<HH',raw,off+68*j);groups.append(struct.unpack_from('<'+str(count)+'H',raw,off+68*j+4))
  # The existing group rows partition every native mesh exactly. Keep this
  # tested structural interpretation separate from the game's FOVA solve.
  group_for={}
  for group,count,first,_,_ in m['meshGroupEntries']:
   assert 0<=group<len(m['meshGroups'])
   for index in range(first,first+count):assert index not in group_for;group_for[index]=group
  assert sorted(group_for)==list(range(len(m['meshes'])))
  return {'path':str(path),'data':m,'palette':pal,'rest':rest,'groups':groups,'groupFor':group_for}
 body=load_model(P/'dds3_main0_def.fmdl');heads=[load_model(P/n)for n in ['cm_m0_head0_v009_cov.fmdl','cm_m0_head0_v011_cov.fmdl']]
 blade=load_model(C/'stock-counter-prop-binding-20261118/bl00_main0_def.fmdl')
 mesh_events=d['meshEvents']
 def show(model,index,actor,frame):
  group=model['groupFor'][index];entry=model['data']['meshGroups'][group];state=not entry['hidden']
  for e in mesh_events:
   if e['strings'][0]['sameSceneFOX2Name']==actor and int(e['strings'][1]['storedHash'],16)==entry['nameHash']:
    for at,_ in e['times']:
     if at<=frame:state=e['ints'][0]!=0
  return state
 def skin(model,mesh,pose):
  points=[]
  for vertex,weights,ids in zip(mesh['vertices'],mesh['attributes']['1'],mesh['attributes']['7']):
   assert sum(weights)==255;value=[0.,0.,0.]
   for weight,local_index in zip(weights,ids):
    if not weight:continue
    src=model['groups'][mesh['boneGroup']][local_index];target=model['palette'][src];assert target is not None
    p,q=pose[target];v=M.add(p,M.rotate(q,M.sub(vertex,model['rest'][src])))
    for j in range(3):value[j]+=v[j]*weight/255
   points.append(tuple(value))
  return points
 geometry={};colors=[(65,126,185),(206,132,57)]
 for frame in allframes:
  data=[]
  for i,name in enumerate(names):
   pose=poses[(frame,name)]
   for model in [body,heads[i]]:
    for j,mesh in enumerate(model['data']['meshes']):
     if show(model,j,name,frame):data.append((skin(model,mesh,pose),mesh['faces'],colors[i]if model is body else(175,150,123)))
  for prop,(p,q)in worlds[str(frame)]['props'].items():
   if prop=='HM_bl00_blod0_cov':continue
   first=2487 if prop.endswith('def1')else 3265
   if frame<first:continue
   for mesh in blade['data']['meshes']:data.append(([M.add(p,M.rotate(q,v))for v in mesh['vertices']],mesh['faces'],(243,244,224)if prop.endswith('def1')else(90,235,140)))
  geometry[frame]=data
 font=ImageFont.load_default(size=18);small=ImageFont.load_default(size=13)
 records=[]
 for label,frames in clips:
  boards=[];views=[]
  for yaw in [math.radians(30),math.radians(120)]:
   elev=math.radians(13);right=(math.cos(yaw),0,-math.sin(yaw));up=(math.sin(yaw)*math.sin(elev),math.cos(elev),math.cos(yaw)*math.sin(elev));depth=(math.sin(yaw)*math.cos(elev),-math.sin(elev),math.cos(yaw)*math.cos(elev))
   project=lambda p,axes=(right,up,depth):tuple(sum(p[j]*v[j]for j in range(3))for v in axes)
   vertices=[project(v)for fr in frames for points,faces,color in geometry[fr]for v in points]
   lo=[min(v[k]for v in vertices)for k in range(2)];hi=[max(v[k]for v in vertices)for k in range(2)]
   scale=min(580/max(.1,hi[0]-lo[0]),375/max(.1,hi[1]-lo[1]));mid=[(lo[k]+hi[k])/2 for k in range(2)]
   views.append((project,scale,mid))
  for frame in frames:
   assert time.monotonic()-start<180,'finite180s render bound'
   image=Image.new('RGB',(1280,430),(25,29,34));draw=ImageDraw.Draw(image)
   for vi,(project,scale,mid)in enumerate(views):
    tris=[]
    for points,faces,color in geometry[frame]:
     projected=[project(p)for p in points]
     for face in faces:
      if len(set(face))<3:continue
      vs=[projected[j]for j in face];xy=[(vi*640+320+(v[0]-mid[0])*scale,215-(v[1]-mid[1])*scale)for v in vs]
      a,b,c=[points[j]for j in face];u=M.sub(b,a);v=M.sub(c,a);normal=(u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]);length=math.sqrt(sum(x*x for x in normal))
      shade=.64+.36*abs(sum(x*y for x,y in zip(normal,(.3,.8,-.5))))/max(length,1e-12)
      tris.append((sum(v[2]for v in vs),xy,tuple(min(255,int(x*shade))for x in color)))
    for depth,xy,color in sorted(tris,key=lambda x:x[0],reverse=True):draw.polygon(xy,fill=color)
    # Explicit diagnostic markers can show occluded anchors; they are not native visibility.
    def marker(point,label,color):
     v=project(point);x=vi*640+320+(v[0]-mid[0])*scale;y=215-(v[1]-mid[1])*scale
     draw.ellipse((x-3,y-3,x+3,y+3),outline=color,width=2);draw.text((x+5,y-13),label,font=small,fill=color)
    for actor_index,name in enumerate(names):
     pose=poses[(frame,name)]
     for side,code in [('R',0x38b1433c),('L',0x3e2d77e5)]:
      marker(pose[bh[code]][0],('DD1'if actor_index==0 else'DD10')+side,(240,130,170)if side=='R'else(100,215,245))
    for prop,(point,rotation)in worlds[str(frame)]['props'].items():
     if prop=='HM_bl00_blod0_cov':continue
     if frame<(2487 if prop.endswith('def1')else 3265):continue
     marker(point,'MOVE20'if prop.endswith('def1')else'MOVE18',(243,244,224)if prop.endswith('def1')else(90,235,140))
   raw=clean/f'{label}-{frame:04}.png';image.save(raw)
   board=Image.new('RGB',(1280,500),(15,18,22));board.paste(image,(0,45));caption=ImageDraw.Draw(board)
   caption.text((12,10),f'p51_010040 | {label} | source frame {frame} | DD1 blue / DD10 orange / MOVE20 white / MOVE18 green',font=font,fill=(245,245,245))
   caption.text((12,478),'Reconstructed owned scene | diagnostic hand/prop anchors may be occluded | selected forward samples at6fps | no native/FOVA/ownership proof',font=small,fill=(210,215,220))
   board.save(titled/f'{label}-{frame:04}.png');boards.append(board)
  gif=out/(label+'.titled.gif');boards[0].save(gif,save_all=True,append_images=boards[1:],duration=167,loop=0,optimize=False)
  thumb=out/(label+'.thumbnail.png');boards[len(boards)//2].save(thumb)
  records.append({'label':label,'views':[{'axes':fn.__defaults__[0],'scale':scale,'mid':mid}for fn,scale,mid in views],'sourceFrames':frames,'displayFps':6,'gif':{'path':str(gif),'bytes':gif.stat().st_size,'sha256':hashlib.sha256(gif.read_bytes()).hexdigest()},'thumbnail':str(thumb)})
 report={'status':'CPU_RECONSTRUCTED_REFERENCE_NOT_NATIVE','models':model_pins,'frames':allframes,'anchorMarkers':'Diagnostic overlays show source hand bones and distinct prop root pivots, including occluded points. MOVE20 white, MOVE18 green; hidden overlay16 omitted.','meshGroupAssignment':'Existing raw row (group,count,first,...) structurally checked as a complete nonoverlapping partition on every loaded model; native FOVA/visibility solve is not reproduced.',
 'storedSceneHandReplayMaxError':0,'handReplayScope':'Second full96-parent solve agrees with the hand-only solve at every selected right/left hand within1e-12m/1e-5degree.',
 'freshPrivateFsmBytes':reader.READ,'readCap':reader.CAP,'byteRanges':ranges,'clips':records,'elapsedSeconds':time.monotonic()-start,
 'limits':['All source motion remains forward; no altered actor/prop poses. Same-package heads are appearance references.',
 'Independent model visibility and named mesh overrides are shown using parsed model defaults, not complete native FOVA/material/physics evaluation.',
 'Bloody-overlay mesh is omitted: both configured mesh hashes remain hidden during this interval.','No view proves a native gameplay attachment, transfer command, weapon behavior or source frame-rate identity.']}
 with(out/'VISUAL-RECEIPT.PRIVATE.json').open('x',encoding='utf-8')as f:json.dump(report,f,indent=2)
 print(json.dumps({'clips':records,'readBytes':reader.READ,'elapsedSeconds':report['elapsedSeconds']},indent=2))
if __name__=='__main__':main()
