"""Decode the two selected MGSV role tracks directly into private preview frames."""
from pathlib import Path
from xml.etree import ElementTree as ET
import ctypes
import hashlib
import json
import os
import runpy
import shutil
import subprocess
import sys
import time


def sha(data):
    return hashlib.sha256(data).hexdigest()


def put(path,data):
    with path.open("xb") as out:out.write(data)


def decode_budget(work):
    adapter = Path(__file__).resolve().parent.parent / "tools/scene23_storage.py"
    if sha(adapter.read_bytes()) != "5999391735b9218f6031c64ebb738d4280efd587178ac41b4638720142833995":
        raise ValueError("Unexpected memory status implementation")
    memory_type = runpy.run_path(str(adapter))["MemoryStatus"]

    def available(start=False):
        data = memory_type()
        data.length = ctypes.sizeof(data)
        ok = bool(ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(data)))
        volumes = {drive: shutil.disk_usage(drive + ":/").free for drive in ("C", "E", "J")}
        required = 9 if start else 4
        passed = ok and data.availablePhysical >= required * 1024**3
        passed = passed and all(free >= (11 if start and drive == "J" else 10) * 1024**3 for drive, free in volumes.items())
        return {"admitted": passed, "availableMemory": data.availablePhysical if ok else None, "freeBytes": volumes}

    admission = available(start=True)
    put(work/"DECODE-ADMISSION.PRIVATE.json", (json.dumps(admission, indent=2)+"\n").encode())
    if not admission["admitted"]:
        raise RuntimeError("Insufficient resources for the private decode")
    return available


def main(fixture, packet, work):
    manifest=packet/"PAIR-MANIFEST.PRIVATE.json"
    data=manifest.read_bytes()
    assert sha(data)=="de799cfc28ec54d8ecc8f03fe187b8752476a1510bbdd9c75948fbfaad4170f2"
    pair=json.loads(data)
    original_cfg=(fixture/"input.json").read_bytes()
    proof=json.loads((fixture/"fixture.json").read_bytes())
    assert sha(original_cfg)==proof["inputSha256"]
    inputs={"shared":json.loads(original_cfg)["shared"],"roles":{}}
    for role,phases in pair["roles"].items():
        entries=[]
        for phase in phases:
            path=Path(phase["existingPrivateBody"]) if "existingPrivateBody" in phase else packet/phase["file"]
            entries.append({"path":str(path),"sha256":phase["sha256"],"intervals":phase["intervals"]})
        inputs["roles"][role]=entries
    work.mkdir()
    resources = decode_budget(work)
    staging=work/"bridge-r1";staging.mkdir()
    tmp=work/"tmp"; tmp.mkdir()
    cfg=(json.dumps(inputs,indent=2)+"\n").encode()
    put(work/"input.json",cfg)
    project=ET.parse(fixture/"Boundary.csproj")
    props=project.getroot().find("PropertyGroup")
    props.find("StartupObject").text="DecodePairedPreviewCli"
    items=project.getroot().find("ItemGroup")
    for entry in list(items):
        source=Path(entry.get("Include"))
        assert sha(source.read_bytes())==proof["sources"][str(source)]
        if source.name in ("GunRecoveryBoundaryTrial.cs","RecoveryBoundary.cs"):
            items.remove(entry)
    export=Path(__file__).resolve().parent/"DecodePairedPreview.cs"
    ET.SubElement(items,"Compile",Include=str(export))
    put(work/"Decode.csproj",ET.tostring(project.getroot(),encoding="utf-8"))
    put(work/"NuGet.Config",(fixture/"NuGet.Config").read_bytes())
    env=dict(os.environ,DOTNET_PROCESSOR_COUNT="1",OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",
             DOTNET_CLI_TELEMETRY_OPTOUT="1",DOTNET_NOLOGO="1",DOTNET_CLI_HOME=str(tmp),TEMP=str(tmp),TMP=str(tmp))
    for name,args,limit in [
        ("build",["dotnet","build","Decode.csproj","-c","Release","--configfile","NuGet.Config","--disable-build-servers","--nologo","-v","quiet","-p:UseSharedCompilation=false","-m:1"],90),
        ("decode",["dotnet",str(work/"bin/Release/net10.0/Decode.dll"),str(work/"input.json"),sha(cfg),str(staging)],60)
    ]:
        deadline = time.monotonic() + limit
        stdout_path, stderr_path = work/(name+".stdout"), work/(name+".stderr")
        with stdout_path.open("xb") as stdout, stderr_path.open("xb") as stderr:
            with subprocess.Popen(args, cwd=work, env=env, stdout=stdout, stderr=stderr) as proc:
                while proc.poll() is None:
                    try:
                        proc.wait(timeout=1)
                    except subprocess.TimeoutExpired:
                        if time.monotonic() >= deadline or not resources()["admitted"]:
                            proc.kill()
                            proc.wait()
                            raise RuntimeError(name + " stopped at its time or resource limit")
        if proc.returncode:
            print((stdout_path.read_bytes()+stderr_path.read_bytes()).decode(errors="replace")[-2600:])
            raise RuntimeError(name)
    read=json.loads((staging/"DECODED-PAIR-FRAMES.PRIVATE.json").read_bytes())
    for row in read["roles"]:
        f=Path(row["file"]["path"])
        assert f.stat().st_size==593*96*7*4 and sha(f.read_bytes())==row["file"]["sha256"]
        print(row["role"],row["frames"],row["joins"]["MaxMetres"],row["joins"]["MaxDegrees"],row["file"]["sha256"])


if __name__=="__main__":
    main(*(Path(v).resolve() for v in sys.argv[1:]))
