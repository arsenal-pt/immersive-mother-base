"""Stage the verified five-, seven-, nine- or eleven-body soldier package in its own private game archive."""
from pathlib import Path
import ctypes
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

GIB=1024**3
MIB=1024**2
MAX_CASE=6*GIB
MAX_CONTENT=2*GIB
READ_LIMIT=12*GIB
logical="Assets/tpp/pack/soldier/common/Soldier2Common.fpk"

class Memory(ctypes.Structure):
    _fields_=[("length",ctypes.c_uint32),("load",ctypes.c_uint32)]+[(k,ctypes.c_uint64) for k in ("total","available","pageTotal","pageAvailable","virtTotal","virtAvailable","ext")]

def check_runtime(case, initial=False):
    m=Memory();m.length=ctypes.sizeof(m)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):raise OSError("available memory unknown")
    if m.available < (9 if initial else 4)*GIB:raise RuntimeError("private copy memory reserve")
    size=sum(f.stat().st_size for f in case.rglob("*") if f.is_file()) if case.exists() else 0
    if size>MAX_CASE:raise RuntimeError("private case size cap")
    if shutil.disk_usage("C:/").free<10*GIB or shutil.disk_usage(case.parent).free<10*GIB+(MAX_CASE-size):raise RuntimeError("private copy disk reserve")
    return {"availableMemory":m.available,"outputFree":shutil.disk_usage(case.parent).free}

def build(case,parent,package,dependencies):
    trials = Path("E:/MGSV Modding/Private-Trials").resolve()
    profiles = {
        "scscene5-20261118": ("sccqcface1-20261118",
            "0c7a64e13ad2709bb7f9e5aaae6e60cc362298ce3d0893acf087bd75d66fae75",
            "18759e731a962d3c6a3fc07c5afafca25a7970a7d4153a5e5bcfa108ffcad76a",
            "50e625f6d8a004f12b6df9ca487143c583a4147b758573a9ffcf9beb613b8df1", "FIVE"),
        "scscene11-20261118": ("scscene9-20261118",
            "d84827f02de8745c7e9633a4a58ca230b31d77504560fb18796ab2ec8c318f06",
            "beb10cc59f9fcdbf9ff1291a30da9604eb86c81a00c0ddabbedff79f42dc6601",
            "4f7c261bf3dbb2ed880a136cb15209af9784b197a66b1e6ca9ff4a2b0860422c", "ELEVEN"),
        "scscene9-20261118": ("scscene7-20261118",
            "3e64dab34e8d9b1cf69e40922adffe561b874c57f48cad7bb0f4958d305d0203",
            "4193d78f684052035e85da6ee5f08f4b67888e746860ae80d933dbe849263485",
            "beb10cc59f9fcdbf9ff1291a30da9604eb86c81a00c0ddabbedff79f42dc6601", "NINE"),
        "scscene7-20261118": ("scscene5-20261118",
            "549ea1e04dc9070d61796dd32a6e4c5496c57bc44a61014a08b67ee29d9ff970",
            "50e625f6d8a004f12b6df9ca487143c583a4147b758573a9ffcf9beb613b8df1",
            "4193d78f684052035e85da6ee5f08f4b67888e746860ae80d933dbe849263485", "SEVEN"),
    }
    if case.resolve().parent != trials or case.name not in profiles:
        raise ValueError("dedicated private copy path")
    if case.exists():raise FileExistsError(case)
    resources=check_runtime(case,True)
    parent=parent.resolve();package=package.resolve()
    parent_case, old_hash, old_fpk_hash, new_fpk_hash, profile = profiles[case.name]
    assert parent == (trials / parent_case / "pack/00.dat").resolve()
    assert package.name=="s.fpk"
    state=parent.stat()
    total=0;started=time.monotonic()
    def digest(p):
        nonlocal total
        h=hashlib.sha256()
        with p.open("rb") as stream:
            for blk in iter(lambda:stream.read(2*MIB),b""):
                total+=len(blk)
                if total>READ_LIMIT or time.monotonic()-started>900:raise RuntimeError("bounded input/deadline")
                h.update(blk)
        return h.hexdigest()
    def inventory(folder):
        files=[p for p in folder.rglob("*") if p.is_file()]
        if len(files)>10000 or sum(p.stat().st_size for p in files)>MAX_CONTENT:raise RuntimeError("unpacked archive cap")
        return {p.relative_to(folder).as_posix():(p.stat().st_size,digest(p)) for p in files}
    def xml_entries(p,inventory):
        tree=ET.parse(p).getroot()
        items=tree.find("Entries");assert items is not None
        lines={}
        for item in items:
            key=item.get("FilePath").replace(chr(92),"/").lstrip("/")
            assert key not in lines
            lines[key]=sorted((key,val) for key,val in item.attrib.items() if key!="FilePath")
        assert set(lines)==set(inventory)
        return (tree.tag,dict(tree.attrib),lines)
    assert digest(parent)==old_hash and digest(package)==new_fpk_hash
    inputs=json.loads(dependencies.read_bytes())["files"]
    assert len(inputs)>1 and all(digest(Path(f["path"]))==f["sha256"] for f in inputs)
    gzs=next(Path(row["path"]) for row in inputs if Path(row["path"]).name=="GzsTool.exe")
    assert digest(gzs)=="7c36a2b8bae42cea573dd38aa922c9215f1e19f90f08fa943afb6d49af87d809"
    case.mkdir();(case/"pack").mkdir();(case/"verify").mkdir();(case/"temp").mkdir()
    env=dict(os.environ,TEMP=str(case/"temp"),TMP=str(case/"temp"),DOTNET_PROCESSOR_COUNT="2")
    calls=[]
    def run(arg,tag):
        check_runtime(case)
        start=time.monotonic()
        with (case/(tag+".log")).open("xb") as log:
            p=subprocess.Popen([str(gzs),str(arg)],cwd=arg.parent,env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
            try:
                while p.poll() is None:
                    if time.monotonic()-start>300 or time.monotonic()-started>900:raise RuntimeError("converter deadline")
                    check_runtime(case)
                    try:p.wait(timeout=2)
                    except subprocess.TimeoutExpired:pass
            except BaseException:
                if p.poll() is None:p.terminate()
                p.wait(timeout=10);raise
        calls.append(dict(operation=tag,code=p.returncode,seconds=round(time.monotonic()-start,3)))
        if p.returncode:raise RuntimeError(tag+" converter status "+str(p.returncode))
    record={"inputArchive":str(parent),"inputSha256":old_hash,"inputFpk":str(package),"inputFpkSha256":new_fpk_hash,
            "initialResources":resources,"installed":False,"gameRun":False,"scope":"private offline repack of the verified preceding game archive"}
    try:
        dat=case/"pack/00.dat";shutil.copy2(parent,dat);assert digest(dat)==old_hash
        run(dat,"01-unpack")
        tree=dat.parent/"00_dat"
        before=inventory(tree);manifest=xml_entries(Path(str(dat)+".xml"),before)
        assert len(before)>=1647 and logical in before and before[logical][1]==old_fpk_hash
        shutil.copyfile(package,tree/logical);assert digest(tree/logical)==new_fpk_hash
        run(Path(str(dat)+".xml"),"02-pack")
        assert dat.stat().st_size<state.st_size+64*MIB
        verify=case/"verify/00.dat";shutil.copy2(dat,verify)
        final_hash=digest(dat);assert digest(verify)==final_hash
        run(verify,"03-reopen-final")
        after=inventory(verify.parent/"00_dat");expected=dict(before)
        expected[logical]=(package.stat().st_size,new_fpk_hash)
        assert after==expected,"unrelated archive member changed"
        assert xml_entries(Path(str(verify)+".xml"),after)==manifest,"archive flags or file assignment changed"
        end=parent.stat();assert (end.st_ino,end.st_size,end.st_mtime_ns)==(state.st_ino,state.st_size,state.st_mtime_ns)
        assert digest(parent)==old_hash
        record.update(status=f"PRIVATE_{profile}_MOTION_ARCHIVE_VERIFIED",candidate=str(dat),candidateSHA256=final_hash,bytes=dat.stat().st_size,
                      membersReopened=len(after),priorMembersPreserved=len(after)-1,onlyChanged=logical,manifestFlagsPreserved=True,
                      previousFpkSha256=old_fpk_hash,allOtherMemberBytesExact=True)
    except Exception as exc:
        record.update(status="HELD",errorType=type(exc).__name__,error=str(exc))
        raise
    finally:
        record.update(converters=calls,logicalHashReads=total,elapsedSeconds=round(time.monotonic()-started,2))
        (case/"ARCHIVE-BUILD.PRIVATE.json").write_text(json.dumps(record,indent=2)+"\n",encoding="utf8")
    print(record["status"],record["membersReopened"],record["candidateSHA256"],flush=True)
if __name__=="__main__":
    build(*(Path(v) for v in sys.argv[1:]))
