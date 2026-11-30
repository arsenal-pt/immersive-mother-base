"""Carry the two-volume counter installer and game recorder forward to the exact-staff build."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import uuid


BASE_HANDOFF = "98baa603e988593cd69043e2eca108c6c2b5797c49393c668be2ef6bf010c612"
PACKAGE_PROOF = "873c8177e57bd03e3f68fbb02d9aa34151a9bf0d66c0ebde8bcf1c97e46d9072"
STAFF_REVIEW = "8328ecacbd4f82820d07858fb43170d913a33ab52f1f0e6ad24e7a98cf1f0b1d"
BASE_NAME = "sc24counter-20261124"
CASE_NAME = "sc25staff-20261124"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path, expected):
    if digest(path) != expected:
        raise ValueError("Different input at " + str(path))
    return json.loads(path.read_bytes())


def replace(text, old, new, count=1):
    if text.count(old) != count:
        raise ValueError("Unexpected number of bindings for " + old)
    return text.replace(old, new)


def build(parent, work, project):
    handoff = read(parent / "HANDOFF-VERIFIED.PRIVATE.json", BASE_HANDOFF)
    for name, signature in handoff["files"].items():
        if digest(parent / name) != signature:
            raise ValueError("The trusted handoff changed at " + name)
    package = work / "scene.25"
    report = read(package / "SCENE-TRIAL-VERIFIED.json", PACKAGE_PROOF)
    prior_package = Path(handoff["package"])
    prior = read(prior_package / "SCENE-TRIAL-VERIFIED.json", report["parentSceneProof"])
    tests = read(work / "EXACT-STAFF-COUNTER-REVIEW.PRIVATE.json", STAFF_REVIEW)
    strict_path = work / "Review-Exact-Staff-Counter.py"
    if digest(strict_path) != tests["strictReviewer"] or report["archiveSHA256"] != handoff["archiveSha256"]:
        raise ValueError("The staff reviewer or paired-motion dependency changed")
    destination = work / "handoff"
    if destination.exists():
        raise FileExistsError(destination)
    stage = destination.with_name("handoff-staging-" + uuid.uuid4().hex)
    stage.mkdir()
    for name in ("ForwardCounterProfile.lua", "patrol_return.py", "Test-Forward-Counter-Storage.py"):
        shutil.copyfile(parent / name, stage / name)
    shutil.copyfile(parent / "Review-Forward-Counter.py", stage / "Review-Counter-Motion.py")
    shutil.copyfile(strict_path, stage / "Review-Forward-Counter.py")
    tracks_path = stage / "counter_patrol_evidence.py"
    shutil.copyfile(work / tracks_path.name, tracks_path)
    binder = (work / "exact_staff_trial.py").read_text(encoding="utf-8")
    binder = replace(binder, "__EXACT_STAFF_RECEIPT__", PACKAGE_PROOF)
    binder = replace(binder, "__FORWARD_COUNTER_PARENT__", prior_package.as_posix())
    (stage / "forward_counter_trial.py").write_bytes(binder.encode("utf-8"))
    binder_hash = digest(stage / "forward_counter_trial.py")
    storage = (parent / "forward_counter_storage.py").read_text(encoding="utf-8")
    storage = replace(storage, BASE_NAME, CASE_NAME)
    storage = replace(storage, "scene.24", "scene.25", 2)
    (stage / "forward_counter_storage.py").write_bytes(storage.encode("utf-8"))
    for name in ("Trial-Forward-Counter.py", "Observe-Forward-Counter.py"):
        text = (parent / name).read_text(encoding="utf-8")
        text = replace(text, prior_package.as_posix(), package.as_posix())
        text = replace(text, handoff["case"], handoff["case"].replace(BASE_NAME, CASE_NAME))
        text = replace(text, handoff["files"]["forward_counter_trial.py"], binder_hash)
        if name.startswith("Trial-"):
            text = replace(text, prior["manifestSha256"], report["manifestSha256"])
            text = replace(text, report["parentSceneProof"], PACKAGE_PROOF)
            text = replace(text, handoff["storageAdapterSha256"], digest(stage / "forward_counter_storage.py"))
            text = replace(text, prior["version"], report["version"])
        else:
            text = replace(text, prior["version"], report["version"], 6)
            text = replace(text, handoff["files"]["Review-Forward-Counter.py"], tests["strictReviewer"])
            text = replace(text, "    review = bind_review()", "    tracks = load_checked(ROOT / 'counter_patrol_evidence.py', "
                           + repr(digest(tracks_path)) + ")\n    review = bind_review()")
            text = replace(text, '= patrol["film_patrol_return"](', '= tracks["follow_patrol"](patrol["film_patrol_return"],')
            text = replace(text, 'if (tail["reason"] == "capture_window_complete"', 'if (tail.get("allFourTracked") is True '
                           'and tail["reason"] == "capture_window_complete"')
        (stage / name).write_bytes(text.encode("utf-8"))
    interpreter = [sys.executable, "-B", "-X", "utf8"]
    command = subprocess.run([*interpreter, str(stage / "Trial-Forward-Counter.py"), "verify-package"],
                             check=True, capture_output=True, text=True, timeout=90)
    official = json.loads(command.stdout)
    if official != {"version": report["version"], "baselineLuaTargets": 21, "privatePackageVerified": True, "gameFilesTouched": False}:
        raise ValueError("The matched installer's package check failed")
    storage_test = subprocess.run([*interpreter, str(stage / "Test-Forward-Counter-Storage.py")],
                                  check=True, capture_output=True, text=True, timeout=40)
    if "Ran 5 tests" not in storage_test.stderr or "OK" not in storage_test.stderr:
        raise ValueError("Incomplete two-drive storage tests")
    actual = runpy.run_path(str(work / "Check-Exact-Staff-Ids.py"))["check"](
        package / "core/GameDir/mod/modules/NpcLife.lua", project, work / "STAFF-ID-SAMPLE.PRIVATE.json",
        prior_package.parent / "qa-review/MODELED-TERMINAL-FOR-REVIEW.PRIVATE.json",
        stage / "Review-Forward-Counter.py", stage / "ForwardCounterProfile.lua")
    if actual != tests["accepted"]:
        raise ValueError("The package and recording tool disagree at the patrol handoff")
    recorder = runpy.run_path(str(stage / "Observe-Forward-Counter.py"))
    recorder["bind_review"]()
    if Path(recorder["CASE"]).name != CASE_NAME or recorder["PACKAGE"] != package:
        raise ValueError("The recording tool points to another case")
    tracks_test = runpy.run_path(str(work / "Check-Counter-Patrol-Tracks.py"))["exercise"](stage)
    files = {path.name: digest(path) for path in sorted(stage.iterdir()) if path.is_file()}
    result = {"version": report["version"], "status": "NATIVE_HANDOFF_READY", "parentHandoff": BASE_HANDOFF,
              "privatePackageProof": PACKAGE_PROOF, "case": Path(recorder["CASE"]).as_posix(), "package": package.as_posix(),
              "previousRestoreDriver": handoff["previousRestoreDriver"], "priorCase": handoff["priorCase"],
              "priorStageSha256": handoff["priorStageSha256"], "payload": handoff["stagedPayload"].replace(BASE_NAME, CASE_NAME),
              "archiveSha256": report["archiveSHA256"], "storageTests": 5, "scriptTargets": official["baselineLuaTargets"],
              "counter": actual["counter"], "strictReview": STAFF_REVIEW, "patrolTrackChecks": tracks_test, "files": files,
              "nativeVerified": False, "gameFilesTouched": False, "createdUtc": datetime.now(timezone.utc).isoformat()}
    (stage / "HANDOFF-VERIFIED.PRIVATE.json").write_bytes((json.dumps(result, indent=2) + "\n").encode("utf-8"))
    stage.rename(destination)
    return digest(destination / "HANDOFF-VERIFIED.PRIVATE.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("parent", "work", "project"):
        parser.add_argument(name, type=Path)
    print(build(**vars(parser.parse_args())))
