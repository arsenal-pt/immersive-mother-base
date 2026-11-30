"""Native decoded joins, material footing, original upper-body and loop checks."""
from pathlib import Path
import json,sys,os,math
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
H=Path(__file__).resolve().parent;C=H.parent;R=C/'imb-010060-arm-reset-20261119';profileName,folder,tag=sys.argv[1:];p=json.loads((H/profileName).read_bytes());N=p['frameCount'];K=p['sourceFramesInclusive'][1]-402;names=json.loads((H/'R2-DIAGNOSIS.PRIVATE.json').read_bytes())['bodyBoneNames'];world={};soles={}
def rot(q):
 x,y,z,w=q;return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
def compose(a,b):return np.concatenate((a[3]*b[...,:3]+b[...,3:]*a[:3]+np.cross(a[:3],b[...,:3]),a[3]*b[...,3:]-np.sum(a[:3]*b[...,:3],axis=-1,keepdims=True)),axis=-1)
def angle(a,b):
 a=a/np.linalg.norm(a,axis=-1,keepdims=True);b=b/np.linalg.norm(b,axis=-1,keepdims=True);return np.degrees(4*np.arcsin(np.minimum(1,np.minimum(np.linalg.norm(a-b,axis=-1),np.linalg.norm(a+b,axis=-1))/2)))
for name,a in p['actors'].items():
 rd=H/folder/('round1-readback'if name.endswith('1')else'round2-readback');w=np.fromfile(rd/f'{name}.world.f32',dtype='<f4').reshape(-1,96,7).astype(float);s=np.fromfile(rd/f'{name}.soles.f32',dtype='<f4').reshape(-1,2,142,3).astype(float);f=a['fixedPlaybackFrame'];q=np.asarray(f['quaternionXYZW']);Rmat=rot(q);origin=np.asarray(f['originXZ']);w[:,:,:3]=w[:,:,:3]@Rmat.T+origin;w[:,:,3:]=compose(q,w[:,:,3:]);s=s@Rmat.T+origin;world[name]=w;soles[name]=s
report={'frameCount':N,'sourceFramesInclusive':p['sourceFramesInclusive'],'durationSeconds':N/30,'sampleHz':120,'joins':{},'velocity':{},'deck':{},'support':{},'sourcePrefix':{},'nativeGameplayVerified':False}
def velocity(name,before,center,after):
 vb=(center[:,:3]-before[:,:3])*120;va=(after[:,:3]-center[:,:3])*120;d=np.linalg.norm(va-vb,axis=-1);rank=np.argsort(d)[-4:][::-1]
 return {'max96BoneChangeMps':float(d.max()),'worst':[{'bone':int(i),'identity':names[str(i)],'changeMps':float(d[i])}for i in rank],'visibleNamed':{str(i):{'identity':names[str(i)],'incomingMps':float(np.linalg.norm(vb[i])),'outgoingMps':float(np.linalg.norm(va[i])),'changeMps':float(d[i])}for i in [0,2,8,12,15,19]}}
for name,w in world.items():
 report['velocity'][name+'_source_to_reset']=velocity(name,w[4*K-1],w[4*K],w[4*K+1]);s=soles[name];i=int(np.argmin(s[:,:,:,1]));sample,foot,mat=np.unravel_index(i,s[:,:,:,1].shape)
 report['deck'][name]={'minimumMm':float(s[:,:,:,1].min()*1000),'worstSample':sample/4,'foot':['left','right'][foot],'material':int(mat),'maximumLowerOfTwoShoesMm':float(s[:,:,:,1].min(axis=2).min(axis=1).max()*1000),'minimumEachShoeMm':[float(s[:,k,:,1].min()*1000)for k in [0,1]]}
 plan=json.loads((H/'R2-STEP-PLAN.PRIVATE.json').read_bytes())[p['actors'][name]['sourceRole']];items=[]
 for step in plan['supportIntervals']:
  i=4*(K+step['first']+2);j=4*(K+step['last']-2)+1;k=0 if step['support']=='left'else 1;c=s[i:j,k];mask=c[:,:,1].max(axis=0)<.020;travel=np.linalg.norm(c[:,:,[0,2]]-c[:1,:,[0,2]],axis=-1)
  best=int(np.where(mask)[0][np.argmin(travel[:,mask].max(axis=0))])if mask.any()else None
  items.append({'step':step,'persistentMaterialCount':int(mask.sum()),'maximumXZTravelMm':float(travel[:,mask].max()*1000)if mask.any()else None,'leastPersistentMaterialXZTravelMm':float(travel[:,mask].max(axis=0).min()*1000)if mask.any()else None,'leastMovingPoint':best,'leastMovingPointHeightRangeMm':[float(c[:,best,1].min()*1000),float(c[:,best,1].max()*1000)]if best is not None else None,'footRotationDegrees':float(angle(w[j-1,[15,19][k],3:],w[i,[15,19][k],3:]))})
 report['support'][name]=items
for a in ['a','b']:
 for l,r in [(a+'_round1',a+'_round2'),(a+'_round2',a+'_round1')]:
  x=world[l][-1];y=world[r][0];report['joins'][l+'->'+r]={'bonePositionMm':float(np.linalg.norm(x[:,:3]-y[:,:3],axis=-1).max()*1000),'boneAngleDegrees':float(angle(x[:,3:],y[:,3:]).max()),'shoeMm':float(np.linalg.norm(soles[l][-1]-soles[r][0],axis=-1).max()*1000)};report['velocity'][l+'->'+r]=velocity(l,world[l][-2],x,world[r][1])
for a,role in [('a','check'),('b','feed')]:
 old=np.fromfile(R/'baseline/positions'/f'{role}.world.f32',dtype='<f4').reshape(-1,96,7).astype(float);w=world[a+'_round1'][:len(old)];upper=list(range(13))+list(range(24,53));report['sourcePrefix'][a]={'upper53SetExcludingLegsPositionMm':float(np.linalg.norm(w[:,upper,:3]-old[:,upper,:3],axis=-1).max()*1000),'upperRotationDegrees':float(angle(w[:,upper,3:],old[:,upper,3:]).max())}
if folder!='prefit-bodies':
 pre=json.loads((H/'R2-PREFIT-LOCAL.PRIVATE.json').read_bytes());same=True;maximum=0.
 for name,a in p['actors'].items():
  for i,row in enumerate(a['frames']):
   for slot,(v,b)in enumerate(zip(row['controls'],pre['actors'][name]['frames'][i]['controls'])):
    if slot in (16,19):same&=v[0]==b[0]and v[2]==b[2]
    else:same&=v==b
  rd=H/'prefit-bodies'/('round1-readback'if name.endswith('1')else'round2-readback');oldw=np.fromfile(rd/f'{name}.world.f32',dtype='<f4').reshape(-1,96,7);neww=np.fromfile(H/folder/('round1-readback'if name.endswith('1')else'round2-readback')/f'{name}.world.f32',dtype='<f4').reshape(-1,96,7);upper=list(range(13))+list(range(24,53));maximum=max(maximum,float(np.max(np.abs(oldw[:,upper]-neww[:,upper]))))
 report['verticalFitIsolation']={'only16and19YChanged':bool(same),'allTimeUpperPositionQuaternionMaximumComponentDifference':maximum};assert same and maximum==0
cycle=np.stack([np.concatenate((world[a+'_round1'][::4],world[a+'_round2'][4::4]),axis=0)for a in ['a','b']]);cycle.astype('<f4').tofile(H/(tag+'-CYCLE-WORLD.f32'));report['cycleShape']=list(cycle.shape)
with(H/(tag+'-REVIEW.PRIVATE.json')).open('x',encoding='utf-8')as out:json.dump(report,out,indent=2)
print(tag,'C0MAX',max(x['bonePositionMm']for x in report['joins'].values()),'VELOCITYMAX',max(x['max96BoneChangeMps']for x in report['velocity'].values()),'DECK',report['deck'],'SUPPORTMAX',max(x['maximumXZTravelMm']or 0 for v in report['support'].values()for x in v));print('VELOCITIES',[(k,v['max96BoneChangeMps'])for k,v in report['velocity'].items()])
