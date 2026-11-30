"""Compare physical packed readbacks, planned material contacts and reciprocal closure."""
from pathlib import Path
import hashlib,json,sys
import numpy as np
H=Path(__file__).resolve().parent;C=H.parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(folder,row,suffix,shape):
 p=folder/(row['name']+'.'+suffix+'.f32');key={'world':'worldSha256','soles':'sampleSha256','roots':'rootsSha256'}[suffix]
 assert sha(p)==row[key];x=np.fromfile(p,dtype='<f4').reshape(shape);assert np.isfinite(x).all();return x
def angle(a,b):
 dot=np.abs(np.sum(a*b,axis=-1))/np.sqrt(np.sum(a*a,axis=-1)*np.sum(b*b,axis=-1));return np.degrees(2*np.arccos(np.clip(dot,0,1)))
def main():
 old=H/'packed/positions';new=H/'fit-r7/positions'
 before=json.loads((old/'PACKED-PUNCH-SHOES.PRIVATE.json').read_bytes());after=json.loads((new/'PACKED-PUNCH-SHOES.PRIVATE.json').read_bytes())
 hierarchy=json.loads((C/'motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification/DDS3-RIG-JOIN.PRIVATE.json').read_bytes())['fmdlBoneHierarchy']
 legs={13,17};positions=[]
 for b in hierarchy:
  if b['boneIndex']in legs or b['parentIndex']in legs:legs.add(b['boneIndex'])
  else:positions.append(b['boneIndex'])
 rotations=[i for i in positions if i not in(82,85)];assert len(positions)==83 and len(rotations)==81
 report={};after_world={};after_soles={}
 for a,b in zip(before['records'],after['records']):
  name=a['name'];assert b['name']==name and b['parentSha256']==a['sourceSha256']
  aw=load(old,a,'world',(1217,96,7));bw=load(new,b,'world',(1217,96,7));asole=load(old,a,'soles',(1217,2,142,3));bsole=load(new,b,'soles',(1217,2,142,3))
  ar=load(old,a,'roots',(1217,7));br=load(new,b,'roots',(1217,7));assert np.array_equal(ar,br)
  assert np.array_equal(aw[:,positions,:3],bw[:,positions,:3])
  assert np.array_equal(aw[:,rotations,3:],bw[:,rotations,3:])
  assert np.array_equal(aw[0],bw[0])and np.array_equal(aw[832:],bw[832:])
  assert np.array_equal(asole[832:],bsole[832:])
  body=new/name/(name+'.gani.body');assert sha(body)==b['sourceSha256'] and body.stat().st_size==113648
  fit=json.loads((new/name/'STANDING-FOOTWORK-FIT.PRIVATE.json').read_bytes());assert fit['unchangedChannels']==54 and fit['originalKeyTimesPreserved']
  assert max(fit['physicalResidualM'])<.0005
  plan=json.loads((H/'fit-r7/plans'/(name+'.json')).read_bytes());feet={}
  for ix,side in enumerate(('left','right')):
   stances=[]
   for rest in plan['sides'][side]['planted']:
    first,last=rest['first'],rest['last'];v=rest['vertex'];anchor=np.asarray(rest['xz']);x=bsole[first*4:last*4+1,ix];y=asole[first*4:last*4+1,ix]
    if last==first:continue
    maximum=lambda z:float(1000*np.linalg.norm(z[:,v][:,[0,2]]-anchor,axis=1).max())
    stances.append({'first':first,'last':last,'materialPoint':v,'beforeMaximumAnchorErrorMm':maximum(y),'afterMaximumAnchorErrorMm':maximum(x),
      'selectedMaterialMaximumHeightAboveBootMinMm':float(1000*(x[:,v,1]-x[:,:,1].min(axis=1)).max()),
      'afterFloorRangeMm':[float(1000*x[:,:,1].min()),float(1000*x[:,:,1].min(axis=1).max())]})
   feet[side]={'stances':stances,'swing':plan['sides'][side]['swing'],'fullRoleMinSoleYmmBeforeAfter':[float(1000*z[:,:,:,1].min())for z in(asole,bsole)]}
  support=[]
  for z in(asole,bsole):
   minimum=z[:833,:,:,1].min(axis=2).astype(float)
   support.append({'highestNearestSoleYmm':float(1000*minimum.min(axis=1).max()),'greatestNearestAbsoluteDeckDistanceMm':float(1000*np.abs(minimum).min(axis=1).max()),'lowestSoleYmm':float(1000*minimum.min())})
  assert support[1]['highestNearestSoleYmm']<=max(5.,support[0]['highestNearestSoleYmm']+.5),'Lost two-foot support continuity'
  report[name]={'parentSha256':a['sourceSha256'],'newSha256':b['sourceSha256'],'body':str(body),'bytes':body.stat().st_size,'frames':304,
    'physicalRootsBitIdentical':True,'nonlegPositionsExactlyUnchanged':83,'nonlegOrientationsExactlyUnchanged':81,'legDependentRotationsAllowed':[82,85],
    'openingAndWalkingReturn96BonesBitIdentical':True,'walkingReturnQuarterSamples':385,'rootAnd54OtherChannelsUnchanged':True,'twoShoeSupportBeforeAfter':support,'standingQuarterSamples':833,'feet':feet,'fit':fit}
  after_world[name]=bw;after_soles[name]=bsole
 pivot=after_world['drill_partner'][0,0,:3].astype(float);pivot[1]=0;swaps=[]
 for left,right in [('drill_lead','drill_partner'),('drill_partner','drill_lead')]:
  incoming=after_world[right][0].astype(float).copy();incoming[:,0]=pivot[0]-incoming[:,0];incoming[:,2]=pivot[2]-incoming[:,2]
  q=incoming[:,3:].copy();incoming[:,3]=q[:,2];incoming[:,4]=q[:,3];incoming[:,5]=-q[:,0];incoming[:,6]=-q[:,1]
  previous=after_world[left][-1].astype(float)
  delta=float(1000*np.linalg.norm(previous[:,:3]-incoming[:,:3],axis=1).max());degrees=float(angle(previous[:,3:],incoming[:,3:]).max())
  assert delta<.001 and degrees<.001
  swaps.append({'from':left,'to':right,'max96BoneSeamMm':delta,'max96BoneSeamDegrees':degrees,'unchangedSixIntervalReadyHold':True})
 result={'status':'PRIVATE_PACKED_NUMERICAL_QUALIFICATION','nativeGameplay':False,'roles':report,'roleSwap':swaps,
  'sourceManifest':sha(old/'PACKED-PUNCH-SHOES.PRIVATE.json'),'candidateManifest':sha(new/'PACKED-PUNCH-SHOES.PRIVATE.json'),
  'clock':'304 forward encoded intervals; 30 intervals/s chosen preview rate; four samples per interval; unchanged six-interval between-round hold',
  'provenance':'Source-derived MGSV punch upper body/contact clock and authored walking return retained. Foot placements are newly authored same-game controls, not claimed stock original footwork.',
  'limits':'Reconstructed rig and weighted material only; native placement, sampled engine frame rate, runtime blend behavior, mesh/FOVA/cloth, and inter-actor triangle collision are not certified by this report.'}
 out=H/'PUNCH-FOOTWORK-QUALIFICATION.PRIVATE.json'
 with out.open('x',encoding='utf8')as f:json.dump(result,f,indent=2,allow_nan=False)
 print('QUALIFIED',sha(out))
 for name,r in report.items():print(name,r['newSha256'],r['bytes'],{s:max((p['afterMaximumAnchorErrorMm']for p in f['stances']),default=0)for s,f in r['feet'].items()})
if __name__=='__main__':main()
