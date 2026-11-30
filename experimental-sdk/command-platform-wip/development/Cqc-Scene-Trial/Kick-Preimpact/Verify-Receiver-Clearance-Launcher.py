"""Verify the new physical receiver package and the same 21 controller scripts before a private game observation."""
from pathlib import Path
import ast
import hashlib
import json
import runpy
import sys


def require(condition,reason):
    if not condition:
        raise ValueError(reason)


def sha(file):
    with file.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def methods(file):
    return {node.name: ast.dump(node,include_attributes=False) for node in ast.parse(file.read_text('utf8')).body
            if isinstance(node,ast.FunctionDef)}


def verify(work, prior_work, previous, old_readiness, result):
    launcher = work/"Trial-Receiver-Clearance.py"
    native = runpy.run_path(str(launcher))
    observer = runpy.run_path(str(work/"Observe-Training.py"))
    base, _, _, _, manifest, originals, _ = native["load"]()
    pkg = native["PACKAGE"]
    report = native["get"](native["REPORT"],native["PROOF_SHA"])
    old = json.loads((previous/"installer/package-manifest.json").read_bytes())
    prior = json.loads(old_readiness.read_bytes())
    before = prior_work/"Trial-Training-Audience.py"
    require(sha(before)==prior["launcherSha256"] and prior["stagedManifest"]==report["parentManifest"]
            and prior["status"]=="PRIVATE_THREE_DRILL_AUDIENCE_LAUNCHER_VERIFIED_OFFLINE"
            and prior["audienceCasesVerified"]==9 and prior["groundedMatchedEnds"]==64
            and prior["punchRoundsPerPair"]==4 and len(prior["kickSessions"])==6 and prior["foreignRestoreRejected"],
            "Prior normal-game launcher, duty and three-drill checks")
    a,b = methods(before),methods(launcher)
    require(a.keys()==b.keys() and [k for k in a if a[k]!=b[k]]==["load"],"All install, restore and launch operations preserved")
    require(manifest["files"]==old["files"] and len(originals)==21 and manifest["version"]=="1.0.0-scene.15",
            "All old controller tests bind all 21 current modules")
    version=manifest["version"]
    require(observer["PACKAGES"][version]["case"]==native["CASE"] and native["CASE"].parent==base.OUTPUT_ROOT,
            "Distinct native transaction owner")
    file=Path(report["archiveFile"])
    require(observer["check_payload"](pkg,pkg/"core/GameDir",file)==report and file.parents[1]!=native["CASE"],"Proven private archive and scripts")
    prior_file=Path(json.loads((previous/"SCENE-TRIAL-VERIFIED.json").read_bytes())["archiveFile"])
    try:
        observer["check_payload"](pkg,pkg/"core/GameDir",prior_file)
    except ValueError as error:
        require("archive differs" in str(error),"Unexpected failure for old archive")
    else:
        raise ValueError("The preceding uncorrected receiver was accepted")
    current_observer = methods(work/"Observe-Training.py"); prior_observer=methods(prior_work/"Observe-Training.py")
    for k in ("audience_frame","review_terminal","terminal_reviewer"):
        require(current_observer[k]==prior_observer[k],"Motion and audience observation rules "+k)
    packet=json.loads((pkg/"PREIMPACT-QA.PRIVATE.json").read_bytes())
    require(packet["packedShoeReviewPassed"] and packet["allOtherBodiesIdentical"]
            and sha(pkg/"PREIMPACT-QA.PRIVATE.json")==report["clearanceReceipt"],
            "Fresh physical-body proof for the changed foot")
    data=dict(status="PRIVATE_RECEIVER_CLEARANCE_LAUNCHER_VERIFIED_OFFLINE",packageVersion=version,
              manifestSha256=report["manifestSha256"],archiveSha256=report["archiveSHA256"],unchangedLua=21,
              ordinaryDrills=["grounded_counter","punch_counter","kick_cycle"],twoCompleteRoleCyclesInRetainedController=True,
              previousReadinessSha256=sha(old_readiness),previousPackageRejected=True,
              archiveReceipt=report["archiveProofSha256"],clearanceReceipt=report["clearanceReceipt"],
              launcherSha256=sha(launcher),observerSha256=sha(work/"Observe-Training.py"),installed=False,nativeGameplay=False)
    with result.open("x",encoding="utf-8") as dest: json.dump(data,dest,indent=2)
    print(version,"all 21 controller files, receiver body, archive and retained drill verification passed")


if __name__=="__main__":
    verify(*(Path(a).resolve() for a in sys.argv[1:]))
