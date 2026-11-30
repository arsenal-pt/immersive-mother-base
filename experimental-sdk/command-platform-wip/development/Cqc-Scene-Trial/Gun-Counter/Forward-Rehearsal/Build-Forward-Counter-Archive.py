"""Repack the two registered counter resources into a private scene.23 copy and reopen every entry."""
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
SOLDIER = "Assets/tpp/pack/soldier/common/Soldier2Common.fpk"
ROUTES = "3f5b15890f88e.fpk"
PARENT = "ac2fab8ed7ebd762af6b2ca3835b0e9056deecb51941962a1e7b6f5c9dde7f87"
OLD_BANK = "7eed4ebf66b0eafe42d9256c0a4f07cab8ab396b4f4a5dddd5e51ccef6677a8f"
OLD_ROUTES = "ba6be74e5aa70609441b708860910ab4ce8b0a94374c22adf708dc61fd28300f"
GIB = 1024 ** 3


def require(condition, message):
    if not condition:
        raise ValueError(message)


def build(args):
    out = args.output.resolve()
    require(out == (TRIALS/"scforward24-20261124").resolve() and not out.exists(), "Fresh private archive destination required")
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
    scene = args.native/"imb-standing-ready-handoff-stage-20261120/scene.23"
    release = document(scene/"SCENE-TRIAL-VERIFIED.json","abb24a9f7bb3f9f5e148216be5c8bb33729b8a3d5b1fa236d0e5ab15f28b98f4")
    archive_proof = document(scene/"ACTOR-LOCAL-ARCHIVE.PRIVATE.json","d940347b5bf709a189de3eff3e19dd3b7503933d674e08c7ffc7842932b3224f")
    require(release["version"]=="1.0.0-scene.23" and archive_proof["candidateSHA256"]==PARENT
            and archive_proof["bytes"]==770767872, "Standing rehearsal parent archive")
    parent = Path(archive_proof["candidate"]).resolve()
    require(parent==(TRIALS/"scorigin22-20261120/pack/00.dat").resolve(), "Owned archive copy required")
    bank_pin="f7eb35d9647f03fadf7a73fb92945e72dd571523ce103d807ac1d6c9f4fae518"
    route_pin="a949000b80ff4ed244d163adea441bc230455a5afd44d6a5f239323cc266c3ff"
    bank=document(args.native/"imbgun24a/FORWARD-GUN-BANK.PRIVATE.json",bank_pin)
    nav=document(args.native/"imbgr24b/FORWARD-GUN-ROUTES.PRIVATE.json",route_pin)
    st=args.work/"gun-rehearsal"
    stage=document(st/"controller/CONTROLLER-STAGE.PRIVATE.json","ded1c1856d1b40ff2ab3d8af3baf8fa56254c90dedb4de600661474da62899c3")
    qa=document(st/"qa-class/FORWARD-COUNTER-CLASS.PRIVATE.json","aa219efaea5e99714474526d018d9a7550ee1e573cf89f431d4984daced3a67a")
    fault=document(st/"qa-pairs/FORWARD-COUNTER-PAIR-REGRESSION.PRIVATE.json","f8d0e98ad1bc1ef3982c19b9d3759ba849d60315834b1351ff1235ca980178a0")
    require(stage["profile"]["bankSHA256"]==bank_pin and stage["profile"]["routesSHA256"]==route_pin and
            qa["stage"]==stage["candidate"]==fault["stage"] and qa["ends"]==qa["starts"]==80 and qa["cycles"]==2 and
            len(fault["cases"])==11 and fault["verified"] and all(digest(st/"controller"/name)==sha for name,sha in stage["candidate"].items()),
            "Current controller, ordinary manual test, walk and end-event evidence")
    require(bank["originalMotionCount"]==1411 and bank["finalMotionCount"]==1431 and bank["originalPhysicalPayloads"]==3905
            and bank["relativeOriginalOrderPreserved"] and bank["sourcePackage"]["sha256"]==OLD_BANK and
            nav["registeredRoutes"]==748 and nav["originalRoutesAndOrdinalsVerified"]==744 and nav["physicalRemovalInverseExact"],
            "New Soldier2 registrations and four appended approach routes")
    replacements={SOLDIER:bank["package"],ROUTES:nav["candidateFPK"]}
    expected_old={SOLDIER:OLD_BANK,ROUTES:OLD_ROUTES}
    tool_manifest=document(args.tools,"7e912c81c422e85cf7c3ebe1dd6e6854c2060bde00fcfbc4b54a614a70ef1d56")
    initial=reserve(out,True)
    state=parent.stat()
    require(state.st_size==770767872 and digest(parent)==PARENT, "Private source archive bytes")
    for item in replacements.values():
        src=Path(item["path"])
        require(src.stat().st_size==item["bytes"] and digest(src)==item["sha256"],"Physical replacement FPK")
    out.mkdir()
    pack, verify, tools, temporary=(out/x for x in ("pack","verify","tools","temp"))
    for directory in (pack,verify,tools,temporary):
        directory.mkdir()
    calls=[]
    record={"parentArchive":str(parent),"parentSHA256":PARENT,"replacements":replacements,
            "bankReceipt":bank_pin,"routeReceipt":route_pin,"controller":stage["candidate"],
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
        for item in tool_manifest["files"]:
            original=Path(item["path"])
            name=original.name
            src=parent.parent.parent/"tools"/name
            dst=tools/name
            require(src.is_file() and not dst.exists() and digest(src)==item["sha256"],"Reviewed archive tool "+name)
            shutil.copy2(src,dst)
            require(digest(dst)==item["sha256"],"Local tool copy "+name)
        require(digest(tools/"GzsTool.exe")=="7c36a2b8bae42cea573dd38aa922c9215f1e19f90f08fa943afb6d49af87d809","GZS binary")
        dat=pack/"00.dat"
        shutil.copy2(parent,dat)
        require(digest(dat)==PARENT,"Private original copy")
        convert(dat,"01-open-standing-parent")
        before=inventory(pack/"00_dat")
        order=manifest_for(dat,before)
        require(order[2][1610][0]==ROUTES and all(before[name][1]==value for name,value in expected_old.items()),
                "Original routes, Soldier2 archive and member ordinals")
        expected=dict(before)
        for name,item in replacements.items():
            dst=pack/"00_dat"/name
            shutil.copyfile(Path(item["path"]),dst)
            expected[name]=(item["bytes"],item["sha256"])
            require(digest(dst)==item["sha256"],"Staged archive member "+name)
        convert(Path(str(dat)+".xml"),"02-pack-forward-counter")
        require(dat.stat().st_size<state.st_size+64*1024**2,"Private archive size limit")
        final_sha=digest(dat)
        require(final_sha!=PARENT,"Distinct archive output")
        reopened=verify/"00.dat"
        shutil.copy2(dat,reopened)
        require(digest(reopened)==final_sha,"Independent verification copy")
        convert(reopened,"03-reopen-forward-counter")
        after=inventory(verify/"00_dat")
        require(after==expected and manifest_for(reopened,after)==order,"Archive contents, physical order or flags changed")
        end=parent.stat()
        require((state.st_ino,state.st_mtime_ns,state.st_size)==(end.st_ino,end.st_mtime_ns,end.st_size) and digest(parent)==PARENT,
                "Original archive changed during packaging")
        require(all(digest(Path(item["path"]))==after[name][1] for name,item in replacements.items()),"Independent FPK closing evidence")
        record.update(status="PRIVATE_FORWARD_COUNTER_ARCHIVE_VERIFIED",candidate=str(dat),sha256=final_sha,bytes=dat.stat().st_size,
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
    for param in ("project","native","work","tools","output"):
        parser.add_argument(param,type=Path)
    build(parser.parse_args())
