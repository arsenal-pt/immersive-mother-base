"""Stage the private, opt-in Command counter session with its verified archive and installer."""
from pathlib import Path
import argparse
import hashlib
import json
import runpy
import shutil
import uuid


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def write(path,value):
    with path.open("xb") as stream:
        stream.write((json.dumps(value,ensure_ascii=False,indent=2)+"\n").encode())


def require(condition,message):
    if not condition:
        raise ValueError(message)


def stage(parent,candidate,archive_file,controller_file,out):
    require(not out.exists(),"A new private package destination is required")
    require(sha(parent/"installer/package-manifest.json")=="6e534e860f6e9466ad769919c6de5d5a5b76ac152134380642a1be14dc7fa294",
            "Reviewed scene.8 parent manifest")
    install=parent/"installer/install.py"
    require(sha(install)=="5347384bd948068776729210f307b987c226c0e8b63c5859ba01b2a6d0326a12","Reviewed transaction installer")
    loader=runpy.run_path(str(install))
    engine=loader["load_engine"](parent/"installer/transaction_engine.py")
    _,manifest,previous=loader["load_release"](engine,parent)
    require(manifest["version"]=="1.0.0-scene.8" and len(previous)==21,"Current normal package entry point")
    archive=read(archive_file)
    require(archive["status"]=="PRIVATE_COUNTER_09_ARCHIVE_VERIFIED" and archive["membersReopened"]==1989 and
            archive["priorMembersPreserved"]==1987 and archive["manifestFlagsPreserved"] and archive["allMemberOrdinalsExact"],
            "Complete reopened private game archive")
    archive_dep=manifest["localDependencies"]["master/0/00.dat"]
    require(archive["inputSha256"]==archive_dep["sha256"] and archive["allOtherMemberBytesExact"],"Owned parent dependencies")
    dat=Path(archive["candidate"])
    require(sha(dat)==archive["candidateSHA256"] and dat.stat().st_size==archive["bytes"],"Current physical trial archive")
    verified=read(controller_file)
    require(verified["status"]=="COMMAND_COUNTER_CONTROLLER_VERIFIED_OFFLINE" and len(verified["luaSHA256"])==21,
            "Controller, profile and regressions")
    require(verified["soldierPackageSha256"]==archive["inputFpkSha256"] and
            verified["routePackageSha256"]==archive["newRouteFpkSha256"],"Reviewed actor and route bindings")
    tmp=out.with_name("station-stage-"+uuid.uuid4().hex)
    tmp.mkdir()
    expected={}
    for row in manifest["files"]:
        target=row["target"]
        source=candidate/row["source"]
        data=source.read_bytes()
        value=hashlib.sha256(data).hexdigest()
        require(verified["luaSHA256"][target]==value,"Verified runtime Lua "+target)
        row.update(size=len(data),sha256=value)
        expected[target]=data
        dst=tmp/row["source"]
        dst.parent.mkdir(parents=True,exist_ok=True)
        dst.write_bytes(data)
    changed=sorted(n for n in expected if expected[n]!=previous[n])
    require(changed==["mod/modules/NpcLife.lua","mod/nlab/NativeCqcTraining.lua"],"The private opt-in changes exactly its two normal entry points")
    (tmp/"installer").mkdir(exist_ok=True)
    for name in ["installer/install.py","installer/transaction_engine.py","LICENSE"]:
        shutil.copyfile(parent/name,tmp/name)
    version="1.0.0-scene.9"
    archive_dep.update(bytes=archive["bytes"],sha256=archive["candidateSHA256"])
    write(tmp/"scene-runtime.json",dict(version=version,parentSha256=sha(parent/"installer/package-manifest.json"),
        archiveProofSha256=sha(archive_file),controllerProofSha256=sha(controller_file),
        files=manifest["files"],localDependencies=manifest["localDependencies"],nativeAcceptance=False))
    manifest.update(version=version,sourceTreeSha256=sha(tmp/"scene-runtime.json"))
    write(tmp/"installer/package-manifest.json",manifest)
    shutil.copyfile(controller_file,tmp/"SCENE-REGRESSION.json")
    (tmp/"VERSION").write_text(version+"\n",encoding="utf8")
    (tmp/"README.md").write_text(
        "# Command 1 counter training\n\n"
        "This private trial adds the opt-in `cqc_grounded_counter` command at Command 1. Two pairs walk to their own marks. "
        "Each pair runs four forward rounds with alternating roles. `cqc_stop` ends the drill. "
        "The current player save and ordinary duties supply the participants.\n\n"
        "The controller, route archive and authored actions passed offline checks. The actual Command observation and "
        "player-visible facing, contact and recovery are required for gameplay acceptance.\n",encoding="utf8")
    _,reopened,payload=loader["load_release"](engine,tmp)
    require(reopened==manifest and payload==expected,"Installer must reopen the exact staged package")
    report=dict(status="PRIVATE_COUNTER_DIAGNOSTIC_STAGED",version=version,command="cqc_grounded_counter",
                manifestSha256=sha(tmp/"installer/package-manifest.json"),archiveSHA256=archive["candidateSHA256"],
                archiveBytes=archive["bytes"],archiveFile=dat.as_posix(),controllerReceipt=sha(controller_file),
                changedLua=changed,unchangedLua=19,nativeAccepted=False,installed=False)
    write(tmp/"SCENE-TRIAL-VERIFIED.json",report)
    tmp.rename(out)
    print(report["status"],report["manifestSha256"],report["archiveSHA256"])


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("parent","candidate","archive_file","controller_file","out"):
        p.add_argument(key,type=Path)
    stage(**vars(p.parse_args()))
