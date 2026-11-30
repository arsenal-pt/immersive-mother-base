"""Prepare and exercise the normal three-drill launcher against the exact walked-exchange release."""
from pathlib import Path
import ast
import hashlib
import json
import runpy
import shutil
import sys
import uuid

OLD_LAUNCH = "c4b8befb23abaca2fad2d6dbf2ca684c12f2bca9f8ae88cd7ce4e519238dfc9a"
OLD_OBSERVE = "814d201c149cae73534b59b6732de4ed04e9cbc446e384691ebeee48994f2fa0"
OLD_MANIFEST = "8070a50aca7a8123ededa408674d7306d595436d88c9ec2c799bb3e7d31f9200"
OLD_REPORT = "6e331e58b0eb320e42340852d27d966bbf9f87ee67bc9fa6d631b5b6fabc447c"


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def one(source, old, new):
    if source.count(old)!=1:
        raise ValueError("Missing reviewed source boundary: "+old[:72])
    return source.replace(old,new)


def methods(source):
    return {node.name:ast.dump(node,include_attributes=False) for node in ast.parse(source).body if isinstance(node,ast.FunctionDef)}


def prepare(parent, prior, package, directory):
    if directory.exists():
        raise FileExistsError(directory)
    before_launch = prior/"Trial-Receiver-Clearance.py"
    before_observer = prior/"Observe-Training.py"
    assert sha(before_launch)==OLD_LAUNCH and sha(before_observer)==OLD_OBSERVE
    receipt = package/"SCENE-TRIAL-VERIFIED.json"
    report=json.loads(receipt.read_bytes())
    assert report["parentManifest"]==OLD_MANIFEST and report["previousClearanceReport"]==OLD_REPORT
    assert report["manifestSha256"]==sha(package/"installer/package-manifest.json")
    assert report["controllerReceipt"]==sha(package/"SCENE-REGRESSION.json") and report["drillChecks"]==sha(package/"TRAINING-EXCHANGE-CHECKS.PRIVATE.json")
    assert report["archiveReusedFromParent"] and report["changedLua"]==1 and report["unchangedLua"]==20
    old_source=before_launch.read_text("utf-8")
    launch=one(old_source,'WORK.parent / "scene.15"','WORK.parent / "scene.16"')
    launch=one(launch,'1.0.0-scene.15','1.0.0-scene.16')
    launch=one(launch,'sc15play-20261119','sc16walk-20261119')
    launch=one(launch,OLD_MANIFEST,report["manifestSha256"])
    launch=one(launch,OLD_REPORT,sha(receipt))
    launch=one(launch,'PRIVATE_TRAINING_RECEIVER_CLEARANCE_STAGED',report["status"])
    launch=one(launch,'report["unchangedLua"] == 21 and report["changedLua"] == 0 and report["parentArchivePinRejected"] is True',
                      'report["unchangedLua"] == 20 and report["changedLua"] == 1 and report["archiveReusedFromParent"] is True')
    launch=one(launch,'    read(PACKAGE / "PREIMPACT-QA.PRIVATE.json"',
                      '    read(PACKAGE / "RETURN-WALK-QA.PRIVATE.json", report["exchangeReceipt"])\n'
                      '    read(PACKAGE / "TRAINING-EXCHANGE-CHECKS.PRIVATE.json", report["drillChecks"])\n'
                      '    read(PACKAGE / "PREIMPACT-QA.PRIVATE.json"')
    old_observer=before_observer.read_text("utf-8")
    table='    "1.0.0-scene.15": {'
    profile = f'''    "1.0.0-scene.16": {{
        "case": Path("E:/MGSV Modding/Private-Trials/sc16walk-20261119"),
        "status": "{report['status']}",
        "manifest": "{report['manifestSha256']}",
        "controller": "{report['controllerReceipt']}",
    }},
'''
    observer=one(old_observer,table,profile+table)
    observer=observer.replace('"1.0.0-scene.15")','"1.0.0-scene.15", "1.0.0-scene.16")')
    observer=one(observer,'if manifest["version"] == "1.0.0-scene.15":','if manifest["version"] in ("1.0.0-scene.15", "1.0.0-scene.16"):')
    marker='    controller = json.loads(proof_file.read_bytes())'
    observer=one(observer,marker,'''    if manifest["version"] == "1.0.0-scene.16":
        for filename, field in (("RETURN-WALK-QA.PRIVATE.json","exchangeReceipt"), ("TRAINING-EXCHANGE-CHECKS.PRIVATE.json","drillChecks")):
            if sha(package/filename) != receipt[field]:
                raise ValueError("Walked role exchange evidence differs at " + filename)
'''+marker)
    old_funcs, new_funcs = methods(old_source),methods(launch)
    assert old_funcs.keys()==new_funcs.keys() and [k for k in old_funcs if old_funcs[k]!=new_funcs[k]]==["load"]
    assert methods(old_observer)["review_terminal"]==methods(observer)["review_terminal"]
    temp=directory.with_name("launcher-work-"+uuid.uuid4().hex)
    temp.mkdir(parents=True)
    for name in ("KICK-HANDOFF-MARKS.PRIVATE.json","Review-Counter-Session.py","Review-Kick-Session.py","Review-Walked-Punch-Session.py"):
        shutil.copyfile(prior/name,temp/name)
    lp=temp/"Trial-Walked-Role-Exchange.py"
    op=temp/"Observe-Training.py"
    lp.write_text(launch,encoding="utf-8")
    op.write_text(observer,encoding="utf-8")
    runner=runpy.run_path(str(lp));watch=runpy.run_path(str(op))
    assert runner["PACKAGE"]==package and watch["PACKAGES"][report["version"]]["case"]==runner["CASE"]
    base,_,_,_,manifest,originals,_=runner["load"]()
    assert len(originals)==len(manifest["files"])==21 and runner["CASE"].parent==base.OUTPUT_ROOT
    archive=Path(report["archiveFile"])
    assert watch["check_payload"](package,package/"core/GameDir",archive)==report
    try:
        watch["check_payload"](package,parent/"core/GameDir",archive)
    except ValueError as error:
        assert "NativeCqcTraining.lua" in str(error), str(error)
    else:
        raise ValueError("Prior controller accepted")
    results=dict(status="PRIVATE_WALKED_EXCHANGE_LAUNCHER_VERIFIED_OFFLINE",version=manifest["version"],
                 manifestSha256=report["manifestSha256"],reportSha256=sha(receipt),launcherSha256=sha(lp),observerSha256=sha(op),
                 previousControllerRejected=True,archiveSha256=report["archiveSHA256"],walkedExchange=report["exchangeReceipt"],
                 currentDrills=report["drillChecks"],gameLaunched=False,installed=False,nativeGameplay=False)
    (temp/"WALKED-EXCHANGE-LAUNCHER.PRIVATE.json").write_text(json.dumps(results,indent=2)+"\n",encoding="utf-8")
    temp.rename(directory)
    print(results["status"],results["launcherSha256"],results["observerSha256"])


if __name__=="__main__":
    prepare(*(Path(arg).resolve() for arg in sys.argv[1:]))
