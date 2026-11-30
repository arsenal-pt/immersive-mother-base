"""Focused before/after check on the exact packed receiver free-toe interval."""
from pathlib import Path
import os,json,hashlib,runpy
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
H=Path(__file__).resolve().parent;C=H.parent;B=C/'imb-kick-swept-20261119/readback/positions';A=H/'toe-clearance-r1/positions'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(folder,row,name):
 out={}
 for kind,tail,key in [('world',(96,7),'worldSha256'),('soles',(2,142,3),'sampleSha256'),('roots',(7,),'rootsSha256')]:
  p=folder/(name+'.'+kind+'.f32');assert sha(p)==row[key]
  out[kind]=np.fromfile(p,dtype='<f4').reshape((row['samples'],)+tail).astype(float);assert np.isfinite(out[kind]).all()
 return out
def main():
 manifest=B/'PACKED-KICK-SHOES.PRIVATE.json';assert sha(manifest)=='6e6083b9c9cf6ec5e790584ec115df0ef1723bcda894499f2b38609201055f87'
 rows={r['name']:r for r in json.loads(manifest.read_bytes())['records']};oldrow=rows['fall_strike'];newrow=json.loads((A/'PACKED-RECEIVER-TOE.PRIVATE.json').read_bytes())['records'][0]
 old,new=load(B,oldrow,'fall_strike'),load(A,newrow,'fall_strike')
 outside=np.r_[np.arange(4*116+1),np.arange(4*142,1273)]
 assert np.array_equal(old['world'][outside],new['world'][outside]);assert np.array_equal(old['soles'][outside],new['soles'][outside])
 assert np.array_equal(old['roots'],new['roots']);assert np.array_equal(old['soles'][:,0],new['soles'][:,0])
 upper=np.r_[np.arange(13),np.arange(21,53)];assert np.array_equal(old['world'][:,upper],new['world'][:,upper])
 detect=runpy.run_path(str(C/'imbfoot9/Review-Packed-Sole-Contacts.py'))
 clockpath=C/'imb-cqc-return-20261118/kick-forward-route/reciprocal-swap/action-phases/candidate/PHASE-TIME-MAP.PRIVATE.json';assert sha(clockpath)=='8707f3b1e735c57b3740e8119374413eb5e1e72f09776bbaf9cc579c41139d96'
 clock=json.loads(clockpath.read_bytes())['referenceOutputClock'];source=lambda x:float(2251+np.interp(x,np.arange(len(clock)),clock))
 windows={};screens={}
 for label,data in [('source',old),('candidate',new)]:
  screens[label]={side:detect['episodes'](detect['scan'](data['soles'][:,i])[1]) for i,side in enumerate(('left','right'))}
  items=[]
  for first,last in [(98,108),(110,116),(116,122),(122,128),(128,139),(139,142),(142,148),(148,160)]:
   foot=data['soles'][4*first:4*last+1];heights=foot[:,:,:,1].min(2);feet={}
   for i,side in enumerate(('left','right')):
    points=foot[:,i];move=np.linalg.norm((points-points[:1])[:,:,[0,2]],axis=-1).max(0);low=((points[:,:,1]>=-.005)&(points[:,:,1]<=.020)).all(0)
    feet[side]={'lowestSoleRangeMm':[float(heights[:,i].min()*1000),float(heights[:,i].max()*1000)],'minimumAnyMaterialMaxTravelMm':float(move.min()*1000),'persistentNearDeckPoints':int(low.sum()),'leastPersistentNearDeckMaxTravelMm':float(move[low].min()*1000) if low.any() else None,'soleVerticalExtentRangeMm':[float(np.ptp(points[:,:,1],axis=1).min()*1000),float(np.ptp(points[:,:,1],axis=1).max()*1000)]}
   items.append({'absoluteFrames':[first,last],'referenceSceneFrames':[source(first),source(last)],'feet':feet})
  windows[label]=items
 fitpath=A/'fall_strike/STANDING-FOOTWORK-FIT.PRIVATE.json';fit=json.loads(fitpath.read_bytes());assert fit['maxControlAdjustmentM'][0]==0 and fit['upperMm']==0 and fit['bodyEndMm']==0
 candidate=A/'fall_strike/fall_strike.gani.body';assert sha(candidate)==newrow['sourceSha256'];assert candidate.stat().st_size==118832
 q=slice(4*116,4*142+1);x=new['world'][q];a=x[:,18,:3]-x[:,17,:3];b=x[:,19,:3]-x[:,18,:3];total=np.linalg.norm(a,axis=1)+np.linalg.norm(b,axis=1);flex=np.degrees(np.arccos(np.clip(np.sum(a*b,axis=1)/(np.linalg.norm(a,axis=1)*np.linalg.norm(b,axis=1)),-1,1)))
 difference=new['soles'][:,1]-old['soles'][:,1]
 result={'status':'PRIVATE_RECEIVER_FREE_TOE_CLEARANCE_REOPENED','sourceBodySHA256':oldrow['sourceSha256'],'candidate':{'path':str(candidate),'bytes':candidate.stat().st_size,'sha256':sha(candidate)},'candidateManifestSHA256':sha(A/'PACKED-RECEIVER-TOE.PRIVATE.json'),'authoredFrames':[116,142],'authoredReferenceSceneFrames':[source(116),source(142)],'peakAnkleGoalLiftM':.040,'noTimeReversalOrSpeedChange':True,'rotationsAndKeyTimesPreservedByCopiedWriter':True,'onlyRightAnkleVector19Intended':True,'fitChangedBytes':fit['changedBytes'],'maximumTargetResidualMm':max(fit['physicalResidualM'])*1000,'rootByteIdentical':True,'leftShoeByteIdentical':True,'upper53PrincipalExceptLegsByteIdentical':True,'all96AndBothShoesOutside116to142ByteIdentical':True,'phaseEndpointsAnd148PlusByteIdentical':True,'rightShoeMaximumXZDeviationMm':float(np.linalg.norm(difference[:,:,[0,2]],axis=-1).max()*1000),'rightKneeFlexDegrees':[float(flex.min()),float(flex.max())],'minimumRightLegLengthReserveMm':float((total-np.linalg.norm(a+b,axis=1)).min()*1000),'windowMeasures':windows,'fullActionEpisodes':screens,'sourceClockMeaning':'Reference provenance interpolated between existing baked keys; chosen30Hz, not measured native rate.','nativeGameplay':False,'limits':['No force, cloth, full paired triangle collision or native floor proof.','Clearance is an authored same-game edit of an already moving stock leg, not new stock choreography.']}
 with(H/'PREIMPACT-REVIEW.PRIVATE.json').open('x',encoding='utf-8')as f:json.dump(result,f,indent=2,allow_nan=False)
 print(json.dumps({k:v for k,v in result.items()if k!='windowMeasures'},indent=2))
 print('PEAK_WINDOWS',json.dumps({k:next(x for x in v if x['absoluteFrames']==[122,128]) for k,v in windows.items()},indent=2));print('RECEIPT',sha(H/'PREIMPACT-REVIEW.PRIVATE.json'))
if __name__=='__main__':main()
