"""Stage the packed kick receiver clearance while preserving the complete scene.14 controller and route set."""
from pathlib import Path
import hashlib
import json
import runpy
import shutil
import sys
import uuid


VERSION = "1.0.0-scene.15"
PARENT_MANIFEST = "4075606762f2b58f20540a4a9394416ba9dceff0365d95d1f391298a1cd518d1"
PARENT_REPORT = "45cf0d093b4c97d5df99a24c50e6ad1def6a0f42061ae96ee7f0a2e4595bf97e"
BASE_ARCHIVE = "a339d892039135778ac8b838451457fedb7883368f7e3da9c6fa096f0449e21b"
CONTROL = "dccece3de8709a31e264de9f46c1695814d4d4c7a5b796ff84906b4460d7a50a"
BODY = "82c4a2294e8653f600c06538060cd04ddfe775764ea9e3f25ea2d6f4a0a510c5"


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def get(path):
    return json.loads(path.read_bytes())


def write(path,value):
    with path.open("x",encoding="utf8",newline="\n") as dest:
        json.dump(value,dest,indent=2)
        dest.write("\n")


def check(condition,reason):
    if not condition:
        raise ValueError(reason)


def stage(previous, acceptance, archive_proof, gameplay_readiness, output):
    check(not output.exists() and sha(previous/"installer/package-manifest.json")==PARENT_MANIFEST
          and sha(previous/"SCENE-TRIAL-VERIFIED.json")==PARENT_REPORT,"Expected accepted private scene.14")
    old=get(previous/"SCENE-TRIAL-VERIFIED.json")
    check(old["archiveSHA256"]==BASE_ARCHIVE and old["controllerReceipt"]==CONTROL,"Parent controller and game archive")
    review, archive, readiness=get(acceptance),get(archive_proof),get(gameplay_readiness)
    check(readiness["stagedManifest"]==PARENT_MANIFEST and readiness["audienceCasesVerified"]==9
          and readiness["groundedMatchedEnds"]==64 and readiness["punchRoundsPerPair"]==4,
          "Three normal paired drills on the identical Lua scripts")
    check(archive["status"]=="PRIVATE_RECEIVER_CLEARANCE_ARCHIVE_VERIFIED" and archive["parentSha256"]==BASE_ARCHIVE
          and archive["acceptanceSha256"]==sha(acceptance) and archive["bodySha256"]==review["bodySha256"]==BODY
          and archive["inputFpkSha256"]==review["newFpkSha256"] and archive["unchangedMembers"]==1988
          and archive["allMemberOrdinalsExact"] and archive["manifestFlagsPreserved"]
          and archive["unchangedRouteBank"]=="16d3779a26d0244101d8987e5e650ef29352f0fc0a339f355ef893004d130b4b",
          "Reopened route and motion hierarchy")
    check(sha(previous/"installer/install.py")=="5347384bd948068776729210f307b987c226c0e8b63c5859ba01b2a6d0326a12","Reviewed installer")
    driver=runpy.run_path(str(previous/"installer/install.py"))
    engine=driver["load_engine"](previous/"installer/transaction_engine.py")
    _,manifest,old_payload=driver["load_release"](engine,previous)
    check(len(old_payload)==21 and manifest["version"]=="1.0.0-scene.14","Complete parent controller")
    game=Path(archive["candidate"])
    with driver["readonly_dependency"](game) as reader:
        binding={"sha256":hashlib.file_digest(reader,"sha256").hexdigest(),"bytes":game.stat().st_size}
    check(binding=={"bytes":archive["bytes"],"sha256":archive["candidateSHA256"]} and binding["sha256"]!=BASE_ARCHIVE,
          "Final physical dependency")
    scratch=output.with_name("clearance-stage-"+uuid.uuid4().hex)
    (scratch/"installer").mkdir(parents=True)
    proof_files={ "SCENE-REGRESSION.json":CONTROL, "FOOTWORK-QA.PRIVATE.json":old["footworkReceipt"],
       "PUNCH-QA.PRIVATE.json":old["punchReceipt"], "KICK-QA.PRIVATE.json":old["kickReceipt"],
       "RECEIVER-QA.PRIVATE.json":old["receiverReceipt"], "MUSTER-QA.PRIVATE.json":old["musterReceipt"],
       "TRAINING-HANDOFF-QA.PRIVATE.json":old["extraReceipt"], "AUDIENCE-QA.PRIVATE.json":old["audienceReceipt"],
       "AUDIENCE-STATIONS-QA.PRIVATE.json":old["stationReceipt"], "AUDIENCE-SEATS.PRIVATE.json":old["seatReceipt"],
       "AUDIENCE-ROUTES.PRIVATE.json":old["routeReceipt"] }
    for name,expected in proof_files.items():
        check(sha(previous/name)==expected,"Parent evidence "+name)
        shutil.copyfile(previous/name,scratch/name)
    for name in ["LICENSE","installer/install.py","installer/transaction_engine.py"]:
        shutil.copyfile(previous/name,scratch/name)
    for row in manifest["files"]:
        source=previous/row["source"]
        check(source.read_bytes()==old_payload[row["target"]],"Parent payload "+row["target"])
        destination=scratch/row["source"]
        destination.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,destination)
    shutil.copyfile(acceptance,scratch/"PREIMPACT-QA.PRIVATE.json")
    manifest["localDependencies"]["master/0/00.dat"]=binding
    write(scratch/"scene-runtime.json",dict(version=VERSION,parentManifest=PARENT_MANIFEST,controllerProofSha256=CONTROL,
          receiverClearanceReview=sha(acceptance),archiveProof=sha(archive_proof),files=manifest["files"],
          localDependencies=manifest["localDependencies"],nativeAccepted=False))
    manifest.update(version=VERSION,sourceTreeSha256=sha(scratch/"scene-runtime.json"))
    write(scratch/"installer/package-manifest.json",manifest)
    (scratch/"VERSION").write_text(VERSION+"\n",encoding="utf8")
    (scratch/"README.md").write_text("# Command 1 training\n\nTwo pairs train with the grounded counter, standing punch "
        "or paired kick. Nearby available staff can walk over to watch. The kick receiver lifts his right foot during "
        "the sweep before impact. Use `cqc_grounded_counter`, `cqc_punch_counter` or `cqc_kick_cycle` for a trial, "
        "and `cqc_stop` to finish early. In-game presentation still needs review.\n",encoding="utf8")
    _,actual,contents=driver["load_release"](engine,scratch)
    check(actual==manifest and contents==old_payload,"Identical installed Lua inventory")
    result=dict(old,status="PRIVATE_TRAINING_RECEIVER_CLEARANCE_STAGED",version=VERSION,
                manifestSha256=sha(scratch/"installer/package-manifest.json"),archiveSHA256=binding["sha256"],
                archiveBytes=binding["bytes"],archiveFile=game.as_posix(),archiveProofSha256=sha(archive_proof),
                previousControllerTrials=sha(gameplay_readiness),clearanceReceipt=sha(acceptance),
                previousBankReceipt=old["bankReceipt"],bankReceipt=review["bankReceiptSha256"],parentManifest=PARENT_MANIFEST,
                changedLua=0,unchangedLua=21,parentArchivePinRejected=True,installed=False,nativeAccepted=False)
    write(scratch/"SCENE-TRIAL-VERIFIED.json",result)
    scratch.rename(output)
    print(VERSION,result["manifestSha256"],binding["sha256"])


if __name__=="__main__":
    stage(*(Path(p).resolve() for p in sys.argv[1:]))
