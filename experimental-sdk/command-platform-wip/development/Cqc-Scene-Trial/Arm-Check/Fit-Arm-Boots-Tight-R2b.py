"""Measured near-linear boot fit; tight120Hz clearance constraints and rate-bounded lift.
Previous conservative fit is retained. Root/rotation/hands/XZ remain immutable.
"""
from pathlib import Path
import os,json,copy
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
H=Path(__file__).resolve().parent;p=json.loads((H/'R2-PREFIT-LOCAL.PRIVATE.json').read_bytes());old=json.loads((H/'R2-FITTED-LOCAL.PRIVATE.json').read_bytes());N=p['frameCount'];L=2*N;soles={};error=0.
oldDelta=np.asarray(old['fitting']['periodicIntegerEnvelopeM']);times=np.arange(4*N+1)/4
for name,a in p['actors'].items():
 rd='round1-readback'if name.endswith('1')else'round2-readback';before=np.fromfile(H/'prefit-bodies'/rd/f'{name}.soles.f32',dtype='<f4').reshape(-1,2,142,3).astype(float);after=np.fromfile(H/'fitted-bodies'/rd/f'{name}.soles.f32',dtype='<f4').reshape(-1,2,142,3).astype(float);shift=0 if a['sourceRole']=='check'else N
 for k in [0,1]:
  predicted=np.interp(times,np.arange(N+1),oldDelta[(shift+np.arange(N+1))%L,k]);error=max(error,float(np.abs(after[:,k,:,1]-before[:,k,:,1]-predicted[:,None]).max()))
 soles[name]=before[:,:,:,1].min(axis=2)
assert error<.001,('surrogate deviation exceeds1mm; unsupported',error)
check=np.minimum(soles['a_round1'],soles['b_round2']);feed=np.minimum(soles['b_round1'],soles['a_round2']);cycle=np.concatenate((check,feed[1:]),axis=0)[:-1];target=.0001+error;delta=np.maximum(0,target-cycle[::4])
for q in range(4*L):
 i=q//4;j=(i+1)%L;u=(q%4)/4;w=1-u;need=target-cycle[q];deficit=np.maximum(0,need-w*delta[i]-u*delta[j]);den=w*w+u*u;delta[i]+=deficit*w/den;delta[j]+=deficit*u/den
# Finite positive rate envelope, at most4mm per30Hz interval: major corrections
# therefore span several frames, while avoiding the old13-frame hovering envelope.
cap=.004;reach=int(np.ceil(delta.max()/cap))+1;delta=np.maximum.reduce([np.roll(delta,j,axis=0)-cap*abs(j)for j in range(-reach,reach+1)])
pred=np.empty_like(cycle)
for q in range(4*L):
 i=q//4;u=(q%4)/4;pred[q]=(1-u)*delta[i]+u*delta[(i+1)%L]
assert np.min(pred+cycle)>=target-1e-10
assert delta.max()<.02
profile=copy.deepcopy(p)
for name,a in profile['actors'].items():
 shift=0 if a['sourceRole']=='check'else N
 for i,row in enumerate(a['frames']):
  for foot,slot in enumerate([16,19]):row['controls'][slot][1]+=float(delta[(shift+i)%L,foot])
profile['action']='R2 final forward arm-check, tangent return, tightly fitted boots';profile['fitting']={'targetM':target,'measuredNearLinearShoeErrorM':error,'strictAffineGatePassed':False,'qualification':'Previous exact-affinity0.1mm assumption failed at0.430857mm; this surrogate uses that measured deviation as margin and requires fresh complete native readback','periodicIntegerEnvelopeM':delta.tolist(),'maximumGoalLiftM':float(delta.max()),'maximumGoalLiftChangePerFrameM':float(np.abs(delta-np.roll(delta,1,axis=0)).max()),'method':'Measured near-linear goalY-to-materialY response with empirical error margin; actual new native decode is authoritative. Positive quarter-frame constraints then4mm/frame periodic rate envelope; no upper-body/root/rotation/XZ edits.','slots':[16,19],'components':['Y']}
with(H/'R2-FINAL-LOCAL.PRIVATE.json').open('x',encoding='utf-8')as out:json.dump(profile,out,separators=(',',':'))
with(H/'R2-TIGHT-FOOT-FIT.PRIVATE.json').open('x',encoding='utf-8')as out:json.dump(profile['fitting'],out,indent=2)
print('AFFINE ERROR MM',error*1000,'MAX LIFT MM',delta.max()*1000,'RATE MM/FRAME',profile['fitting']['maximumGoalLiftChangePerFrameM']*1000,'PREDICTED LOWER SHOE MAX MM',np.min(pred+cycle,axis=1).max()*1000)
