"""One admitted encode/FK job. No installer, game, archive or renderer invocation."""
from pathlib import Path
from ctypes import wintypes
import ast
import ctypes
import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

CASE=Path(__file__).resolve().parent
MARKED=CASE.parent
N=MARKED.parent.parent
GIB=1024**3
START_FLOORS={"RAM":9*GIB,"C:/":10*GIB,"J:/":11*GIB,"E:/":10*GIB}
LIVE_FLOORS={"RAM":4*GIB,"C:/":10*GIB,"J:/":10*GIB,"E:/":10*GIB}
INPUT_CAP=16*1024**2
OUTPUT_CAP=32*1024**2
READ_BYTES=0

def read(path):
    global READ_BYTES
    data=path.read_bytes()
    READ_BYTES+=len(data)
    if READ_BYTES>INPUT_CAP:
        raise ValueError("Python logical fixture input cap")
    return data

def info(path):
    data=read(path)
    return {"path":str(path),"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}

def save(path,value):
    with path.open("x",encoding="utf-8") as stream:
        json.dump(value,stream,indent=2)

def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

class BasicLimit(ctypes.Structure):
    _fields_=[("processTime",ctypes.c_longlong),("jobTime",ctypes.c_longlong),("flags",wintypes.DWORD),
        ("minWorkingSet",ctypes.c_size_t),("maxWorkingSet",ctypes.c_size_t),("activeProcesses",wintypes.DWORD),
        ("affinity",ctypes.c_size_t),("priority",wintypes.DWORD),("scheduling",wintypes.DWORD)]

class IOCounters(ctypes.Structure):
    _fields_=[(name,ctypes.c_ulonglong) for name in ("readOps","writeOps","otherOps","readBytes","writeBytes","otherBytes")]

class ExtendedLimit(ctypes.Structure):
    _fields_=[("basic",BasicLimit),("io",IOCounters),("processMemory",ctypes.c_size_t),
        ("jobMemory",ctypes.c_size_t),("peakProcessMemory",ctypes.c_size_t),("peakJobMemory",ctypes.c_size_t)]

class OwnedJob:
    def __init__(self):
        self.k=ctypes.WinDLL("kernel32",use_last_error=True)
        self.k.CreateJobObjectW.argtypes=[ctypes.c_void_p,wintypes.LPCWSTR]
        self.k.CreateJobObjectW.restype=wintypes.HANDLE
        self.k.SetInformationJobObject.argtypes=[wintypes.HANDLE,ctypes.c_int,ctypes.c_void_p,wintypes.DWORD]
        self.k.AssignProcessToJobObject.argtypes=[wintypes.HANDLE,wintypes.HANDLE]
        self.k.CloseHandle.argtypes=[wintypes.HANDLE]
        self.handle=self.k.CreateJobObjectW(None,None)
        if not self.handle:
            raise OSError(ctypes.get_last_error(),"Create private worker job")
        limit=ExtendedLimit()
        limit.basic.flags=0x2000
        if not self.k.SetInformationJobObject(self.handle,9,ctypes.byref(limit),ctypes.sizeof(limit)):
            self.close()
            raise OSError(ctypes.get_last_error(),"Set private worker lifetime")
    def attach(self,process):
        if not self.k.AssignProcessToJobObject(self.handle,wintypes.HANDLE(int(process._handle))):
            process.kill()
            process.wait(timeout=5)
            raise OSError(ctypes.get_last_error(),"Assign own worker and descendants")
    def close(self):
        if self.handle:
            self.k.CloseHandle(self.handle)
            self.handle=None

def main():
    started=time.monotonic()
    deadline=started+175
    assert not (CASE/"JOB-RESULT.PRIVATE.json").exists()
    helper=N/"imb-forward-handoff-live-20261124/tools/scene23_storage.py"
    raw=read(helper)
    if hashlib.sha256(raw).hexdigest()!="5999391735b9218f6031c64ebb738d4280efd587178ac41b4638720142833995":
        raise ValueError("Resource helper identity changed")
    tree=ast.parse(raw.decode("utf-8-sig"))
    node=next(x for x in tree.body if isinstance(x,ast.ClassDef) and x.name=="MemoryStatus")
    context={"ctypes":ctypes,"wintypes":wintypes}
    exec(compile(ast.Module(body=[node],type_ignores=[]),str(helper),"exec"),context)
    MemoryStatus=context["MemoryStatus"]
    def resources(floors):
        values={}
        errors=[]
        try:
            memory=MemoryStatus()
            memory.length=ctypes.sizeof(memory)
            if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory)):
                raise OSError("GlobalMemoryStatusEx failed")
            values["RAM"]=int(memory.availablePhysical)
        except Exception as error:
            values["RAM"]=None
            errors.append(str(error))
        for drive in ("C:/","J:/","E:/"):
            try:values[drive]=shutil.disk_usage(drive).free
            except Exception as error:
                values[drive]=None
                errors.append(str(error))
        good=not errors and all(values[k] is not None and values[k]>=v for k,v in floors.items())
        return {"atUtc":utc(),"availableBytes":values,"minimumBytes":floors,"admitted":good,"errors":errors}
    # Exactly one real admission. A low/unknown reading leaves compile/FK unstarted.
    admission=resources(START_FLOORS)
    save(CASE/"ADMISSION.PRIVATE.json",admission)
    if not admission["admitted"]:
        result={"status":"RESOURCE_HOLD_UNSTARTED","admission":admission,"compiled":False,
            "solverStarted":False,"slotReturned":True,"retried":False,"sourceGameOrArchiveChanged":False}
        save(CASE/"JOB-RESULT.PRIVATE.json",result)
        print(json.dumps(result,indent=2))
        return
    pair_path=N/"imb-forward-handoff-live-20261124/tangent-bridge/recovery-pair/PAIR-MANIFEST.PRIVATE.json"
    pair_info=info(pair_path)
    assert pair_info["sha256"]=="de799cfc28ec54d8ecc8f03fe187b8752476a1510bbdd9c75948fbfaad4170f2"
    pair=json.loads(pair_path.read_bytes())
    controls=MARKED.parent/"approach-corrected-r5-20261124/CORRECTED-APPROACH-CONTROLS-R5.PRIVATE.json"
    controls_info=info(controls)
    assert controls_info["sha256"]=="09ec8d4e33ec41e5a63e9c19dc968d6067b2f7c67fcccfedfdeebfc584ec4903"
    baseline_folder=MARKED.parent/"approach-marked-r3-20261124/fk-check-r2/output"
    baseline_pins={
        "round1_A":"5a065147610b3c6af13b68e52d07ee4f20aeec4d68031eaf716b412c51141a99",
        "round1_B":"6aa14f44656f968901c00fd79708b641a453f9e8cda55a0d3ef154ddcf33003a",
        "round2_A":"e4e4e063c8cf6530cf08ed79568dd1f0cf492de6b2a8e0166d7ad15c8db5c58c",
        "round2_B":"d5176f8a60b9f6861b5657c3332ce2657f9ecc177c453bd5bf16ae48f9c3101e"}
    baseline_bodies={}
    for name,pin in baseline_pins.items():
        record=info(baseline_folder/(name+".gani.body"))
        assert record["sha256"]==pin
        baseline_bodies[name]=record
    r1=MARKED.parent/"resume-20261124"
    inputs=json.loads(read(r1/"BRIDGE-INPUTS.PRIVATE.json"))["inputs"]
    bodies={}
    original_records=[]
    for role,rows in pair["roles"].items():
        for phase,suffix in (("original_action","_action"),("recovery_b","_end")):
            row=next(x for x in rows if x["phase"]==phase)
            path=Path(row["existingPrivateBody"]) if "existingPrivateBody" in row else pair_path.parent/row["file"]
            record=info(path)
            assert record["sha256"]==row["sha256"]
            original_records.append(record)
            bodies[role+suffix]=record
    solver=CASE/"solver"
    output=CASE/"output"
    temp=CASE/"tmp"
    for path in (solver,output,temp):
        path.mkdir()
    sources=[]
    for source in (r1/"solver-r1").glob("*.cs"):
        data=read(source)
        target=solver/source.name
        with target.open("xb") as stream:
            stream.write(data)
        sources.append({"path":str(source),"sha256":hashlib.sha256(data).hexdigest()})
    with (solver/"Check-Marked-Approaches.cs").open("xb") as stream:
        stream.write(read(CASE/"Check-Marked-Approaches.cs"))
    project=read(r1/"solver-r1/GunRecovery.csproj").decode("utf-8-sig").replace("GunRecoveryCli","ApproachCheckCli")
    with (solver/"ApproachCheck.csproj").open("x",encoding="utf-8") as stream:
        stream.write(project)
    with (solver/"NuGet.Config").open("xb") as stream:
        stream.write(read(r1/"solver-r1/NuGet.Config"))
    config={"output":str(output),"inputs":inputs,"controls":controls_info,"pairManifest":pair_info,"bodies":bodies,"baselineBodies":baseline_bodies}
    save(CASE/"INPUTS.PRIVATE.json",config)
    config_info=info(CASE/"INPUTS.PRIVATE.json")
    save(CASE/"COPIED-SOURCES.PRIVATE.json",sources)
    env=dict(os.environ,TEMP=str(temp),TMP=str(temp),DOTNET_CLI_HOME=str(CASE/"dotnet-home"),
        DOTNET_CLI_TELEMETRY_OPTOUT="1",DOTNET_PROCESSOR_COUNT="1",DOTNET_GENERATE_ASPNET_CERTIFICATE="false",
        DOTNET_ADD_GLOBAL_TOOLS_TO_PATH="false",DOTNET_SKIP_FIRST_TIME_EXPERIENCE="1",
        OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1")
    live=[]
    commands=[
        (["dotnet","build","ApproachCheck.csproj","-c","Release","--configfile","NuGet.Config",
          "--disable-build-servers","--nologo","-v","quiet","-p:UseSharedCompilation=false","-m:1"],solver,120,"BUILD"),
        (["dotnet",str(solver/"bin/Release/net10.0/ApproachCheck.dll"),str(CASE/"INPUTS.PRIVATE.json"),config_info["sha256"]],CASE,90,"FK")]
    status="COMPLETED_CHECK"
    executed=[]
    for argv,cwd,cap,label in commands:
        if time.monotonic()+2>=deadline:
            status="OVERALL_BOUND_NO_NEXT_CHILD"
            break
        job=OwnedJob()
        phase_start=time.monotonic()
        stop=min(deadline,phase_start+cap)
        reason=None
        with (CASE/(label+".stdout.txt")).open("xb") as stdout,(CASE/(label+".stderr.txt")).open("xb") as stderr:
            process=subprocess.Popen(argv,cwd=cwd,env=env,stdout=stdout,stderr=stderr)
            try:
                job.attach(process)
                while process.poll() is None:
                    if time.monotonic()>=stop:
                        reason="BOUND_EXPIRED"
                        job.close()
                        break
                    sample=resources(LIVE_FLOORS)
                    live.append(sample)
                    if not sample["admitted"]:
                        reason="RESOURCE_HOLD_LIVE"
                        job.close()
                        break
                    if sum(p.stat().st_size for p in output.iterdir() if p.is_file())>OUTPUT_CAP:
                        reason="OUTPUT_CAP"
                        job.close()
                        break
                    time.sleep(min(2,max(.01,stop-time.monotonic())))
                process.wait(timeout=5)
            finally:
                job.close()
        item={"phase":label,"argv":argv,"exitCode":process.returncode,"reason":reason,
            "seconds":time.monotonic()-phase_start,"stdout":str(CASE/(label+".stdout.txt")),
            "stderr":str(CASE/(label+".stderr.txt"))}
        executed.append(item)
        save(CASE/(label+"-COMMAND.PRIVATE.json"),item)
        if reason or process.returncode:
            status=reason or label+"_FAILED"
            break
    after=[]
    for record in original_records:
        current=info(Path(record["path"]))
        assert current==record
        after.append(current)
    check_path=output/"MARKED-APPROACH-FK.PRIVATE.json"
    check=json.loads(read(check_path)) if check_path.exists() else None
    child_bound=check["logicalInputBytes"] if check else controls_info["bytes"]+sum(x["bytes"] for x in bodies.values())+400000
    assert READ_BYTES+child_bound<=INPUT_CAP
    save(CASE/"LIVE-RESOURCES.PRIVATE.json",live)
    result={"status":status,"startedUtc":admission["atUtc"],"endedUtc":utc(),
        "seconds":time.monotonic()-started,"overallBoundSeconds":180,"oneCPU":True,"commands":executed,
        "pythonLogicalInputBytes":READ_BYTES,"childLogicalInputBytesOrBound":child_bound,
        "totalLogicalInputsOrBound":READ_BYTES+child_bound,"logicalInputCapBytes":INPUT_CAP,
        "outputBytes":sum(p.stat().st_size for p in output.iterdir() if p.is_file()),
        "outputCapBytes":OUTPUT_CAP,"actualReadback":info(check_path) if check_path.exists() else None,
        "originalInputBodiesAfter":after,"noRuntimeArchiveGameOrRenderAction":True,"slotReturned":True,
        "qualification":"Actual check results require review. Process completion is not physical/native acceptance."}
    save(CASE/"JOB-RESULT.PRIVATE.json",result)
    print(json.dumps(result,indent=2))
if __name__=="__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:main()
    except Exception:
        import traceback
        traceback.print_exc()
        if not (CASE/"JOB-RESULT.PRIVATE.json").exists():
            save(CASE/"JOB-RESULT.PRIVATE.json",{"status":"FAILED_PRESERVED","slotReturned":True,
                "seeStderr":True,"noAutomaticRetry":True,"nativeGame":False})
        raise SystemExit(1)
