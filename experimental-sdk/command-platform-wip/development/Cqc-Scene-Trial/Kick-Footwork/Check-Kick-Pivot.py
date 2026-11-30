"""Check the retained stock shoe pivot and exact DD leg reach before authoring."""
from pathlib import Path
import os,json,hashlib
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
H=Path(__file__).resolve().parent;C=H.parent;P=C/'imb-kick-swept-20261119/readback/positions'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def hull(points):
 a=sorted(set(map(tuple,points)))
 def cross(o,a,b):return(a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0])
 lo=[];hi=[]
 for x in a:
  while len(lo)>=2 and cross(lo[-2],lo[-1],x)<=0:lo.pop()
  lo.append(x)
 for x in a[::-1]:
  while len(hi)>=2 and cross(hi[-2],hi[-1],x)<=0:hi.pop()
  hi.append(x)
 return np.array(lo[:-1]+hi[:-1])
def distance_to_polygon(p,v):
 a=v;b=np.roll(v,-1,axis=0);d=b-a;u=np.clip(np.sum((p-a)*d,axis=1)/np.sum(d*d,axis=1),0,1)
 cross=d[:,0]*(p-a)[:,1]-d[:,1]*(p-a)[:,0]
 inside=bool(np.all(cross>=0)or np.all(cross<=0))
 return 0. if inside else float(np.linalg.norm(a+u[:,None]*d-p,axis=1).min())
def main():
 manifest=P/'PACKED-KICK-SHOES.PRIVATE.json';assert sha(manifest)=='6e6083b9c9cf6ec5e790584ec115df0ef1723bcda894499f2b38609201055f87'
 row=next(r for r in json.loads(manifest.read_bytes())['records']if r['name']=='kick_strike')
 ps=P/'kick_strike.soles.f32';pw=P/'kick_strike.world.f32';assert sha(ps)==row['sampleSha256']and sha(pw)==row['worldSha256']
 s=np.fromfile(ps,dtype='<f4').reshape(1273,2,142,3).astype(float);w=np.fromfile(pw,dtype='<f4').reshape(1273,96,7).astype(float)
 spans=[]
 for first,last in [(130,146),(136,142),(135,175),(135,200)]:
  a=s[4*first,0][:,[0,2]];b=s[4*last,0][:,[0,2]];ac=a.mean(0);bc=b.mean(0);u,_,vt=np.linalg.svd((a-ac).T@(b-bc));rot=u@vt
  if np.linalg.det(rot)<0:u[:,-1]*=-1;rot=u@vt
  t=bc-ac@rot;pivot=np.linalg.solve((np.eye(2)-rot).T,t)
  rec=s[4*first:4*last+1,0];travel=np.linalg.norm((rec-rec[:1])[:,:,[0,2]],axis=-1).max(0)
  spans.append({'first':first,'last':last,'fittedSoleYawDegrees':float(np.degrees(np.arctan2(rot[0,1],rot[0,0]))),'rigidPlanarResidualMm':float(np.linalg.norm(a@rot+t-b,axis=-1).max()*1000),'impliedFixedPivotXZ':pivot.tolist(),'pivotDistanceOutsideInitialSoleHullMm':distance_to_polygon(pivot,hull(a))*1000,'smallestMaximumMaterialTravelAnySolePointMm':float(travel.min()*1000),'nearestSolePoint':int(travel.argmin())})
 legs=[];reach=[]
 for f in range(96,209):
  hip,knee,ankle,toe=w[4*f,[13,14,15,16],:3];l1=np.linalg.norm(knee-hip);l2=np.linalg.norm(ankle-knee);a=knee-hip;b=ankle-knee
  legs.append({'frame':f,'upperLength':float(l1),'lowerLength':float(l2),'hipAnkleDistance':float(np.linalg.norm(ankle-hip)),'kneeFlexDegrees':float(np.degrees(np.arccos(np.clip(np.dot(a,b)/(l1*l2),-1,1)))),'leftLowestMm':float(s[4*f,0,:,1].min()*1000),'rightLowestMm':float(s[4*f,1,:,1].min()*1000)})
 for first,last,anchor in [(130,146,138),(136,142,139),(135,175,155),(135,200,167),(96,208,152)]:
  target=w[4*anchor,16,:3];records=[]
  for q in range(4*first,4*last+1):
   hip,knee,ankle,toe=w[q,[13,14,15,16],:3];delta=target-toe;delta[1]=0;new=ankle+delta;total=np.linalg.norm(knee-hip)+np.linalg.norm(ankle-knee);d=np.linalg.norm(new-hip)
   records.append((d-total,np.linalg.norm(delta),q/4,d,total))
  worst=max(records)
  reach.append({'first':first,'last':last,'toeAnchorFrame':anchor,'xzOnlyToePivot':True,'maximumOverReachMm':worst[0]*1000,'worstFrame':worst[2],'minimumReachMarginMm':-worst[0]*1000,'maximumAnkleCorrectionMm':max(x[1]for x in records)*1000,'qualification':'Necessary geometric leg-length bound only; no new IK/body/contact or visual acceptance.'})
 result={'status':'PREAUTHORING_GEOMETRY_ONLY','sourceManifestSha256':sha(manifest),'sourceBodySha256':row['sourceSha256'],'sourceBoneIndices':{'leftHip':13,'leftKnee':14,'leftAnkle':15,'leftToe':16},'boneIdentityEvidence':'DDS3 hierarchy13->14->15->16, pinned shoe weights use14/15/16; exact FRIG/model from the closed readback','pivotSpans':spans,'necessaryReachTests':reach,'sourceLegAndBothFeetAtIntegers':legs,'rootOrStrikeChanged':False,'nativeGameplay':False}
 with(H/'PIVOT-AND-REACH.PRIVATE.json').open('x',encoding='utf-8')as f:json.dump(result,f,indent=2,allow_nan=False)
 print(json.dumps({k:v for k,v in result.items()if k!='sourceLegAndBothFeetAtIntegers'},indent=2));print('RECEIPT',sha(H/'PIVOT-AND-REACH.PRIVATE.json'))
if __name__=='__main__':main()
