"""Assemble the continuous Command 1 trial on the verified scene.5 installer."""
from pathlib import Path
import argparse
import hashlib
import json
import runpy
import shutil
import subprocess
import uuid

PARENT_MANIFEST="9db88dcd506a95cc2ef4f34a55b3451c24e21929b5135e8c04e38ef1ba29c453"
INSTALLER="5347384bd948068776729210f307b987c226c0e8b63c5859ba01b2a6d0326a12"
PRIOR_ARCHIVE="d17dd91fdf9c69aa772ee4656a2bc1dd5acbd29250041753b8244cc8819517f3"
RETURN_ARCHIVE="70f9790aeae9606b817441ec84122bdc0d3fbbd1f489e90aed774e295d2fa7c3"
RETURN_FPK="1e4f9ce925050294e8930dc0297de5e23cb85b1e9781d8e97e6d1b7c9fba071a"
CHANGED={"mod/nlab/NativeCqcTraining.lua"}
VERSION="1.0.0-scene.6"

def sha(p):
    with p.open("rb") as stream:return hashlib.file_digest(stream,"sha256").hexdigest()

def write_json(path,data):
    path.write_bytes((json.dumps(data,indent=2,ensure_ascii=False)+"\n").encode())

def build(parent,destination,archive_receipt,facing,previous,placement,opening,reply,returns,lua_libs):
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
    required=(proof["status"]=="PRIVATE_FIFTEEN_MOTION_ARCHIVE_VERIFIED" and proof["inputFpkSha256"]==RETURN_FPK
              and proof["inputSha256"]==dependency["sha256"]==PRIOR_ARCHIVE and proof["candidateSHA256"]==RETURN_ARCHIVE
              and proof["membersReopened"]==1989 and proof["priorMembersPreserved"]==1988
              and proof["allOtherMemberBytesExact"] and proof["manifestFlagsPreserved"])
    archive=Path(proof["candidate"])
    if not required or proof["bytes"]!=769356800 or archive.stat().st_size!=proof["bytes"] or sha(archive)!=RETURN_ARCHIVE:
        raise ValueError("The repacked archive does not match the fifteen-body evidence.")
    stage=destination.with_name("stage-continuous-round-"+uuid.uuid4().hex);stage.mkdir()
    for row in manifest["files"]:
        path=stage/row["source"];path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(old[row["target"]])
    for rel in ("installer/install.py","installer/transaction_engine.py","LICENSE"):
        (stage/rel).parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(parent/rel,stage/rel)
    here=Path(__file__).resolve().parent
    patch=here/"Cqc-Continuous-Rehearsal.patch"
    subprocess.run(["git","apply","--no-index","--whitespace=error",str(patch)],check=True,cwd=stage)
    changed=set()
    for row in manifest["files"]:
        path=stage/row["source"]
        if path.read_bytes()!=old[row["target"]]:
            changed.add(row["target"]);row.update(size=path.stat().st_size,sha256=sha(path))
    if changed!=CHANGED:raise ValueError("Counter trial changed an unexpected file.")
    if sha(stage/"core/GameDir/mod/nlab/NativeCqcTraining.lua")!="ec0c72f180e176aee58ad9e51595b11abfa1950085eeffe626e84c05f6af9dcb":
        raise ValueError("Unexpected assembled controller.")
    suite=runpy.run_path(str(here/"Test-Continuous-Controller.py"))["run"]
    result=suite(stage,facing,previous,placement,opening,reply,returns,lua_libs)
    write_json(stage/"SCENE-REGRESSION.json",result)
    dependency.update(bytes=proof["bytes"],sha256=RETURN_ARCHIVE)
    write_json(stage/"scene-runtime.json",dict(version=VERSION,parentSha256=PARENT_MANIFEST,patchSha256=sha(patch),
               files=manifest["files"],localDependencies=manifest["localDependencies"],nativeAcceptance=False))
    manifest.update(version=VERSION,sourceTreeSha256=sha(stage/"scene-runtime.json"))
    write_json(stage/"installer/package-manifest.json",manifest)
    (stage/"VERSION").write_bytes((VERSION+"\n").encode())
    (stage/"README.md").write_bytes(("# Command 1 punch and counterstrike\n\n"
        "On Command 1, run `cqc_punch_counter` for four alternating rounds with two pairs of soldiers. "
        "Each pair walks to its station and takes the next move’s own starting stance. The two partners play the punch, counterstrike and stagger from the low-morale scene. "
        "Each soldier plays one continuous forward motion for the complete round and then holds the other role’s opening pose. Both participants walk back onto their marks within the same motion. The scene uses the marks the soldiers actually reached. The two stations progress independently, and each soldier changes roles on the same side.\n\n"
        "Use `cqc_punch` for the single punch, `cqc_arm_check` for one standing arm check or `cqc_four` for throws. "
        "Use `cqc_stop` to end any drill. The installer expects the private fifteen-motion archive identified in the manifest. "
        "The planting and standing poses have been checked on the decoded soldier meshes. Command 1 facing, contact, planted steps and return to duty still need live verification.\n").encode())
    _,checked,files=tools["load_release"](engine,stage);assert checked==manifest and len(files)==21
    verification=dict(version=VERSION,status="PRIVATE_CONTINUOUS_CQC_VERIFIED_OFFLINE",command="cqc_punch_counter",
        changedLua=sorted(changed),unchangedLua=20,manifestSHA256=sha(stage/"installer/package-manifest.json"),
        parentManifestSHA256=PARENT_MANIFEST,archiveSHA256=RETURN_ARCHIVE,archiveBytes=proof["bytes"],
        regressionSHA256=sha(stage/"SCENE-REGRESSION.json"),gameRun=False,installed=False)
    write_json(stage/"SCENE-TRIAL-VERIFIED.json",verification)
    stage.rename(destination)
    return verification

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("parent","destination","archive_receipt","facing","previous","placement","opening","reply","returns","lua_libs"):
        p.add_argument(name,type=Path)
    print(json.dumps(build(**vars(p.parse_args())),indent=2))
