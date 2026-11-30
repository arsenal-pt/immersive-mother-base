"""Repack and reopen the two CQC rehearsal banks in a verified private copy of scene.7."""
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
# GzsTool retains this real archive entry as its hashed member name.
route_logical="3f5b15890f88e.fpk"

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

def build(case,parent,package,approaches,dependencies,approved_route_map_hash,route_accept,route_accept_sha):
    trials = Path("E:/MGSV Modding/Private-Trials").resolve()
    if case.resolve().parent != trials or case.name != "sckick25-20261118":
        raise ValueError("dedicated private copy path")
    if case.exists():raise FileExistsError(case)
    resources=check_runtime(case,True)
    parent=parent.resolve();package=package.resolve()
    old_hash="318b8010a55f25c3a1d9dfaf3a10c65f960a8858f9e5c6ba5796167d15677a28"
    old_fpk_hash="87fa5411344184a8c85a4b66c86dc1c18264b55a832d6793164746f4e3f6e561"
    new_fpk_hash="9d608b7fb3646a2077e461085bb2b45c76f1bbc78f76f729d3de3954bc020929"
    assert parent == (trials / "scdeck15-20261118" / "pack/00.dat").resolve()
    assert package.name=="s.fpk"
    package_receipt=package.parent.parent/"KICK-SCENE-MOTIONS.PRIVATE.json"
    state=parent.stat()
    assert state.st_size==769356800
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
    assert digest(parent)==old_hash and digest(package)==new_fpk_hash and package.stat().st_size==20678512
    package_receipt_sha=digest(package_receipt)
    assert package_receipt_sha=="e12f1b2a5e5c8ab580e0e892a0d751014e04a13defbad9cd46f18967a3f3210c"
    bank=json.loads(package_receipt.read_bytes())
    assert bank["status"]=="KICK_SCENE_MOTIONS_PLUS_ORIGINAL_THROW" and bank["parentSHA256"]==old_fpk_hash
    assert bank["fpkSha256"]==new_fpk_hash and Path(bank["fpkPath"]).resolve()==package
    assert (bank["priorEntries"],bank["finalEntries"],len(bank["newMotions"]),bank["unrelatedFpkMembers"])==(1368,1378,10,9)
    assert bank["allPreviousMotionsAndSidecarsExact"] is True
    assert digest(approaches)==approved_route_map_hash
    route=json.loads(approaches.read_bytes())
    assert set(route["drills"])=={"kick_cycle","punch_counter"}
    assert route["originalRouteCount"]==720 and route["routeCount"]==728 and route["originalRoutesExact"] is True
    assert digest(Path(route["decodedRouteFile"]))==route["decodedRouteSha256"]
    assert digest(route_accept)==route_accept_sha
    closed=json.loads(route_accept.read_bytes())
    assert closed["scope"]=="REOPENED_NAMED_TRAINING_ROUTES"
    assert closed["decodedRouteSha256"]==route["decodedRouteSha256"]
    assert closed["routeMapSha256"]==approved_route_map_hash
    route_package=Path(closed["packageFile"])
    old_route_hash=closed["oldPackageSha256"];new_route_hash=closed["packageSha256"]
    assert old_route_hash=="46dbebbd6606ed9cff2b38927bc78078905b1736ee3c2c3bf88c347ca1111052"
    assert digest(route_package)==new_route_hash and old_route_hash!=new_route_hash
    assert digest(dependencies)=="7e912c81c422e85cf7c3ebe1dd6e6854c2060bde00fcfbc4b54a614a70ef1d56"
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
            "initialResources":resources,"installed":False,"gameRun":False,"scope":"private offline repack of the verified preceding game archive",
            "inputBankReceipt":str(package_receipt),"inputBankReceiptSha256":package_receipt_sha,
            "routeBankAcceptance":str(route_accept),"routeBankAcceptanceSha256":route_accept_sha,
            "routeMap":str(approaches),"routeMapSha256":approved_route_map_hash,"inputRouteFpkSha256":old_route_hash,
            "newRouteFpkSha256":new_route_hash,"newMotionsCount":10,"archiveToolManifest":str(dependencies),"archiveToolManifestSha256":digest(dependencies)}
    try:
        dat=case/"pack/00.dat";shutil.copy2(parent,dat);assert digest(dat)==old_hash
        run(dat,"01-unpack")
        tree=dat.parent/"00_dat"
        before=inventory(tree);manifest=xml_entries(Path(str(dat)+".xml"),before)
        assert len(before)==1989 and logical in before and before[logical][1]==old_fpk_hash
        assert route_logical in before and before[route_logical][1]==old_route_hash
        shutil.copyfile(package,tree/logical);assert digest(tree/logical)==new_fpk_hash
        shutil.copyfile(route_package,tree/route_logical);assert digest(tree/route_logical)==new_route_hash
        run(Path(str(dat)+".xml"),"02-pack")
        assert dat.stat().st_size<state.st_size+64*MIB
        verify=case/"verify/00.dat";shutil.copy2(dat,verify)
        final_hash=digest(dat);assert digest(verify)==final_hash
        run(verify,"03-reopen-final")
        after=inventory(verify.parent/"00_dat");expected=dict(before)
        expected[logical]=(package.stat().st_size,new_fpk_hash)
        expected[route_logical]=(route_package.stat().st_size,new_route_hash)
        assert after==expected,"unrelated archive member changed"
        assert xml_entries(Path(str(verify)+".xml"),after)==manifest,"archive flags or file assignment changed"
        end=parent.stat();assert (end.st_ino,end.st_size,end.st_mtime_ns)==(state.st_ino,state.st_size,state.st_mtime_ns)
        assert digest(parent)==old_hash
        record.update(status="PRIVATE_MOTION_AND_ROUTE_ARCHIVE_VERIFIED",candidate=str(dat),candidateSHA256=final_hash,bytes=dat.stat().st_size,
                      membersReopened=len(after),priorMembersPreserved=len(after)-2,onlyChanged=[logical,route_logical],manifestFlagsPreserved=True,
                      previousFpkSha256=old_fpk_hash,allOtherMemberBytesExact=True)
    except Exception as exc:
        record.update(status="HELD",errorType=type(exc).__name__,error=str(exc))
        raise
    finally:
        record.update(converters=calls,logicalHashReads=total,elapsedSeconds=round(time.monotonic()-started,2))
        (case/"ARCHIVE-BUILD.PRIVATE.json").write_text(json.dumps(record,indent=2)+"\n",encoding="utf8")
    print(record["status"],record["membersReopened"],record["candidateSHA256"],flush=True)
if __name__=="__main__":
    build(*(Path(v) for v in sys.argv[1:6]),sys.argv[6],Path(sys.argv[7]),sys.argv[8])
