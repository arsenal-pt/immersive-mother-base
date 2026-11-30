"""Two named retained-model controls, using each model's own FMDL hierarchy."""
from pathlib import Path
from bisect import bisect_right
import json,hashlib,math,struct,importlib.util
H=Path(__file__).resolve().parent;C=H.parent;A=C/'motherbase-scene-asset-identification-20261118'
K=C/'motherbase-cutscene-training-20261026/selected-cinematic-packages-01'
def sha(b):return hashlib.sha256(b).hexdigest()
def module(n,p):
 s=importlib.util.spec_from_file_location(n,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
def main():
 M=module('rigid_math',H/'Measure-Blade-Hands.py');reader=module('scene_reader',A/'010040-dd-pair-qualification/measure_dd_move_r2.py');reader.CAP=2*1024**2
 qm=module('quat',A/'gani-compatibility-check/compare_gani_layout.py');data=json.loads((H/'INPUT-DISCOVERY.PRIVATE.json').read_bytes());old=json.loads((H/'HAND-PROP-FRAMES.PRIVATE.json').read_bytes())['frames']
 cfg=[('HM_oce0_main0_def','f30050_ocelot.fpk','e9330a6700eaf35d4181cfdc65ad7bfb222cfeb9dcf1891bc391cd53df9f6317','oce0_main0_def.fmdl','93af89c4d7c08156b4819cf21b0cc3f154a9ab2a8ca1452295ff371335800a24'),
 ('HM_dds9_main0_def4','f30050_d000.fpk','a81a2bd05a5dfa009335b238e5c0df6b7084f359bb39de06aa22be23abd95682','dds9_main0_def.fmdl','b583b3e96dd376784aba72666f58b7c161cbebe43f354e46a8652649192cdad4')]
 actors=[];specs={};rigs=[];packReads=0
 for name,package,pin,model,indexpin in cfg:
  idx=(K/(package+'.index.jsonl')).read_bytes();assert sha(idx)==indexpin
  ix=[json.loads(r)for r in idx.splitlines()];member,=[r for r in ix if r['name'].endswith('/'+model)]
  path=K/package;before=path.stat();assert before.st_size<4*1024**2
  raw=path.read_bytes();packReads+=len(raw);assert sha(raw)==pin
  b=raw[member['offset']:member['offset']+member['declared_size']];assert len(b)==member['declared_size']and b[:4]==b'FMDL'
  after=path.stat();assert(before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_ino,after.st_size,after.st_mtime_ns)
  table=struct.unpack_from('<Q',b,8)[0];nf,_,base,_,_,_=struct.unpack_from('<6I',b,32);ft={}
  for j in range(nf):typ,over,n,off=struct.unpack_from('<BBHI',b,table+8*j);ft[typ]=(base+off,n+(over<<16))
  off,nb=ft[0];ho,nh=ft[22];bind={};byhash={}
  for j in range(nb):
   ni,parent=struct.unpack_from('<Hh',b,off+j*48);code=struct.unpack_from('<Q',b,ho+8*ni)[0]
   bind[j]={'parent':parent,'pivot':struct.unpack_from('<3f',b,off+j*48+32),'hash':hex(code)};assert code&0xffffffff not in byhash;byhash[code&0xffffffff]=j
  named={'right':byhash[0x38b1433c],'left':byhash[0x3e2d77e5],'waist':byhash[0x36c5b26b]};needed=set()
  for i in named.values():
   while i>=0:needed.add(i);i=bind[i]['parent']
  target=next(t for t in data['targets']if t['name']==name);units={}
  for u in target['sandSkel']['units']:
   i=byhash.get(u['nameHash'])
   if i in needed:units[i]=u['segments']
  for items in list(units.values())+[target['sandMove']['units'][0]['segments']]:
   for c in items:specs[c['id']]=c
  actors.append({'name':name,'bind':bind,'named':named,'units':units,'move':target['sandMove']['units'][0]['segments']})
  rigs.append({'name':name,'privatePack':str(path),'packSHA256':pin,'indexSHA256':indexpin,'member':member,'modelSHA256':sha(b),'boneCount':nb,'namedBoneIndices':named,'handAncestorIndices':sorted(needed),'fmdlBones':bind})
 assert packReads<8*1024**2
 packets=[];ranges=[];scene=A/'r2/p51_010040_000_final.fsm';before=scene.stat()
 with scene.open('rb')as f:
  for d in data['selectedPackets']:
   offsets,flags,bounds,base,hh=reader.parse_packet(f,d);channels={}
   for sid,c in specs.items():
    flag=flags[sid];ch={'type':c['type'],'flags':flag,'keys':None}
    if not flag&2:
     off=offsets[sid];end=bounds[bisect_right(bounds,off)];raw=reader.read_at(f,d['offset']+off,end-off)
     ch['keys']=reader.q_keys(qm,raw,flag,d['frameCount'])if c['type']==0 else reader.decode_vec(raw,flag,d['frameCount'])
     ranges.append({'offset':d['offset']+off,'bytes':len(raw),'sha256':sha(raw),'segment':sid})
    channels[sid]=ch
   packets.append({'start':d['startFrame'],'count':d['frameCount'],'base':base,'channels':channels,'headerSHA256':hh})
 after=scene.stat();assert(before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_ino,after.st_size,after.st_mtime_ns)
 def evals(ch,segs,t,base=None):
  p=q=None
  for s in segs:
   v=M.curve(ch[s['id']],t,qm)
   if s['type']==0:q=v
   else:
    p=v
    if p is not None and base is not None and ch[s['id']]['flags']&4:p=M.add(p,base)
  return p,q
 worlds={};unknown=[]
 for frame in range(2487,3398):
  packet=next(p for p in packets if p['start']<=frame<p['start']+p['count']);ch=packet['channels'];t=frame-packet['start'];hands={}
  for a in actors:
   rootp,rootq=evals(ch,a['move'],t,packet['base'])
   if rootp is None or rootq is None:unknown.append([frame,a['name'],'MOVE']);continue
   memo={};bind=a['bind']
   def calc(i):
    if i in memo:return memo[i]
    b=bind[i];parent=b['parent'];previous=(rootp,rootq)if parent<0 else calc(parent)
    if previous is None:memo[i]=None;return None
    p=M.sub(b['pivot'],bind[parent]['pivot']if parent>=0 else(0.,0.,0.));q=(0.,0.,0.,1.)
    if i in a['units']:
     xyz,q=evals(ch,a['units'][i],t)
     if q is None or(len(a['units'][i])>1 and xyz is None):unknown.append([frame,a['name'],i]);memo[i]=None;return None
     if xyz is not None:p=xyz if parent<0 else M.add(p,xyz)
    pp,pq=previous;memo[i]=(M.add(pp,M.rotate(pq,p)),M.mul(pq,q));return memo[i]
   for side,i in a['named'].items():
    pose=calc(i)
    if pose is not None:hands[a['name']+':'+side]=pose
  worlds[frame]=hands
 stats=[]
 for prop in ['HM_bl00_main0_def1','HM_bl00_main0_def','HM_bl00_blod0_cov']:
  for a in actors:
   for side in ['right','left','waist']:
    key=a['name']+':'+side;pairs=[]
    for frame,hands in worlds.items():
     p=old[str(frame)]['props'].get(prop)
     if p is not None and key in hands:pairs.append((frame,hands[key],p))
    if pairs:
     close=[f for f,h,p in pairs if math.dist(h[0],p[0])<=.2]
     stats.append({'prop':prop,'actorBone':key,'samples':len(pairs),'minDistanceM':min(math.dist(h[0],p[0])for _,h,p in pairs),'maxDistanceM':max(math.dist(h[0],p[0])for _,h,p in pairs),'within20cmSpans':M.ranges(close)})
 result={'privatePackReadBytes':packReads,'privateFsmReadBytes':reader.READ,'rigs':rigs,'statistics':stats,'unknownChannels':unknown,'byteRanges':ranges,
 'qualification':'Own-model FMDL hierarchy and stored source curves. Reconstructed scene transform controls, not native attachment or physics. Player hands are not covered.'}
 p=H/'ALTERNATE-HAND-CONTROLS.PRIVATE.json'
 with p.open('x',encoding='utf-8')as f:json.dump(result,f,indent=2)
 with(H/'ALTERNATE-HAND-FRAMES.PRIVATE.json').open('x',encoding='utf-8')as f:json.dump(worlds,f,separators=(',',':'))
 print(json.dumps(stats,indent=2));print('READ',packReads,reader.READ,'UNKNOWN',len(unknown));print('OUTPUT',p.stat().st_size,sha(p.read_bytes()))
if __name__=='__main__':main()
