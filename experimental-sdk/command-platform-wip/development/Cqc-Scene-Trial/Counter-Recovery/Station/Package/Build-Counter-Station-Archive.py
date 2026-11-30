"""Repack and reopen the two CQC rehearsal banks in a verified private copy of scene.8."""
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
    if case.resolve().parent != trials or case.name != "sccounter32-20261119":
        raise ValueError("dedicated private copy path")
    if case.exists():raise FileExistsError(case)
    resources=check_runtime(case,True)
    parent=parent.resolve();package=package.resolve()
    old_hash="83bd95938b01e5cb693126ef632b60e8fe6ff28fc5ca3576c59aaaa5da5d47fd"
    old_fpk_hash="9d608b7fb3646a2077e461085bb2b45c76f1bbc78f76f729d3de3954bc020929"
    new_fpk_hash="5adde079ffd3bbeb164005612e0db2d2f396936ef53fbe1518f33579fda7d46f"
    assert parent == (trials / "sckick25-20261118" / "pack/00.dat").resolve()
    assert package.name=="s.fpk"
    package_receipt=package.parent.parent/"LOCAL-PHASE-BANK.PRIVATE.json"
    state=parent.stat()
    assert state.st_size==769694720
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
        return (tree.tag,dict(tree.attrib),list(lines.items()))
    assert digest(parent)==old_hash and digest(package)==new_fpk_hash and package.stat().st_size==22043232
    parent_proof=parent.parent.parent/"ARCHIVE-BUILD.PRIVATE.json"
    assert digest(parent_proof)=="2deecf4fc88651b7e8a426967af57e41b63d3967b7e4fae31e1621a5de83d5c2"
    previous=json.loads(parent_proof.read_bytes())
    assert previous["candidateSHA256"]==old_hash and previous["inputFpkSha256"]==old_fpk_hash
    assert previous["membersReopened"]==1989 and previous["manifestFlagsPreserved"] and previous["allOtherMemberBytesExact"]
    package_receipt_sha=digest(package_receipt)
    assert package_receipt_sha=="22f98ddd51dec7e7c5a18e1fa2986ddf985f3100b9e610916f77aee96c2e4067"
    bank=json.loads(package_receipt.read_bytes())
    assert bank["status"]=="VERIFIED_PRIVATE_ZERO_ENTRY_COUNTER_BANK"
    assert bank["fpkSha256"]==new_fpk_hash and Path(bank["fpkPath"]).resolve()==package
    assert (bank["priorEntries"],bank["finalEntries"],len(bank["newMotions"]),bank["unrelatedFpkMembers"])==(1393,1403,10,9)
    assert bank["previousMembersAndSidecarsExact"] and bank["zeroSectionEntries"]==10
    chain=bank
    for expected_receipt,pin in [
        ("STATION-BANK.PRIVATE.json","c399ecb2e1df1a61b852a72ea5699d6970c94c9db7d2d60a4cf6714f8b170eed"),
        ("CONTACT-BANK.PRIVATE.json","098a39b9c971758dc243be47148d4a43c0b5f45b585bf5138d8a4febdd4a6e86"),
        ("COUNTER-BANK.PRIVATE.json","76ca4031ead815f3186e8f23ea33ae2b9bcb4f0da0df990b2f38e8fe34dd81ee")]:
        receipt_file=Path(chain["parent"]).parent.parent/expected_receipt
        assert digest(receipt_file)==pin
        earlier=json.loads(receipt_file.read_bytes())
        assert earlier["fpkSha256"]==chain["parentHash"] and earlier["finalEntries"]==chain["priorEntries"]
        assert earlier["previousMembersAndSidecarsExact"] and earlier["unrelatedFpkMembers"]==9
        chain=earlier
    assert chain["parentHash"]==old_fpk_hash and chain["priorEntries"]==1378
    assert digest(approaches)==approved_route_map_hash=="cf7fb71cacc733db20183f623cb2d8b53971b180f30037f1ef85b69d48b0cc5d"
    route=json.loads(approaches.read_bytes())
    assert (route["originalRoutes"],route["totalRoutes"])==(728,732) and route["allPriorRoutesExact"]
    assert digest(route_accept)==route_accept_sha=="f322b6f71e8743e50868abd161c6f71196f0b10a08f8487abde61037d57e305e"
    closed=json.loads(route_accept.read_bytes())
    assert closed["status"]=="PRIVATE_COUNTER_APPROACH_FPK_REOPENED" and closed["routeHash"]==route["newRouteHash"]
    assert closed["controlFpkExact"] and closed["typedPreviousRoutesUnchanged"] and closed["physicalInverseVerified"]
    route_package=Path(closed["packageFile"])
    old_route_hash=closed["oldPackHash"];new_route_hash=closed["packageHash"]
    assert old_route_hash==previous["newRouteFpkSha256"]=="1d1dee98fb9de8bca4bb8754e44267cc2114f0c3d492880aa46f8c66b7fdcf2b"
    assert digest(route_package)==new_route_hash=="b4214a4e8361b5f43b992ac2fe752d853f32fb72d12bc5f69df050ca7b1414cf"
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
            "newRouteFpkSha256":new_route_hash,"newMotionsCount":10,"totalMotionAdditionsSinceScene8":25,"archiveToolManifest":str(dependencies),"archiveToolManifestSha256":digest(dependencies)}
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
        record.update(status="PRIVATE_COUNTER_09_ARCHIVE_VERIFIED",candidate=str(dat),candidateSHA256=final_hash,bytes=dat.stat().st_size,
                      membersReopened=len(after),priorMembersPreserved=len(after)-2,onlyChanged=[logical,route_logical],manifestFlagsPreserved=True,
                      previousFpkSha256=old_fpk_hash,allOtherMemberBytesExact=True,allMemberOrdinalsExact=True,
                      precedingArchiveReceiptSha256=digest(parent_proof))
    except Exception as exc:
        record.update(status="HELD",errorType=type(exc).__name__,error=str(exc))
        raise
    finally:
        record.update(converters=calls,logicalHashReads=total,elapsedSeconds=round(time.monotonic()-started,2))
        (case/"ARCHIVE-BUILD.PRIVATE.json").write_text(json.dumps(record,indent=2)+"\n",encoding="utf8")
    print(record["status"],record["membersReopened"],record["candidateSHA256"],flush=True)
if __name__=="__main__":
    build(*(Path(v) for v in sys.argv[1:6]),sys.argv[6],Path(sys.argv[7]),sys.argv[8])
