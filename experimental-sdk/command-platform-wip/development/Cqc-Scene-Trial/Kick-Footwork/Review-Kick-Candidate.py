"""Independent saved-array contact/pose comparison of the packed private candidate."""
from pathlib import Path
import os,json,hashlib,runpy
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
H=Path(__file__).resolve().parent;C=H.parent;B=C/'imb-kick-swept-20261119/readback/positions';A=H/'candidate-r1/positions'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def angle(a,b):
 a=a/np.linalg.norm(a,axis=-1,keepdims=True);b=b/np.linalg.norm(b,axis=-1,keepdims=True)
 return np.degrees(2*np.arccos(np.clip(abs(np.sum(a*b,axis=-1)),-1,1)))
def load(folder,manifest,name):
 row=next(r for r in manifest['records']if r['name']==name);out={}
 for kind,shape,key in [('world',(1273,96,7),'worldSha256'),('soles',(1273,2,142,3),'sampleSha256'),('roots',(1273,7),'rootsSha256')]:
  p=folder/(name+'.'+kind+'.f32');assert sha(p)==row[key];x=np.fromfile(p,dtype='<f4').reshape(shape).astype(float);assert np.isfinite(x).all();out[kind]=x
 return out,row
def main():
 bp=B/'PACKED-KICK-SHOES.PRIVATE.json';ap=A/'PACKED-KICK-CANDIDATE.PRIVATE.json';assert sha(bp)=='6e6083b9c9cf6ec5e790584ec115df0ef1723bcda894499f2b38609201055f87'and sha(ap)=='5f0195cb4fc34e142a68d5c58d73fb879e52ea7474a6c97eced62f37c8c80502'
 before,old=load(B,json.loads(bp.read_bytes()),'kick_strike');after,new=load(A,json.loads(ap.read_bytes()),'kick_strike')
 source=C/'imbfoot9/Review-Packed-Sole-Contacts.py';assert sha(source)=='f42a771b4c4d068316834a134c7fea04ad4e71067b18b4179b92374fce0e418e';d=runpy.run_path(str(source))
 plan=json.loads((H/'candidate-r1/plans/kick_strike.json').read_bytes());protected=[0,1,2,3,4,5,6,7,8,9,10,11,12,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50,51,52,53,54,55,56,57,58,59,60,61,62,63,64,65,66,67,68,69,70,71,72,73,74,75,76,77,78,79,80,81,88,90,91,92,93,94,95]
 protected_error=float(np.linalg.norm(before['world'][:,protected,:3]-after['world'][:,protected,:3],axis=-1).max()*1000)
 protected_angle=float(angle(before['world'][:,protected,3:],after['world'][:,protected,3:]).max())
 outside=np.r_[np.arange(0,417),np.arange(736,1273)]
 outside_error=float(np.linalg.norm(before['world'][outside,:,:3]-after['world'][outside,:,:3],axis=-1).max()*1000)
 assert np.array_equal(before['roots'],after['roots'])and np.array_equal(before['soles'][:,1],after['soles'][:,1])
 assert protected_error==0 and outside_error==0
 screens={}
 for label,data in [('before',before),('after',after)]:
  result={}
  for side,foot in zip(('left','right'),data['soles'].transpose(1,0,2,3)):
   count,events=d['scan'](foot);result[side]={'eligibleWindows':count,'episodes':d['episodes'](events)}
  screens[label]=result
 detailed={}
 for label,data in [('before',before),('after',after)]:
  s=data['soles'];w=data['world'];rec={}
  for first,last in [(96,104),(104,118),(118,166),(130,146),(136,142),(166,184),(184,208),(208,318)]:
   x=s[4*first:4*last+1];foot=x[:,0];travel=np.linalg.norm((foot-foot[:1])[:,:,[0,2]],axis=-1).max(0)
   hips=w[4*first:4*last+1,13,:3];knees=w[4*first:4*last+1,14,:3];ankles=w[4*first:4*last+1,15,:3]
   a=knees-hips;b=ankles-knees;l1=np.linalg.norm(a,axis=1);l2=np.linalg.norm(b,axis=1);flex=np.degrees(np.arccos(np.clip(np.sum(a*b,axis=1)/(l1*l2),-1,1)))
   rec[str(first)+'-'+str(last)]={'leftLowestRangeMm':[float(foot[:,:,1].min()*1000),float(foot[:,:,1].min(axis=1).max()*1000)],'rightLowestRangeMm':[float(x[:,1,:,1].min()*1000),float(x[:,1,:,1].min(axis=1).max()*1000)],'largestLowestOfBothMm':float(x[:,:,:,1].min(axis=2).min(axis=1).max()*1000),'leastMaximumSoleMaterialTravelMm':float(travel.min()*1000),'minimumMovingPoint':int(travel.argmin()),'kneeFlexRangeDegrees':[float(flex.min()),float(flex.max())],'minimumLegLengthReserveMm':float((l1+l2-np.linalg.norm(ankles-hips,axis=1)).min()*1000)}
  detailed[label]=rec
 q15=float(angle(before['world'][:,15,3:],after['world'][:,15,3:]).max());q16=float(angle(before['world'][:,16,3:],after['world'][:,16,3:]).max())
 raw_old=C/'imb-cqc-return-20261118/kick-station-20261118/phase-controller/local-clips/010040-kick_strike.gani.body';raw_new=A/'kick_strike/kick_strike.gani.body';assert sha(raw_old)==old['sourceSha256']and sha(raw_new)==new['sourceSha256']
 fit=json.loads((A/'kick_strike/STANDING-FOOTWORK-FIT.PRIVATE.json').read_bytes());assert fit['maxControlAdjustmentM'][1]==0 and fit['bodyEndMm']==0 and fit['upperMm']==0
 result={'status':'PACKED_CANDIDATE_MEASURED_NOT_VISUALLY_ACCEPTED','beforeBody':{'path':str(raw_old),'sha256':sha(raw_old),'bytes':raw_old.stat().st_size},'afterBody':{'path':str(raw_new),'sha256':sha(raw_new),'bytes':raw_new.stat().st_size},'onlyLeftAnkleGoalKeyBytesChanged':True,'byteProof':'Pinned copied fitter writes only12-byte interiors of existing32-bit13-byte vector keys; right goal adjustment0; all other bytes guarded by original mask.','changedBytes':fit['changedBytes'],'rootSampleBytesIdentical':True,'rightShoeSamplesIdentical':True,'protectedPositionMm':protected_error,'protectedOrientationDegrees':protected_angle,'outside104to184All96PositionsMm':outside_error,'leftAnkleWorldOrientationChangeDegrees':q15,'leftToeWorldOrientationChangeDegrees':q16,'sweptScreens':screens,'detailedIntervals':detailed,'plan':{'fixedToeXZ':plan['fixedToeXZ'],'materialPoint':plan['leftMaterialPoint'],'entryLift':plan['entryLift'],'supportedPivot':plan['supportedPivot'],'outgoingLift':plan['outgoingLift']},'fitResidualMm':max(fit['physicalResidualM'])*1000,'nativeGameplay':False,'limits':['Source right preparation98..108 remains unchanged and still needs its own visual decision.','A stationary rigid pivot may leave moving material away from the pivot; low-patch flags require viewing actual shoe turn.','Partner and watch/rise/return bytes were not altered or redundantly decoded; closed scene.11 sweep/joins reused.','No root, active strike135..208/right foot, root heading, partner, phase clock or walking return change.']}
 with(H/'CANDIDATE-REVIEW.PRIVATE.json').open('x',encoding='utf-8')as f:json.dump(result,f,indent=2,allow_nan=False)
 print('REVIEW',sha(H/'CANDIDATE-REVIEW.PRIVATE.json'));print(json.dumps({k:v for k,v in result.items()if k!='detailedIntervals'},indent=2));print('MEASURES',json.dumps(detailed))
if __name__=='__main__':main()
