"""Repack the Command 1 walking routes into the verified rehearsal archive and reopen every entry."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import time

TRIALS = Path("J:/MGSV-Animation-Library/_workflow/motherbase-native-repair-20261109")
ROUTES = "3f5b15890f88e.fpk"
PARENT = "f3a822546905654975493cfd7840dc8b1ca59d04f7efd62cc853d85b94c65e7a"
OLD_ROUTES = "7c522e7aff653651301994d802fa4af46cd2f188d8df57db202dd3c516a748b3"
NEW_ROUTES = "9e23148d06c8804767b87a1dff7839630a61926cd8bc63aaa3ae2cfbbd1e5f7c"
INWARD_ROUTE_CHANGE = (
    "dee948fe5f10a9ed90b66a9de16824a4a1d70aa522639bb9028193817e1810f9",
    NEW_ROUTES,
    "29015e59623f4fafe568857c7c1d930fb29c0e908ae412e28d69afa36bbd7888",
)
GIB = 1024 ** 3


def require(condition, message):
    if not condition:
        raise ValueError(message)


def build(args):
    inward = getattr(args, "inward_kicks", False)
    if inward:
        parent_sha,old_routes,new_routes = INWARD_ROUTE_CHANGE
        previous_name,output_name = "sccqcapproach26-20261125","sckickapproach27-20261125"
        parent_receipt = "be0f4033bd09ca21836fdf5a1bf691890ec1e8c347df7422728b3111a4c03764"
    else:
        parent_sha,old_routes,new_routes = PARENT,OLD_ROUTES,NEW_ROUTES
        previous_name,output_name = "scforward24-20261124","sccqcapproach26-20261125"
        parent_receipt = "4230734c294a5ae89ef77e8451505fabdad5d92d2254c32c4f06b78af93e005c"
    out = args.output.resolve()
    require(out == (TRIALS/output_name).resolve() and not out.exists(), "Fresh private archive destination required")
    began = time.monotonic()
    hashed = 0

    def digest(path):
        nonlocal hashed
        value = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(2*1024**2), b""):
                hashed += len(chunk)
                require(hashed <= 12*GIB and time.monotonic()-began < 900, "Private archive hash-read or time limit")
                value.update(chunk)
        return value.hexdigest()

    def document(path, expected):
        require(digest(path) == expected, "Unexpected receipt " + str(path))
        return json.loads(path.read_bytes())

    def inventory(directory):
        files = [f for f in directory.rglob("*") if f.is_file()]
        require(len(files)==1989 and sum(f.stat().st_size for f in files)<2*GIB, "Archive member count or size")
        return {f.relative_to(directory).as_posix():(f.stat().st_size,digest(f)) for f in files}

    physical = args.project/"Cqc-Scene-Trial/Standing-Punch/Footwork/Build-Punch-Archive.py"
    limits = args.project/"Cqc-Scene-Trial/Build-Private-Scene-Archive.py"
    require(digest(physical)=="41b4c0d0ce4def7dfb19ac9a50b1fb73b3ffc595230bf868b912917cb9dc0764"
            and digest(limits)=="703d497e796b72c176cf134717b2e1202c9a80ed8154226574725c650ce6c0cd", "Archive reader and existing reserves")
    manifest_for = runpy.run_path(str(physical))["physical_manifest"]
    reserve = runpy.run_path(str(limits))["check_runtime"]
    previous = TRIALS/previous_name
    archive = document(previous/"ARCHIVE-BUILD.PRIVATE.json",parent_receipt)
    parent = Path(archive["candidate"]).resolve()
    require(parent==(previous/"pack/00.dat").resolve() and archive["sha256"]==parent_sha
            and archive["members"]==1989 and archive["allOrdinalsAndFlagsPreserved"],"Verified physical Command 1 parent archive")
    nav = json.loads(args.packet.read_bytes())
    require(nav["inverseExact"] and nav["untouchedRoutes"]==(744 if inward else 736) and len(nav["routes"])==12
            and (not inward or nav.get("changedEntrances")==4)
            and nav["floor"]["revision"]==23 and nav["parentFPKHash"]==old_routes
            and nav["packageSHA256"]==new_routes, "Verified registered walks and original standing events")
    route_file=Path(nav["package"])
    require(route_file.resolve()==(args.packet.parent/"verify/nlab_training.fpk").resolve(),"Reopened physical packet")
    replacements={ROUTES:dict(path=str(route_file),sha256=new_routes,bytes=nav["packageBytes"])}
    expected_old={ROUTES:old_routes}
    approved_tools = {
        "CityHash.dll":"def6c4506d461b65e4059b2936b2cbd5f852ba5d1d8a1a527f1c0e6dc7008c8f",
        "fpk_dictionary.txt":"b6e920d3cccd3a2e2b63c4f5c7262a902d9d8ca113e4ae99bc403678a9c9b00a",
        "GzsTool.Core.dll":"bd641918bbcd6d7efcee7f1dcbb8de2879355220ff04d10c5e05e2e31d8449b7",
        "GzsTool.exe":"7c36a2b8bae42cea573dd38aa922c9215f1e19f90f08fa943afb6d49af87d809",
        "qar_dictionary.txt":"b93a71d53560f76d17426d7f205d9f5ba393e00381bd07810c27acc9fa01c104",
        "Zlib.Portable.dll":"fe84781ba35ca9cc5ff5f73fd08d2a66c59e5257b4573f5fe59743f30bf78e42"
    }
    initial=reserve(out,True)
    state=parent.stat()
    require(state.st_size==archive['bytes']==771237888 and digest(parent)==parent_sha, "Private source archive bytes")
    for item in replacements.values():
        src=Path(item["path"])
        require(src.stat().st_size==item["bytes"] and digest(src)==item["sha256"],"Physical replacement FPK")
    out.mkdir()
    pack, verify, tools, temporary=(out/x for x in ("pack","verify","tools","temp"))
    for directory in (pack,verify,tools,temporary):
        directory.mkdir()
    calls=[]
    record={"parentArchive":str(parent),"parentSHA256":parent_sha,"replacements":replacements,
            "routeReceipt":digest(args.packet),"changedStandingEvents":0,
            "initialResources":initial,"nativeGameplay":False,"installed":False}

    def convert(target, label):
        reserve(out)
        require(not (out/"STOP").exists(),"Private archive stop")
        env=dict(os.environ,TEMP=str(temporary),TMP=str(temporary),DOTNET_PROCESSOR_COUNT="2")
        start=time.monotonic()
        with (out/(label+".log")).open("xb") as log:
            with subprocess.Popen([str(tools/"GzsTool.exe"),str(target)],cwd=target.parent,env=env,stdin=subprocess.DEVNULL,
                                  stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW) as child:
                try:
                    while child.poll() is None:
                        require(not (out/"STOP").exists() and time.monotonic()-began<900 and time.monotonic()-start<300,
                                "Private archive stop or converter deadline")
                        reserve(out)
                        try:
                            child.wait(timeout=2)
                        except subprocess.TimeoutExpired:
                            continue
                except BaseException:
                    if child.poll() is None:
                        child.terminate()
                    child.wait(timeout=10)
                    raise
                calls.append({"operation":label,"exitCode":child.returncode})
                require(child.returncode==0,"Archive converter failed during "+label)
    try:
        for name, expected_tool in approved_tools.items():
            src=previous/"tools"/name
            dst=tools/name
            require(src.is_file() and not dst.exists() and digest(src)==expected_tool,"Reviewed game archive tool "+name)
            shutil.copy2(src,dst)
            require(digest(dst)==expected_tool,"Local tool copy "+name)
        require(digest(tools/"GzsTool.exe")=="7c36a2b8bae42cea573dd38aa922c9215f1e19f90f08fa943afb6d49af87d809","GZS binary")
        dat=pack/"00.dat"
        shutil.copy2(parent,dat)
        require(digest(dat)==parent_sha,"Private original copy")
        convert(dat,"01-open-standing-parent")
        before=inventory(pack/"00_dat")
        order=manifest_for(dat,before)
        require(order[2][1610][0]==ROUTES and all(before[name][1]==value for name,value in expected_old.items()),
                "Original route package and physical ordinal")
        expected=dict(before)
        for name,item in replacements.items():
            dst=pack/"00_dat"/name
            shutil.copyfile(Path(item["path"]),dst)
            expected[name]=(item["bytes"],item["sha256"])
            require(digest(dst)==item["sha256"],"Staged archive member "+name)
        convert(Path(str(dat)+".xml"),"02-pack-registered-walk-ins")
        require(dat.stat().st_size<state.st_size+64*1024**2,"Private archive size limit")
        final_sha=digest(dat)
        require(final_sha!=parent_sha,"Distinct archive output")
        reopened=verify/"00.dat"
        shutil.copy2(dat,reopened)
        require(digest(reopened)==final_sha,"Independent verification copy")
        convert(reopened,"03-reopen-registered-walk-ins")
        after=inventory(verify/"00_dat")
        require(after==expected and manifest_for(reopened,after)==order,"Archive contents, physical order or flags changed")
        end=parent.stat()
        require((state.st_ino,state.st_mtime_ns,state.st_size)==(end.st_ino,end.st_mtime_ns,end.st_size) and digest(parent)==parent_sha,
                "Original archive changed during packaging")
        require(all(digest(Path(item["path"]))==after[name][1] for name,item in replacements.items()),"Independent FPK closing evidence")
        record.update(status="PRIVATE_REGISTERED_WALK_INS_ARCHIVE_VERIFIED",candidate=str(dat),sha256=final_sha,bytes=dat.stat().st_size,
                      members=len(before),unchangedMembers=len(before)-len(replacements),allOrdinalsAndFlagsPreserved=True)
    except BaseException as error:
        record.update(status="HELD",errorType=type(error).__name__,reason=str(error))
        raise
    finally:
        record.update(converters=calls,hashReadBytes=hashed,elapsedSeconds=round(time.monotonic()-began,3))
        with (out/"ARCHIVE-BUILD.PRIVATE.json").open("x",encoding="utf-8") as receipt:
            json.dump(record,receipt,indent=2)
            receipt.write("\n")
    print(f"{record['sha256']}  {record['bytes']} bytes, {record['unchangedMembers']} other members preserved",flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for param in ("project","packet","output"):
        parser.add_argument(param,type=Path)
    parser.add_argument("--inward-kicks",action="store_true",help="Build the four revised kick return approaches over the registered archive")
    build(parser.parse_args())
