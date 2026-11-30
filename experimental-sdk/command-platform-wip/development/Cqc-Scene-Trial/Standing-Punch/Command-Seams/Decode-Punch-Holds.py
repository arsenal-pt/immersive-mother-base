"""Fresh tiny readback of current6-frame punch holds, reusing the qualified96-bone solver."""
from pathlib import Path
import argparse,hashlib,json,os,shutil,subprocess
Q=Path(__file__).resolve().parent;C=Q.parent
PAIR=C/'motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification'
SOURCE=C/'imbpunch11/packed/solver'
CURRENT=C/'imbarms17/b/mv/m_mtar/Assets/tpp/motion/SI_game/fani/bodies/nlab'
FRIG=C/'motherbase-scene-asset-identification-20261118/weapon-handoff-check/player2-rig-index-check/human_finger.frig'
WEIGHTS=C/'imb-cqc-soldier-counter-20261118/counter-ground/SOLE-WEIGHTS.PRIVATE.json'
PINS={'drill_lead':'f9a2eba2803a74f44c5c34e6af5478a7ee11876ee791549dbd348ecb60391033','drill_partner':'18125907a791fa3022fb90cd5f51e930334be7b73819da5ac257b4e416f61ed4','hold_punch':'92744c610850151fa09912bf9f94884121f431d4f1c131529d0811ec583150f7','hold_recoil':'7422da1bfe9308d5e1e181fa59de8c7fbf14131a6e034d800f74db69ee8e77a8'}
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def once(s,a,b):
 assert s.count(a)==1,(a,s.count(a));return s.replace(a,b)
def run(out):
 out=out.resolve();out.mkdir();build=out/'solver';build.mkdir();poses=out/'positions';poses.mkdir();temp=out/'tmp';temp.mkdir()
 pins=[]
 for name,pin in PINS.items():
  p=CURRENT/('nlab_p51_010040_dd_'+name+'.gani');assert sha(p)==pin;pins.append({'path':str(p),'sha256':pin,'bytes':p.stat().st_size})
 for p in SOURCE.glob('*.cs'):
  shutil.copyfile(p,build/p.name);pins.append({'path':str(p),'sha256':sha(p),'bytes':p.stat().st_size})
 shutil.copyfile(SOURCE/'NuGet.Config',build/'NuGet.Config')
 s=(SOURCE/'Export-Punch-Soles.cs').read_text(encoding='utf-8-sig')
 s=s.replace('PunchSoleCli','PunchHoldSeamCli').replace('ExportPunchSoles','ExportPunchHoldSeams')
 s=once(s,'("drill_lead","58fc1a158a721d59d8d5c21ebbcf1bcb5b9983c1369e2957242694c62fa0261e"),("drill_partner","ce4b793f794a4404e2f7393a6e0482433292c2947cfc7278686045f37c1ea654")','("hold_punch","'+PINS['hold_punch']+'"),("hold_recoil","'+PINS['hold_recoil']+'")')
 s=once(s,'"010040-"+name+".gani.body"','"nlab_p51_010040_dd_"+name+".gani"')
 s=once(s,'clip.FrameCount==304','clip.FrameCount==6');s=once(s,'1217L*2*142*3*4','25L*2*142*3*4')
 s=once(s,'frames=304,samples=1217','frames=6,samples=25');s=s.replace('PACKED-PUNCH-SHOES.PRIVATE.json','PACKED-PUNCH-HOLDS.PRIVATE.json')
 s=s.replace('Reopened two actual304-interval bodies;1217 poses each','Reopened two actual6-interval holds;25 poses each')
 (build/'Export-Punch-Hold-Seams.cs').write_text(s,encoding='utf-8')
 project=(SOURCE/'Punch.csproj').read_text(encoding='utf-8-sig');project=once(project,'PunchSoleCli','PunchHoldSeamCli');(build/'HoldSeams.csproj').write_text(project,encoding='utf-8')
 binding=PAIR/'soldier2-binding/SOLDIER2-BINDING-COMPARISON.PRIVATE.json';bank=Path(json.loads(binding.read_bytes())['mount']['copy']);assert bank.stat().st_size==16024336
 for p in [Path(__file__),SOURCE/'Punch.csproj',SOURCE/'NuGet.Config',binding,PAIR/'DDS3-RIG-JOIN.PRIVATE.json',FRIG,WEIGHTS]:pins.append({'path':str(p),'sha256':sha(p),'bytes':p.stat().st_size})
 (out/'INPUTS.PRIVATE.json').write_text(json.dumps({'pins':pins,'referenceLayout':{'path':str(bank),'bytes':bank.stat().st_size,'decoderRequiresWholeMemberSHA256':'aa2204f1e453fcde568460a676c8cb44129a66177393d2cc8ef9f81834ef77cf'},'note':'No FPK/DAT scan, extraction, game or native process; only two current hold bodies are sampled.'},indent=2),encoding='utf-8')
 env=dict(os.environ,TEMP=str(temp),TMP=str(temp),DOTNET_CLI_HOME=str(out/'dotnet-home'),DOTNET_CLI_TELEMETRY_OPTOUT='1',DOTNET_NOLOGO='1',DOTNET_SKIP_FIRST_TIME_EXPERIENCE='1',DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE='1',MSBUILDDISABLENODEREUSE='1',DOTNET_PROCESSOR_COUNT='1',OMP_NUM_THREADS='1',DOTNET_GCHeapHardLimit='10000000')
 for label,cwd,cmd,bound in [('build',build,['dotnet','build','HoldSeams.csproj','-c','Release','--configfile','NuGet.Config','--disable-build-servers','--nologo','-v','quiet','-p:UseSharedCompilation=false','-m:1'],120),('readback',out,['dotnet',build/'bin/Release/net10.0/HoldSeams.dll',CURRENT,PAIR,FRIG,bank,WEIGHTS,poses],90)]:
  with(out/(label+'.log')).open('xb')as log:r=subprocess.run(list(map(str,cmd)),cwd=cwd,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=bound)
  if r.returncode:raise RuntimeError((out/(label+'.log')).read_text(encoding='utf-8-sig',errors='replace')[-5000:])
 for p in pins:assert sha(Path(p['path']))==p['sha256']
 m=poses/'PACKED-PUNCH-HOLDS.PRIVATE.json';x=json.loads(m.read_bytes());assert x['drives']==53 and x['ikJobs']==4 and x['helperOperators']==27
 print(json.dumps({'manifest':str(m),'sha256':sha(m),'records':x['records'],'sourceInputsUnchanged':True},indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args();run(a.out)