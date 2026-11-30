"""Assemble the optional two-strike Command 1 trial with the verified scene.2 installer."""
from pathlib import Path
import argparse
import hashlib
import json
import runpy
import shutil
import subprocess
import uuid

PARENT_MANIFEST="a70b887130e27c748dc4ce60a9b6ed8e3f397475104be677bdae5b6f66860e82"
INSTALLER="5347384bd948068776729210f307b987c226c0e8b63c5859ba01b2a6d0326a12"
PRIOR_ARCHIVE="3e64dab34e8d9b1cf69e40922adffe561b874c57f48cad7bb0f4958d305d0203"
NINE_ARCHIVE="d84827f02de8745c7e9633a4a58ca230b31d77504560fb18796ab2ec8c318f06"
NINE_FPK="beb10cc59f9fcdbf9ff1291a30da9604eb86c81a00c0ddabbedff79f42dc6601"
CHANGED={"mod/nlab/NativeCqcTraining.lua","mod/modules/NpcLife.lua"}
VERSION="1.0.0-scene.3"

def sha(p):
    with p.open("rb") as stream:return hashlib.file_digest(stream,"sha256").hexdigest()

def write_json(path,data):
    path.write_bytes((json.dumps(data,indent=2,ensure_ascii=False)+"\n").encode())

def build(parent,destination,archive_receipt,facing,previous,placement,opening,reply,lua_libs):
    parent=parent.resolve();destination=destination.resolve()
    if destination.exists() or parent==destination or parent in destination.parents:
        raise ValueError("A new private package directory is required.")
    inst=parent/"installer/install.py"
    if sha(inst)!=INSTALLER or sha(parent/"installer/package-manifest.json")!=PARENT_MANIFEST:
        raise ValueError("Unexpected installer or parent package.")
    tools=runpy.run_path(str(inst));engine=tools["load_engine"](parent/"installer/transaction_engine.py")
    _,manifest,old=tools["load_release"](engine,parent)
    proof=json.loads(archive_receipt.read_bytes())
    dependency=manifest["localDependencies"]["master/0/00.dat"]
    required=(proof["status"]=="PRIVATE_NINE_MOTION_ARCHIVE_VERIFIED" and proof["inputFpkSha256"]==NINE_FPK
              and proof["inputSha256"]==dependency["sha256"]==PRIOR_ARCHIVE and proof["candidateSHA256"]==NINE_ARCHIVE
              and proof["membersReopened"]==1989 and proof["priorMembersPreserved"]==1988
              and proof["allOtherMemberBytesExact"] and proof["manifestFlagsPreserved"])
    archive=Path(proof["candidate"])
    if not required or proof["bytes"]!=769156096 or archive.stat().st_size!=proof["bytes"] or sha(archive)!=NINE_ARCHIVE:
        raise ValueError("The repacked archive does not match the nine-body evidence.")
    stage=destination.with_name("stage-counter-"+uuid.uuid4().hex);stage.mkdir()
    for row in manifest["files"]:
        path=stage/row["source"];path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(old[row["target"]])
    for rel in ("installer/install.py","installer/transaction_engine.py","LICENSE"):
        (stage/rel).parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(parent/rel,stage/rel)
    here=Path(__file__).resolve().parent
    patch=here/"Cqc-Punch-Counter.patch"
    subprocess.run(["git","apply","--no-index","--whitespace=error",str(patch)],check=True,cwd=stage)
    changed=set()
    for row in manifest["files"]:
        path=stage/row["source"]
        if path.read_bytes()!=old[row["target"]]:
            changed.add(row["target"]);row.update(size=path.stat().st_size,sha256=sha(path))
    if changed!=CHANGED:raise ValueError("Counter trial changed an unexpected file.")
    suite=runpy.run_path(str(here/"Test-Punch-Counter.py"))["run"]
    result=suite(stage,facing,previous,placement,opening,reply,lua_libs)
    write_json(stage/"SCENE-REGRESSION.json",result)
    dependency.update(bytes=proof["bytes"],sha256=NINE_ARCHIVE)
    write_json(stage/"scene-runtime.json",dict(version=VERSION,parentSha256=PARENT_MANIFEST,patchSha256=sha(patch),
               files=manifest["files"],localDependencies=manifest["localDependencies"],nativeAcceptance=False))
    manifest.update(version=VERSION,sourceTreeSha256=sha(stage/"scene-runtime.json"))
    write_json(stage/"installer/package-manifest.json",manifest)
    (stage/"VERSION").write_bytes((VERSION+"\n").encode())
    (stage/"README.md").write_bytes(("# Command 1 punch and counterstrike\n\n"
        "On Command 1, run `cqc_punch_counter` for four alternating rounds with two pairs of soldiers. "
        "Each pair performs the punch, counterstrike and stagger from the low-morale scene. "
        "The second strike starts when both partners finish the opening. Each soldier keeps their side when the roles swap.\n\n"
        "Use `cqc_punch` for the single punch, `cqc_arm_check` for one standing arm check or `cqc_four` for throws. "
        "Use `cqc_stop` to end any drill. The installer expects the private nine-motion archive identified in the manifest. "
        "Ordinary-game facing, contact, foot placement and return to stance still need live verification.\n").encode())
    _,checked,files=tools["load_release"](engine,stage);assert checked==manifest and len(files)==21
    verification=dict(version=VERSION,status="PRIVATE_TWO_BEAT_COMMAND_VERIFIED_OFFLINE",command="cqc_punch_counter",
        changedLua=sorted(changed),unchangedLua=19,manifestSHA256=sha(stage/"installer/package-manifest.json"),
        parentManifestSHA256=PARENT_MANIFEST,archiveSHA256=NINE_ARCHIVE,archiveBytes=proof["bytes"],
        regressionSHA256=sha(stage/"SCENE-REGRESSION.json"),gameRun=False,installed=False)
    write_json(stage/"SCENE-TRIAL-VERIFIED.json",verification)
    stage.rename(destination)
    return verification

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("parent","destination","archive_receipt","facing","previous","placement","opening","reply","lua_libs"):
        p.add_argument(name,type=Path)
    print(json.dumps(build(**vars(p.parse_args())),indent=2))
