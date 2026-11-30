"""Stage the verified deck-fitted motion bank with scene.6's existing ordinary Command controller."""
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import sys
import uuid

VERSION="1.0.0-scene.7"
PARENT="d66a116f9a7da874672a5f76e93b5af93d8fa7fcfdf25e7685fcdd003a971950"
OLD_ARCHIVE="70f9790aeae9606b817441ec84122bdc0d3fbbd1f489e90aed774e295d2fa7c3"
NEW_BANK="87fa5411344184a8c85a4b66c86dc1c18264b55a832d6793164746f4e3f6e561"


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def save(path,value):
    path.write_bytes((json.dumps(value,ensure_ascii=False,indent=2)+"\n").encode())


def main(parent, out, archive_receipt, mesh_receipt, *fixture_args):
    assert len(fixture_args)==7 and not out.exists() and parent not in out.parents
    proof=json.loads(archive_receipt.read_bytes())
    assert proof["status"]=="PRIVATE_FITTED_MOTION_ARCHIVE_VERIFIED"
    assert proof["inputSha256"]==OLD_ARCHIVE and proof["inputFpkSha256"]==NEW_BANK
    assert (proof["membersReopened"],proof["priorMembersPreserved"])==(1989,1988)
    assert proof["allOtherMemberBytesExact"] and proof["manifestFlagsPreserved"]
    archive=Path(proof["candidate"])
    assert archive.stat().st_size==proof["bytes"] and sha(archive)==proof["candidateSHA256"]
    assert sha(parent/"installer/package-manifest.json")==PARENT
    installer=parent/"installer/install.py"
    assert sha(installer)=="5347384bd948068776729210f307b987c226c0e8b63c5859ba01b2a6d0326a12"
    tools=runpy.run_path(str(installer))
    engine=tools["load_engine"](parent/"installer/transaction_engine.py")
    _,manifest,old=tools["load_release"](engine,parent)
    assert len(old)==21 and manifest["version"]=="1.0.0-scene.6"
    stage=out.with_name("stage-fitted-"+uuid.uuid4().hex)
    stage.mkdir()
    for file in manifest["files"]:
        dst=stage/file["source"]
        dst.parent.mkdir(exist_ok=True,parents=True)
        dst.write_bytes(old[file["target"]])
    for name in ("installer/install.py","installer/transaction_engine.py","LICENSE"):
        (stage/name).parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(parent/name,stage/name)
    needed=manifest["localDependencies"]["master/0/00.dat"]
    assert needed["sha256"]==OLD_ARCHIVE
    needed.update(bytes=proof["bytes"],sha256=proof["candidateSHA256"])
    runtime=dict(version=VERSION,parentSha256=PARENT,archiveProofSha256=sha(archive_receipt),
                 contactProofSha256=sha(mesh_receipt),files=manifest["files"],
                 localDependencies=manifest["localDependencies"],nativeAcceptance=False)
    save(stage/"scene-runtime.json",runtime)
    manifest.update(version=VERSION,sourceTreeSha256=sha(stage/"scene-runtime.json"))
    save(stage/"installer/package-manifest.json",manifest)
    (stage/"VERSION").write_text(VERSION+"\n", encoding="utf8")
    (stage/"README.md").write_text("# Command 1 punch and counterstrike\n\n"
        "Run `cqc_punch_counter` on Command 1 for four alternating rounds at both stations. "
        "Each pair walks to its marks and each soldier plays one forward punch, counter and return. "
        "The soldiers exchange roles at the marks. This private build adjusts each boot's height during the strike and stagger. "
        "Use `cqc_stop` to end the rehearsal. The installer needs the private game archive listed in its manifest. "
        "The source mesh and ordinary-command fixture have been checked. In-game footage is pending.\n",encoding="utf8")
    fixture=parent.parent/"Test-Continuous-Controller.py"
    result=runpy.run_path(str(fixture))["run"](stage,*fixture_args)
    save(stage/"SCENE-REGRESSION.json",result)
    _, checked, livefiles=tools["load_release"](engine,stage)
    assert checked==manifest and livefiles==old
    verify=dict(version=VERSION,status="PRIVATE_FITTED_ROUND_VERIFIED_OFFLINE",command="cqc_punch_counter",
        unchangedLua=21,changedLua=[],archiveSHA256=sha(archive),archiveBytes=proof["bytes"],
        manifestSHA256=sha(stage/"installer/package-manifest.json"),parentManifestSHA256=PARENT,
        regressionSHA256=sha(stage/"SCENE-REGRESSION.json"),meshEvidence=sha(mesh_receipt),
        installed=False,gameRun=False)
    save(stage/"SCENE-TRIAL-VERIFIED.json",verify)
    stage.rename(out)
    print(json.dumps(verify))


if __name__=="__main__":
    main(*(Path(a).resolve() for a in sys.argv[1:]))
