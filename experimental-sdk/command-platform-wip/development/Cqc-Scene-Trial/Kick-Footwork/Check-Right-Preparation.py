"""Is the unchanged low right preparation a planted pivot? Saved arrays only."""
from pathlib import Path
import os,json,hashlib,runpy
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
H=Path(__file__).resolve().parent;C=H.parent;B=C/'imb-kick-swept-20261119/readback/positions';A=H/'candidate-r1/positions'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def angle(a,b):
 a=a/np.linalg.norm(a,axis=-1,keepdims=True);b=b/np.linalg.norm(b,axis=-1,keepdims=True)
 return np.degrees(2*np.arccos(np.clip(abs(np.sum(a*b,axis=-1)),-1,1)))
def mul(a,b):return np.concatenate((a[...,3:]*b[...,:3]+b[...,3:]*a[...,:3]+np.cross(a[...,:3],b[...,:3]),a[...,3:]*b[...,3:]-np.sum(a[...,:3]*b[...,:3],axis=-1,keepdims=True)),axis=-1)
def relative(w,child,parent):
 a=w[:,parent,3:].copy();a[:,:3]*=-1;return mul(a,w[:,child,3:])
def main():
 row=next(r for r in json.loads((B/'PACKED-KICK-SHOES.PRIVATE.json').read_bytes())['records']if r['name']=='kick_strike')
 sp=B/'kick_strike.soles.f32';wp=B/'kick_strike.world.f32';assert sha(sp)==row['sampleSha256']and sha(wp)==row['worldSha256']
 s=np.fromfile(sp,dtype='<f4').reshape(1273,2,142,3).astype(float);w=np.fromfile(wp,dtype='<f4').reshape(1273,96,7).astype(float)
 ar=next(r for r in json.loads((A/'PACKED-KICK-CANDIDATE.PRIVATE.json').read_bytes())['records']if r['name']=='kick_strike');ap=A/'kick_strike.world.f32';assert sha(ap)==ar['worldSha256'];wa=np.fromfile(ap,dtype='<f4').reshape(1273,96,7).astype(float)
 pivot=runpy.run_path(str(H/'Check-Kick-Pivot.py'));disk=runpy.run_path(str(H/'Check-Support-Envelope.py'))
 spans=[]
 for first,last in [(98,108),(100,106)]:
  a=s[4*first,1][:,[0,2]];b=s[4*last,1][:,[0,2]];ac=a.mean(0);bc=b.mean(0);u,_,vt=np.linalg.svd((a-ac).T@(b-bc));rot=u@vt
  if np.linalg.det(rot)<0:u[:,-1]*=-1;rot=u@vt
  t=bc-ac@rot;centre=np.linalg.solve((np.eye(2)-rot).T,t);x=s[4*first:4*last+1,1];travel=np.linalg.norm((x-x[:1])[:,:,[0,2]],axis=-1).max(0);floor=x[:,:,1].min(1);low=(x[:,:,1]<=floor[:,None]+.012).all(0)&(np.ptp(x[:,:,1],axis=0)<=.01)
  spans.append({'first':first,'last':last,'minimumAnyMaterialPointMaximumTravelMm':float(travel.min()*1000),'fittedPlanarYawDegrees':float(np.degrees(np.arctan2(rot[0,1],rot[0,0]))),'fitResidualMm':float(np.linalg.norm(a@rot+t-b,axis=-1).max()*1000),'impliedPivotOutsideInitialSoleHullMm':pivot['distance_to_polygon'](centre,pivot['hull'](a))*1000,'rightLowestRangeMm':[float(floor.min()*1000),float(floor.max()*1000)],'leftLowestRangeMm':[float(s[4*first:4*last+1,0,:,1].min()*1000),float(s[4*first:4*last+1,0,:,1].min(1).max()*1000)],'persistentLowPointIndices':np.flatnonzero(low).tolist(),'rightAnkleOrientationChangeDegrees':float(angle(w[4*first,19,3:],w[4*last,19,3:]))})
 first,last=96,117;q=np.arange(4*first,4*last+1,4);hip=w[q,17,:3];knee=w[q,18,:3];ankle=w[q,19,:3];toe=w[q,20,:3]
 length=np.linalg.norm(knee-hip,axis=1)+np.linalg.norm(ankle-knee,axis=1)-.006;ankle_y=ankle[:,1]-s[q,1,:,1].min(1)+.001;radius2=length*length-(hip[:,1]-ankle_y)**2;assert radius2.min()>0
 centres=(hip-ankle+toe)[:,[0,2]];radii=np.sqrt(radius2);witnesses=[]
 for cap in(.25,.35):
  found,proof=disk['feasible'](np.r_[centres,toe[:,[0,2]]],np.r_[radii,np.repeat(cap,len(q))],np.mean(toe[:,[0,2]],axis=0))
  witness=None
  if found is not None:
   anchor=found[1];qq=np.arange(4*first,4*last+1);h=w[qq,17,:3];k=w[qq,18,:3];a=w[qq,19,:3];t=w[qq,20,:3];new=a.copy();new[:,[0,2]]+=anchor-t[:,[0,2]];new[:,1]-=s[qq,1,:,1].min(1)-.001;reach=np.linalg.norm(k-h,axis=1)+np.linalg.norm(a-k,axis=1)-np.linalg.norm(new-h,axis=1)
   witness={'toeXZ':anchor.tolist(),'minimumQuarterFrameLegLengthReserveMm':float(reach.min()*1000),'maximumHorizontalCorrectionMm':float(np.linalg.norm(anchor-t[:,[0,2]],axis=1).max()*1000)}
  witnesses.append({'first':first,'last':last,'capM':cap,'exists':found is not None,'witness':witness,'proof':proof})
 labels=[]
 for frame in range(64,129,2):labels.append({'frame':frame,'leftLowestMm':float(s[4*frame,0,:,1].min()*1000),'rightLowestMm':float(s[4*frame,1,:,1].min()*1000)})
 local_before=relative(w,15,14);local_after=relative(wa,15,14)
 result={'status':'MEASURED_RIGHT_PREPARATION','sourceBodySha256':row['sourceSha256'],'rightSpans':spans,'rightPivotReachWitnesses':witnesses,'entrySupportSchedule':labels,'R1leftAnkleParentRelativeChangeMaximumDegrees':float(angle(local_before,local_after).max()),'R1leftAnkleQuarterRotationMaximumDegrees':float(angle(local_after[:-1],local_after[1:]).max()),'sourceLeftAnkleQuarterRotationMaximumDegrees':float(angle(local_before[:-1],local_before[1:]).max()),'rootOrClipChanged':False,'nativeGameplay':False,'limits':'Pivot fits are2D whole-sole approximations with explicit residuals. Reach disks are necessary, not an independently decoded new pose. Relative ankle angles are model-parent rotations, not an anatomical safety assertion.'}
 with(H/'RIGHT-PREPARATION.PRIVATE.json').open('x',encoding='utf-8')as f:json.dump(result,f,indent=2,allow_nan=False)
 print(json.dumps({k:v for k,v in result.items()if k!='entrySupportSchedule'},indent=2));print('SCHEDULE',json.dumps(labels));print('RECEIPT',sha(H/'RIGHT-PREPARATION.PRIVATE.json'))
if __name__=='__main__':main()
