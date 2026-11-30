"""Compare the existing ankle control with native cubic alternatives at unchanged clip times."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


def main(ground,stock,pair,target):
    base=ground/"solver"
    build=target/"solver";build.mkdir()
    for src in base.glob("*.cs"):shutil.copyfile(src,build/src.name)
    shutil.copyfile(target/"CounterTakeoff.cs",build/"CounterTakeoff.cs")
    old=(base/"CounterGround.csproj").read_text()
    if old.count("<StartupObject>GroundCli</StartupObject>")!=1:raise ValueError("Unexpected existing solver")
    (build/"CounterTakeoff.csproj").write_text(old.replace("<StartupObject>GroundCli</StartupObject>","<StartupObject>CurveCli</StartupObject>"))
    shutil.copyfile(base/"NuGet.Config",build/"NuGet.Config")
    tmp=target/"tmp";tmp.mkdir()
    env=dict(os.environ,TEMP=str(tmp),TMP=str(tmp),DOTNET_CLI_HOME=str(target/"dotnet-home"),
             DOTNET_NOLOGO="1",DOTNET_CLI_TELEMETRY_OPTOUT="1",DOTNET_SKIP_FIRST_TIME_EXPERIENCE="1",
             DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1",MSBUILDDISABLENODEREUSE="1",DOTNET_PROCESSOR_COUNT="2")
    bank=json.loads((pair/"soldier2-binding/SOLDIER2-BINDING-COMPARISON.PRIVATE.json").read_bytes())["mount"]["copy"]
    for label,cwd,cmd in [("build",build,["dotnet","build","CounterTakeoff.csproj","-c","Release","--configfile","NuGet.Config","--disable-build-servers","--nologo","-v","quiet","-p:UseSharedCompilation=false","-m:1"]),("compare",target,["dotnet",build/"bin/Release/net10.0/CounterTakeoff.dll",ground,stock,pair,bank])]:
        proc=subprocess.run(list(map(str,cmd)),cwd=cwd,env=env,capture_output=True,timeout=190)
        log=proc.stdout+proc.stderr
        (target/(label+".log")).write_bytes(log)
        if proc.returncode:raise RuntimeError(log.decode(errors="replace")[-2900:])
    result=json.loads((target/"TAKEOFF-CURVES.PRIVATE.json").read_bytes())
    for k,v in result['outcomes'].items():
        print(k,{s:round(1000*v[s],2) for s in ('dip','hover','nearXZ','anyXZ','airY')},'timing',v['hoverAt'],v['dipAt'])


if __name__=="__main__":
    main(*(Path(a).resolve() for a in sys.argv[1:]))
