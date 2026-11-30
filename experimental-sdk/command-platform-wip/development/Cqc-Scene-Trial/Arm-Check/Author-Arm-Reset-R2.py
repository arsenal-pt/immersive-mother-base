"""Later stock tail and finite tangent-matched return, original source contacts retained.
All source402..596 poses run forward; only authored return keys change velocity.
"""
from pathlib import Path
import os,json,runpy,math,copy
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
H=Path(__file__).resolve().parent;C=H.parent;R=C/'imb-010060-arm-reset-20261119'
m=runpy.run_path(str(R/'Continue-Cached-Arm-Source-R3.py'));m['p']['packets']+=json.loads((R/'NEXT-PACKET-KEYS.PRIVATE.json').read_bytes())['packets']
base=runpy.run_path(str(C/'imb-cqc-return-20261118/Author-Station-Return-R2.py'));unit,mul,conj,rotate=[base[k]for k in ['unit','mul','conj','rotate']]
old=json.loads((R/'ARM-RESET-LOCAL-CONTROLS.PRIVATE.json').read_bytes());ctl=m['ctl'];source={};cut=596;K=cut-402;N=K+96;M=12
for name,skel,move in [('check',25,26),('feed',27,29)]:
 seq=copy.deepcopy(ctl['actors'][name]['frames'])
 for f in range(520,cut+1):seq.append({'source':f,'controls':m['controls'](*m['pose'](skel,move,f))})
 source[name]=seq
receiver=np.asarray(source['feed'][0]['controls'][1]);boots=json.loads((C/'imb-cqc-return-20261118/BOOT-BIND.PRIVATE.json').read_bytes())['feet']
rig=m['rig'];reset={};seq={}
for role,other,count in [('check','feed',4),('feed','check',6)]:
 reset[role]=base['make_role'](source[role][-1],source[other][0],receiver,rig['fmdlBoneHierarchy'],count,'right',boots);seq[role]=source[role]+reset[role]['frames'][1:]
def flip(row):
 a=base['swapped'](row,receiver)
 if a[0][3]<0:a[0]=-a[0]
 return {'controls':[x.tolist()for x in a]}
def qlog(q):
 q=unit(q)
 if q[3]<0:q=-q
 n=np.linalg.norm(q[:3]);return q[:3]*(2*math.atan2(n,q[3])/n)if n>1e-12 else np.zeros(3)
def qexp(v):
 n=np.linalg.norm(v);return np.r_[v*(math.sin(n/2)/n),math.cos(n/2)]if n>1e-12 else np.array([0.,0.,0.,1.])
def reflect(p,n):
 p=np.asarray(p);n=np.asarray(n)
 return unit(mul(mul(p,conj(n)),p))if len(p)==4 else 2*p-n
changes={}
for role,other in [('check','feed'),('feed','check')]:
 a=copy.deepcopy(seq[role]);incoming=a[K-1]['controls'];join=a[K]['controls'];nextrow=flip(source[other][1])['controls'];end=a[N]['controls'];basefirst=a[K+1]['controls'];baselast=a[N-1]['controls'];first=[reflect(p,n)for p,n in zip(join,incoming)];last=[reflect(p,n)for p,n in zip(end,nextrow)]
 maxima={}
 for boundary,offset,reference,target,forward in [('source_to_walk',K,basefirst,first,True),('walk_to_next_source',N,baselast,last,False)]:
  diffs=[qlog(mul(t,conj(np.asarray(b))))if len(b)==4 else np.asarray(t)-np.asarray(b)for b,t in zip(reference,target)];vmax=rmax=0.
  for j in range(1,M):
   f=j*(1-j/M)**2/(1-1/M)**2;idx=offset+j if forward else offset-j
   for slot,(orig,diff)in enumerate(zip(a[idx]['controls'],diffs)):
    orig=np.asarray(orig)
    if len(orig)==4:
     q=unit(mul(qexp(diff*f),orig));q=-q if np.dot(q,orig)<0 else q;a[idx]['controls'][slot]=q.tolist();rmax=max(rmax,float(np.linalg.norm(diff*f)*180/math.pi))
    else:a[idx]['controls'][slot]=(orig+diff*f).tolist();vmax=max(vmax,float(np.linalg.norm(diff*f)))
  maxima[boundary]={'intervals':M,'maximumControlVectorAdjustmentM':vmax,'maximumControlAngleAdjustmentDegrees':rmax,'nativeCurveContract':'First/last authored interval reflected from adjacent stock key; linear vector + shortest quaternion slerp, then12-frame smooth spatial envelope'}
 seq[role]=a;changes[role]=maxima
rounds={'a_round1':seq['check'],'b_round1':seq['feed'],'a_round2':[flip(x)for x in seq['feed']],'b_round2':[flip(x)for x in seq['check']]}
common={k:{'frames':v}for k,v in rounds.items()}
with(H/'R2-COMMON-PREFIT.PRIVATE.json').open('x',encoding='utf-8')as stream:json.dump({'actors':common,'frameCount':N,'controlSlotTypes':ctl['controlSlotTypes']},stream,separators=(',',':'))
actors={}
for name,rows in rounds.items():
 frame=old['physicalActorFrames'][name[0]];p=np.asarray(frame['originXZ']);inv=conj(np.asarray(frame['quaternionXYZW']));out=[]
 for i,row in enumerate(rows):
  a=base['arrays'](row);a[0]=unit(mul(inv,a[0]));
  if a[0][3]<0:a[0]=-a[0]
  for slot in base['WORLD_VECTORS']:a[slot]=rotate(inv,a[slot]-p)
  out.append({'frame':i,'controls':[x.tolist()for x in a]})
 actors[name]={'frames':out,'fixedPlaybackFrame':frame,'physicalActor':name[0],'sourceRole':'check'if name in ('a_round1','b_round2')else'feed'}
profile={k:old[k]for k in ['controlSlotTypes','geometryBoneIndices','unitContract','physicalActorFrames','relativeMarkSpacingM','swap']};profile.update(actors=actors,frameCount=N,sourceFramesInclusive=[402,cut],authoredReturnIntervals=96,roundDurationSeconds=N/30,action='R2 forward unarmed arm-check, stock tail596 and tangent-matched walking reset',nativeGameplayVerified=False,propTransferVerified=False,tangentRecipe=changes)
with(H/'R2-PREFIT-LOCAL.PRIVATE.json').open('x',encoding='utf-8')as stream:json.dump(profile,stream,separators=(',',':'))
with(H/'R2-STEP-PLAN.PRIVATE.json').open('x',encoding='utf-8')as stream:json.dump(reset,stream,separators=(',',':'))
print('ROUNDS',N,N/30,'CHANGES',json.dumps(changes,indent=2))
