"""Retain R1 left support; fix only right preparation before its original airborne strike."""
from pathlib import Path
import os,json,hashlib,shutil,subprocess
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
H=Path(__file__).resolve().parent;C=H.parent;R1=H/'candidate-r1/positions'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def smooth(u):u=np.clip(u,0,1);return u*u*u*(u*(6*u-15)+10)
def main():
 proof=H/'RIGHT-PREPARATION.PRIVATE.json';assert sha(proof)=='659fc6ff471229f2af1c51c52af098367a9fee3c8128f23b3378dd9d47173a71'
 right=json.loads(proof.read_bytes());witness=next(x['witness']for x in right['rightPivotReachWitnesses']if x['capM']==.25);anchor=np.array(witness['toeXZ']);assert witness['minimumQuarterFrameLegLengthReserveMm']>25 and witness['maximumHorizontalCorrectionMm']<150
 manifest=R1/'PACKED-KICK-CANDIDATE.PRIVATE.json';assert sha(manifest)=='5f0195cb4fc34e142a68d5c58d73fb879e52ea7474a6c97eced62f37c8c80502';row=json.loads(manifest.read_bytes())['records'][0]
 p=R1/'kick_strike.world.f32';s=R1/'kick_strike.soles.f32';assert sha(p)==row['worldSha256']and sha(s)==row['sampleSha256']
 world=np.fromfile(p,dtype='<f4').reshape(1273,96,7)[::4].astype(float);soles=np.fromfile(s,dtype='<f4').reshape(1273,2,142,3)[::4].astype(float)
 low=soles[96,1,:,1]<=soles[96,1,:,1].min()+.020;dist=np.linalg.norm(soles[96,1][:,[0,2]]-world[96,20,[0,2]],axis=1);dist[~low]=np.inf;vertex=int(dist.argmin());delta_start=anchor-world[96,20,[0,2]];delta_end=anchor-world[117,20,[0,2]]
 sides={x:{'targets':[]}for x in('left','right')}
 for f in range(319):
  for side,index in [('left',0),('right',1)]:
   v=vertex if side=='right'and 80<=f<=124 else int(soles[f,index,:,1].argmin());target=soles[f,index,v].copy();target[1]=soles[f,index,:,1].min()
   if side=='right':
    if 80<f<96:
     target[[0,2]]+=smooth((f-80)/16)*delta_start
     if f>=93:target[1]=(1-smooth((f-93)/3))*target[1]+smooth((f-93)/3)*.001
    elif 96<=f<=117:
     target[[0,2]]+=anchor-world[f,20,[0,2]];target[1]=.001
    elif 117<f<124:
     u=(f-117)/7;weight=smooth(u);target[[0,2]]+=(1-weight)*delta_end
     target[1]+=(1-weight)*(.001-soles[117,1,:,1].min())+.015*np.sin(np.pi*u)**2
   sides[side]['targets'].append({'vertex':v,'target':target.tolist()})
 out=H/'candidate-r2';out.mkdir();plans=out/'plans';plans.mkdir();build=out/'solver';build.mkdir();positions=out/'positions';positions.mkdir();temp=out/'tmp';temp.mkdir();inputs=out/'input';inputs.mkdir()
 original=R1/'kick_strike/kick_strike.gani.body';assert sha(original)=='2dc50321faa67460aaf636b865a3a0f81325dc5d49498504bb713fd011f08527';shutil.copyfile(original,inputs/'010040-kick_strike.gani.body')
 plan={'sourceBody':sha(original),'frames':318,'first':80,'last':124,'sides':sides,'authored':True,'rootOrPartnerChanged':False,'R1leftRetained':True,'sourceRightAirborne124PlusRetained':True,'rightToeXZ':anchor.tolist(),'rightMaterialPoint':vertex,'descendingStockEntry':[80,96],'supportedPivot':[96,117],'liftRejoin':[117,124],'additionalLiftEnvelopeMetres':.015,'necessaryWitness':witness}
 (plans/'kick_strike.json').write_text(json.dumps(plan,separators=(',',':')),encoding='utf-8')
 base=H/'candidate-r1/solver'
 for p in base.glob('*.cs'):
  if p.name!='Fit-Kick-Soles.cs':shutil.copyfile(p,build/p.name)
 source=(base/'Fit-Kick-Soles.cs').read_text(encoding='utf-8');assert source.count('b78dc98582554ecef2a53f5e123305fdda9f90ef7166885548eff33ca290a0f8')==1
 source=source.replace('b78dc98582554ecef2a53f5e123305fdda9f90ef7166885548eff33ca290a0f8',sha(original));assert source.count('new int[]{17,18,19,20}')==1;source=source.replace('new int[]{17,18,19,20}','new int[]{13,14,15,16}')
 source=source.replace('Reopened two actual318-interval bodies;1217 poses each;53 drives/4IK/27helpers;142 points per foot.','Reopened one318-interval candidate;1273 poses;53 drives/4IK/27helpers;142 points per foot.')
 (build/'Fit-Kick-Soles.cs').write_text(source,encoding='utf-8');shutil.copyfile(base/'NuGet.Config',build/'NuGet.Config');shutil.copyfile(base/'KickFit.csproj',build/'KickFit.csproj')
 facts=json.loads((C/'imb-kick-swept-20261119/readback/INPUT-PINS.PRIVATE.json').read_bytes());pair=C/'motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification';rig=C/'motherbase-scene-asset-identification-20261118/weapon-handoff-check/player2-rig-index-check/human_finger.frig';weights=C/'imb-cqc-soldier-counter-20261118/counter-ground/SOLE-WEIGHTS.PRIVATE.json'
 env=dict(os.environ,TEMP=str(temp),TMP=str(temp),DOTNET_CLI_HOME=str(out/'dotnet-home'),DOTNET_CLI_TELEMETRY_OPTOUT='1',DOTNET_NOLOGO='1',DOTNET_SKIP_FIRST_TIME_EXPERIENCE='1',MSBUILDDISABLENODEREUSE='1',DOTNET_PROCESSOR_COUNT='1',OMP_NUM_THREADS='1')
 for label,cwd,cmd,limit in [('build',build,['dotnet','build','KickFit.csproj','-c','Release','--configfile','NuGet.Config','--disable-build-servers','--nologo','-v','quiet','-p:UseSharedCompilation=false','-m:1'],120),('fit',out,['dotnet',build/'bin/Release/net10.0/KickFit.dll',inputs,pair,rig,facts['referenceLayoutBank'],weights,positions,plans],180)]:
  with(out/(label+'.log')).open('xb')as f:p=subprocess.run(list(map(str,cmd)),cwd=cwd,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=limit)
  if p.returncode:raise RuntimeError((out/(label+'.log')).read_text(encoding='utf-8-sig',errors='replace')[-4000:])
 assert sha(original)==row['sourceSha256'];print((out/'fit.log').read_text(encoding='utf-8-sig'));print('R2_MANIFEST',sha(positions/'PACKED-KICK-CANDIDATE.PRIVATE.json'))
if __name__=='__main__':main()
