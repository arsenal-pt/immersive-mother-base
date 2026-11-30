"""Prepare the four-drill private launcher/observer without starting any native action.

Run with python -B. Inputs must be the exact closed scene.17 package and closed
arm terminal reviewer. All output is a fresh private C working directory.
"""
from pathlib import Path
import argparse
import ast
import hashlib
import json
import runpy
import shutil
import uuid

PRIVATE = Path("C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e")
PARENT_LAUNCH_SHA = "41fa0a50cd8c2de7d9e2a225f2e9fd7d7e77ed35b4d473a2078cc77267b7173a"
PARENT_OBSERVER_SHA = "9e22bbbc010958468ea6da42994991a109613e43d563b44db620a5cb15c1aa71"
ARCHIVE_SHA = "151b3fb86debe5a4e49ea7aa9e1033ed83078fe787928be08c9f893a5d7bf67f"
ARCHIVE_BYTES = 770767872
CASE = "E:/MGSV Modding/Private-Trials/sc17armplay-20261119"
NEW_EVIDENCE = (
    ("ARM-BANKS.PRIVATE.json", "armCheckInputs"),
    ("ARM-CONTROLLER-CHECKS.PRIVATE.json", "armCheckChecks"),
    ("ARM-ARCHIVE.PRIVATE.json", "archiveProofSha256"),
)
REVIEWER_NAME = "Review-Arm-Cycle-Session.py"
LEGACY = {
    "Review-Counter-Session.py": "391514641de829e116182574106f0ee48afdb233b4bce4888e28b5a643481e8e",
    "Review-Kick-Session.py": "61170ea1713efc0a151c8935a03aaa8d75b72ca3cf4044172a6aa16b8bfe8bcb",
    "Review-Walked-Punch-Session.py": "37539a6588fbe181a895bd9b4e05513615d4fe83d3c9dc1c9b4c106dffc2537a",
    "KICK-HANDOFF-MARKS.PRIVATE.json": "0883277d35b693a400437b826c4dbdde1e537ce6da70c3da70edf0a8879c1c43",
}

def need(condition, message):
    if not condition:
        raise ValueError(message)

def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def read_json(path, expected):
    path = Path(path)
    need(path.is_file() and not path.is_symlink() and path.stat().st_size <= 512 * 1024,
         "Bounded private receipt required: " + str(path))
    data = path.read_bytes()
    need(hashlib.sha256(data).hexdigest() == expected, "Exact receipt pin: " + path.name)
    return json.loads(data)

def one(source, old, new):
    need(source.count(old) == 1, "Reviewed source boundary: " + old[:90])
    return source.replace(old, new)

def methods(source):
    return {node.name: ast.dump(node, include_attributes=False)
            for node in ast.parse(source).body if isinstance(node, ast.FunctionDef)}

def replace_method(source, name, transform):
    node = next(node for node in ast.parse(source).body
                if isinstance(node, ast.FunctionDef) and node.name == name)
    lines = source.splitlines(keepends=True)
    old = "".join(lines[node.lineno-1:node.end_lineno])
    return "".join(lines[:node.lineno-1]) + transform(old) + "".join(lines[node.end_lineno:])

def write_json(path, record):
    with Path(path).open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(record, indent=2) + "\n")

def prepare(prior, package, directory, proof_sha, reviewer, reviewer_sha):
    prior, package, directory, reviewer = (Path(path).resolve()
                                          for path in (prior, package, directory, reviewer))
    need(directory.is_relative_to(PRIVATE) and not directory.exists()
         and not package.is_relative_to(directory) and not prior.is_relative_to(directory),
         "Fresh private working output separate from all source inputs")
    proof_file = package / "SCENE-TRIAL-VERIFIED.json"
    report = read_json(proof_file, proof_sha)
    need(report["version"] == "1.0.0-scene.17"
         and report["status"] == "PRIVATE_TRAINING_ARM_CHECK_STAGED"
         and report["archiveSHA256"] == ARCHIVE_SHA and report["archiveBytes"] == ARCHIVE_BYTES
         and report["changedLua"] == 3 and report["unchangedLua"] == 18
         and report["archiveReusedFromParent"] is False
         and report["armCheckCommand"] == "cqc_arm_check_cycle"
         and report["bankReceipt"] == "fc9ba10a7c213c552a19dda71a422c706f818ecf3d0cb332fd4fa07652ab6b50",
         "Exact reviewed scene.17 stage")
    controller_version = report["nativeControllerVersion"]
    need(isinstance(controller_version, str) and controller_version
         and len(controller_version) < 100 and '"' not in controller_version
         and "\n" not in controller_version, "Pinned actual controller version")
    manifest = read_json(package / "installer/package-manifest.json", report["manifestSha256"])
    archive_binding = manifest["localDependencies"]["master/0/00.dat"]
    need(manifest["version"] == report["version"] and len(manifest["files"]) == 21
         and archive_binding["bytes"] == ARCHIVE_BYTES and archive_binding["sha256"] == ARCHIVE_SHA,
         "Actual manifest and physical archive binding")
    for filename, key in NEW_EVIDENCE:
        read_json(package / filename, report[key])
    bank_inputs = read_json(package / "ARM-BANKS.PRIVATE.json", report["armCheckInputs"])
    for key, pin in {
        "holdReviewSHA256":"82ec3bd1f0848051ea5e9baa5e845c9a92aaa4914755c71a2b6dfdfbe506921a",
        "bodyClosureSHA256":"17eb172c92c52ad6241aa1163629a0feb1c9343bdba23371c503c42d9b4517d8",
        "routeClosureSHA256":"9b1ef41fc8f640d1ac5d78a89f5d7ce3c79b82b422a19592623a91dd97a9aad6",
        "bankWriterAckSHA256":"8dca8f9c8161984487564a751a71f97462787d8ba367f98a9381bcc222aac44c",
    }.items():
        need(bank_inputs[key] == pin, "Closed arm input: " + key)
    before_launch = prior / "Trial-Walked-Role-Exchange.py"
    before_observer = prior / "Observe-Training.py"
    need(sha(before_launch) == PARENT_LAUNCH_SHA and sha(before_observer) == PARENT_OBSERVER_SHA
         and sha(reviewer) == reviewer_sha, "Immutable .16 templates and closed arm reviewer")
    old_launch = before_launch.read_text(encoding="utf-8")
    old_observer = before_observer.read_text(encoding="utf-8")
    launch = one(old_launch, 'WORK.parent / "scene.16"', "Path(" + repr(package.as_posix()) + ")")
    launch = one(launch, 'sc16walk-20261119', 'sc17armplay-20261119')
    launch = one(launch, '508bad4a173c0bde0a10b53ca6246758a80e199877a1f80b6fde0264d7fc415d', ARCHIVE_SHA)
    launch = one(launch, 'e00f82e32b185d2d7b47fca6624ed4e73fe5db07b6fc0f3499571e2947352f6d', proof_sha)
    launch = one(launch, 'c5ba5643795efdee0d78464fa0b9b9a3bccab9356ea1de50c7a5c9debf3e5444', report["manifestSha256"])
    def arm_load(source):
        source = one(source, 'PRIVATE_TRAINING_WALKED_EXCHANGE_STAGED', report["status"])
        source = one(source,
            'report["unchangedLua"] == 20 and report["changedLua"] == 1 and report["archiveReusedFromParent"] is True',
            'report["unchangedLua"] == 18 and report["changedLua"] == 3 and report["archiveReusedFromParent"] is False')
        source = one(source, '1.0.0-scene.16', report["version"])
        marker = '    read(PACKAGE / "RETURN-WALK-QA.PRIVATE.json", report["exchangeReceipt"])'
        lines = "".join('    read(PACKAGE / ' + repr(filename) + ', report[' + repr(key) + '])\n'
                        for filename, key in NEW_EVIDENCE)
        return one(source, marker, lines + marker)
    launch = replace_method(launch, "load", arm_load)
    launch = one(launch,
        'Run the private Command 1 kick, punch and grounded-counter trial and restore the original archive and Lua files.',
        'Run the private Command 1 arm-check, kick, punch and grounded-counter trial and restore the original archive and Lua files.')
    profile = {
        "case":None, "status":report["status"], "manifest":report["manifestSha256"],
        "controller":report["controllerReceipt"], "proof":proof_sha,
        "armControllerVersion":controller_version,
    }
    profile_source = '    "1.0.0-scene.17": {\n        "case": Path(' + repr(CASE) + '),\n'
    profile_source += "".join("        " + repr(key) + ": " + repr(value) + ",\n"
                              for key, value in profile.items() if key != "case") + "    },\n"
    observer = one(old_observer, '    "1.0.0-scene.16": {', profile_source + '    "1.0.0-scene.16": {')
    observer = observer.replace('"1.0.0-scene.16")', '"1.0.0-scene.16", "1.0.0-scene.17")')
    observer = one(observer, 'if manifest["version"] == "1.0.0-scene.16":',
                   'if manifest["version"] in ("1.0.0-scene.16", "1.0.0-scene.17"):')
    marker = '    controller = json.loads(proof_file.read_bytes())'
    new_checks = '''    if manifest["version"] == "1.0.0-scene.17":
        if sha(package / "SCENE-TRIAL-VERIFIED.json") != profile["proof"]:
            raise ValueError("The exact arm-check stage receipt differs")
        for filename, field in (("ARM-BANKS.PRIVATE.json", "armCheckInputs"),
                                ("ARM-CONTROLLER-CHECKS.PRIVATE.json", "armCheckChecks"),
                                ("ARM-ARCHIVE.PRIVATE.json", "archiveProofSha256")):
            if sha(package / filename) != receipt[field]:
                raise ValueError("Arm-check evidence differs at " + filename)
'''
    observer = one(observer, marker, new_checks + marker)
    marker = '    """Load the correct role evidence before dispatching a game command."""'
    branch = '''
    if technique == "arm_check_cycle":
        source = Path(__file__).resolve().parent / "Review-Arm-Cycle-Session.py"
        if controller != ''' + repr(controller_version) + ''' or sha(source) != ''' + repr(reviewer_sha) + ''':
            raise ValueError("Arm-check controller or terminal reviewer differs")
        loaded = runpy.run_path(str(source))
        review = loaded["review"]
        checked = lambda last, epoch, original: review(last, epoch, controller, original)
        checked.capture_original = loaded["capture_original"]
        return checked
'''
    observer = one(observer, marker, marker + branch)
    observer = one(observer, '    controller = VERSION',
        '    controller = PACKAGES[version]["armControllerVersion"] if technique == "arm_check_cycle" else VERSION\n'
        '    if technique == "arm_check_cycle" and version != "1.0.0-scene.17":\n'
        '        raise ValueError("Arm-check cycles require the exact scene.17 package")')
    observer = one(observer, '    recorder, attempt, epoch = None, False, None',
                             '    recorder, attempt, epoch = None, False, None\n    arm_original = None')
    observer = one(observer, '                    epoch=a["epoch"]',
        '                    epoch=a["epoch"]\n'
        '                    if technique == "arm_check_cycle" and arm_original is None:\n'
        '                        arm_original = review.capture_original(a, epoch)\n'
        '                        result["originalArmParticipants"] = arm_original')
    observer = one(observer, 'result["evidence"] = review(last, epoch)',
        'result["evidence"] = review(last, epoch, arm_original) if technique == "arm_check_cycle" else review(last, epoch)')
    observer = one(observer, 'choices=("grounded_counter", "punch_counter", "kick_cycle")',
                             'choices=("grounded_counter", "punch_counter", "kick_cycle", "arm_check_cycle")')
    old_methods, new_methods = methods(old_launch), methods(launch)
    need(old_methods.keys() == new_methods.keys()
         and [key for key in old_methods if old_methods[key] != new_methods[key]] == ["load"],
         "All native archive, ownership, launch and restore routines stay exact")
    before, after = methods(old_observer), methods(observer)
    need(before.keys() == after.keys()
         and {key for key in before if before[key] != after[key]} == {"check_payload","terminal_reviewer","observe"}
         and before["review_terminal"] == after["review_terminal"]
         and before["audience_frame"] == after["audience_frame"],
         "Existing three terminal validators, audience and camera helpers stay exact")
    temp = directory.with_name(directory.name + "-pending-" + uuid.uuid4().hex)
    temp.mkdir(parents=True)
    try:
        for filename, expected in LEGACY.items():
            need(sha(prior / filename) == expected, "Original terminal helper pin: " + filename)
            shutil.copyfile(prior / filename, temp / filename)
        shutil.copyfile(reviewer, temp / REVIEWER_NAME)
        lp, op = temp / "Trial-Arm-Check-Cycle.py", temp / "Observe-Training.py"
        lp.write_text(launch, encoding="utf-8", newline="\n")
        op.write_text(observer, encoding="utf-8", newline="\n")
        runner, watch = runpy.run_path(str(lp)), runpy.run_path(str(op))
        need(callable(watch["terminal_reviewer"]("arm_check_cycle", controller_version)),
             "Arm terminal reviewer loads from the copyable working directory")
        for technique in ("grounded_counter", "punch_counter", "kick_cycle"):
            need(callable(watch["terminal_reviewer"](technique, watch["VERSION"])),
                 "Retained terminal reviewer loads: " + technique)
        need(runner["PACKAGE"] == package and str(runner["CASE"]).replace("\\","/") == CASE,
             "Copyable launch binding")
        base, _, _, _, actual_manifest, original, _ = runner["load"]()
        need(actual_manifest == manifest and len(original) == 21
             and runner["CASE"].parent == base.OUTPUT_ROOT, "Ordinary release and restoration scope")
        archive = Path(report["archiveFile"])
        need(watch["check_payload"](package, package / "core/GameDir", archive) == report,
             "Authenticated actual scene.17 scripts and physical archive")
        negatives = {}
        parent_package = prior.parent / "scene.16"
        old_report = json.loads((parent_package / "SCENE-TRIAL-VERIFIED.json").read_bytes())
        for name, lua, candidate in (
            ("actual_prior_controller", parent_package / "core/GameDir", archive),
            ("actual_prior_archive", package / "core/GameDir", Path(old_report["archiveFile"])),
        ):
            try:
                watch["check_payload"](package, lua, candidate)
            except ValueError as error:
                negatives[name] = str(error)
            else:
                raise ValueError("Old actual package input accepted: " + name)
        result = dict(
            status="PRIVATE_ARM_CHECK_LAUNCHER_VERIFIED_OFFLINE", version=report["version"],
            stageReceiptSHA256=proof_sha, manifestSHA256=report["manifestSha256"],
            archiveSHA256=ARCHIVE_SHA, actualArchiveBytes=ARCHIVE_BYTES,
            launcherSHA256=sha(lp), observerSHA256=sha(op), armReviewerSHA256=reviewer_sha,
            nativeControllerVersion=controller_version,
            priorNativeLifecycleFunctionsAstExact=True, priorThreeTerminalValidatorsExact=True,
            priorCameraAndPadHandlingRetained=True, priorHelperHashesExact=True,
            actualPriorInputsRejected=negatives, originalSourcesUnchanged=
                sha(before_launch)==PARENT_LAUNCH_SHA and sha(before_observer)==PARENT_OBSERVER_SHA,
            gameOrProcessAccess=False, nativeActionCalled=False, installed=False,
            gameLaunched=False, nativeGameplay=False, visualAcceptance="PENDING")
        write_json(temp / "ARM-CHECK-LAUNCHER.PRIVATE.json", result)
        temp.rename(directory)
        print(json.dumps(dict(status=result["status"],directory=str(directory),
                              receiptSHA256=sha(directory / "ARM-CHECK-LAUNCHER.PRIVATE.json"),
                              launcherSHA256=result["launcherSHA256"],
                              observerSHA256=result["observerSHA256"]),indent=2))
    except BaseException as error:
        write_json(temp / "PREPARATION-HOLD.PRIVATE.json",
                   dict(status="HELD_OFFLINE_PREPARATION",error=str(error),
                        nativeActionCalled=False,sourceOriginalsChanged=False))
        raise

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("prior","package","directory"):
        parser.add_argument(name, type=Path)
    parser.add_argument("proof_sha")
    parser.add_argument("reviewer", type=Path)
    parser.add_argument("reviewer_sha")
    prepare(**vars(parser.parse_args()))

