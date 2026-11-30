"""Review the actual packed punch bodies at four samples per encoded interval."""
from pathlib import Path
import hashlib,json,runpy,sys
import numpy as np

H=Path(__file__).resolve().parent;C=H.parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
DETECTOR=C/'imbfoot9/Review-Packed-Sole-Contacts.py'
D=runpy.run_path(str(DETECTOR))

def review(folder,output):
 m=json.loads((folder/'PACKED-PUNCH-SHOES.PRIVATE.json').read_bytes());result={};data={};world={}
 assert m['sampleRate']==120 and m['samplesPerInterval']==4
 for r in m['records']:
  name=r['name'];p=folder/(name+'.soles.f32');assert sha(p)==r['sampleSha256']
  x=np.fromfile(p,dtype='<f4').reshape(1217,2,142,3).astype(float);assert np.isfinite(x).all();data[name]=x
  p=folder/(name+'.world.f32');assert sha(p)==r['worldSha256'];world[name]=np.fromfile(p,dtype='<f4').reshape(1217,96,7)
  feet={}
  for side,ix in [('left',0),('right',1)]:
   regions={}
   for label,a,b in [('standing',0,208),('opening',0,61),('reply',61,208),('walking',208,304)]:
    eligible=0;events=[];largest=None
    for width in D['WINDOWS']:
     for start in range(a*4,b*4-width+1,4):
      hit=D['patch_motion'](x[start:start+width+1,ix])
      if hit is None:continue
      eligible+=1;travel,least,count=hit;row=(start//4,(start+width)//4,travel,least,count)
      if largest is None or min(travel,least)>min(largest[2],largest[3]):largest=row
      if min(travel,least)>D['MIN_ADVANCE']:events.append(row)
    events.sort()
    regions[label]={'first':a,'last':b,'eligible':eligible,'flagged':len(events),'episodes':D['episodes'](events),
       'largestEligible':None if largest is None else {'first':largest[0],'last':largest[1],'commonMm':largest[2]*1000,'leastPointMm':largest[3]*1000,'points':largest[4]}}
   feet[side]=regions
  result[name]={'feet':feet,'minSoleYmm':(1000*x[:,:,:,1].min(axis=(0,2))).tolist()}
 roots={}
 for r in m['records']:
  p=folder/(r['name']+'.roots.f32');assert sha(p)==r['rootsSha256'];v=np.fromfile(p,dtype='<f4').reshape(1217,7).astype(float)
  step=np.linalg.norm(np.diff(v[:,:3],axis=0),axis=1);j=int(step.argmax());roots[r['name']]={'maxQuarterStepMm':float(step[j]*1000),'interval':[j/4,(j+1)/4]}
 pivot=world['drill_partner'][0,0,:3].astype(float);pivot[1]=0
 seams=[]
 for before,after in [('drill_lead','drill_partner'),('drill_partner','drill_lead')]:
  incoming=data[after].copy();incoming[...,0]=pivot[0]-incoming[...,0];incoming[...,2]=pivot[2]-incoming[...,2]
  # This is the unchanged six-interval ready hold's constant endpoint, not a newly decoded body.
  hold=np.repeat(data[before][-1:],24,axis=0)
  joined=np.concatenate((data[before][-121:],hold,incoming[1:121]));boundary=120
  feet=[]
  for side,ix in [('left',0),('right',1)]:
   eligible,hits=D['scan'](joined[:,ix]);cross=[e for e in hits if e[0]<36 and e[1]>30]
   feet.append({'side':side,'seamMaterialMm':float(1000*np.linalg.norm(data[before][-1,ix]-incoming[0,ix],axis=1).max()),'crossJoinFlags':D['episodes'](cross)})
  seams.append({'before':before,'next':after,'feet':feet})
 original=C/'imb-cqc-return-20261118/deck-fit-20261118/candidate2/solver/CONTINUOUS-POSES.PRIVATE.json'
 old=json.loads(original.read_bytes());consistency={}
 # The saved integer proof is deliberately separate from this fresh packed interpolation.
 if isinstance(old,dict):
  for name in data:
   if name in old:
    a=np.asarray(old[name]['world'],dtype=float)
    if a.shape==world[name][::4].shape:consistency[name]={'maxPositionMm':float(1000*np.linalg.norm(a[:,:,:3]-world[name][::4,:,:3],axis=2).max())}
 report={'nativeGameplay':False,'clock':'30 selected encoded intervals/s; four samples/interval; not a measured engine clock',
 'manifestSha256':sha(folder/'PACKED-PUNCH-SHOES.PRIVATE.json'),'detector':str(DETECTOR),'detectorSha256':sha(DETECTOR),
 'records':result,'roots':roots,'roleSwap':seams,'sourceIntegerComparison':consistency,
 'limits':'A low, level, coherently moving material patch is a skating candidate; genuine airborne/rolling shoes are excluded by the existing detector. The six-interval hold is reused constant-endpoint evidence. No native actor or deck measurement.'}
 with output.open('x',encoding='utf8')as f:json.dump(report,f,indent=2,allow_nan=False)
 print(json.dumps({k:{s:{g:(v['flagged'],v['largestEligible'])for g,v in a.items()}for s,a in r['feet'].items()}for k,r in result.items()},indent=2))
 print('REPORT',sha(output))
if __name__=='__main__':review(Path(sys.argv[1]),Path(sys.argv[2]))
