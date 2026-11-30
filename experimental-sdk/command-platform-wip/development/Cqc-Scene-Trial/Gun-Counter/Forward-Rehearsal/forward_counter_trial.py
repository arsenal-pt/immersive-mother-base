"""Bind the private scene.24 command, installer, Lua payload and installed archive for local rehearsal."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy

VERSION="1.0.0-scene.24"
RECEIPT_SHA256="17534b15d3801846399e261d8cdc1e83545938eb9452f5e282adcf94b08cccdb"
ARCHIVE_SHA256="f3a822546905654975493cfd7840dc8b1ca59d04f7efd62cc853d85b94c65e7a"
ARCHIVE_BYTES=771237888
PARENT_SHA256="ac2fab8ed7ebd762af6b2ca3835b0e9056deecb51941962a1e7b6f5c9dde7f87"
FIELDS={"FORWARD-COUNTER-ARCHIVE.PRIVATE.json":"forwardCounterArchive",
        "FORWARD-COUNTER-CONTROLLER.PRIVATE.json":"forwardCounterStage",
        "FORWARD-COUNTER-PAIR-REGRESSION.PRIVATE.json":"forwardCounterPairs",
        "FORWARD-COUNTER-CLASS.PRIVATE.json":"forwardCounterClass",
        "SCENE-REGRESSION.json":"controllerReceipt"}


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def evidence(path, expected):
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("Private evidence differs at "+str(path))
    return json.loads(raw)


def check_sources(package, lua_root):
    report=evidence(package/"SCENE-TRIAL-VERIFIED.json",RECEIPT_SHA256)
    manifest=evidence(package/"installer/package-manifest.json",report["manifestSha256"])
    tree=evidence(package/"scene-runtime.json",report["treeSha256"])
    if not (report["version"]==manifest["version"]==tree["version"]==VERSION and
            report["status"]=="PRIVATE_FORWARD_COUNTER_TRIAL_STAGED" and report["changedLua"]==3 and report["unchangedLua"]==18 and
            report["command"]=="cqc_gun_counter" and report["nativeAccepted"] is False and manifest["nativeAcceptance"] is False and
            tree["nativeAccepted"] is False and report["archiveSHA256"]==ARCHIVE_SHA256 and report["archiveBytes"]==ARCHIVE_BYTES and
            manifest["sourceTreeSha256"]==report["treeSha256"] and tree["files"]==manifest["files"] and
            tree["localDependencies"]==manifest["localDependencies"]):
        raise ValueError("Forward rehearsal identity or dependency manifest differs")
    proofs={name:evidence(package/name,report[key]) for name,key in FIELDS.items()}
    mounts=proofs["FORWARD-COUNTER-ARCHIVE.PRIVATE.json"]
    current=proofs["FORWARD-COUNTER-CONTROLLER.PRIVATE.json"]
    qa=proofs["FORWARD-COUNTER-CLASS.PRIVATE.json"]
    pairs=proofs["FORWARD-COUNTER-PAIR-REGRESSION.PRIVATE.json"]
    pins={row["target"]:row for row in manifest["files"]}
    if not (len(pins)==len(manifest["files"])==21 and qa["stage"]==pairs["stage"]==current["candidate"]==mounts["controller"] and
            qa["cycles"]==2 and qa["starts"]==qa["ends"]==80 and mounts["members"]==1989 and mounts["unchangedMembers"]==1987 and
            mounts["parentSHA256"]==PARENT_SHA256 and mounts["bytes"]==ARCHIVE_BYTES and mounts["sha256"]==ARCHIVE_SHA256 and
            manifest["localDependencies"]["master/0/00.dat"]=={"bytes":ARCHIVE_BYTES,"sha256":ARCHIVE_SHA256}):
        raise ValueError("The counter sources, both package mounts and controller evidence disagree")
    if {name:item["sha256"] for name,item in pins.items()}!=proofs["SCENE-REGRESSION.json"]["luaSHA256"]:
        raise ValueError("Private script set differs")
    for name,item in pins.items():
        path=lua_root/name
        if path.stat().st_size!=item["size"] or digest(path)!=item["sha256"]:
            raise ValueError("Runtime script differs at "+name)
    return report


def check_archive(path):
    if path.stat().st_size!=ARCHIVE_BYTES or digest(path)!=ARCHIVE_SHA256:
        raise ValueError("The physical animation archive differs")


def verify(package,parent,output):
    report=check_sources(package,package/"core/GameDir")
    previous=evidence(parent/"SCENE-TRIAL-VERIFIED.json","abb24a9f7bb3f9f5e148216be5c8bb33729b8a3d5b1fa236d0e5ab15f28b98f4")
    old_archive=Path(previous["archiveFile"])
    if old_archive.stat().st_size!=previous["archiveBytes"] or previous["archiveSHA256"]!=PARENT_SHA256:
        raise ValueError("Private standing-punch archive differs")
    check_archive(Path(report["archiveFile"]))
    try:
        check_archive(old_archive)
    except ValueError as ex:
        rejected=str(ex)
    else:
        raise ValueError("The previous archive was accepted as a counter archive")
    installer=runpy.run_path(str(package/"installer/install.py"))
    engine=installer["load_engine"](package/"installer/transaction_engine.py")
    _,before,old=installer["load_release"](engine,parent)
    _,after,new=installer["load_release"](engine,package)
    changed=sorted(name for name in new if new[name]!=old[name])
    expected=["mod/modules/NpcLife.lua","mod/nlab/CqcDrillSession.lua","mod/nlab/NativeCqcTraining.lua"]
    if set(old)!=set(new) or changed!=expected or before["localDependencies"]["mod/nlab/native-staff-names.lua"]!=after["localDependencies"]["mod/nlab/native-staff-names.lua"]:
        raise ValueError("Unexpected installer target or staff catalogue change")
    result={"version":VERSION,"packageProof":RECEIPT_SHA256,"manifest":report["manifestSha256"],"tree":report["treeSha256"],
            "scripts":len(new),"changed":changed,"sameScripts":len(new)-len(changed),"archiveBytes":ARCHIVE_BYTES,
            "archiveSHA256":ARCHIVE_SHA256,"previousPhysicalArchiveRejected":rejected,"previousArchive":str(old_archive),
            "installed":False,"nativeGameplay":False}
    with output.open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2)
        f.write("\n")
    print(f"Read back {len(new)} installer payloads and the mounted archive. The previous archive was rejected. {digest(output)}")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("package","parent","output"):
        parser.add_argument(name,type=Path)
    verify(**vars(parser.parse_args()))
