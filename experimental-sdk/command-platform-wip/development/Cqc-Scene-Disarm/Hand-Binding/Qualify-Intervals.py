"""Exact fighter/control intervals and mesh-hash links from the frozen samples."""
from pathlib import Path
import importlib.util,json,hashlib,math,struct,sys
H=Path(__file__).resolve().parent;C=H.parent
def module(name,p):
 spec=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def main():
 M=module('measured_math',H/'Measure-Blade-Hands.py');world=json.loads((H/'HAND-PROP-FRAMES.PRIVATE.json').read_bytes())['frames']
 d=json.loads((H/'INPUT-DISCOVERY.PRIVATE.json').read_bytes());bounds=[(2487,2530),(2531,2711),(2712,2839),(2840,3125),(3126,3213),(3214,3264),(3265,3306),(3307,3397)]
 names=['HM_dds3_main0_demo1','HM_dds3_main0_demo10'];props=[t['name']for t in d['targets']if t['name'].startswith('HM_bl00')]
 rows=[]
 for prop in props:
  for lo,hi in bounds:
   for name in names:
    for side in ['right','left','waist']:
     entries=[]
     for f in range(lo,hi+1):
      w=world[str(f)];hand=w['hands'].get(name+':'+side);blade=w['props'].get(prop)
      if hand is not None and blade is not None:entries.append((f,hand,blade,M.relative(hand,blade)))
     if not entries:continue
     reference=entries[0][3];hp=entries[0][1];bp=entries[0][2]
     rows.append({'prop':prop,'span':[lo,hi],'samples':len(entries),'actorBone':name+':'+side,
      'minOriginDistanceM':min(math.dist(h[0],p[0])for _,h,p,_ in entries),'maxOriginDistanceM':max(math.dist(h[0],p[0])for _,h,p,_ in entries),
      'maxRelativePositionFromFirstM':max(math.dist(r[0],reference[0])for *_,r in entries),
      'maxRelativeAngleFromFirstDegrees':max(M.angle(r[1],reference[1])for *_,r in entries),
      'handTravelFromFirstM':max(math.dist(h[0],hp[0])for _,h,_,_ in entries),'handAngleFromFirstDegrees':max(M.angle(h[1],hp[1])for _,h,_,_ in entries),
      'propTravelFromFirstM':max(math.dist(p[0],bp[0])for _,_,p,_ in entries),'propAngleFromFirstDegrees':max(M.angle(p[1],bp[1])for _,_,p,_ in entries),
      'firstRelativePosition':reference[0],'firstRelativeRotation':reference[1]})
 comparison=[]
 for a,b in [('HM_bl00_main0_def','HM_bl00_blod0_cov'),('HM_bl00_main0_def','HM_bl00_main0_def1')]:
  pairs=[(f,w['props'][a],w['props'][b])for f,w in world.items()if a in w['props']and b in w['props']]
  comparison.append({'a':a,'b':b,'samples':len(pairs),'minRootDistanceM':min(math.dist(x[0],y[0])for _,x,y in pairs),'maxRootDistanceM':max(math.dist(x[0],y[0])for _,x,y in pairs),'maxRotationDegrees':max(M.angle(x[1],y[1])for _,x,y in pairs)})
 dec=C/'asset-tool-stable-execution-20261026/prepared-shared233-r2/public/tools/asset-reference-pipeline/decoder';sys.path.insert(0,str(dec));import FmdlReader
 bodypath=C/'motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification/dds3_main0_def.fmdl';raw=bodypath.read_bytes();body=FmdlReader.read_fmdl(bodypath)
 table=struct.unpack_from('<Q',raw,8)[0];nf,_,base,_,_,_=struct.unpack_from('<6I',raw,32);features={}
 for j in range(nf):typ,over,n,off=struct.unpack_from('<BBHI',raw,table+8*j);features[typ]=(base+off,n+(over<<16))
 bo,nb=features[0];ho,nh=features[22];palette=[]
 for j in range(nb):ni=struct.unpack_from('<H',raw,bo+48*j)[0];palette.append(struct.unpack_from('<Q',raw,ho+8*ni)[0])
 go,ng=features[5];groups=[]
 for j in range(ng):_,count=struct.unpack_from('<HH',raw,go+68*j);groups.append(struct.unpack_from('<'+str(count)+'H',raw,go+68*j+4))
 exactgroup=next(i for i,g in enumerate(body['meshGroups'])if g['nameHash']==0xccf6adde1f33)
 assignment=next(r for r in body['meshGroupEntries']if r[0]==exactgroup);group,count,first,*_=assignment
 influenced={}
 for mi in range(first,first+count):
  mesh=body['meshes'][mi]
  for weights,indices in zip(mesh['attributes']['1'],mesh['attributes']['7']):
   for weight,index in zip(weights,indices):
    if weight:
     bone=groups[mesh['boneGroup']][index];key=hex(palette[bone]);influenced[key]=influenced.get(key,0)+weight
 bone_by_hash={int(b['nameHash64'],16):b for b in d['rig']['fmdlBoneHierarchy']}
 event=d['bladeEvents'];unresolved3397=next(e for e in event if e['evtType']=='ExecCommand'and e['times'][0][0]==3397)
 matches=[]
 for value in unresolved3397['strings']:
  code=int(value['storedHash'],16)
  if code in bone_by_hash:matches.append({'eventHash':value['storedHash'],'DDS3BoneIndex':bone_by_hash[code]['boneIndex']})
  if code==0x1ceef08b256e:matches.append({'eventHash':value['storedHash'],'bladeModelBoneIndex':0})
 out={'intervals':rows,'distinctPropComparisons':comparison,
  'dd10VisibleMeshTarget':{'hash':'0xccf6adde1f33','groupIndex':exactgroup,'rawAssignment':assignment,'interpretedMeshIndices':list(range(first,first+count)),'weightedBoneHashes':influenced,
   'sourceBodyHash':body['sha256'],'qualification':'Raw table row interpretation is verified as a complete partition by the companion visual reader; no native mesh/FOVA solve.'},
  'frame3397UnresolvedCommand':unresolved3397,'exactModelBoneHashMatchesInCommand':matches,
  'commandInterpretation':'The blade root-bone literal matches exactly; the operation and remaining arguments are unresolved. No ownership transition is inferred.'}
 dest=H/'QUALIFIED-INTERVALS.PRIVATE.json'
 with dest.open('x',encoding='utf-8')as f:json.dump(out,f,indent=2)
 for r in rows:
  if r['actorBone'].endswith(':right')and(('demo10:'in r['actorBone']and r['prop'].endswith('def1'))or('demo1:'in r['actorBone']and r['prop']=='HM_bl00_main0_def')):print('INTERVAL',json.dumps(r))
 print('PROPS',json.dumps(comparison));print('EMBEDDED',json.dumps(out['dd10VisibleMeshTarget']));print('CMD3397',json.dumps(matches));print('OUTPUT',dest.stat().st_size,hashlib.sha256(dest.read_bytes()).hexdigest())
if __name__=='__main__':main()
