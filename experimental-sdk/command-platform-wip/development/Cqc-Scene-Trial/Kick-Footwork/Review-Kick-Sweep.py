"""Read saved quarter-frame kick material samples; never alter game motions."""
from pathlib import Path
import hashlib, importlib.util, json, os, sys
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
import numpy as np
H=Path(__file__).resolve().parent; C=H.parent; P=H/'readback/positions'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,x):
 with p.open('x',encoding='utf-8') as f: json.dump(x,f,indent=2,allow_nan=False)
def qmul(a,b):
 av,aw=a[...,:3],a[...,3:]; bv,bw=b[...,:3],b[...,3:]
 return np.concatenate((aw*bv+bw*av+np.cross(av,bv),aw*bw-np.sum(av*bv,axis=-1,keepdims=True)),axis=-1)
def angle(a,b):
 a=a/np.linalg.norm(a,axis=-1,keepdims=True); b=b/np.linalg.norm(b,axis=-1,keepdims=True)
 return np.degrees(2*np.arccos(np.clip(np.abs(np.sum(a*b,axis=-1)),-1,1)))
def turn(x,kind):
 y=x.copy();y[...,0]*=-1;y[...,2]*=-1
 if kind in ('world','roots'):y[...,3:]=qmul(np.array([0.,1.,0.,0.]),x[...,3:])
 return y
def main():
 source=C/'imbfoot9/Review-Packed-Sole-Contacts.py'
 assert sha(source)=='f42a771b4c4d068316834a134c7fea04ad4e71067b18b4179b92374fce0e418e'
 spec=importlib.util.spec_from_file_location('contact_screen',source);d=importlib.util.module_from_spec(spec);spec.loader.exec_module(d)
 receipt=P/'PACKED-KICK-SHOES.PRIVATE.json';assert sha(receipt)=='6e6083b9c9cf6ec5e790584ec115df0ef1723bcda894499f2b38609201055f87'
 manifest=json.loads(receipt.read_bytes());sel=json.loads((H/'readback/SELECTION.PRIVATE.json').read_bytes())
 assert manifest['samplesPerInterval']==4 and manifest['chosenIntervalsPerSecond']==30
 data={};rows={r['name']:r for r in manifest['records']}
 for name,r in rows.items():
  data[name]={}
  for kind,shape,key in [('soles',(r['samples'],2,142,3),'sampleSha256'),('world',(r['samples'],96,7),'worldSha256'),('roots',(r['samples'],7),'rootsSha256')]:
   p=P/(name+'.'+kind+'.f32');assert sha(p)==r[key]
   x=np.fromfile(p,dtype='<f4').reshape(shape).astype(np.float64);assert np.isfinite(x).all();data[name][kind]=x
 roles={};phases={};boundaries=[];support=[];candidates=[]
 for prefix in ('kick','fall'):
  names=[prefix+'_'+x for x in ('strike','watch','rise','return')]
  role={k:np.concatenate([data[n][k][:-1] for n in names]+[data[names[-1]][k][-1:]]) for k in ('soles','world','roots')}
  assert role['world'].shape==(3865,96,7);roles[prefix]=role
  for n in names:
   start=next(r['first'] for r in sel['records'] if r['name']==n);feet={}
   for side,foot in zip(('left','right'),data[n]['soles'].transpose(1,0,2,3)):
    count,events=d.scan(foot);eligible=[]
    for width in d.WINDOWS:
     for a in range(0,len(foot)-width,4):
      m=d.patch_motion(foot[a:a+width+1])
      if m is not None:eligible.append((min(m[0],m[1]),a/4,(a+width)/4,m[0],m[1],m[2]))
    peak=max(eligible,default=None)
    feet[side]={'eligibleWindows':count,'candidateWindows':len(events),'episodes':d.episodes(events),'minimumSoleMm':float(foot[:,:,1].min()*1000),'peakEligibleWindow':None if peak is None else {'leastOfCommonAndFixedTravelMm':peak[0]*1000,'first':peak[1],'last':peak[2],'commonMm':peak[3]*1000,'leastMaterialMm':peak[4]*1000,'persistentVertices':peak[5]}}
    for event in d.episodes(events):
     candidates.append(dict(role=prefix,body=n,foot=side,sourceBodySha256=rows[n]['sourceSha256'],globalFirst=start+event['firstInterval'],globalLast=start+event['lastInterval'],**event))
   roots=data[n]['roots'];step=np.linalg.norm(np.diff(roots[:,:3],axis=0),axis=1)
   phases[n]={'first':start,'frames':rows[n]['frames'],'sourceSha256':rows[n]['sourceSha256'],'feet':feet,'rootFirst':roots[0].tolist(),'rootLast':roots[-1].tolist(),'largestQuarterRootStepMm':float(step.max()*1000)}
  # A fixed own-role horizontal basis across all phases. The reciprocal role
  # begins under a half turn about the same own mark, not a per-cut reset.
  chain=[prefix+'_hold']+names;other='fall' if prefix=='kick' else 'kick'
  for a,b in zip(chain,chain[1:]+[other+'_hold']):
   swap=b==other+'_hold';previous=data[a];next_data={k:turn(v,k) if swap else v for k,v in data[b].items()}
   wp=previous['world'][-1];wn=next_data['world'][0];sp=previous['soles'][-1];sn=next_data['soles'][0]
   angle_error=angle(wp[:,3:],wn[:,3:]);p_error=np.linalg.norm(wp[:,:3]-wn[:,:3],axis=-1)
   joined=np.concatenate((previous['soles'][-121:],next_data['soles'][1:121]));seam=(min(120,len(previous['soles'])-1))/4
   cross={}
   for side,foot in zip(('left','right'),joined.transpose(1,0,2,3)):
    _,events=d.scan(foot);cross[side]=d.episodes([e for e in events if e[0]<seam<e[1]])
   boundaries.append({'before':a,'after':b,'reciprocalRoleSwap':swap,'maximumBonePositionMm':float(p_error.max()*1000),'maximumBoneAngleDegrees':float(angle_error.max()),'maximumSolePositionMm':float(np.linalg.norm(sp-sn,axis=-1).max()*1000),'crossingPatchCandidates':cross,'lastQuarterBoneTravelMm':float(np.linalg.norm(previous['world'][-1,:,:3]-previous['world'][-2,:,:3],axis=-1).max()*1000),'firstQuarterBoneTravelMm':float(np.linalg.norm(next_data['world'][1,:,:3]-next_data['world'][0,:,:3],axis=-1).max()*1000)})
  feet_min=role['soles'][:,:,:,1].min(axis=2)
  stance={}
  for label,a,b in [('entry',0,96),('originalContact',135,208),('kickerWatch',315,870),('sixStepReturn',870,966)]:
   x=feet_min[4*a:4*b+1]
   stance[label]={'frameRange':[a,b],'minimumSoleMm':float(x.min()*1000),'largestLowestOfBothSolesMm':float(x.min(axis=1).max()*1000),'qualification':'receiver fall/rise is deliberately moving; deck proximity alone does not prove weight bearing' if prefix=='fall' else 'contact candidate screen, not force measurement'}
  phases[prefix+'_wholeRound']={'range':[0,966],'footing':stance,'largestQuarterRootStepMm':float(np.linalg.norm(np.diff(role['roots'][:,:3],axis=0),axis=-1).max()*1000)}
  for i in range(6):
   a=870+16*i;b=a+16;side=(i%2 if prefix=='kick' else 1-i%2);foot=role['soles'][4*a:4*b+1,side]
   support.append({'role':prefix,'foot':('left','right')[side],'first':a,'last':b,'initialLow20mmMaterialTravelMm':d.sole_travel(foot),'lowestSoleMinMm':float(foot[:,:,1].min()*1000),'largestLowestSoleMm':float(foot[:,:,1].min(axis=1).max()*1000)})
 holds={}
 for name in ('kick_hold','fall_hold'):
  x=data[name];holds[name]={'frames':6,'maximumBoneTravelMm':float(np.linalg.norm(x['world'][:,:,:3]-x['world'][:1,:,:3],axis=-1).max()*1000),'maximumSoleTravelMm':float(np.linalg.norm(x['soles']-x['soles'][:1],axis=-1).max()*1000),'maximumBoneAngleDegrees':float(angle(x['world'][:,:,3:],x['world'][:1,:,3:]).max())}
 results={'status':'MEASURED_PRIVATE_OFFLINE','stage':'scene.11','sourceManifestSha256':sha(receipt),'detectorSource':str(source),'detectorSourceSha256':sha(source),'sampleRateSelectedHz':120,'actualEngineRate':None,'derivedPoseProof':'fresh packed GANI forward solve on qualified96-bone DD; weighted142 retained material points per shoe','nativeGameplay':False,'noRenderOrFit':True,'phases':phases,'holds':holds,'boundaries':boundaries,'namedSixStepSupport':support,'materialTranslationCandidates':candidates,'limits':['A coherent low shoe patch moving>25mm is a review candidate, not proof of force or unintended sliding; falling/get-up and source contact remain separately qualified.','Scene.11 bytes linked by prior preservation receipts and exact retained loose hashes; no fresh whole-bank/archive extraction.','Phase joins here are decoded C0 pose geometry only. Native actor-anchor/animation transition behavior belongs to root.','Selected30 intervals/s and4 samples/interval are analysis clocks, not independently measured engine playback.']}
 save(H/'KICK-SWEPT-REVIEW.PRIVATE.json',results)
 print('REPORT',sha(H/'KICK-SWEPT-REVIEW.PRIVATE.json'))
 print('CANDIDATES',json.dumps(candidates));print('BOUNDARY_MAX_MM',max(x['maximumBonePositionMm'] for x in boundaries));print('SUPPORT_MAX_MM',max(x['initialLow20mmMaterialTravelMm'] for x in support))
 print('WATCH',json.dumps({n:phases[n] for n in ('kick_watch','kick_rise')}))
if __name__=='__main__':main()
