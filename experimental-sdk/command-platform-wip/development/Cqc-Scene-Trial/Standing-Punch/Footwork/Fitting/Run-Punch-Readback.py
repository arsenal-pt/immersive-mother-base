"""One bounded single-CPU packed punch readback. No archive change or render."""
from pathlib import Path
import hashlib,json,os,shutil,subprocess
H=Path(__file__).resolve().parent;C=H.parent
PAIR=C/'motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification'
FITTED=C/'imb-cqc-return-20261118/deck-fit-20261118/candidate2/solver'
WEIGHTS=C/'imb-cqc-soldier-counter-20261118/counter-ground/SOLE-WEIGHTS.PRIVATE.json'
FRIG=C/'motherbase-scene-asset-identification-20261118/weapon-handoff-check/player2-rig-index-check/human_finger.frig'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 assert sha(WEIGHTS)=='741e81b8147fe32a474cc9125984c7dfb90bf0fb392ac955d9fdbd01dfa0d6d6'
 source=C/'imbphase32/fk/solver';project=source/'Check.csproj';assert sha(project)=='503d43b23bfddd86c5f91ae28e7a6d6b89087f6710daba8ba5b6956c3d1dc758'
 out=H/'packed';out.mkdir();build=out/'solver';build.mkdir();positions=out/'positions';positions.mkdir();temp=out/'tmp';temp.mkdir();pins=[]
 for p in source.glob('*.cs'):
  q=build/p.name;shutil.copyfile(p,q);pins.append({'path':str(p),'sha256':sha(p)})
 shutil.copyfile(H/'Export-Punch-Soles.cs',build/'Export-Punch-Soles.cs');shutil.copyfile(source/'NuGet.Config',build/'NuGet.Config')
 text=project.read_text(encoding='utf-8-sig');assert text.count('VerifyLocalPhasesCli')==1
 (build/'Punch.csproj').write_text(text.replace('VerifyLocalPhasesCli','PunchSoleCli'),encoding='utf-8')
 bank=Path(json.loads((PAIR/'soldier2-binding/SOLDIER2-BINDING-COMPARISON.PRIVATE.json').read_bytes())['mount']['copy'])
 for p in [Path(__file__),H/'Export-Punch-Soles.cs',WEIGHTS,FRIG,PAIR/'DDS3-RIG-JOIN.PRIVATE.json',FITTED/'FITTED-BODIES.PRIVATE.json']:
  pins.append({'path':str(p),'sha256':sha(p)})
 (out/'INPUTS.PRIVATE.json').write_text(json.dumps({'pins':pins,'referenceLayoutBank':str(bank),'fitSourceBodies':str(FITTED),'newSolverNative':False},indent=2),encoding='utf-8')
 env=dict(os.environ,TEMP=str(temp),TMP=str(temp),DOTNET_CLI_HOME=str(out/'dotnet-home'),DOTNET_CLI_TELEMETRY_OPTOUT='1',DOTNET_NOLOGO='1',DOTNET_SKIP_FIRST_TIME_EXPERIENCE='1',DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE='1',MSBUILDDISABLENODEREUSE='1',DOTNET_PROCESSOR_COUNT='1',OMP_NUM_THREADS='1')
 commands=[('build',build,['dotnet','build','Punch.csproj','-c','Release','--configfile','NuGet.Config','--disable-build-servers','--nologo','-v','quiet','-p:UseSharedCompilation=false','-m:1'],120),('export',out,['dotnet',build/'bin/Release/net10.0/Punch.dll',FITTED,PAIR,FRIG,bank,WEIGHTS,positions],180)]
 for label,cwd,cmd,bound in commands:
  with(out/(label+'.log')).open('xb')as stream:r=subprocess.run(list(map(str,cmd)),cwd=cwd,env=env,stdout=stream,stderr=subprocess.STDOUT,timeout=bound)
  if r.returncode:raise RuntimeError((out/(label+'.log')).read_text(encoding='utf-8-sig',errors='replace')[-3500:])
 for p in pins:assert sha(Path(p['path']))==p['sha256']
 print((out/'export.log').read_text(encoding='utf-8-sig'));print('PHYSICAL_MANIFEST',sha(positions/'PACKED-PUNCH-SHOES.PRIVATE.json'))
if __name__=='__main__':main()
