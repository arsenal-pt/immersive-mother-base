"""Exercise the private training launcher's file checks without opening or changing the game."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import re
import runpy


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def functions(path):
    body = ast.parse(path.read_text(encoding="utf-8")).body
    return {f.name: ast.dump(f, include_attributes=False) for f in body if isinstance(f, ast.FunctionDef)}


def reject_previous_archive(observe, runner, path):
    try:
        observe["check_payload"](runner["PACKAGE"], runner["PACKAGE"]/"core/GameDir", path)
    except ValueError as exc:
        if "archive differs" not in str(exc):
            raise
        return
    raise ValueError("Previous physical archive was accepted under the new runtime")


def verify(workspace, earlier_tools, footwork_launcher, punch_fixtures, grounded_fixture, preceding_archive, output):
    runner_path = workspace/"Trial-Training-Punch.py"
    observer_path = workspace/"Observe-Training.py"
    runner = runpy.run_path(str(runner_path))
    observe = runpy.run_path(str(observer_path))
    base, _, _, _, manifest, original, identity = runner["load"]()
    version = manifest["version"]
    receipt = runner["get"](runner["REPORT"], runner["PROOF_SHA"])
    branch = observe["PACKAGES"][version]
    trial_case = runner["CASE"]
    original_archive = Path(receipt["archiveFile"])
    if not (branch["case"] == trial_case and trial_case.parent == base.OUTPUT_ROOT
            and re.fullmatch(r"sc[a-z0-9_-]{1,20}", trial_case.name)
            and original_archive.parents[1] != trial_case and len(original) == 21):
        raise ValueError("The package, observer and archive transaction must agree on one separate playable trial case")
    checked = observe["check_payload"](runner["PACKAGE"], runner["PACKAGE"]/"core/GameDir", original_archive)
    if checked != receipt:
        raise ValueError("Physical archive and scripts do not match the launch profile")
    prior = Path("E:/MGSV Modding/Private-Trials/scmusterc1r2-20261111")
    true_final = runner["get"](prior/"RESTORE-VERIFIED.json", "584463b4f94cac2fb3cef9bf08968a8ee677bcf92c0485bddddb3adcce69aec1")
    prior_stage = runner["get"](prior/"Stage-Receipt.json")
    journal = runner["get"](sorted((prior/"transaction-events").glob("*.json"))[-1])
    check = runner["check_restored_parent"]
    check(true_final, journal, prior_stage, runner["PARENT_SHA"], prior_stage["candidateSHA"], original, identity, base.same_physical)
    facing = Path("E:/MGSV Modding/Private-Trials/sccqcface1-20261118")
    facing_stage = runner["get"](facing/"Stage-Receipt.json", runner["PRIOR_FACING_STAGE"])
    if facing_stage["candidateSHA"] != prior_stage["candidateSHA"]:
        raise ValueError("The cross-trial regression control must use identical candidate archive bytes")
    try:
        check(true_final, journal, facing_stage, runner["PARENT_SHA"], runner["PRIOR_FACING_CANDIDATE"], original, identity, base.same_physical)
    except RuntimeError as exc:
        if "journal" not in str(exc):
            raise
    else:
        raise ValueError("A different, completed trial could claim the open facing installation")
    old_runner = earlier_tools/"Trial-Cqc-Facing.py"
    if digest(old_runner) != "fa087a92591e90a3b2411556416394c0ec6eb3f15dd922e307d1eb1a40dd4dee":
        raise ValueError("The previous transaction driver differs")
    before, after = functions(old_runner), functions(runner_path)
    retained = sorted(key for key in before if before[key] == after.get(key))
    if preceding_archive.stat().st_size != original_archive.stat().st_size:
        raise ValueError("Use the preceding same-size archive as the control")
    reject_previous_archive(observe, runner, preceding_archive)
    if digest(footwork_launcher) != "c066f61fd61fe213ad5a95359d0cf22f5b64f01160576838fbe9176056fc4587":
        raise ValueError("The previous grounded-footwork transaction driver differs")
    footwork_helpers = functions(footwork_launcher)
    shared = ("check_restored_parent", "previous_facing_restore", "verify_stage", "before_lua", "installed_receipt", "launch")
    for key in shared:
        if footwork_helpers[key] != after[key]:
            raise ValueError("Transaction ownership changed in " + key)
    review = observe["review_terminal"]
    controller = observe["VERSION"]
    ground = json.loads(grounded_fixture.read_bytes())
    ground_result = review(ground, "grounded_counter", ground["epoch"], controller)
    if ground_result["matchedActionEnds"] != 64:
        raise ValueError("Complete ground-counter callbacks required")
    packets = json.loads(punch_fixtures.read_bytes())["cases"]
    results = {}
    for key in ("animated_root", "translated_arrival"):
        packet = packets[key]
        epoch = packet["rehearsal"]["ends"][0]["epoch"]
        result = review(packet, "punch_counter", epoch, controller)
        if (result["people"], result["stations"], result["rounds"], result["cycles"], result["distinctRoleEnds"]) != (4, 2, 4, 2, 16):
            raise ValueError("Every ordinary punch pair must complete both role cycles")
        results[key] = result
    wrong_epoch = "not-this-native-epoch"
    wrong = dict(packets["animated_root"], epoch=wrong_epoch)
    damaged = json.loads(json.dumps(packets["animated_root"]))
    damaged["rehearsal"]["ends"][-1]["epoch"] = wrong_epoch
    for packet, technique, owner in (
        (ground, "grounded_counter", wrong_epoch), (packets["animated_root"], "punch_counter", wrong_epoch),
        (wrong, "punch_counter", epoch), (damaged, "punch_counter", epoch),
        (packets["incompatible_spacing"], "punch_counter", epoch), (ground, "punch_counter", epoch),
        (packets["animated_root"], "grounded_counter", epoch),
    ):
        try:
            review(packet, technique, owner, controller)
        except (KeyError, ValueError, TypeError):
            continue
        raise ValueError("Foreign or incomplete session was accepted")
    previous = facing/"RESTORE-VERIFIED.json"
    closed = runner["previous_facing_restore"](base, original, identity) if previous.is_file() else None
    verified = dict(status="PRIVATE_TRAINING_LAUNCHER_VERIFIED_OFFLINE", version=version,
                    packageSHA256=runner["MANIFEST_SHA"], privateArchiveSHA256=receipt["archiveSHA256"],
                    trialDriverSHA256=digest(runner_path), observerSHA256=digest(observer_path),
                    archiveCase=original_archive.parents[1].as_posix(), gameplayCase=trial_case.as_posix(),
                    nativeActionStarted=False, liveInstall=False, cameraInput=False,
                    groundedMatchedEnds=ground_result["matchedActionEnds"], walkedPunchSessions=results,
                    foreignOrIncompleteTerminalsRejected=7, previousSameSizedArchiveRejected=True,
                    matchedFootworkOwnershipFunctions=list(shared), earlierClosedCaseMatched=True, foreignReceiptSameArchiveRejected=True, preservedHelpers=retained,
                    scopeOfPriorNativeEvidence="Previous muster archive restoration only", currentFacingRestore=closed)
    with output.open("x", encoding="utf-8") as stream:
        json.dump(verified, stream, indent=2)
    print(verified["status"], len(retained), "shared functions match;", "earlier facing restore", bool(closed))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("workspace", "earlier_tools", "footwork_launcher", "punch_fixtures", "grounded_fixture", "preceding_archive", "output"):
        parser.add_argument(key, type=Path)
    verify(**vars(parser.parse_args()))
