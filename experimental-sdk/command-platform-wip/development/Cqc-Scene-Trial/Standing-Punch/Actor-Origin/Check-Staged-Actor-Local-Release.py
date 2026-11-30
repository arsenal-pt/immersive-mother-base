"""Check the actual staged release against its parent and validated motion/controller pairing."""
import hashlib
import json
from pathlib import Path
import sys


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def check(parent, stage, inputs_path, expected_report, destination):
    inputs=load(inputs_path)
    for key in ("archiveProof","bodyBindings","controllerBindings","functionalCheck","bankReadback"):
        item=inputs[key]
        assert sha(Path(item["path"]))==item["sha256"]
    archive=load(Path(inputs["archiveProof"]["path"]))
    fixture=Path(inputs["fixtureRoot"])
    parent_file=parent/"installer/package-manifest.json"
    actual_file=stage/"installer/package-manifest.json"
    a,b=load(parent_file),load(actual_file)
    report_path=stage/"SCENE-TRIAL-VERIFIED.json"
    assert sha(parent_file)=="59bab68cbb98d724ba069036b24958c05680bd92318ffd058de939088f70341e"
    assert sha(report_path)==expected_report
    report=load(report_path)
    assert report["version"]==b["version"]=="1.0.0-scene.22" and report["manifestSha256"]==sha(actual_file)
    assert not report["installed"] and not report["nativeAccepted"] and b["nativeAcceptance"] is False
    original, actual = a["files"], b["files"]
    assert len(original)==len(actual)==21
    changed=[]
    for old, new in zip(original,actual):
        path=Path(new["source"])
        assert old["source"]==new["source"] and old["target"]==new["target"]
        assert sha(parent/path)==old["sha256"]
        assert sha(stage/path)==sha(fixture/path)==new["sha256"]
        assert (stage/path).stat().st_size==new["size"]
        if old!=new:
            assert {k:v for k,v in old.items() if k not in ("size","sha256")}=={k:v for k,v in new.items() if k not in ("size","sha256")}
            changed.append(new["source"])
    assert changed==["core/GameDir/mod/nlab/NativeCqcTraining.lua"]
    aa,bb=a["localDependencies"],b["localDependencies"]
    assert set(aa)==set(bb)=={"master/0/00.dat","mod/nlab/native-staff-names.lua"}
    assert aa["mod/nlab/native-staff-names.lua"]==bb["mod/nlab/native-staff-names.lua"]
    assert bb["master/0/00.dat"]=={"sha256":archive["candidateSHA256"],"bytes":archive["bytes"]}
    assert archive["candidateSHA256"]==report["archiveSHA256"]=="ac2fab8ed7ebd762af6b2ca3835b0e9056deecb51941962a1e7b6f5c9dde7f87"
    assert Path(report["archiveFile"]).samefile(archive["candidate"])
    assert sha(stage/"scene-runtime.json")==b["sourceTreeSha256"]
    for name in ("installer/install.py","installer/transaction_engine.py","LICENSE"):
        assert sha(parent/name)==sha(stage/name)
    for kind,file in {"archiveProof":"ARCHIVE","functionalCheck":"FUNCTIONAL-CHECK","bodyBindings":"BODY-BINDINGS",
                      "controllerBindings":"CONTROLLER-BINDINGS","bankReadback":"BANK-READBACK"}.items():
        assert sha(stage/("ACTOR-LOCAL-"+file+".PRIVATE.json"))==inputs[kind]["sha256"]
    evidence=dict(version=b["version"],manifestSha256=sha(actual_file),privateProofSha256=expected_report,
                  matchedControllerSha256=sha(stage/changed[0]),changedScripts=changed,unchangedScripts=20,
                  archiveSHA256=archive["candidateSHA256"],unchangedArchiveMembers=archive["unchangedMembers"],
                  motionBankReadback=inputs["bankReadback"]["sha256"],walkRegression=inputs["functionalCheck"]["sha256"],
                  nativeRun=False,installed=False)
    with destination.open("x",encoding="utf-8") as out:
        json.dump(evidence,out,indent=2)
        out.write("\n")
    print(sha(destination), json.dumps(evidence))


if __name__=="__main__":
    check(Path(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4],Path(sys.argv[5]))
