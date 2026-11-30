"""Necessary fixed-pivot reach envelopes from saved stock poses, no clip edits."""
from pathlib import Path
import os,json,hashlib
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
H=Path(__file__).resolve().parent;P=H.parent/'imb-kick-swept-20261119/readback/positions'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def feasible(centres,radii,preferred):
 # For closed2D disks a nonempty intersection contains a disk centre or a
 # pairwise boundary intersection, unless all disks are the full plane.
 # Enumerate those finite candidates; do not call failed projection a proof.
 candidates=[np.asarray(preferred),np.mean(centres,axis=0)]+list(centres)
 for i in range(len(radii)):
  delta=centres[i+1:]-centres[i];d=np.linalg.norm(delta,axis=1);rr=radii[i+1:]
  ok=(d>1e-12)&(d<=radii[i]+rr+1e-10)&(d>=np.abs(radii[i]-rr)-1e-10)
  delta=delta[ok];d=d[ok];rr=rr[ok]
  if not len(d):continue
  unit=delta/d[:,None];a=(radii[i]**2-rr**2+d*d)/(2*d);height=np.sqrt(np.maximum(0,radii[i]**2-a*a));middle=centres[i]+a[:,None]*unit;perp=unit[:,[1,0]]*[-1,1]
  candidates.extend(middle+height[:,None]*perp);candidates.extend(middle-height[:,None]*perp)
 best=None;least=float('inf')
 for a in range(0,len(candidates),256):
  points=np.asarray(candidates[a:a+256]);excess=np.linalg.norm(points[:,None,:]-centres[None,:,:],axis=2)-radii
  peak=excess.max(1);least=min(least,float(peak.min()));valid=peak<=1e-8
  if valid.any():
   x=points[valid];cost=np.linalg.norm(x-preferred,axis=1);j=int(cost.argmin())
   if best is None or cost[j]<best[0]:best=(float(cost[j]),x[j])
 gap=np.linalg.norm(centres[:,None]-centres[None,:],axis=-1)-radii[:,None]-radii[None,:];i,j=np.unravel_index(gap.argmax(),gap.shape)
 return best,{'enumeratedCandidates':len(candidates),'smallestCandidateMaximumExcessMm':least*1000,'maximumDisjointDiskGapMm':float(gap[i,j]*1000),'disjointIndices':[int(i),int(j)]}
def main():
 row=next(r for r in json.loads((P/'PACKED-KICK-SHOES.PRIVATE.json').read_bytes())['records']if r['name']=='kick_strike')
 sp=P/'kick_strike.soles.f32';wp=P/'kick_strike.world.f32';assert sha(sp)==row['sampleSha256']and sha(wp)==row['worldSha256']
 s=np.fromfile(sp,dtype='<f4').reshape(1273,2,142,3).astype(float);w=np.fromfile(wp,dtype='<f4').reshape(1273,96,7).astype(float)
 entries=[]
 for first,last in [(118,166),(120,166),(124,166),(130,166),(135,166)]:
  # Restrict necessary tests to integer poses; any integer impossibility also
  # rules out a continuous solution under these specific constraints.
  q=np.arange(4*first,4*last+1,4);hip=w[q,13,:3];knee=w[q,14,:3];ankle=w[q,15,:3];toe=w[q,16,:3]
  length=np.linalg.norm(knee-hip,axis=1)+np.linalg.norm(ankle-knee,axis=1)
  radius2=length*length-(hip[:,1]-ankle[:,1])**2;assert radius2.min()>0
  centres=(hip-ankle+toe)[:,[0,2]];radii=np.sqrt(radius2);preferred=w[4*first,16,[0,2]]
  for cap in (None,.25):
   cc=centres if cap is None else np.concatenate((centres,toe[:,[0,2]]));rr=radii if cap is None else np.r_[radii,np.repeat(cap,len(q))]
   result,proof=feasible(cc,rr,preferred);x=None if result is None else result[1]
   actual=None
   if x is not None:
    qq=np.arange(4*first,4*last+1);hh=w[qq,13,:3];kk=w[qq,14,:3];aa=w[qq,15,:3];tt=w[qq,16,:3];new=aa.copy();new[:,[0,2]]+=x-tt[:,[0,2]]
    ll=np.linalg.norm(kk-hh,axis=1)+np.linalg.norm(aa-kk,axis=1);margin=ll-np.linalg.norm(new-hh,axis=1)
    actual={'quarterFrameMinimumReachMarginMm':float(margin.min()*1000),'quarterFrameMaximumCorrectionMm':float(np.linalg.norm(x-tt[:,[0,2]],axis=1).max()*1000),'witnessToeXZ':x.tolist()}
   entries.append({'first':first,'last':last,'maximumAnkleCorrectionMetres':cap,'fixedToeXZIntersectionAtIntegers':result is not None,'witness':actual,'necessaryGeometryProof':proof,'scope':'Keeps stock foot orientation and original ankleY, changes only horizontal ankle target; allows knee to change. This is not all possible anatomical/articulation solutions.'})
 source=[]
 for frame in range(90,209,2):
  p=w[4*frame];source.append({'frame':frame,'leftLowestMm':float(s[4*frame,0,:,1].min()*1000),'rightLowestMm':float(s[4*frame,1,:,1].min()*1000),'hipY':float(p[13,1]),'kneeY':float(p[14,1]),'ankleY':float(p[15,1])})
 out={'status':'NECESSARY_ENVELOPE_ONLY','sourceBodySha256':row['sourceSha256'],'entries':entries,'bothFeetAndLeftLeg':source,'originalsChanged':False,'nativeGameplay':False}
 with(H/'SUPPORT-ENVELOPE-R2.PRIVATE.json').open('x',encoding='utf-8')as f:json.dump(out,f,indent=2,allow_nan=False)
 print(json.dumps(entries,indent=2));print('PHYSICAL_WINDOW',json.dumps(source));print('RECEIPT',sha(H/'SUPPORT-ENVELOPE-R2.PRIVATE.json'))
if __name__=='__main__':main()
