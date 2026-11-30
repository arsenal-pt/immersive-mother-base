"""Stage the matched private installation and observation tools for the forward Command 1 counter."""
import argparse
import ast
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys
import uuid


STANDING_TRIAL = "f00dda2746915ec58350b8e0623f57446e1f3221572ade5c1294964f2ae0adae"
STANDING_STORAGE = "5999391735b9218f6031c64ebb738d4280efd587178ac41b4638720142833995"
STANDING_STORAGE_TEST = "210c6e6417d75acf68ef1b6f71e363da8b41da146cc0793c1cd171b345d836a4"
OBSERVER = "2273aaa754dd0cd936fae2ec30d08c8a56366cde8c8116307290ac21fa839515"
FACING = "16355b561168b3a51a235bbe5a8515001b3b627f6bad9ceace33c6a951cccb44"
PATROL = "3aa4913cb302e59fc2f6852370ca74ddce76c3fbaee19fd15ee293dbc1c4c8da"
BIND = "77eedc5e5c20ef1cc0c8b15db747fdd2cb9e09c84551e3e95e2e9314e1235c8f"
REVIEW = "892cca2d1c6643b7a1c33bcba3c1ec9318a834d5676e225450c50dd59610d743"
PROFILE = "212189dfb3ad3cf99d406b513e0a3a2d517285db0a540fb9d3225707e7f671c8"
QA = "48b98856d5ab9f0c54cb79abbbadb08cc309209a2883bd7f3f76a77fb1c48801"
OLD_CASE = Path("E:/MGSV Modding/Private-Trials/sc23ready-20261120")
CASE = Path("E:/MGSV Modding/Private-Trials/sc24counter-20261124")
OLD_STAGE = "81f81d95d8e578427996b9e2dfcd4921dd7398783078a1f29ce14fb3a5ec619f"
OLD_PROOF = "abb24a9f7bb3f9f5e148216be5c8bb33729b8a3d5b1fa236d0e5ab15f28b98f4"
PROOF = "17534b15d3801846399e261d8cdc1e83545938eb9452f5e282adcf94b08cccdb"
OLD_ARCHIVE = "ac2fab8ed7ebd762af6b2ca3835b0e9056deecb51941962a1e7b6f5c9dde7f87"
ARCHIVE = "f3a822546905654975493cfd7840dc8b1ca59d04f7efd62cc853d85b94c65e7a"
MANIFEST = "0e9899e2373744c956122835b3c45206a6dc7e38414fbbe7ccda662261a3c260"
OLD_BIND = "06994317cd934c13886df62895d24dff0fb0b120c6b19b8790fcfdc2280fe71a"
LIVE_TRIAL = "Trial-Forward-Counter.py"
LIVE_OBSERVER = "Observe-Forward-Counter.py"


def checked(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("Source differs at " + str(path))
    return data


def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError("Expected one source binding for " + old)
    return source.replace(old, new)


def storage_source(standing_tools):
    source = checked(standing_tools / "scene23_storage.py", STANDING_STORAGE).decode("utf-8-sig")
    source = once(source, OLD_CASE.as_posix(), CASE.as_posix())
    source = once(source, "CANDIDATE_BYTES = 770_767_872", "CANDIDATE_BYTES = 771_237_888")
    return source.replace("scene.23", "scene.24").encode("utf-8")


def trial_source(old, package, standing_driver, storage_digest):
    source = checked(standing_driver, STANDING_TRIAL).decode("utf-8-sig")
    edits = [
        ("Run the private Command 1 four-drill shift trial", "Run the private Command 1 forward-counter trial"),
        (f"CASE = Path('{OLD_CASE.as_posix()}')", f"CASE = Path('{CASE.as_posix()}')"),
        ((old.parent / "scene.23").as_posix(), package.as_posix()),
        ("previous = Path(\"E:/MGSV Modding/Private-Trials/sccqcface1-20261118\")",
         f"previous = Path('{OLD_CASE.as_posix()}')"),
        ("0c7a64e13ad2709bb7f9e5aaae6e60cc362298ce3d0893acf087bd75d66fae75", OLD_ARCHIVE),
        ("8255efad9e0a6e0c1f1893cc2671f301f693e7dee00a42c4c6346c4c566dccbf", OLD_STAGE),
        (f"CANDIDATE_SHA = '{OLD_ARCHIVE}'", f"CANDIDATE_SHA = '{ARCHIVE}'"),
        (OLD_PROOF, PROOF),
        ("766969173b50ede09285b7e6ff1bc256008f590ce7df440dc3c4366c0b7e40f9", MANIFEST),
        (STANDING_STORAGE, storage_digest), ("scene23_storage.py", "forward_counter_storage.py"),
        ("scene23_staging", "forward_counter_staging"),
        (OLD_BIND, BIND), ('"1.0.0-scene.23"', '"1.0.0-scene.24"'),
        ("command-1-actor-local-training-and-patrol-return", "command-1-forward-counter-and-patrol-return"),
    ]
    for before, after in edits:
        source = once(source, before, after)
    for before, after in (("PRIOR_FACING", "PRIOR_STANDING"), ("previous_facing_restore", "previous_standing_restore"),
                          ("previousFacingRestore", "previousStandingRestore"), ("actor_local_trial.py", "forward_counter_trial.py")):
        if before not in source:
            raise ValueError("Missing trial binding " + before)
        source = source.replace(before, after)
    return source


def observer_source(old, package, project, facing_tools):
    base = checked(old / "Observe-Training.py", OBSERVER).decode("utf-8-sig")
    tree = ast.parse(base)
    function, = (node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "observe")
    original = ast.get_source_segment(base, function)
    start = '    original = (facing_tools / "Observe-Cqc-Facing.py").resolve()'
    if original.count(start) != 1:
        raise ValueError("The original observer changed")
    body = original[original.index(start):]
    if body.count('"1.0.0-scene.23"') != 5:
        raise ValueError("The native observation and patrol-return phase bindings changed")
    body = body.replace('"1.0.0-scene.23"', '"1.0.0-scene.24"')
    body = once(body, '    arm_original = None', '    arm_original = None\n    return_roster = None')
    body = once(body, 'return_roster = patrol["bind_roster"](a["participants"], state)',
                'return_roster = bind_return_roster(return_roster, patrol["bind_roster"](a["participants"], state))')
    body = once(body, '                        result["status"] = "GAME_TELEMETRY_VERIFIED_VISUAL_REVIEW_PENDING"\n                        break',
                '                        result["status"] = return_status(result["patrolReturn"])\n                        break')
    header = f'''"""Record the four ordinary soldiers on Command 1 through two full counter cycles and their patrol handoff."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import runpy
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parent
GAME = Path("E:/SteamLibrary/steamapps/common/MGS_TPP")
FACING_OBSERVER = {FACING!r}
PACKAGE = Path({package.as_posix()!r})
CASE = Path({CASE.as_posix()!r})
PROJECT = Path({project.as_posix()!r})


def load_checked(path, expected):
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError("Changed observation dependency " + str(path))
    return runpy.run_path(str(path))


def bind_review():
    module = load_checked(ROOT / "Review-Forward-Counter.py", {REVIEW!r})
    return module["bind"](ROOT / "ForwardCounterProfile.lua", PROJECT)


def bind_return_roster(previous, observed):
    if previous is None:
        return observed
    latest = {{(row["id"], row["identity"]): row for row in observed}}
    if len(previous) != len(latest) or set(latest) != {{(row["id"], row["identity"]) for row in previous}}:
        raise ValueError("A different soldier entered the patrol-return observation")
    bound = []
    for first in previous:
        current = latest[(first["id"], first["identity"])]
        if first.get("staff") is not None and current.get("staff") not in (None, first["staff"]):
            raise ValueError("The observed actor changed staff identity")
        bound.append(first if first.get("staff") is not None else current)
    return bound


def return_status(tail):
    staff = {{row.get("staff") for row in tail["roster"]}}
    if (tail["reason"] == "capture_window_complete" and tail["freshGameTicks"] >= 2
            and len(tail["roster"]) == len(staff) == 4 and None not in staff):
        return "GAME_TELEMETRY_VERIFIED_VISUAL_REVIEW_PENDING"
    return "COUNTER_COMPLETE_PATROL_RETURN_INCOMPLETE"


def observe():
    version = (PACKAGE / "VERSION").read_text(encoding="utf-8").strip()
    if version != "1.0.0-scene.24":
        raise ValueError("This observation requires the forward-counter package")
    case = CASE.resolve()
    controller = "0.3.0-counter-no-overrides"
    technique = "gun_counter"
    facing_tools = Path({facing_tools.as_posix()!r})
    previous = load_checked(Path({(old / "Observe-Training.py").as_posix()!r}), {OBSERVER!r})
    audience_frame = previous["audience_frame"]
    patrol = load_checked(ROOT / "patrol_return.py", {PATROL!r})
    review = bind_review()
    package_check = load_checked(ROOT / "forward_counter_trial.py", {BIND!r})
    installed = package_check["check_sources"](PACKAGE, GAME)
    package_check["check_archive"](GAME / "master/0/00.dat")
    install_file = case / "INSTALL-VERIFIED.json"
    install = json.loads(install_file.read_bytes())
    admission = json.loads((case / "LAUNCH-ADMISSION.json").read_bytes())
    if (install["status"] != "CQC_TRAINING_RUNTIME_INSTALLED" or admission["status"] != "NORMAL_TITLE_ONLY"
            or admission["install"]["sha256"] != hashlib.sha256(install_file.read_bytes()).hexdigest()
            or (case / "RESTORE-VERIFIED.json").exists()):
        raise ValueError("The native launch does not own this installed trial")
'''
    return header + body + '\n\n\nif __name__ == "__main__":\n    observe()\n'


def stage(previous, work, project, facing_tools, output, standing_driver=None):
    previous, work, project, facing_tools, output = (p.resolve() for p in (previous, work, project, facing_tools, output))
    package = work / "scene.24"
    standing_driver = (standing_driver or work.parent / "tools/Trial-Standing-Training.py").resolve()
    checked(facing_tools / "Observe-Cqc-Facing.py", FACING)
    earlier = json.loads(checked(OLD_CASE / "Stage-Receipt.json", OLD_STAGE))
    if (earlier["storageAdapterSHA256"] != STANDING_STORAGE or earlier["candidateSHA"] != OLD_ARCHIVE or
            Path(earlier["candidate"]).parent.parent.name != OLD_CASE.name):
        raise ValueError("The previous installation did not use the reviewed staging layout")
    checked(package / "SCENE-TRIAL-VERIFIED.json", PROOF)
    reviewed_qa = json.loads(checked(work / "qa-review/REVIEWER-CHECKS.PRIVATE.json", QA))
    storage = storage_source(standing_driver.parent)
    storage_digest = hashlib.sha256(storage).hexdigest()
    storage_test = checked(standing_driver.parent / "Test-Standing-Staging.py", STANDING_STORAGE_TEST).decode("utf-8-sig")
    storage_test = once(storage_test, "import scene23_storage as storage", "import forward_counter_storage as storage")
    storage_test = once(storage_test, "        self.case = storage.CASE", '''        def available_memory(pointer):
            pointer._obj.availablePhysical = 8 * GIB
            return True
        memory = patch.object(storage.ctypes.windll.kernel32, "GlobalMemoryStatusEx", side_effect=available_memory)
        memory.start()
        self.addCleanup(memory.stop)
        self.case = storage.CASE''')
    sources = {LIVE_TRIAL: trial_source(previous, package, standing_driver, storage_digest).encode("utf-8"),
               LIVE_OBSERVER: observer_source(previous, package, project, facing_tools).encode("utf-8"),
               "forward_counter_storage.py": storage,
               "Test-Forward-Counter-Storage.py": storage_test.encode("utf-8"),
               "forward_counter_trial.py": checked(work / "forward_counter_trial.py", BIND),
               "Review-Forward-Counter.py": checked(work / "Review-Forward-Counter.py", REVIEW),
               "ForwardCounterProfile.lua": checked(work / "profile/ForwardCounterProfile.lua", PROFILE),
               "patrol_return.py": checked(previous / "patrol_return.py", PATROL)}
    digests = {name: hashlib.sha256(data).hexdigest() for name, data in sources.items()}
    if output.exists():
        proof = json.loads((output / "HANDOFF-VERIFIED.PRIVATE.json").read_bytes())
        if proof["files"] != digests or proof["qaSha256"] != QA:
            raise ValueError("Existing handoff differs")
        for name, digest in digests.items():
            checked(output / name, digest)
        return proof
    stage_dir = output.with_name(output.name + ".building-" + uuid.uuid4().hex)
    stage_dir.mkdir()
    try:
        for name, data in sources.items():
            if name.endswith(".py"):
                compile(data, name, "exec")
            (stage_dir / name).write_bytes(data)
        verifier = subprocess.run([sys.executable, "-B", str(stage_dir / LIVE_TRIAL), "verify-package"],
                                   check=True, capture_output=True, text=True)
        verification = json.loads(verifier.stdout)
        if verification != {"version":"1.0.0-scene.24","baselineLuaTargets":21,"privatePackageVerified":True,"gameFilesTouched":False}:
            raise ValueError("Private trial verification differs")
        trial = runpy.run_path(str(stage_dir / LIVE_TRIAL))
        prior_payload = Path(earlier["candidate"]).parent.parent
        if (trial["PAYLOAD"] != prior_payload.with_name(CASE.name) or trial["PAYLOAD"].drive.upper() != "J:"
                or trial["CASE"].drive.upper() != "E:" or trial["storage"].CANDIDATE_BYTES != 771237888):
            raise ValueError("The counter archive or its rollback would use the wrong volume")
        storage_test_run = subprocess.run([sys.executable, "-B", str(stage_dir / "Test-Forward-Counter-Storage.py")],
                                          text=True, capture_output=True, check=True)
        if "Ran 5 tests" not in storage_test_run.stderr or not storage_test_run.stderr.rstrip().endswith("OK"):
            raise ValueError("All five storage and rollback cases are required")
        observer = runpy.run_path(str(stage_dir / LIVE_OBSERVER))
        validate = observer["bind_review"]()
        fixture = json.loads(checked(work / "qa-review/MODELED-TERMINAL-FOR-REVIEW.PRIVATE.json", reviewed_qa["model"]))
        terminal = fixture["terminal"]
        # The offline fixture contains the terminal packet. The native observer captures
        # the four original identities separately while the live session is active.
        result = validate(terminal, terminal["epoch"])
        if result != reviewed_qa["accepted"] or (result["actions"], result["ownedEnds"], result["cyclesPerPair"], result["visualReviewRequired"]) != (80,80,2,True):
            raise ValueError("The staged reviewer did not recover the modeled two-pair session")
        proof = {"status":"NATIVE_HANDOFF_READY","version":verification["version"],"case":CASE.as_posix(),
                 "priorCase":OLD_CASE.as_posix(),"priorStageSha256":OLD_STAGE,"preparationRequiresPriorPhysicalRestore":True,
                 "package":package.as_posix(),"archiveSha256":ARCHIVE,"files":digests,"sourceTrial":STANDING_TRIAL,
                 "previousRestoreDriver":standing_driver.as_posix(),"storageAdapterSha256":storage_digest,
                 "stagedPayload":trial["PAYLOAD"].as_posix(),"storageTests":5,"liveArchiveDrive":"E:",
                 "sourceObserver":OBSERVER,"windowObserver":FACING,"qaSha256":QA,"reviewedRegression":reviewed_qa,
                 "packageVerification":verification,"modeledReview":result,"gameFilesTouched":False,"nativeVerified":False,
                 "createdUtc":datetime.now(timezone.utc).isoformat()}
        (stage_dir / "HANDOFF-VERIFIED.PRIVATE.json").write_text(json.dumps(proof,indent=2)+"\n",encoding="utf-8")
        stage_dir.rename(output)
    finally:
        if stage_dir.exists():
            for name in (*sources, "HANDOFF-VERIFIED.PRIVATE.json"):
                (stage_dir / name).unlink(missing_ok=True)
            stage_dir.rmdir()
    return proof


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("previous","work","project","facing_tools","output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--standing-driver", type=Path, help="The driver that installed the preceding private trial")
    proof = stage(**vars(parser.parse_args()))
    print(proof["status"], proof["version"], len(proof["files"]), "files", proof["packageVerification"])
