"""Stage the reviewed standing-punch controller against the unchanged Command 1 training package."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import shutil
from uuid import uuid4

VERSION = "1.0.0-scene.19"
PARENT = "8a3005374cf8bb332e3dd5c9617b52ddc6285d2ee75a1fe5cbcfa9ab828503ca"
PARENT_REPORT = "ca20c086dcbab050c1a1fb3ca0856cb97226e19857d90d98d6b3833f761cefb2"
ARCHIVE = "151b3fb86debe5a4e49ea7aa9e1033ed83078fe787928be08c9f893a5d7bf67f"
CHANGED = {"mod/nlab/NativeCqcTraining.lua"}
ORDER = ["arm_check_cycle", "punch_counter", "kick_cycle", "grounded_counter"]
def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()
def read(path):
    return json.loads(path.read_bytes())
def save(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

def stage(parent, candidate, receipt, output):
    if output.exists():
        raise FileExistsError(output)
    assert digest(parent/"SCENE-TRIAL-VERIFIED.json") == PARENT_REPORT
    assert digest(parent/"installer/package-manifest.json") == PARENT
    old = read(parent/"SCENE-TRIAL-VERIFIED.json")
    accepted = read(receipt)
    assert accepted["status"] == "STANDING_PUNCH_CADENCE_CHECKED" and accepted["nativeGameplay"] is False
    assert accepted["classes"] == ORDER and accepted["roundsPerPair"] == 4 and accepted["cyclesPerPair"] == 2
    assert accepted["ownedMatchedHolds"] and accepted["otherDrillsPreserved"]
    assert accepted["requiresNativeVisualReview"] is True
    assert set(accepted["changedLua"]) == CHANGED
    for row in accepted["evidence"]:
        assert digest(Path(row["path"])) == row["sha256"]
    driver = runpy.run_path(str(parent/"installer/install.py"))
    engine = driver["load_engine"](parent/"installer/transaction_engine.py")
    _, manifest, originals = driver["load_release"](engine,parent)
    assert len(originals) == 21
    archive = Path(old["archiveFile"])
    binding = manifest["localDependencies"]["master/0/00.dat"]
    assert old["archiveSHA256"] == binding["sha256"] == ARCHIVE
    assert archive.stat().st_size == binding["bytes"] == old["archiveBytes"]
    assert digest(archive) == ARCHIVE
    temp = output.with_name("stage-punch-cadence-" + uuid4().hex)
    temp.mkdir(parents=True)
    shutil.copytree(parent/"installer",temp/"installer")
    shutil.copyfile(parent/"LICENSE",temp/"LICENSE")
    for item in parent.glob("*.PRIVATE.json"):
        shutil.copyfile(item,temp/item.name)
    shutil.copyfile(receipt,temp/"PUNCH-CADENCE.PRIVATE.json")
    summary = {"version": VERSION, "parentControllerReceipt":old["controllerReceipt"],
               "shiftTrainingReceipt":old["shiftTrainingReceipt"], "punchCadenceReceipt":digest(receipt),
               "luaSHA256":{}, "nativeGameplay":False}
    for row in manifest["files"]:
        target = row["target"]
        source = candidate if target in CHANGED else parent/row["source"]
        data = source.read_bytes()
        signature = hashlib.sha256(data).hexdigest()
        if target in CHANGED:
            assert data != originals[target] and signature == accepted["changedLua"][target]
            row.update(size=len(data), sha256=signature)
        else:
            assert data == originals[target]
        summary["luaSHA256"][target] = signature
        dst = temp/row["source"]
        dst.parent.mkdir(parents=True,exist_ok=True)
        dst.write_bytes(data)
    save(temp/"SCENE-REGRESSION.json",summary)
    runtime = read(parent/"scene-runtime.json")
    runtime.update(version=VERSION, parentManifest=PARENT, files=manifest["files"],
                   controllerProofSha256=digest(temp/"SCENE-REGRESSION.json"),
                   punchCadence=digest(receipt), nativeAccepted=False)
    save(temp/"scene-runtime.json",runtime)
    manifest.update(version=VERSION,sourceTreeSha256=digest(temp/"scene-runtime.json"))
    save(temp/"installer/package-manifest.json",manifest)
    (temp/"VERSION").write_text(VERSION+"\n",encoding="utf-8")
    (temp/"README.md").write_text(
        "# Command 1 training\n\n"
        "In the standing-punch drill, the next round can proceed on the ordinary update once both partners finish their motions and pass their mark checks. "
        "On Command Platform 1, `cqc_shift_trial` arms one daytime rotation of arm check, standing punch, kick and grounded counter. "
        "Four eligible soldiers train in two pairs. The next class can begin after 20 real minutes. "
        "Muster, gatherings and service needs take priority. `cqc_stop` cancels an armed trial. "
        "The four individual rehearsal commands remain available. Visual gameplay review is pending.\n",
        encoding="utf-8")
    _, reopened, payload = driver["load_release"](engine,temp)
    assert reopened == manifest and payload.keys() == originals.keys()
    assert {k for k in payload if payload[k] != originals[k]} == CHANGED
    assert all((parent/"installer"/name).read_bytes() == (temp/"installer"/name).read_bytes()
               for name in ("install.py","transaction_engine.py"))
    report = dict(old, status="PRIVATE_COMMAND_PUNCH_CADENCE_STAGED", version=VERSION,
                  parentManifest=PARENT,
                  manifestSha256=digest(temp/"installer/package-manifest.json"),
                  controllerReceipt=digest(temp/"SCENE-REGRESSION.json"),
                  controllerSha256=summary["luaSHA256"]["mod/nlab/NativeCqcTraining.lua"],
                  punchCadenceReceipt=digest(receipt), changedLua=1, unchangedLua=20,
                  archiveReusedFromParent=True, installed=False, nativeAccepted=False)
    save(temp/"SCENE-TRIAL-VERIFIED.json",report)
    temp.rename(output)
    return report

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("parent","candidate","receipt","output"):
        parser.add_argument(name,type=Path)
    result = stage(**vars(parser.parse_args()))
    print(result["version"], result["manifestSha256"])
