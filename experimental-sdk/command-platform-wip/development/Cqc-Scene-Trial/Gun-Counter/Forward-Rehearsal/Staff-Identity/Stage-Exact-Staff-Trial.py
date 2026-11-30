"""Build the private forward-counter rehearsal with lossless staff identities."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import uuid


VERSION = "1.0.0-scene.25"
BASE_BINDER = "77eedc5e5c20ef1cc0c8b15db747fdd2cb9e09c84551e3e95e2e9314e1235c8f"
STAFF_TARGET = "mod/modules/NpcLife.lua"
QA_FILE = "COUNTER-STAFF-IDENTITY-VERIFIED.PRIVATE.json"
SCOPE = ("The same stock motion, station routes and controller are used. The ordinary staff number now "
         "round-trips through both Lua save readers and the status writer for tracking the four returning soldiers. "
         "Game footage is still required to assess foot contact, facing, lean and movement continuity.")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    path.write_bytes((json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))


def stage(parent, work, destination):
    if destination.exists():
        raise FileExistsError(destination)
    parent_binder = parent.parent / "forward_counter_trial.py"
    if sha(parent_binder.read_bytes()) != BASE_BINDER:
        raise ValueError("The parent package verifier changed")
    base = runpy.run_path(str(parent_binder))
    report = base["check_sources"](parent, parent / "core/GameDir")
    parent_receipt = base["RECEIPT_SHA256"]
    installer = runpy.run_path(str(parent / "installer/install.py"))
    engine = installer["load_engine"](parent / "installer/transaction_engine.py")
    _, manifest, original = installer["load_release"](engine, parent)
    tree = base["evidence"](parent / "scene-runtime.json", report["treeSha256"])
    regression = base["evidence"](parent / "SCENE-REGRESSION.json", report["controllerReceipt"])
    qa_data = (work / QA_FILE).read_bytes()
    qa = json.loads(qa_data)
    formatter = work / "exact_staff_ids.py"
    if sha(formatter.read_bytes()) != qa["formatter"]:
        raise ValueError("The tested serializer correction changed")
    corrected = runpy.run_path(str(formatter))["corrected"](original[STAFF_TARGET])
    if not (qa["passed"] and qa["inputs"] == qa["jsonValuesExact"] == qa["jsonKeysExact"]
            == qa["luaLifeRoundTrips"] == qa["luaRankRoundTrips"] == 44 and qa["duplicateJsonKeys"] == 0
            and qa["exactCounterStaffFields"] == 164 and qa["staffFromSnapshot"] == 35
            and qa["counter"]["cyclesPerPair"] == 2 and qa["counter"]["actions"] == qa["counter"]["ownedEnds"] == 80
            and sha(original[STAFF_TARGET]) == qa["parentSource"] and sha(corrected) == qa["source"]
            and corrected == (work / "counter/NpcLife.lua").read_bytes() and not qa["nativeGameplay"]):
        raise ValueError("The exercised serializer and the package payload differ")
    stage_dir = destination.with_name(destination.name + "-staging-" + uuid.uuid4().hex)
    stage_dir.mkdir()
    for name in ("install.py", "transaction_engine.py"):
        (stage_dir / "installer").mkdir(exist_ok=True)
        shutil.copyfile(parent / "installer" / name, stage_dir / "installer" / name)
    shutil.copyfile(parent / "LICENSE", stage_dir / "LICENSE")
    for filename in base["FIELDS"]:
        if filename.startswith("FORWARD-COUNTER-"):
            shutil.copyfile(parent / filename, stage_dir / filename)
    (stage_dir / QA_FILE).write_bytes(qa_data)
    for entry in manifest["files"]:
        name = entry["target"]
        data = corrected if name == STAFF_TARGET else original[name]
        target = stage_dir / entry["source"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        entry.update(sha256=sha(data), size=len(data))
    shared = dict(version=VERSION, parentVersion=report["version"], parentSceneProof=parent_receipt,
                  parentControllerReceipt=report["controllerReceipt"], staffIdentityChecks=sha(qa_data))
    regression.update(**shared, parentEvidenceScope=SCOPE)
    regression["luaSHA256"][STAFF_TARGET] = sha(corrected)
    write_json(stage_dir / "SCENE-REGRESSION.json", regression)
    proof = sha((stage_dir / "SCENE-REGRESSION.json").read_bytes())
    tree.update(**shared, parentManifest=report["manifestSha256"], parentEvidenceScope=SCOPE, files=manifest["files"],
                controllerProofSha256=proof, stagingScriptSha256=sha(Path(__file__).read_bytes()))
    write_json(stage_dir / "scene-runtime.json", tree)
    tree_hash = sha((stage_dir / "scene-runtime.json").read_bytes())
    manifest.update(version=VERSION, sourceTreeSha256=tree_hash)
    write_json(stage_dir / "installer/package-manifest.json", manifest)
    (stage_dir / "VERSION").write_text(VERSION + "\n", encoding="utf-8")
    (stage_dir / "README.md").write_text(
        "# Immersive Mother Base private counter rehearsal\n\n"
        "At Command 1, the manual `cqc_gun_counter` command assigns four ordinary Diamond Dogs to two pairs. "
        "The partners walk to their marks, perform the stock counter and recovery, step into each other's roles, "
        "then return to ordinary patrol after four rounds. Capture both pairs at game speed.\n\n" + SCOPE + "\n",
        encoding="utf-8")
    _, reopened, actual = installer["load_release"](engine, stage_dir)
    if (reopened != manifest or set(actual) != set(original) or len(actual) != 21
            or [name for name in actual if actual[name] != original[name]] != [STAFF_TARGET]
            or tree["localDependencies"] != manifest["localDependencies"]):
        raise ValueError("Official installer readback differs")
    child = {**report, **shared, "status": "PRIVATE_EXACT_STAFF_COUNTER_TRIAL_STAGED",
             "manifestSha256": sha((stage_dir / "installer/package-manifest.json").read_bytes()),
             "treeSha256": tree_hash, "controllerReceipt": proof, "parentManifest": report["manifestSha256"],
             "changedLua": 1, "unchangedLua": 20, "installerFilesRead": len(actual)}
    write_json(stage_dir / "SCENE-TRIAL-VERIFIED.json", child)
    stage_dir.rename(destination)
    return sha((destination / "SCENE-TRIAL-VERIFIED.json").read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for item in ("parent", "work", "destination"):
        parser.add_argument(item, type=Path)
    print(stage(**vars(parser.parse_args())))
