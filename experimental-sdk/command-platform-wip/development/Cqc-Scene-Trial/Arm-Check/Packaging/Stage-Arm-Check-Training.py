"""Stage the four Command 1 training commands with their physically reopened motion and route banks."""
from pathlib import Path
import argparse
import copy
import hashlib
import json
import runpy
import shutil
import uuid

PARENT_MANIFEST = "c5ba5643795efdee0d78464fa0b9b9a3bccab9356ea1de50c7a5c9debf3e5444"
PARENT_REPORT = "e00f82e32b185d2d7b47fca6624ed4e73fe5db07b6fc0f3499571e2947352f6d"
PARENT_ARCHIVE = "508bad4a173c0bde0a10b53ca6246758a80e199877a1f80b6fde0264d7fc415d"
INSTALLER = "5347384bd948068776729210f307b987c226c0e8b63c5859ba01b2a6d0326a12"
SESSION = "0668b8991e4ea4b75579d9b8b38329f78c4e7adf7f5e71e5e9eb02b99538e232"
VERSION = "1.0.0-scene.17"
CHANGED = {"mod/modules/NpcLife.lua", "mod/nlab/NativeCqcTraining.lua", "mod/nlab/CqcDrillSession.lua"}
COMMAND = "cqc_arm_check_cycle"

def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(2*1024**2), b""):
            h.update(block)
    return h.hexdigest()

def read(path):
    return json.loads(path.read_bytes())

def write(path, record):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(record, stream, separators=(",", ":"), ensure_ascii=False)

def need(ok, message):
    if not ok:
        raise ValueError(message)

def stage(parent, archive_proof, bank_inputs, controller_inputs, output):
    need(not output.exists(), "Choose a fresh private package directory")
    need(digest(parent/"SCENE-TRIAL-VERIFIED.json")==PARENT_REPORT and
         digest(parent/"installer/package-manifest.json")==PARENT_MANIFEST and
         digest(parent/"installer/install.py")==INSTALLER, "Verified scene.16 release required")
    base_report = read(parent/"SCENE-TRIAL-VERIFIED.json")
    need(base_report["archiveSHA256"]==PARENT_ARCHIVE and len(base_report["commands"])==3, "Parent drills and history")
    archive = read(archive_proof)
    banks = read(bank_inputs)
    accepted = read(controller_inputs)
    need(archive["status"]=="PRIVATE_ARM_CHECK_ARCHIVE_VERIFIED" and
         archive["parentSha256"]==PARENT_ARCHIVE and archive["acceptedBankInputsSHA256"]==digest(bank_inputs) and
         archive["membersReopened"]==1989 and archive["unchangedMembers"]==1987 and
         archive["manifestFlagsPreserved"] and archive["allMemberOrdinalsExact"], "A reopened physical game archive is required")
    need(banks["status"]=="ACCEPTED_ARM_CHECK_BANKS" and
         banks["motionFPK"]["sha256"]==archive["inputFpkSha256"] and banks["routeFPK"]["sha256"]==archive["routeSHA256"],
         "Both packages must match the reopened archive")
    need(accepted["status"]=="ACCEPTED_ORDINARY_ARM_CHECK_ADAPTER" and accepted["command"]==COMMAND and
         accepted["parentManifest"]==PARENT_MANIFEST and accepted["normalCommandsPreserved"] and
         accepted["directRoundDispatch"] and accepted["walkedReentry"] and
         accepted["roundsPerPair"]==[4,4] and accepted["cyclesPerPair"]==[2,2] and accepted["ordinaryProviderChecked"] and
         accepted["nativeGameplay"] is False and set(accepted["changedLua"])==CHANGED and
         isinstance(accepted.get("nativeControllerVersion"),str) and bool(accepted["nativeControllerVersion"]),
         "Controller integration must qualify both physical pairs and the previous commands")
    driver = runpy.run_path(str(parent/"installer/install.py"))
    engine = driver["load_engine"](parent/"installer/transaction_engine.py")
    _, base_manifest, originals = driver["load_release"](engine,parent)
    need(len(originals)==21 and base_manifest["localDependencies"]["master/0/00.dat"]["sha256"]==PARENT_ARCHIVE,
         "Expected the fully reopenable 21-file parent")
    manifest = copy.deepcopy(base_manifest)
    archive_file = Path(archive["candidate"])
    need(archive_file.stat().st_size==archive["bytes"] and digest(archive_file)==archive["candidateSHA256"],
         "Exact physical scene.17 archive")
    binding = {"bytes": archive["bytes"], "sha256": archive["candidateSHA256"]}
    manifest["localDependencies"]["master/0/00.dat"] = binding
    temp = output.with_name("arm-check-stage-"+uuid.uuid4().hex)
    temp.mkdir(parents=True)
    shutil.copytree(parent/"installer",temp/"installer")
    shutil.copyfile(parent/"LICENSE",temp/"LICENSE")
    for path in parent.glob("*.PRIVATE.json"):
        shutil.copyfile(path,temp/path.name)
    for src,dest in ((archive_proof,"ARM-ARCHIVE.PRIVATE.json"),(bank_inputs,"ARM-BANKS.PRIVATE.json"),
                     (controller_inputs,"ARM-CONTROLLER-CHECKS.PRIVATE.json")):
        shutil.copyfile(src,temp/dest)
    changed = set()
    for row in manifest["files"]:
        target = row["target"]
        destination = temp/row["source"]
        destination.parent.mkdir(parents=True,exist_ok=True)
        if target in CHANGED:
            record = accepted["changedLua"][target]
            source = Path(record["path"])
            need(digest(source)==record["sha256"] and source.stat().st_size==record["bytes"], "Accepted controller "+target)
            data = source.read_bytes()
            need(data!=originals[target], "Expected an implemented change to "+target)
            row.update(sha256=record["sha256"],size=len(data))
            changed.add(target)
        else:
            data = originals[target]
        destination.write_bytes(data)
    need(changed==CHANGED and accepted["changedLua"]["mod/nlab/CqcDrillSession.lua"]["sha256"]==SESSION,
         "Exact three controller changes and forward handoff scheduler")
    summary = {"version":VERSION,"luaSHA256":{row["target"]:row["sha256"] for row in manifest["files"]},
               "parentControllerReceipt":base_report["controllerReceipt"], "actorAndSessionChecks":digest(controller_inputs),
               "motionAndRouteInputs":digest(bank_inputs),"nativeGameplay":False}
    write(temp/"SCENE-REGRESSION.json",summary)
    runtime = read(parent/"scene-runtime.json")
    runtime.update(version=VERSION,parentManifest=PARENT_MANIFEST,controllerProofSha256=digest(temp/"SCENE-REGRESSION.json"),
                   files=manifest["files"],localDependencies=manifest["localDependencies"],archiveProof=digest(archive_proof),
                   armCheckBanks=digest(bank_inputs),armCheckController=digest(controller_inputs),nativeAccepted=False)
    write(temp/"scene-runtime.json",runtime)
    manifest.update(version=VERSION,sourceTreeSha256=digest(temp/"scene-runtime.json"))
    (temp/"installer/package-manifest.json").write_text(json.dumps(manifest,separators=(",",":")),encoding="utf-8")
    (temp/"VERSION").write_text(VERSION+"\n",encoding="utf-8")
    (temp/"README.md").write_text(
        "# Command 1 training\n\nTwo pairs of ordinary DD soldiers can rehearse the arm-check, grounded counter, "
        "standing punch and kick drills. Use `cqc_arm_check_cycle`, `cqc_grounded_counter`, `cqc_punch_counter` "
        "or `cqc_kick_cycle` on Command 1. Use `cqc_stop` to end a trial early. The arm-check uses forward footsteps "
        "to recover and exchange roles. In-game movement review is pending.\n",encoding="utf-8")
    _, loaded, payload = driver["load_release"](engine,temp)
    need(loaded==manifest and set(payload)==set(originals) and
         {k for k in originals if payload[k]!=originals[k]}==CHANGED, "Ordinary installer payload and restoration coverage")
    report = dict(base_report, status="PRIVATE_TRAINING_ARM_CHECK_STAGED", version=VERSION,
                  nativeControllerVersion=accepted["nativeControllerVersion"],
                  commands=base_report["commands"]+[COMMAND], armCheckCommand=COMMAND, parentManifest=PARENT_MANIFEST,
                  manifestSha256=digest(temp/"installer/package-manifest.json"), controllerReceipt=digest(temp/"SCENE-REGRESSION.json"),
                  controllerSha256=summary["luaSHA256"]["mod/nlab/NativeCqcTraining.lua"],
                  previousMotionReceipt=base_report["bankReceipt"], bankReceipt=banks["motionReceiptSHA256"],
                  archiveFile=archive_file.as_posix(), archiveSHA256=binding["sha256"], archiveBytes=binding["bytes"],
                  archiveProofSha256=digest(archive_proof), armCheckInputs=digest(bank_inputs), armCheckChecks=digest(controller_inputs),
                  changedLua=len(CHANGED), unchangedLua=len(originals)-len(CHANGED), archiveReusedFromParent=False,
                  installed=False, nativeAccepted=False)
    write(temp/"SCENE-TRIAL-VERIFIED.json",report)
    temp.rename(output)
    print(VERSION, report["manifestSha256"], report["archiveSHA256"])

if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("parent","archive_proof","bank_inputs","controller_inputs","output"):
        parser.add_argument(key,type=Path)
    args=parser.parse_args()
    stage(**{key:value.resolve() for key,value in vars(args).items()})
