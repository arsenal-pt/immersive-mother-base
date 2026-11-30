"""Private forward left-support candidate; source root/right strike/partner immutable."""
from pathlib import Path
import os,json,hashlib,runpy,shutil,subprocess
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
H=Path(__file__).resolve().parent;C=H.parent;P=C/'imb-kick-swept-20261119/readback/positions'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def smooth(t):t=np.clip(t,0,1);return t*t*t*(t*(6*t-15)+10)
def main():
 manifest=P/'PACKED-KICK-SHOES.PRIVATE.json';assert sha(manifest)=='6e6083b9c9cf6ec5e790584ec115df0ef1723bcda894499f2b38609201055f87'
 row=next(r for r in json.loads(manifest.read_bytes())['records']if r['name']=='kick_strike')
 ps=P/'kick_strike.soles.f32';pw=P/'kick_strike.world.f32';assert sha(ps)==row['sampleSha256']and sha(pw)==row['worldSha256']
 soles=np.fromfile(ps,dtype='<f4').reshape(1273,2,142,3).astype(float)[::4];world=np.fromfile(pw,dtype='<f4').reshape(1273,96,7).astype(float)[::4]
 # Use the actual support window, keeping6mm of leg-length reserve and15mm
 # below the proven250mm control bound for skinning/vertical adjustment.
 first,last=118,166;x=world[first:last+1];hip=x[:,13,:3];knee=x[:,14,:3];ankle=x[:,15,:3];toe=x[:,16,:3]
 length=np.linalg.norm(knee-hip,axis=1)+np.linalg.norm(ankle-knee,axis=1)-.006
 ankle_y=ankle[:,1]-soles[first:last+1,0,:,1].min(axis=1)+.001
 radius2=length*length-(hip[:,1]-ankle_y)**2;assert radius2.min()>0
 centres=(hip-ankle+toe)[:,[0,2]];radii=np.sqrt(radius2)
 check=runpy.run_path(str(H/'Check-Support-Envelope.py'))
 found,proof=check['feasible'](np.r_[centres,toe[:,[0,2]]],np.r_[radii,np.repeat(.235,len(x))],world[first,16,[0,2]])
 assert found is not None,'No witness with original root/right strike and conservative leg/control reserve'
 anchor=found[1]
 low=soles[first,0,:,1]<=soles[first,0,:,1].min()+.020
 distance=np.linalg.norm(soles[first,0][:,[0,2]]-world[first,16,[0,2]],axis=1);distance[~low]=np.inf;vertex=int(distance.argmin())
 # The actual material follows the original foot rotation around a fixed toe
 # basis; we do not freeze the boot orientation or undo the stock turn.
 delta_start=anchor-world[first,16,[0,2]];delta_end=anchor-world[last,16,[0,2]]
 sides={side:{'targets':[]}for side in ('left','right')}
 for f in range(319):
  for side,index in [('left',0),('right',1)]:
   v=vertex if side=='left' and 104<=f<=184 else int(soles[f,index,:,1].argmin())
   target=soles[f,index,v].copy();target[1]=soles[f,index,:,1].min()
   if side=='left':
    if 104<f<118:
     target[[0,2]]+=smooth((f-104)/14)*delta_start
     if f>=115:target[1]=(1-smooth((f-115)/3))*target[1]+smooth((f-115)/3)*.001
    elif 118<=f<=166:
     target[[0,2]]+=anchor-world[f,16,[0,2]];target[1]=.001
    elif 166<f<184:
     u=(f-166)/18;w=smooth(u);target[[0,2]]+=(1-w)*delta_end
     target[1]=max(target[1]+(1-w)*(.001-soles[166,0,:,1].min()),.075*np.sin(np.pi*u)**2)
   sides[side]['targets'].append({'vertex':v,'target':target.tolist()})
 out=H/'candidate-r1';out.mkdir();plans=out/'plans';plans.mkdir();build=out/'solver';build.mkdir();positions=out/'positions';positions.mkdir();temp=out/'tmp';temp.mkdir()
 plan={'sourceBody':row['sourceSha256'],'sourceSamples':row['sampleSha256'],'frames':318,'first':104,'last':184,'sides':sides,'authored':True,'rootChanged':False,'rightStrikeChanged':False,'fixedToeXZ':anchor.tolist(),'leftMaterialPoint':vertex,'entryLift':[104,118],'supportedPivot':[118,166],'outgoingLift':[166,184],'peakAuthoredOutgoingClearanceMetres':.075,'necessaryWitness':proof,'qualification':'New MGSV-only animation footwork, not original cutscene or native gameplay proof.'}
 (plans/'kick_strike.json').write_text(json.dumps(plan,separators=(',',':')),encoding='utf-8')
 base=C/'imb-kick-swept-20261119/readback/solver'
 for p in base.glob('*.cs'):
  if p.name!='Export-Kick-Soles.cs':shutil.copyfile(p,build/p.name)
 fitter=C/'imbpunch11/fit-r3/solver/Fit-Standing-Footwork.cs';assert sha(fitter)=='88ec7db55d13a698ae60ebb01ac60d9bd70033fd2fca81ae5e5e571b999d1eea';shutil.copyfile(fitter,build/fitter.name)
 wrapper=C/'imbpunch11/fit-r3/solver/Fit-Punch-Soles.cs';assert sha(wrapper)=='297e2a48eb697a6555a69c501486316f38adbc2fdd9f7f1406ce968fea806931'
 source=wrapper.read_text(encoding='utf-8')
 original='new[]{("drill_lead","58fc1a158a721d59d8d5c21ebbcf1bcb5b9983c1369e2957242694c62fa0261e"),("drill_partner","ce4b793f794a4404e2f7393a6e0482433292c2947cfc7278686045f37c1ea654")}';assert original in source
 source=source.replace(original,'new[]{("kick_strike","'+row['sourceSha256']+'")}')
 for a,b in [('PunchFitCli','KickFitCli'),('FitPunchFeet','FitKickFeet'),('clip.FrameCount==304','clip.FrameCount==318'),('304-interval','318-interval'),('304-interval','318-interval'),('1217L','1273L'),('frames=304,samples=1217','frames=318,samples=1273'),('PACKED-PUNCH-SHOES.PRIVATE.json','PACKED-KICK-CANDIDATE.PRIVATE.json')]:source=source.replace(a,b)
 marker='var corrected=FitPlantedFeet';assert source.count(marker)==1
 source=source.replace(marker,'protectedBones=protectedBones.Concat(new int[]{17,18,19,20}).ToArray();\n            '+marker)
 (build/'Fit-Kick-Soles.cs').write_text(source,encoding='utf-8');shutil.copyfile(base/'NuGet.Config',build/'NuGet.Config')
 (build/'KickFit.csproj').write_text((base/'Kick.csproj').read_text(encoding='utf-8').replace('KickSoleCli','KickFitCli'),encoding='utf-8')
 inputs=json.loads((C/'imb-kick-swept-20261119/readback/INPUT-PINS.PRIVATE.json').read_bytes());pair=C/'motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification';rig=C/'motherbase-scene-asset-identification-20261118/weapon-handoff-check/player2-rig-index-check/human_finger.frig';weights=C/'imb-cqc-soldier-counter-20261118/counter-ground/SOLE-WEIGHTS.PRIVATE.json';bodies=C/'imb-cqc-return-20261118/kick-station-20261118/phase-controller/local-clips';original_body=bodies/'010040-kick_strike.gani.body';assert sha(original_body)==row['sourceSha256']
 env=dict(os.environ,TEMP=str(temp),TMP=str(temp),DOTNET_CLI_HOME=str(out/'dotnet-home'),DOTNET_CLI_TELEMETRY_OPTOUT='1',DOTNET_NOLOGO='1',DOTNET_SKIP_FIRST_TIME_EXPERIENCE='1',DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE='1',MSBUILDDISABLENODEREUSE='1',DOTNET_PROCESSOR_COUNT='1',OMP_NUM_THREADS='1')
 for label,cwd,cmd,limit in [('build',build,['dotnet','build','KickFit.csproj','-c','Release','--configfile','NuGet.Config','--disable-build-servers','--nologo','-v','quiet','-p:UseSharedCompilation=false','-m:1'],120),('fit',out,['dotnet',build/'bin/Release/net10.0/KickFit.dll',bodies,pair,rig,inputs['referenceLayoutBank'],weights,positions,plans],180)]:
  with(out/(label+'.log')).open('xb')as f:p=subprocess.run(list(map(str,cmd)),cwd=cwd,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=limit)
  if p.returncode:raise RuntimeError((out/(label+'.log')).read_text(encoding='utf-8-sig',errors='replace')[-4000:])
 assert sha(original_body)==row['sourceSha256']
 print((out/'fit.log').read_text(encoding='utf-8-sig'));print('MANIFEST',sha(positions/'PACKED-KICK-CANDIDATE.PRIVATE.json'))
if __name__=='__main__':main()
