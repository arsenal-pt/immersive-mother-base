"""Finite stock-scene hand/prop transform comparison; no engine or installation.

Uses the already reviewed 010040 scene curve and parent-composition method.
No-data curves remain unknown, except unanimated model pivots are reported
separately as a rest-pivot hypothesis. Clocks are raw source frames.
"""
from pathlib import Path
from bisect import bisect_right
from collections import Counter
import hashlib,importlib.util,json,math,struct
H=Path(__file__).resolve().parent
A=H.parent/'motherbase-scene-asset-identification-20261118'
P=A/'010040-dd-pair-qualification'
LO,HI=2487,3397
def sha(b):return hashlib.sha256(b).hexdigest()
def module(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def unit(q):
 n=math.sqrt(sum(v*v for v in q));assert n>0;return tuple(v/n for v in q)
def mul(a,b):
 x,y,z,w=a;X,Y,Z,W=b
 return unit((w*X+x*W+y*Z-z*Y,w*Y-x*Z+y*W+z*X,w*Z+x*Y-y*X+z*W,w*W-x*X-y*Y-z*Z))
def inv(q):return (-q[0],-q[1],-q[2],q[3])
def rotate(q,p):
 x,y,z,w=q;X,Y,Z=p
 tx,ty,tz=2*(y*Z-z*Y),2*(z*X-x*Z),2*(x*Y-y*X)
 return (X+w*tx+y*tz-z*ty,Y+w*ty+z*tx-x*tz,Z+w*tz+x*ty-y*tx)
def add(a,b):return tuple(x+y for x,y in zip(a,b))
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def angle(a,b):return math.degrees(2*math.acos(min(1,abs(sum(x*y for x,y in zip(unit(a),unit(b)))))))
def slerp(a,b,t):
 a,b=unit(a),unit(b);d=sum(x*y for x,y in zip(a,b))
 if d<0:b=tuple(-x for x in b);d=-d
 if d>.9995:return unit(tuple(x+(y-x)*t for x,y in zip(a,b)))
 theta=math.acos(min(1,d));st=math.sin(theta)
 return unit(tuple((math.sin((1-t)*theta)*x+math.sin(t*theta)*y)/st for x,y in zip(a,b)))
def curve(c,t,qmath):
 if c['keys'] is None:return None
 keys=c['keys'];i=max(0,bisect_right([k[0]for k in keys],t)-1);a=keys[i]
 v=unit(qmath.dequant(*a[1:]))if c['type']==0 else tuple(a[1:])
 if i+1==len(keys)or t==a[0]:return v
 b=keys[i+1];u=(t-a[0])/(b[0]-a[0])
 w=unit(qmath.dequant(*b[1:]))if c['type']==0 else tuple(b[1:])
 return slerp(v,w,u)if c['type']==0 else tuple(x+(y-x)*u for x,y in zip(v,w))
def relative(hand,prop):
 p,q=hand;v,r=prop;return rotate(inv(q),sub(v,p)),mul(inv(q),r)
def ranges(frames):
 out=[]
 for f in frames:
  if out and f==out[-1][1]+1:out[-1][1]=f
  else:out.append([f,f])
 return out
def main():
 discovery=json.loads((H/'INPUT-DISCOVERY.PRIVATE.json').read_bytes())
 structure=json.loads((A/'r2/010040-STRUCTURE.PRIVATE.json').read_bytes())
 rig=discovery['rig'];bind={x['boneIndex']:x for x in rig['fmdlBoneHierarchy']}
 hashes={int(x['nameHash32'],16):i for i,x in bind.items()}
 named={'right':hashes[0x38b1433c],'left':hashes[0x3e2d77e5],'waist':hashes[0x36c5b26b]}
 needed=set()
 for i in named.values():
  while i>=0:needed.add(i);i=bind[i]['parentIndex']
 actors=[t for t in discovery['targets']if t['name'].startswith('HM_dds3')]
 props=[t for t in discovery['targets']if t['name'].startswith('HM_bl00')]
 assert len(props)==3 and len(actors)>=2
 specs={};actor_units={}
 for target in actors:
  us={}
  for u in target['sandSkel']['units']:
   idx=hashes.get(u['nameHash'])
   if idx in needed:us[idx]=u['segments']
  # Only the exact DDS3 native hierarchy is used. Missing driven ancestors remain unknown.
  actor_units[target['name']]=us
  for items in us.values():
   for c in items:specs[c['id']]=c
 for target in actors+props:
  for track in [target['sandMove']]+([target['sandSkel']]if target in props else[]):
   for u in track['units']:
    for c in u['segments']:specs[c['id']]=c
 reader=module('saved_scene_reader',P/'measure_dd_move_r2.py')
 qpath=A/'gani-compatibility-check/compare_gani_layout.py'
 assert sha(qpath.read_bytes())=='6264bce7300ed7f596979a60cccf1ff6147a97fb99cc802da5a85d5ebd4941f4'
 qmath=module('saved_quaternion_reader',qpath);reader.CAP=16*1024**2
 fsm=A/'r2/p51_010040_000_final.fsm';before=fsm.stat();assert before.st_size==31418368
 packets=[];reads=[];flags=Counter()
 with fsm.open('rb')as f:
  for d in discovery['selectedPackets']:
   offsets,fs,bounds,base,header=reader.parse_packet(f,d);channels={}
   for sid,c in specs.items():
    flag=fs[sid];flags[flag]+=1
    ch={'type':c['type'],'flags':flag,'keys':None}
    if not flag&2:
     off=offsets[sid];end=bounds[bisect_right(bounds,off)]
     raw=reader.read_at(f,d['offset']+off,end-off)
     if (c['type'],c['componentBits'])==(0,18):ch['keys']=reader.q_keys(qmath,raw,flag,d['frameCount'])
     elif (c['type'],c['componentBits'])==(3,32):ch['keys']=reader.decode_vec(raw,flag,d['frameCount'])
     else:raise NotImplementedError((sid,c))
     reads.append({'offset':d['offset']+off,'bytes':len(raw),'sha256':sha(raw),'segment':sid,'packetStart':d['startFrame']})
    channels[sid]=ch
   packets.append({'start':d['startFrame'],'count':d['frameCount'],'base':base,'headerSHA256':header,'channels':channels})
 after=fsm.stat();assert(before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)
 unknown=Counter();world={};prop_modes=Counter();records=[]
 def eval_channels(channels,segments,t,base=None):
  q,p=None,None
  for c in segments:
   v=curve(channels[c['id']],t,qmath)
   if c['type']==0:q=v
   elif c['type']==3:
    p=v
    if p is not None and base is not None and channels[c['id']]['flags']&4:p=add(p,base)
  return p,q
 for frame in range(LO,HI+1):
  packet=next(p for p in packets if p['start']<=frame<p['start']+p['count']);t=frame-packet['start'];ch=packet['channels'];hands={}
  for target in actors:
   rootp,rootq=eval_channels(ch,target['sandMove']['units'][0]['segments'],t,packet['base'])
   if rootp is None or rootq is None:unknown[(target['name'],'MOVE')]+=1;continue
   us=actor_units[target['name']];memo={}
   def solve(i):
    if i in memo:return memo[i]
    b=bind[i];parent=b['parentIndex'];prior=(rootp,rootq)if parent<0 else solve(parent)
    if prior is None:memo[i]=None;return None
    local=tuple(b['modelPosition4f'][j]-(bind[parent]['modelPosition4f'][j]if parent>=0 else 0)for j in range(3))
    rot=(0.,0.,0.,1.)
    if i in us:
     p,q=eval_channels(ch,us[i],t)
     if q is None:unknown[(target['name'],'SKEL_'+str(i))]+=1;memo[i]=None;return None
     rot=q
     if len(us[i])>1:
      if p is None:unknown[(target['name'],'SKEL_VEC_'+str(i))]+=1;memo[i]=None;return None
      local=p if parent<0 else add(local,p)
    pp,pq=prior;memo[i]=(add(pp,rotate(pq,local)),mul(pq,rot));return memo[i]
   for side,i in named.items():
    pose=solve(i)
    if pose is not None:hands[target['name']+':'+side]=pose
  propworld={}
  for prop in props:
   p,q=eval_channels(ch,prop['sandMove']['units'][0]['segments'],t,packet['base'])
   if p is None or q is None:unknown[(prop['name'],'MOVE')]+=1;continue
   skel=prop['sandSkel']['units'];assert len(skel)==1
   lp,lq=eval_channels(ch,skel[0]['segments'],t)
   if lp is None and lq is None:mode='MOVE_PLUS_MODEL_REST_PIVOT_HYPOTHESIS';lp=(0.,0.,0.);lq=(0.,0.,0.,1.)
   elif lp is None or lq is None:unknown[(prop['name'],'PARTIAL_SKEL')]+=1;continue
   else:mode='MOVE_PLUS_STORED_SKEL_ROOT'
   value=(add(p,rotate(q,lp)),mul(q,lq));propworld[prop['name']]=value;prop_modes[(prop['name'],mode)]+=1
   options=[]
   for hand,pose in hands.items():
    rel=relative(pose,value);options.append({'actorBone':hand,'distance':math.dist(value[0],pose[0]),'relativePosition':rel[0],'relativeRotation':rel[1]})
   options.sort(key=lambda x:x['distance'])
   records.append({'frame':frame,'prop':prop['name'],'propMode':mode,'comparisons':options})
  world[frame]={'hands':hands,'props':propworld}
 # A rigid attachment should have a stable complete hand-relative transform,
 # not only a close origin. Measure maximal contiguous windows against their first sample.
 stats=[]
 for prop in props:
  for actor in actors:
   for side in named:
    key=actor['name']+':'+side;rows=[]
    for row in records:
     if row['prop']==prop['name']:
      c=next((x for x in row['comparisons']if x['actorBone']==key),None)
      if c:rows.append((row['frame'],c))
    if not rows:continue
    near=[f for f,c in rows if c['distance']<=.20]
    runs=[];start=None;reference=None;last=None;maximumP=maximumQ=0.
    for f,c in rows:
     if start is None or last!=f-1 or math.dist(c['relativePosition'],reference['relativePosition'])>.01 or angle(c['relativeRotation'],reference['relativeRotation'])>3:
      if start is not None:runs.append({'span':[start,last],'frames':last-start+1,'maxPositionResidualM':maximumP,'maxAngleResidualDegrees':maximumQ,'offset':reference['relativePosition'],'rotation':reference['relativeRotation']})
      start=f;reference=c;maximumP=maximumQ=0.
     maximumP=max(maximumP,math.dist(c['relativePosition'],reference['relativePosition']));maximumQ=max(maximumQ,angle(c['relativeRotation'],reference['relativeRotation']));last=f
    if start is not None:runs.append({'span':[start,last],'frames':last-start+1,'maxPositionResidualM':maximumP,'maxAngleResidualDegrees':maximumQ,'offset':reference['relativePosition'],'rotation':reference['relativeRotation']})
    stats.append({'prop':prop['name'],'actorBone':key,'sampleCount':len(rows),'minDistanceM':min(c['distance']for _,c in rows),'maxDistanceM':max(c['distance']for _,c in rows),'within20cmSpans':ranges(near),'stableRuns':sorted(runs,key=lambda x:-x['frames'])[:8]})
 # Independent algebra controls: inverse/forward restoration and a known +90Y basis.
 assert math.dist(rotate((0,math.sqrt(.5),0,math.sqrt(.5)),(0,0,1)),(1,0,0))<1e-12
 testhand=((3.,2.,1.),unit((.1,.2,.3,.9)));testprop=((2.,-1.,4.),unit((.3,.2,-.1,.9)))
 rp,rq=relative(testhand,testprop)
 assert math.dist(add(testhand[0],rotate(testhand[1],rp)),testprop[0])<1e-12 and angle(mul(testhand[1],rq),testprop[1])<1e-5
 data={'frames':[LO,HI],'clock':'raw source frames; chosen preview30/s is not native timing','readBytes':reader.READ,'readCap':reader.CAP,
 'sourceFsmHistoricalSHA256':structure['fsm']['identityFromExtractReceiptSha256'],'fsmStatStable':True,
 'handBones':named,'evaluatedActors':[t['name']for t in actors],'props':[t['name']for t in props],'segmentFlags':dict(flags),
 'propModes':[{'prop':a,'mode':b,'frames':n}for(a,b),n in prop_modes.items()],
 'unknownChannels':[{'target':a,'channel':b,'samples':n}for(a,b),n in unknown.items()],
 'qualifications':['Exact owned data identities and stored clocks, reconstructed local-parent scene transforms. Not a native attachment API or runtime ownership record.',
 'Missing driven ancestor data remains unknown. Missing nonanimated helper units use the existing neutral FMDL parent construction.',
 'No-data prop root is separately labeled a rest-pivot hypothesis; it is never treated as a stored zero curve.',
 'Stable-run threshold1cm/3degrees is authored diagnostic only; proximity alone does not identify a holder. Visibility is joined separately.'],
 'statistics':stats,'byteRanges':reads}
 for name,obj in [('HAND-PROP-MEASUREMENTS.PRIVATE.json',data),('HAND-PROP-FRAMES.PRIVATE.json',{'frames':world}),('HAND-PROP-COMPARISONS.PRIVATE.json',records)]:
  with(H/name).open('x',encoding='utf-8')as f:json.dump(obj,f,separators=(',',':'))
  print(name,(H/name).stat().st_size,sha((H/name).read_bytes()))
 print('READ',reader.READ,'ACTORS',len(actors),'UNKNOWN',len(unknown),'PROP_MODES',list(prop_modes.items()))
 for row in sorted(stats,key=lambda r:-(r['stableRuns'][0]['frames']if r['stableRuns']else 0))[:18]:print('STABLE',json.dumps(row))
if __name__=='__main__':main()
