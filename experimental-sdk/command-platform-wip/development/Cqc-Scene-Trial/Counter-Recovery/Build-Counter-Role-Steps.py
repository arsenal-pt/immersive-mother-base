"""Compile the scoped readback, author the steps, and re-open both exported Soldier2 actions."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


def main(work, parser, source, pair, returns, out):
    project=out/"solver"
    project.mkdir()
    manifest=json.loads((parser/"UPSTREAM-SOURCES.json").read_bytes())
    if manifest["ref"]!="e889474b7aa80a2dacc08e2cca6a997baad2f013" or len(manifest["files"])!=12:
        raise ValueError("Unexpected existing animation reader")
    for row in manifest["files"]:
        raw=(parser/row["name"]).read_bytes()
        blob=b"blob "+str(len(raw)).encode()+b"\0"+raw
        if hashlib.sha1(blob).hexdigest()!=row["sha"]:raise ValueError(row["name"])
        (project/row["name"]).write_bytes(raw)
    for name in ("CounterTransfer.cs","CounterRecovery.cs","FindMountedRecovery.cs","CounterRiseActions.cs"):
        shutil.copyfile(work/name,project/name)
    shutil.copyfile(out/"CounterRoleSteps.cs",project/"CounterRoleSteps.cs")
    old=work/"authored-rise/solver"
    csproj=(old/"CounterTransfer.csproj").read_text().replace("<OutputType>","<StartupObject>RoleSwapCli</StartupObject><OutputType>")
    (project/"CounterSteps.csproj").write_text(csproj)
    shutil.copyfile(old/"NuGet.Config",project/"NuGet.Config")
    temp=out/"tmp";temp.mkdir()
    env=dict(os.environ,TEMP=str(temp),TMP=str(temp),DOTNET_CLI_HOME=str(out/"dotnet-home"),
             DOTNET_NOLOGO="1",DOTNET_CLI_TELEMETRY_OPTOUT="1",DOTNET_SKIP_FIRST_TIME_EXPERIENCE="1",
             DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1",MSBUILDDISABLENODEREUSE="1",DOTNET_PROCESSOR_COUNT="2",
             OPENBLAS_NUM_THREADS="2",OMP_NUM_THREADS="2",MKL_NUM_THREADS="2",PYTHONDONTWRITEBYTECODE="1")
    def run(name,cwd,argv):
        result=subprocess.run(list(map(str,argv)),cwd=cwd,env=env,capture_output=True,timeout=210)
        log=result.stdout+result.stderr
        (out/(name+".log")).write_bytes(log)
        if result.returncode:raise RuntimeError(log.decode(errors="replace")[-2800:])
    run("build",project,["dotnet","build","CounterSteps.csproj","-c","Release","--configfile","NuGet.Config","--disable-build-servers","--nologo","-v","quiet","-p:UseSharedCompilation=false","-m:1"])
    bank=Path(json.loads((pair/"soldier2-binding/SOLDIER2-BINDING-COMPARISON.PRIVATE.json").read_bytes())["mount"]["copy"])
    exe=project/"bin/Release/net10.0/CounterSteps.dll"
    run("anchor",out,["dotnet",exe,"anchor",work,source,pair,bank])
    run("author",out,[sys.executable,"-B",out/"Author-Counter-Role-Steps.py",work,returns,pair,out])
    run("bake",out,["dotnet",exe,"bake",work,source,pair,bank])
    print((out/"author.log").read_text(encoding="utf8"))
    print((out/"STEP-BODIES.PRIVATE.json").read_text(encoding="utf8")[:1700])


if __name__=="__main__":
    main(*(Path(x).resolve() for x in sys.argv[1:]))
