"""Read only the already-pinned DDS3 helper member through the retained parser."""
from pathlib import Path
import os,shutil,subprocess
H=Path(__file__).resolve().parent
def main():
 out=H/'helpers';out.mkdir();build=out/'solver';shutil.copytree(H/'packed/solver',build,ignore=shutil.ignore_patterns('bin','obj'))
 shutil.copyfile(H/'Read-Leg-Helpers.cs',build/'Read-Leg-Helpers.cs')
 p=build/'Punch.csproj';p.write_text(p.read_text().replace('PunchSoleCli','HelperProofCli'),encoding='utf8');temp=out/'tmp';temp.mkdir()
 env=dict(os.environ,TEMP=str(temp),TMP=str(temp),DOTNET_CLI_HOME=str(out/'dotnet-home'),DOTNET_CLI_TELEMETRY_OPTOUT='1',DOTNET_NOLOGO='1',DOTNET_SKIP_FIRST_TIME_EXPERIENCE='1',DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE='1',MSBUILDDISABLENODEREUSE='1',DOTNET_PROCESSOR_COUNT='1',OMP_NUM_THREADS='1')
 pair=H.parent/'motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification'
 for label,cwd,cmd in [('build',build,['dotnet','build','Punch.csproj','-c','Release','--configfile','NuGet.Config','--disable-build-servers','--nologo','-v','quiet','-p:UseSharedCompilation=false','-m:1']),('read',out,['dotnet',build/'bin/Release/net10.0/Punch.dll',pair,out/'DDS3-HELPER-OPERATORS.PRIVATE.json'])]:
  with(out/(label+'.log')).open('xb')as f:r=subprocess.run(list(map(str,cmd)),cwd=cwd,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=120)
  if r.returncode:raise RuntimeError((out/(label+'.log')).read_text()[-3500:])
 print((out/'DDS3-HELPER-OPERATORS.PRIVATE.json').read_text())
if __name__=='__main__':main()
