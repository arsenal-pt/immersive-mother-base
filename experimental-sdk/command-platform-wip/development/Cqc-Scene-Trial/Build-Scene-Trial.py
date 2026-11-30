"""Build a private four-soldier Command 1 scene trial from its verified preceding package."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import uuid

PARENT_MANIFEST = "91465dc34ab14cc572e096f415196376cdb5c7c1656fe19df591a0815cf51bb9"
INSTALLER = "5347384bd948068776729210f307b987c226c0e8b63c5859ba01b2a6d0326a12"
ARCHIVE = "549ea1e04dc9070d61796dd32a6e4c5496c57bc44a61014a08b67ee29d9ff970"
CHANGED = {"mod/nlab/CqcTrainingPlan.lua","mod/nlab/CqcDrillSession.lua",
           "mod/nlab/NativeCqcTraining.lua","mod/modules/NpcLife.lua"}
VERSION = "1.0.0-scene.1"
PUNCH_PARENT = "a0d5d92c106c7035555f3e9b9d3c564147a8acfa0e08b4a2fa7a4a7d0fe8502d"
PUNCH_ARCHIVE = "3e64dab34e8d9b1cf69e40922adffe561b874c57f48cad7bb0f4958d305d0203"
PUNCH_FPK = "4193d78f684052035e85da6ee5f08f4b67888e746860ae80d933dbe849263485"
def digest(data):
    return hashlib.sha256(data).hexdigest()
def dump(obj):
    return (json.dumps(obj,indent=2,ensure_ascii=False)+"\n").encode()

def build(parent, destination, archive_receipt, facing_tools, registration, lua_libs, punch_controls=None):
    punch = punch_controls is not None
    parent_sha = PUNCH_PARENT if punch else PARENT_MANIFEST
    archive_sha = PUNCH_ARCHIVE if punch else ARCHIVE
    archive_size = 769078272 if punch else 769042432
    version = "1.0.0-scene.2" if punch else VERSION
    parent = parent.resolve()
    destination = destination.resolve()
    if destination.exists() or destination==parent or parent in destination.parents:
        raise ValueError("Choose a fresh private output folder outside the parent package.")
    manifest_path = parent/"installer/package-manifest.json"
    installer = parent/"installer/install.py"
    if digest(manifest_path.read_bytes()) != parent_sha or digest(installer.read_bytes()) != INSTALLER:
        raise ValueError("Unexpected parent manifest or installer.")
    builder = runpy.run_path(str(installer))
    engine = builder["load_engine"](parent/"installer/transaction_engine.py")
    _, manifest, old_files = builder["load_release"](engine,parent)
    receipt = json.loads(archive_receipt.read_bytes())
    dependency = manifest["localDependencies"]["master/0/00.dat"]
    if punch and (receipt["status"]!="PRIVATE_SEVEN_MOTION_ARCHIVE_VERIFIED" or receipt["inputFpkSha256"]!=PUNCH_FPK):
        raise ValueError("The archive receipt does not identify the seven verified bodies.")
    if (receipt["inputSha256"]!=dependency["sha256"] or receipt["candidateSHA256"]!=archive_sha
        or receipt["membersReopened"]!=1989 or receipt["priorMembersPreserved"]!=1988
        or not receipt["allOtherMemberBytesExact"] or not receipt["manifestFlagsPreserved"]):
        raise ValueError("The final archive did not match the verified replacement.")
    archive = Path(receipt["candidate"])
    if archive.stat().st_size!=receipt["bytes"] or receipt["bytes"]!=archive_size:
        raise ValueError("Unexpected final archive size.")
    with archive.open("rb") as stream:
        if hashlib.file_digest(stream,"sha256").hexdigest()!=archive_sha:
            raise ValueError("Final archive checksum differs.")
    destination.parent.mkdir(parents=True,exist_ok=True)
    stage = destination.with_name("stage-"+uuid.uuid4().hex)
    stage.mkdir()
    for row in manifest["files"]:
        file = stage/row["source"]
        file.parent.mkdir(parents=True,exist_ok=True)
        file.write_bytes(old_files[row["target"]])
    for rel in ("installer/install.py","installer/transaction_engine.py","LICENSE"):
        (stage/rel).parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(parent/rel,stage/rel)
    here=Path(__file__).resolve().parent
    patch=here/("Cqc-Punch-Cycles.patch" if punch else "Cqc-Arm-Check.patch")
    subprocess.run(["git","apply","--no-index","--whitespace=error",str(patch)],cwd=stage,check=True)
    changed=set()
    for row in manifest["files"]:
        data=(stage/row["source"]).read_bytes()
        if old_files[row["target"]]!=data:
            changed.add(row["target"]);row.update(size=len(data),sha256=digest(data))
    if changed!=CHANGED:
        raise ValueError(f"Unexpected patch scope {changed}")
    dependency.update(bytes=receipt["bytes"],sha256=archive_sha)
    if punch:
        run_tests=runpy.run_path(str(here/"Test-Punch-Cycles.py"))["run"]
        results=run_tests(stage,facing_tools,here,registration,punch_controls,lua_libs)
    else:
        run_tests=runpy.run_path(str(here/"Test-Scene-Trial.py"))["run"]
        results=run_tests(stage,facing_tools,registration,lua_libs)
    (stage/"SCENE-REGRESSION.json").write_bytes(dump(results))
    runtime={"version":version,"parentSha256":parent_sha,"patchSha256":digest(patch.read_bytes()),
             "files":manifest["files"],"localDependencies":manifest["localDependencies"],
             "nativeAcceptance":False}
    (stage/"scene-runtime.json").write_bytes(dump(runtime))
    manifest.update(version=version,sourceTreeSha256=digest(dump(runtime)))
    (stage/"installer/package-manifest.json").write_bytes(dump(manifest))
    (stage/"VERSION").write_bytes((version+"\n").encode())
    if punch:
        (stage/"README.md").write_text(
            "# Command 1 punch and recoil trial\n\n"
            "Use `cqc_punch` on Command 1 to rehearse four rounds with two pairs. Each pair swaps roles "
            "at its original station. `cqc_arm_check` plays the standing arm check once per pair. "
            "`cqc_four` runs the original repeated throw. `cqc_stop` releases participants. "
            "The installer expects the private seven-motion archive recorded in the manifest. "
            "Ordinary gameplay verification of this build is pending.\n",encoding="utf-8")
    else:
        (stage/"README.md").write_text("# Command 1 standing arm-check trial\n\nThe private command \x60cqc_arm_check\x60 selects four eligible DD soldiers and rehearses the two standing roles once at each of the two Command 1 stations. The existing \x60cqc_four\x60 command runs the repeated throw. The installer expects the private scene archive described in its manifest. Ordinary gameplay verification is pending.\n",encoding="utf-8")
    _,checked,files=builder["load_release"](engine,stage)
    assert checked==manifest and len(files)==21
    proof={"status":"PRIVATE_SCENE_COMMAND_VERIFIED_OFFLINE","version":version,"changedLua":sorted(changed),
           "unchangedLua":17,"manifestSHA256":digest(dump(manifest)),"parentManifestSHA256":parent_sha,
           "archiveSHA256":archive_sha,"archiveBytes":receipt["bytes"],"regressionSHA256":digest(dump(results)),
           "sceneCommand":"cqc_punch" if punch else "cqc_arm_check","sceneResources":2,"gameRun":False,"installed":False}
    if punch:
        proof.update(stations=2,requestedRounds=4,requestedCycles=2,ordinarySoldierProof="pending")
    (stage/"SCENE-TRIAL-VERIFIED.json").write_bytes(dump(proof))
    stage.rename(destination)
    return proof

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("parent","output","archive_receipt","facing_tools","placement","lua_libs"):
        parser.add_argument(name,type=Path)
    parser.add_argument("--punch-controls",type=Path,help="Use the verified punch source registration and seven-body archive.")
    a=parser.parse_args()
    print(json.dumps(build(a.parent,a.output,a.archive_receipt,a.facing_tools,a.placement,a.lua_libs,a.punch_controls),indent=2))
