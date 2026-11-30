"""Assemble the private scene.24 rehearsal and reopen its 21 scripts with the existing installer."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import uuid

VERSION="1.0.0-scene.24"
PARENT="ac2fab8ed7ebd762af6b2ca3835b0e9056deecb51941962a1e7b6f5c9dde7f87"
DEPENDENCY="master/0/00.dat"
SOLDIER="Assets/tpp/pack/soldier/common/Soldier2Common.fpk"
ROUTE="3f5b15890f88e.fpk"


def expectation(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    result=hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda:stream.read(2*1024**2),b""):
            result.update(chunk)
    return result.hexdigest()


def document(path, expected):
    expectation(digest(path)==expected,"Input differs "+str(path))
    return json.loads(path.read_bytes())


def save(path, value):
    path.write_text(json.dumps(value,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")


def stage(args):
    parent=args.native/"imb-standing-ready-handoff-stage-20261120/scene.23"
    folder=args.work/"gun-rehearsal"
    destination=folder/"scene.24"
    expectation(not destination.exists(),"Existing trial directory")
    parent_pin="abb24a9f7bb3f9f5e148216be5c8bb33729b8a3d5b1fa236d0e5ab15f28b98f4"
    source=document(parent/"SCENE-TRIAL-VERIFIED.json",parent_pin)
    runtime=document(parent/"scene-runtime.json",source["treeSha256"])
    document(parent/"installer/package-manifest.json",source["manifestSha256"])
    prior_summary=document(parent/"SCENE-REGRESSION.json",source["controllerReceipt"])
    expectation(source["version"]==runtime["version"]=="1.0.0-scene.23" and source["archiveSHA256"]==PARENT,"Scene.23 source")
    archive=args.archive.resolve()
    expectation(archive.parent.name=="scforward24-20261124" and archive.name=="ARCHIVE-BUILD.PRIVATE.json","Forward archive record")
    archive_pin=digest(archive)
    built=document(archive,archive_pin)
    expectation(built["status"]=="PRIVATE_FORWARD_COUNTER_ARCHIVE_VERIFIED" and built["parentSHA256"]==PARENT and
                built["members"]==1989 and built["unchangedMembers"]==1987 and built["allOrdinalsAndFlagsPreserved"] and
                set(built["replacements"])=={SOLDIER,ROUTE} and built["installed"] is False,"Both mounted counter packages")
    payload=Path(built["candidate"]).resolve()
    expectation(payload==(archive.parent/"pack/00.dat").resolve() and payload.stat().st_size==built["bytes"] and
                digest(payload)==built["sha256"] and built["sha256"]!=PARENT,"Physical private archive")
    packet_pin="ded1c1856d1b40ff2ab3d8af3baf8fa56254c90dedb4de600661474da62899c3"
    stage_info=document(folder/"controller/CONTROLLER-STAGE.PRIVATE.json",packet_pin)
    cases_pin="f8d0e98ad1bc1ef3982c19b9d3759ba849d60315834b1351ff1235ca980178a0"
    class_pin="aa219efaea5e99714474526d018d9a7550ee1e573cf89f431d4984daced3a67a"
    cases=document(folder/"qa-pairs/FORWARD-COUNTER-PAIR-REGRESSION.PRIVATE.json",cases_pin)
    group=document(folder/"qa-class/FORWARD-COUNTER-CLASS.PRIVATE.json",class_pin)
    expectation(stage_info["candidate"]==built["controller"]==cases["stage"]==group["stage"] and group["cycles"]==2 and
                group["starts"]==group["ends"]==80 and group["nativeGameplay"] is False and cases["verified"],"Manual class evidence")
    installer=runpy.run_path(str(parent/"installer/install.py"))
    engine=installer["load_engine"](parent/"installer/transaction_engine.py")
    _,manifest,baseline=installer["load_release"](engine,parent)
    expectation(len(baseline)==21 and manifest["localDependencies"][DEPENDENCY]=={"bytes":770767872,"sha256":PARENT},"Parent installer profile")
    copies={("mod/"+name):folder/"controller"/name for name in stage_info["candidate"]}
    stage_dir=destination.with_name(destination.name+"-staging-"+uuid.uuid4().hex)
    stage_dir.mkdir()
    shutil.copytree(parent/"installer",stage_dir/"installer")
    shutil.copyfile(parent/"LICENSE",stage_dir/"LICENSE")
    changed={}
    hashes={}
    for row in manifest["files"]:
        name=row["target"]
        original=baseline[name]
        if name in copies:
            data=copies[name].read_bytes()
            expected=stage_info["candidate"][name.removeprefix("mod/")]
            expectation(hashlib.sha256(data).hexdigest()==expected and data!=original,"Staged Lua "+name)
            changed[name]=expected
        else:
            data=original
        signature=hashlib.sha256(data).hexdigest()
        expectation(name in changed or signature==row["sha256"],"Inherited script "+name)
        row.update(sha256=signature,size=len(data))
        target=stage_dir/row["source"]
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(data)
        hashes[name]=signature
    expectation(set(changed)==set(copies) and len(changed)==3,"Three intended Lua targets")
    new_dependency={"bytes":built["bytes"],"sha256":built["sha256"]}
    manifest["localDependencies"][DEPENDENCY]=new_dependency
    provenance={"parentVersion":source["version"],"parentControllerReceipt":source["controllerReceipt"],"parentSceneProof":parent_pin,
                "forwardCounterArchive":archive_pin,"forwardCounterStage":packet_pin,"forwardCounterPairs":cases_pin,"forwardCounterClass":class_pin}
    for file,name in [(archive,"FORWARD-COUNTER-ARCHIVE.PRIVATE.json"),
            (folder/"controller/CONTROLLER-STAGE.PRIVATE.json","FORWARD-COUNTER-CONTROLLER.PRIVATE.json"),
            (folder/"qa-pairs/FORWARD-COUNTER-PAIR-REGRESSION.PRIVATE.json","FORWARD-COUNTER-PAIR-REGRESSION.PRIVATE.json"),
            (folder/"qa-class/FORWARD-COUNTER-CLASS.PRIVATE.json","FORWARD-COUNTER-CLASS.PRIVATE.json")]:
        shutil.copyfile(file,stage_dir/name)
    scope="The standing-punch build supplies the previous 21-script baseline. This rehearsal changes three scripts and two archive members. The forward counter has offline controller and archive evidence. Visible native motion and weapon transfer are pending."
    summary={"version":VERSION,"luaSHA256":hashes,"parentEvidenceScope":scope,"nativeGameplay":False,**provenance}
    save(stage_dir/"SCENE-REGRESSION.json",summary)
    runtime.update(version=VERSION,files=manifest["files"],localDependencies=manifest["localDependencies"],
                   parentManifest=source["manifestSha256"],parentEvidenceScope=scope,archiveProof=archive_pin,
                   controllerProofSha256=digest(stage_dir/"SCENE-REGRESSION.json"),stagingScriptSha256=digest(Path(__file__)),
                   nativeAccepted=False,**provenance)
    save(stage_dir/"scene-runtime.json",runtime)
    manifest.update(version=VERSION,sourceTreeSha256=digest(stage_dir/"scene-runtime.json"),nativeAcceptance=False)
    save(stage_dir/"installer/package-manifest.json",manifest)
    (stage_dir/"VERSION").write_text(VERSION+"\n",encoding="utf-8")
    (stage_dir/"README.md").write_text(
        "# Private Immersive Mother Base counter rehearsal\n\n"
        "Scene.24 adds the manual Command 1 rehearsal `cqc_gun_counter`. Four eligible ordinary Diamond Dogs walk to their starting marks in two pairs. Each pair performs the stock counter, recovers, steps into the opposite roles and repeats.\n\n"
        "The game must load the matching private motion and route archive together with these scripts. The installer verifies the archive and staff-name catalogue before it accepts the Lua profile. Private archive copies and save data stay on the owner’s machine.\n\n"
        "The real controller completed four rounds per pair with modeled movement and game messages. In-game foot contact, partner facing, lean, visible weapon handling and return to patrol still require footage and native evidence. The counter is manual during this review.\n",encoding="utf-8")
    _,reopened,actual=installer["load_release"](engine,stage_dir)
    expectation(set(actual)==set(baseline) and {name for name in actual if actual[name]!=baseline[name]}==set(copies)
                and reopened==manifest and reopened["localDependencies"][DEPENDENCY]==new_dependency,"Installer readback")
    for name in ("install.py","transaction_engine.py"):
        expectation(digest(stage_dir/"installer"/name)==digest(parent/"installer"/name),"Existing installer "+name)
    report={"status":"PRIVATE_FORWARD_COUNTER_TRIAL_STAGED","version":VERSION,"command":"cqc_gun_counter",
            "commands":[*source["commands"],"cqc_gun_counter"],"manifestSha256":digest(stage_dir/"installer/package-manifest.json"),
            "treeSha256":digest(stage_dir/"scene-runtime.json"),"controllerReceipt":digest(stage_dir/"SCENE-REGRESSION.json"),
            "parentManifest":source["manifestSha256"],"archiveProofSha256":archive_pin,"archiveSHA256":built["sha256"],
            "archiveBytes":built["bytes"],"archiveFile":str(payload),"changedLua":3,"unchangedLua":18,"installerFilesRead":len(actual),
            "nativeAccepted":False,"installed":False,**provenance}
    save(stage_dir/"SCENE-TRIAL-VERIFIED.json",report)
    stage_dir.rename(destination)
    print(f"{VERSION}, 21 verified Lua files, two archive replacements. {digest(destination/'SCENE-TRIAL-VERIFIED.json')}")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for item in ("native","work","archive"):
        parser.add_argument(item,type=Path)
    stage(parser.parse_args())
