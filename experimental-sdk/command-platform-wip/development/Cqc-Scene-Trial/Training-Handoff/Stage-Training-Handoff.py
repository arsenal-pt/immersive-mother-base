"""Package the receiver's forward step and the scheduled return to muster for private gameplay testing."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import uuid

VERSION = "1.0.0-scene.13"
ARCHIVE = "master/0/00.dat"
PARENT_MANIFEST = "19919d60e0322666ff4df421ae93387707e2b01cd4a5a8960d5b55108140f0eb"
PARENT_SCENE = "bd4e427730e469c8dd28b4cf2d99cbb8663332597a25db728d2bb6d37b9f4946"
PARENT_ARCHIVE = "4f5e8ed2c1b2a20b602b8886ec5877a3c5606270219700ab75b3faf2a36d24cd"
RECEIVER = "3d967d2776b10dbaa1af31ad92f4d5fcef9bacb0d76ac8c98e084314a75e1150"
MOVEMENT = {
    "FOOTWORK-QA.PRIVATE.json": "c13d6bf735e11dab898796f6796f82abe34b533d6552769298158387ea64f8b1",
    "PUNCH-QA.PRIVATE.json": "72e03ccf80efa11182882213c207ce86859a9d62deaa5289a72d4129dc58219f",
    "KICK-QA.PRIVATE.json": "b35397c4ecd46a98bfb251cc2e96c0953437b63608e175e07d36d54b4dc0249e",
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(file):
    with file.open("rb") as reader:
        return hashlib.file_digest(reader,"sha256").hexdigest()


def obj(file):
    return json.loads(file.read_bytes())


def write(file, value):
    with file.open("x", encoding="utf-8", newline="\n") as dest:
        json.dump(value,dest,ensure_ascii=False,indent=2)
        dest.write("\n")


def stage(parent, scripts, archive_proof, bank_proof, receiver, shift_tests, route_tests, extra_tests, output):
    require(not output.exists() and digest(parent/"installer/package-manifest.json")==PARENT_MANIFEST
            and digest(parent/"SCENE-TRIAL-VERIFIED.json")==PARENT_SCENE, "Expected private scene.12 and a new destination")
    before=obj(parent/"SCENE-TRIAL-VERIFIED.json")
    archive=obj(archive_proof)
    bank=obj(bank_proof)
    require(digest(receiver)==bank["pairedQaSha256"]==archive["pairedQaSha256"]==RECEIVER
            and bank["status"]=="PRIVATE_RECEIVER_STEP_BANK_VERIFIED" and len(bank["retainedPriorMotions"])==6
            and bank["unchangedMotionBodies"]==1402 and bank["allSidecarsAndOffsetsExact"]
            and bank["changed"][0]["after"]==obj(receiver)["candidateBody"]["sha256"],"One receiver body and six prior motion corrections")
    archive_file=Path(archive["candidate"])
    require(archive["status"]=="PRIVATE_RECEIVER_STEP_ARCHIVE_VERIFIED" and archive["parentSha256"]==PARENT_ARCHIVE
            and archive["bankReceiptSha256"]==digest(bank_proof) and bank["fpkSha256"]==archive["inputFpkSha256"]
            and archive["membersReopened"]==1989 and archive["unchangedMembers"]==1988 and archive["allMemberOrdinalsExact"]
            and archive["manifestFlagsPreserved"],"Physical archive hierarchy")
    require(digest(parent/"installer/install.py")=="5347384bd948068776729210f307b987c226c0e8b63c5859ba01b2a6d0326a12","Trial installer")
    installer=runpy.run_path(str(parent/"installer/install.py"))
    engine=installer["load_engine"](parent/"installer/transaction_engine.py")
    _,manifest,earlier_payload=installer["load_release"](engine,parent)
    require(manifest["version"]=="1.0.0-scene.12" and manifest["localDependencies"][ARCHIVE]["sha256"]==PARENT_ARCHIVE,
            "Actual prior package and archive binding")
    with installer["readonly_dependency"](archive_file) as stream:
        binding={"bytes":archive_file.stat().st_size, "sha256":hashlib.file_digest(stream,"sha256").hexdigest()}
    require(binding=={"bytes":archive["bytes"], "sha256":archive["candidateSHA256"]} and binding["sha256"]!=PARENT_ARCHIVE,
            "Staged archive input identity")
    modifications=obj(scripts/"MUSTER-MODULES.PRIVATE.json")
    checks=obj(shift_tests)
    routes=obj(route_tests)["scenarios"]
    extras=obj(extra_tests)
    require(modifications["parentManifest"]==PARENT_MANIFEST and modifications["unchangedLua"]==17
            and len(modifications["changed"])==4 and len(earlier_payload)==21,"Four scheduler and handoff modules")
    require(len(checks["results"])>=7 and len(routes)==15 and routes["animated_root"]["rounds"]==4
            and routes["animated_root"]["cycles"]==2 and routes["animated_root"]["cleanup"],"Normal movement and scheduled handoff tests")
    require(extras["passed"] and extras["luaSHA256"]==modifications["luaSHA256"],"Fresh additional checks on the staged modules")
    for name,case in checks["results"].items():
        require(case["foreignRoutesWhileOwned"]==case["retainedPhysicalOwners"]==case["retainedUnarmed"]==0, "Provider release in "+name)
    building=output.with_name("scene13-stage-"+uuid.uuid4().hex)
    building.mkdir()
    (building/"installer").mkdir()
    for name in ["installer/install.py","installer/transaction_engine.py","LICENSE",*MOVEMENT]:
        if name in MOVEMENT:
            require(digest(parent/name)==MOVEMENT[name], "Retained animation evidence "+name)
        shutil.copyfile(parent/name,building/name)
    for src,name in [(receiver,"RECEIVER-QA.PRIVATE.json"),(scripts/"MUSTER-MODULES.PRIVATE.json","MUSTER-MODULES.PRIVATE.json"),
                     (shift_tests,"MUSTER-QA.PRIVATE.json"),(extra_tests,"TRAINING-HANDOFF-QA.PRIVATE.json")]:
        shutil.copyfile(src,building/name)
        require(digest(src)==digest(building/name),"Copied evidence "+name)
    payload={}
    for row in manifest["files"]:
        key=row["target"]
        data=(scripts/row["source"]).read_bytes()
        new_hash=hashlib.sha256(data).hexdigest()
        require(new_hash==modifications["luaSHA256"][key]==checks["lua"][Path(key).name], "Actual tested source "+key)
        prior=hashlib.sha256(earlier_payload[key]).hexdigest()
        if key in modifications["changed"]:
            require(modifications["changed"][key]=={"previous":prior,"revised":new_hash} and prior!=new_hash,"Changed source "+key)
        else:
            require(data==earlier_payload[key],"Unrelated source "+key)
        target=building/row["source"]
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(data)
        row.update(sha256=new_hash,size=len(data))
        payload[key]=data
    controller=dict(status="PRIVATE_TRAINING_HANDOFF_VERIFIED_OFFLINE",luaSHA256=modifications["luaSHA256"],
                    previousControllerSha256=before["controllerReceipt"],walkedRouteTests=digest(route_tests),walkedRouteCaseCount=len(routes),
                    scheduledHandoffTests=digest(shift_tests),extraTests=digest(extra_tests),scheduleCaseCount=len(checks["results"]),
                    routePackageSha256=archive["unchangedRouteBank"],visualContinuityObservedInMGSV=False)
    write(building/"SCENE-REGRESSION.json",controller)
    controller_pin=digest(building/"SCENE-REGRESSION.json")
    manifest["localDependencies"][ARCHIVE]=binding
    tree=dict(version=VERSION,parentSha256=PARENT_MANIFEST,archiveProofSha256=digest(archive_proof),bankProofSha256=digest(bank_proof),
              receiverProofSha256=RECEIVER,controllerProofSha256=controller_pin,files=manifest["files"],
              localDependencies=manifest["localDependencies"],nativeAcceptance=False)
    write(building/"scene-runtime.json",tree)
    manifest.update(version=VERSION,sourceTreeSha256=digest(building/"scene-runtime.json"))
    write(building/"installer/package-manifest.json",manifest)
    (building/"VERSION").write_text(VERSION+"\n",encoding="utf8")
    (building/"README.md").write_text("# Command 1 training\n\nFour Diamond Dogs soldiers train in two pairs on their walked marks. "
        "Use `cqc_kick_cycle`, `cqc_punch_counter` or `cqc_grounded_counter` to start a private trial. "
        "When muster falls during an exchange, the pairs finish their movement before walking to formation. "
        "Use `cqc_stop` for a manual stop. Gameplay observation is pending.\n",encoding="utf8")
    _,loaded,actual=installer["load_release"](engine,building)
    require(loaded==manifest and actual==payload,"Installable Lua payload differs")
    report=dict(status="PRIVATE_TRAINING_HANDOFF_STAGED",version=VERSION,command=before["command"],commands=before["commands"],
                manifestSha256=digest(building/"installer/package-manifest.json"),archiveSHA256=binding["sha256"],archiveBytes=binding["bytes"],
                archiveFile=archive_file.as_posix(),archiveProofSha256=digest(archive_proof),bankReceipt=digest(bank_proof),receiverReceipt=RECEIVER,
                kickReceipt=before["kickReceipt"],punchReceipt=before["punchReceipt"],footworkReceipt=before["footworkReceipt"],
                controllerReceipt=controller_pin,musterReceipt=digest(shift_tests),extraReceipt=digest(extra_tests),
                parentManifest=PARENT_MANIFEST,unchangedLua=17,changedLua=4,parentArchivePinRejected=True,installed=False,nativeAccepted=False)
    write(building/"SCENE-TRIAL-VERIFIED.json",report)
    building.rename(output)
    print(VERSION,report["manifestSha256"],controller_pin,binding["sha256"])


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    for name in ("parent","scripts","archive_proof","bank_proof","receiver","shift_tests","route_tests","extra_tests","output"):
        ap.add_argument(name,type=Path)
    stage(**{k:v.resolve() for k,v in vars(ap.parse_args()).items()})
