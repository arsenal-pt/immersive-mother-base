"""Preserve the smallest stock support-shoe candidate from saved readback only."""
from pathlib import Path
import hashlib,json,os
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
import numpy as np
H=Path(__file__).resolve().parent;P=H/'readback/positions'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 report=H/'KICK-SWEPT-REVIEW.PRIVATE.json';assert sha(report)=='6c3a3b7b43ad82b6359f898eb394cb4c248a11e1bcfe669a3f3d9e7a374207e7'
 m=json.loads((P/'PACKED-KICK-SHOES.PRIVATE.json').read_bytes());rows={r['name']:r for r in m['records']};r=rows['kick_strike']
 arrays={}
 for kind,shape,key in [('soles',(1273,2,142,3),'sampleSha256'),('world',(1273,96,7),'worldSha256'),('roots',(1273,7),'rootsSha256')]:
  p=P/('kick_strike.'+kind+'.f32');assert sha(p)==r[key];arrays[kind]=np.fromfile(p,dtype='<f4').reshape(shape).astype(np.float64)
 s=arrays['soles'];a=136*4;b=142*4;window=s[a:b+1,0];height=window[:,:,1];floor=height.min(axis=1)
 low=(height<=floor[:,None]+.012).all(axis=0)&(np.ptp(height,axis=0)<=.010)
 ids=np.flatnonzero(low);assert len(ids)==9
 patch=window[:,low];move=(patch-patch[:1])[:,:,[0,2]];common=np.median(move,axis=1)
 samples=[]
 for frame in range(136,143):
  i=frame*4
  samples.append({'frame':frame,'sourceSceneFrame':2251+frame,'leftLowestMm':float(s[i,0,:,1].min()*1000),'rightLowestMm':float(s[i,1,:,1].min()*1000),'leftPatchMedianXZMetres':np.median(s[i,0,ids][:,[0,2]],axis=0).tolist(),'rootControl':arrays['roots'][i].tolist()})
 feet={}
 for side,index in [('left',0),('right',1)]:
  x=s[a:b+1,index]
  feet[side]={'lowestSoleRangeMm':[float(x[:,:,1].min()*1000),float(x[:,:,1].min(axis=1).max()*1000)],'centroidDisplacementMm':float(np.linalg.norm((x[-1]-x[0]).mean(axis=0))*1000)}
 out=H/'stock-support-candidate';out.mkdir()
 for kind,x in arrays.items():
  x[a:b+1].astype('<f4').tofile(out/(kind+'.f32'))
 result={'status':'STOCK_LOW_PATCH_TRANSLATION_CANDIDATE','sourceBodyName':'kick_strike','sourceBodySha256':r['sourceSha256'],'globalOutputIntervals':[136,142],'sourceSceneFrames':[2387,2393],'sourceClockEvidence':'retained PHASE-TIME-MAP contact135..208 maps to source2386..2459; this interval is outside the authored phase-boundary eases','allQuarterFrames':25,'selectedRateHz':120,'role':'kicker/initiator','foot':'left','persistentSolePointIndices':ids.tolist(),'indicesAre':'points in the pinned142-point weighted shoe list, not inferred native vertex IDs','commonXZTranslationMm':float(np.linalg.norm(common[-1])*1000),'minimumMaterialMaximumTravelMm':float(np.linalg.norm(move,axis=-1).max(axis=0).min()*1000),'patchFloorRangeMm':[float(floor.min()*1000),float(floor.max()*1000)],'maximumPersistentPointHeightRangeMm':float(np.ptp(height[:,low],axis=0).max()*1000),'maximumPatchDifferentialMm':float(np.quantile(np.linalg.norm(move-common[:,None],axis=-1),.9,axis=1).max()*1000),'bothFeet':feet,'integerSamples':samples,'unchangedStockContact':True,'nativeGameplay':False,'forceOrWeightBearingMeasured':False,'interpretation':'The left patch translates at low, nearly level height while the right shoe is airborne. This establishes source-reconstructed support-shoe translation, not whether stock intent or native playback makes it unacceptable. Do not auto-fit the strike or reverse playback.','nextSmallestReview':'Review the original full-character kick over output130..146 with the ground and these9 material points marked; decide whether its stock pivot/shuffle is acceptable before an evidence-bound support-foot/leg repair. Root owns any render/native/asset approval.','slices':{k:{'path':str(out/(k+'.f32')),'sha256':sha(out/(k+'.f32')),'shape':list(x[a:b+1].shape)} for k,x in arrays.items()}}
 with(out/'CANDIDATE.PRIVATE.json').open('x',encoding='utf-8')as f:json.dump(result,f,indent=2,allow_nan=False)
 print(json.dumps(result,indent=2));print('CANDIDATE_SHA',sha(out/'CANDIDATE.PRIVATE.json'))
if __name__=='__main__':main()
