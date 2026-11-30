"""Check a private foot-contact candidate across all six forward soldier actions."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


def main(work,parser,source,pair,target):
    projects=work/"role-steps/solver"
    build=target/"solver"
    build.mkdir()
    manifest=json.loads((parser/"UPSTREAM-SOURCES.json").read_bytes())
    if manifest["ref"]!="e889474b7aa80a2dacc08e2cca6a997baad2f013" or len(manifest["files"])!=12:
        raise ValueError("Wrong Fox animation parser")
    for r in manifest["files"]:
        data=(projects/r["name"]).read_bytes()
        if hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()!=r["sha"]:
            raise ValueError(r["name"])
        (build/r["name"]).write_bytes(data)
    for n in ("CounterTransfer.cs","CounterRecovery.cs","CounterRiseActions.cs","FindMountedRecovery.cs","CounterRoleSteps.cs"):
        shutil.copyfile(projects/n,build/n)
    shutil.copyfile(target/"ForwardCounterContact.cs",build/"ForwardCounterContact.cs")
    text=(projects/"CounterSteps.csproj").read_text()
    if text.count("<StartupObject>RoleSwapCli</StartupObject>")!=1:raise ValueError("Unexpected solver project")
    (build/"ForwardContact.csproj").write_text(text.replace("<StartupObject>RoleSwapCli</StartupObject>","<StartupObject>ForwardContactCli</StartupObject>"))
    shutil.copyfile(projects/"NuGet.Config",build/"NuGet.Config")
    tmp=target/"tmp";tmp.mkdir()
    env=dict(os.environ,TEMP=str(tmp),TMP=str(tmp),DOTNET_CLI_HOME=str(target/"dotnet-home"),DOTNET_NOLOGO="1",
             DOTNET_CLI_TELEMETRY_OPTOUT="1",DOTNET_SKIP_FIRST_TIME_EXPERIENCE="1",DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1",
             MSBUILDDISABLENODEREUSE="1",DOTNET_PROCESSOR_COUNT="2")
    bank=json.loads((pair/"soldier2-binding/SOLDIER2-BINDING-COMPARISON.PRIVATE.json").read_bytes())["mount"]["copy"]
    for key,cwd,cmd in [("build",build,["dotnet","build","ForwardContact.csproj","-c","Release","--configfile","NuGet.Config","--disable-build-servers","--nologo","-v","quiet","-p:UseSharedCompilation=false","-m:1"]),
                       ("fit",target,["dotnet",build/"bin/Release/net10.0/ForwardContact.dll",work,source,pair,bank,target.parent/"SOLE-WEIGHTS.PRIVATE.json",target.parent])]:
        proc=subprocess.run(list(map(str,cmd)),cwd=cwd,env=env,capture_output=True,timeout=240)
        log=proc.stdout+proc.stderr
        (target/(key+".log")).write_bytes(log)
        if proc.returncode:raise RuntimeError(log.decode(errors="replace")[-3200:])
    data=json.loads((target/"FORWARD-CONTACT-READBACK.PRIVATE.json").read_bytes())
    for name,r in data["outputs"].items():
        print(name,r["addedForwardSamples"],"original floor mm",[round(i*1000,2) for i in r["floorBefore"]],"fitted floor mm",[round(i*1000,2) for i in r["floorAfter"]],
              "change to low vertex XZ mm",[round(i*1000,2) for i in r["maxLateral"]],"hover mm",round(1000*r["maxHover"],2))
    print("upper body",data["maxUpper"]);print("joins",[(k,1000*v["MaxMetres"]) for k,v in data["joins"].items()])


if __name__=="__main__":
    main(*(Path(a).resolve() for a in sys.argv[1:]))
