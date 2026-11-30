"""One single-CPU copy of the retained shoe decoder, emitting two hand bones only."""
from pathlib import Path
import hashlib,json,os,shutil,subprocess,sys
Q=Path(__file__).resolve().parent;C=Q.parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def run():
 source=C/'imbfoot9/paired2/solver';work=Q/'hand-solver';out=Q/'quarter-fk';temp=Q/'tmp'
 for p in [work,out,temp]:p.mkdir()
 pins=[]
 for p in source.glob('*.cs'):
  shutil.copyfile(p,work/p.name);pins.append({'path':str(p),'sha256':sha(p)})
 shutil.copyfile(Q/'Export-Counter-Hands.cs',work/'Export-Counter-Hands.cs')
 project=(source/'Shoes.csproj').read_text(encoding='utf-8-sig');assert project.count('PhaseSoleCli')==1
 (work/'Hands.csproj').write_text(project.replace('PhaseSoleCli','GripPoseCli'),encoding='utf-8')
 config=(source/'NuGet.Config').read_text(encoding='utf-8-sig');assert '<clear' in config and 'http' not in config
 (work/'NuGet.Config').write_text(config,encoding='utf-8')
 pair=C/'motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification'
 frig=C/'motherbase-scene-asset-identification-20261118/weapon-handoff-check/player2-rig-index-check/human_finger.frig'
 binding=json.loads((pair/'soldier2-binding/SOLDIER2-BINDING-COMPARISON.PRIVATE.json').read_bytes())
 bank=Path(binding['mount']['copy'])
 env=dict(os.environ,TEMP=str(temp),TMP=str(temp),DOTNET_CLI_HOME=str(Q/'dotnet-home'),DOTNET_CLI_TELEMETRY_OPTOUT='1',DOTNET_NOLOGO='1',DOTNET_SKIP_FIRST_TIME_EXPERIENCE='1',DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE='1',MSBUILDDISABLENODEREUSE='1',DOTNET_PROCESSOR_COUNT='1',OMP_NUM_THREADS='1')
 commands=[(['dotnet','build','Hands.csproj','-c','Release','--configfile','NuGet.Config','--disable-build-servers','--nologo','-v','quiet','-p:UseSharedCompilation=false','-m:1'],work,'build.log'),(['dotnet',str(work/'bin/Release/net10.0/Hands.dll'),str(C/'imbphase32'),str(pair),str(frig),str(bank),str(C/'imbfoot9/QUALIFY-PAIRED2.PRIVATE.json'),str(out)],Q,'sample.log')]
 results=[]
 for argv,cwd,name in commands:
  with (Q/name).open('xb')as log:p=subprocess.run(argv,cwd=cwd,env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,timeout=45,creationflags=subprocess.CREATE_NO_WINDOW)
  results.append({'argv':argv,'cwd':str(cwd),'exitCode':p.returncode,'log':name})
  if p.returncode:raise RuntimeError((Q/name).read_text(encoding='utf-8-sig',errors='replace')[-4000:])
 (Q/'FK-READER-SOURCES.PRIVATE.json').write_text(json.dumps({'copiedSources':pins,'authoredExporterSha256':sha(Q/'Export-Counter-Hands.cs'),'commands':results,'singleCPU':True,'noPackageSources':True,'nativeGame':False},indent=2),encoding='utf-8')
 print((out/'QUARTER-FRAME-HANDS.PRIVATE.json').read_text())
if __name__=='__main__':run()
