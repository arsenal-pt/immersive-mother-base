"""Build a small private fixture and compare two 24-frame transitions on the original DD rig."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import subprocess
import time
from xml.etree import ElementTree as ET


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_pin(path, known):
    data = path.read_bytes()
    if sha(data) != known:
        raise ValueError(f"Source changed: {path}")
    return data


def save_new(path, data):
    with path.open("xb") as stream:
        stream.write(data)


def run_fixture(source, case):
    code_dir = Path(__file__).resolve().parent
    closed = json.loads(read_pin(source/"CLOSED-FORWARD-RECOVERY.PRIVATE.json",
                                 "218a1ad4fa6ae06bba78974e984957d8e2764d783b50b819feea2e762ec10c09"))
    original = json.loads((source/"BRIDGE-INPUTS.PRIVATE.json").read_bytes())
    pins = {Path(row["path"]).resolve():row["sha256"] for row in closed["originalInputsAfter"]}
    assets = {Path(row["path"]).name:row for row in closed["newPrivateBodies"]}
    shared = {key:original["inputs"][key] for key in ("soldierCommon","ddRig","frig","ddHelpers","weights")}
    roles = {}
    for role in ("gun_soldier","gun_player"):
        clip = next(x for x in original["clips"] if x["id"] == role)
        roles[role] = {"source":clip,"previousBridge":assets[role+".authored_bridge.gani.body"],
                       "registeredRecovery":assets[role+".recovery_a.gani.body"]}
    for row in [*shared.values(), *(r["source"] for r in roles.values())]:
        path = Path(row["path"]).resolve()
        if pins.get(path) != row["sha256"]:
            raise ValueError(f"Input is outside the verified recovery set: {path}")
    cfg = (json.dumps(dict(shared=shared,roles=roles),indent=2)+"\n").encode()
    case.mkdir()
    output = case/"result"
    output.mkdir()
    temp = case/"tmp"
    temp.mkdir()
    save_new(case/"input.json",cfg)

    project = ET.Element("Project", Sdk="Microsoft.NET.Sdk")
    props = ET.SubElement(project,"PropertyGroup")
    for key,value in dict(StartupObject="RecoveryBoundaryCli",OutputType="Exe",TargetFramework="net10.0",
                          ImplicitUsings="enable",Nullable="enable",AllowUnsafeBlocks="true",EnableDefaultCompileItems="false").items():
        ET.SubElement(props,key).text = value
    items = ET.SubElement(project,"ItemGroup")
    sources = {}
    old_solver = (source/"solver-r1").resolve()
    copied = json.loads((source/"COPIED-SOLVER-SOURCES.PRIVATE.json").read_bytes())
    for spec in copied:
        row = spec["copy"]
        path = Path(row["path"]).resolve()
        if path.parent != old_solver or path.suffix != ".cs" or spec["source"]["sha256"] != row["sha256"]:
            raise ValueError(f"Unexpected source path: {path}")
        read_pin(path,row["sha256"])
        sources[str(path)] = row["sha256"]
    generator = old_solver/"GunForwardRecovery.cs"
    generator_pin = next(row["sha256"] for row in closed["authored"] if Path(row["path"]).name == generator.name)
    read_pin(generator,generator_pin)
    sources[str(generator)] = generator_pin
    for name in ("RecoveryBoundary.cs","GunRecoveryBoundaryTrial.cs"):
        path = code_dir/name
        sources[str(path)] = sha(path.read_bytes())
    for path in sources:
        ET.SubElement(items,"Compile",Include=path)
    save_new(case/"Boundary.csproj",ET.tostring(project,encoding="utf-8"))
    save_new(case/"NuGet.Config",b"<configuration><packageSources><clear/></packageSources></configuration>")
    env = dict(os.environ,DOTNET_PROCESSOR_COUNT="1",OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",
               DOTNET_CLI_TELEMETRY_OPTOUT="1",DOTNET_NOLOGO="1",DOTNET_CLI_HOME=str(temp),
               TEMP=str(temp),TMP=str(temp))
    commands = [
        ("build",["dotnet","build","Boundary.csproj","-c","Release","--configfile","NuGet.Config",
                  "--disable-build-servers","--nologo","-v","quiet","-p:UseSharedCompilation=false","-m:1"],90),
        ("measure",["dotnet",str(case/"bin/Release/net10.0/Boundary.dll"),str(case/"input.json"),sha(cfg),str(output)],45)]
    records = []
    for name,args,timeout in commands:
        started = time.monotonic()
        result = subprocess.run(args,cwd=case,env=env,capture_output=True,timeout=timeout)
        save_new(case/(name+".stdout"),result.stdout)
        save_new(case/(name+".stderr"),result.stderr)
        records.append({"name":name,"exit":result.returncode,"seconds":round(time.monotonic()-started,3)})
        if result.returncode:
            print((result.stdout+result.stderr).decode(errors="replace")[-2500:])
            raise RuntimeError(f"{name} failed with exit {result.returncode}")
    receipt = output/"RECOVERY-BOUNDARY-READBACK.PRIVATE.json"
    data = json.loads(receipt.read_bytes())
    for record in data["records"]:
        print(record["role"],"travel mm",record["candidate"]["maxWeightedSoleTravelMm"],"vs",record["oldBridge"]["maxWeightedSoleTravelMm"])
        for which in ("atSource","atRecovery"):
            values = [q["speeds"][0][which]["maxTranslation"]["changeMmPerFrame"] for q in (record["oldBridge"],record["candidate"])]
            print(which, "worst positional speed change, mm per source frame",values)
    save_new(case/"fixture.json",(json.dumps(dict(sources=sources,inputSha256=sha(cfg),commands=records,
             readbackSha256=sha(receipt.read_bytes())),indent=2)+"\n").encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("closed_source",type=Path)
    parser.add_argument("new_case",type=Path)
    args = parser.parse_args()
    run_fixture(args.closed_source.resolve(),args.new_case.resolve())
