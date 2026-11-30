"""Retain R1 and expose its exact invariant; no accepted body on a failed check."""
from pathlib import Path
import os,shutil,subprocess
H=Path(__file__).resolve().parent
def main():
 old=H/'fit';out=H/'fit-diagnostic';out.mkdir();build=out/'solver';shutil.copytree(old/'solver',build,ignore=shutil.ignore_patterns('bin','obj'))
 positions=out/'positions';positions.mkdir();temp=out/'tmp';temp.mkdir()
 p=build/'Fit-Standing-Footwork.cs';s=p.read_text()
 marker='Require(bodyEndMm<.001 && bodyEndDegrees<.001 && upperMm<.05 && upperDegrees<.02,'
 assert s.count(marker)==1
 s=s.replace(marker,'Console.WriteLine(JsonSerializer.Serialize(new { name, bodyEndMm, bodyEndDegrees, upperMm, upperDegrees, maxAdjustment, residuals, decodedResidual, upper, differencePerJoint }));\n        '+marker)
 marker='upperMm=Math.Max(upperMm,1000.0*Vector3.Distance(a[bone].P,b[bone].P));'
 assert s.count(marker)==1
 s=s.replace(marker,'if(a[bone].P != b[bone].P || a[bone].Q != b[bone].Q) Console.WriteLine($"PROTECTED t={t} bone={bone} p={a[bone].P} => {b[bone].P} q={a[bone].Q} => {b[bone].Q}");\n                '+marker)
 p.write_text(s,encoding='utf8')
 env=dict(os.environ,TEMP=str(temp),TMP=str(temp),DOTNET_CLI_HOME=str(out/'dotnet-home'),DOTNET_CLI_TELEMETRY_OPTOUT='1',DOTNET_NOLOGO='1',DOTNET_SKIP_FIRST_TIME_EXPERIENCE='1',DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE='1',MSBUILDDISABLENODEREUSE='1',DOTNET_PROCESSOR_COUNT='1',OMP_NUM_THREADS='1')
 import json
 base=H.parent;pair=base/'motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification'
 bank=json.loads((H/'packed/INPUTS.PRIVATE.json').read_bytes())['referenceLayoutBank']
 args=[base/'imb-cqc-return-20261118/deck-fit-20261118/candidate2/solver',pair,base/'motherbase-scene-asset-identification-20261118/weapon-handoff-check/player2-rig-index-check/human_finger.frig',bank,base/'imb-cqc-soldier-counter-20261118/counter-ground/SOLE-WEIGHTS.PRIVATE.json',positions,old/'plans']
 commands=[('build',build,['dotnet','build','Punch.csproj','-c','Release','--configfile','NuGet.Config','--disable-build-servers','--nologo','-v','quiet','-p:UseSharedCompilation=false','-m:1']),('diagnostic',out,['dotnet',build/'bin/Release/net10.0/Punch.dll',*args])]
 for label,cwd,cmd in commands:
  with(out/(label+'.log')).open('xb')as f:r=subprocess.run(list(map(str,cmd)),cwd=cwd,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=180)
  if r.returncode:print((out/(label+'.log')).read_text(encoding='utf8')[-6000:]);return r.returncode
 return 0
if __name__=='__main__':raise SystemExit(main())
