"""Decode every frame of the CQC exchange on the same stock rig, including the role-change holds."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main(oracle, opening, reply, holds, output):
    source = Path(__file__).resolve().parent
    output.mkdir()
    upstream = json.loads((oracle/"UPSTREAM-SOURCES.json").read_bytes())
    assert upstream["ref"] == "e889474b7aa80a2dacc08e2cca6a997baad2f013" and len(upstream["files"]) == 12
    for row in upstream["files"]:
        data = (oracle / row["name"]).read_bytes()
        assert hashlib.sha1(b"blob "+str(len(data)).encode()+bytes(1)+data).hexdigest() == row["sha"]
        (output/row["name"]).write_bytes(data)
    for name in ("PairCheck.csproj","NuGet.Config","StationReturnChecks.cs","UPSTREAM-SOURCES.json"):
        shutil.copyfile(oracle/name,output/name)
    src = (oracle/"PairCheck.cs").read_text(encoding="utf8")
    old = "return CheckReturn(args,ctl,segTypes,checkedBones,"
    assert src.count(old) == 1
    (output/"PairCheck.cs").write_text(src.replace(old,"return ExportPhases(args,checkedBones,"),encoding="utf8")
    shutil.copyfile(source/"LoopPhases.cs",output/"LoopPhases.cs")
    entries = []
    for folder, name, frames, pin in [
        (opening,"punch",61,"97160e8106e2fbc9a71e35111f9d38d2111a003552685c1a2ffdf1fb958340cd"),
        (opening,"recoil",61,"f54c1f100dd99cab802e5f9fef5682c26fd9c76680ff20ad27091a5ce4abe701"),
        (reply,"stagger",147,"1995dee0a25451d27d3e82e1a23a36e2883ae521ea1bcdc80e78caf404f67e76"),
        (reply,"counter",147,"aa76c1db5e591f0e402f5b5c0a37ee4429088915cb415689b4011cb0f710b836"),
        (oracle,"return_stagger",96,None),(oracle,"return_counter",96,None),
        (holds,"hold_punch",6,"92744c610850151fa09912bf9f94884121f431d4f1c131529d0811ec583150f7"),
        (holds,"hold_recoil",6,"7422da1bfe9308d5e1e181fa59de8c7fbf14131a6e034d800f74db69ee8e77a8")]:
        path=folder/("010040-"+name+".gani.body")
        if pin is None:
            pin=json.loads((oracle/"RETURN-READBACK.PRIVATE.json").read_bytes())["roles"][name]["sha256"]
        assert sha(path)==pin
        entries.append(dict(name=name,frames=frames,sha256=pin,path=path.as_posix()))
    recipe=output/"ROLES.PRIVATE.json"
    recipe.write_text(json.dumps(entries,indent=2),encoding="utf8")
    temp=output/"temp"
    temp.mkdir()
    env=dict(os.environ,TEMP=str(temp),TMP=str(temp),DOTNET_CLI_HOME=str(output/"dotnet-home"),
             DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1",DOTNET_CLI_TELEMETRY_OPTOUT="1",DOTNET_NOLOGO="1",
             DOTNET_SKIP_FIRST_TIME_EXPERIENCE="1",MSBUILDDISABLENODEREUSE="1",DOTNET_PROCESSOR_COUNT="2")
    ctl=oracle.parent/"RETURN-CONTROLS-R3.PRIVATE.json"
    for stage, args in [("compile",["dotnet","build","PairCheck.csproj","-c","Release","--configfile","NuGet.Config","--disable-build-servers","--nologo","-v","quiet","-p:UseSharedCompilation=false","-m:1"]),
                       ("solve",["dotnet","bin/Release/net10.0/PairCheck.dll",str(ctl),str(recipe),str(output/"DECODED-PHASES.PRIVATE.json")])]:
        r=subprocess.run(args,env=env,cwd=output,capture_output=True,timeout=150)
        (output/(stage+".log")).write_bytes(r.stdout+r.stderr)
        if r.returncode:
            raise RuntimeError((r.stdout+r.stderr).decode(errors="replace")[-2500:])
    print("Eight role motions freshly decoded", (output/"DECODED-PHASES.PRIVATE.json").stat().st_size)

if __name__=="__main__":
    main(*(Path(x).resolve() for x in sys.argv[1:]))
