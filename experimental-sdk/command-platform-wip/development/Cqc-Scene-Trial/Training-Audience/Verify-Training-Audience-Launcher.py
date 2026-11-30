"""Verify a private three-drill session against the staged archive and normal Command controller fixtures."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import runpy


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def functions(path):
    program = ast.parse(path.read_text(encoding="utf-8-sig"))
    return {node.name: ast.dump(node, include_attributes=False)
            for node in program.body if isinstance(node, ast.FunctionDef)}


def verify(work, previous, kick_fixtures, kick_outcomes, punch_fixtures, grounded_fixture, earlier_archive, destination):
    runner_path, observer_path = work / "Trial-Training-Audience.py", work / "Observe-Training.py"
    runner = runpy.run_path(str(runner_path))
    observer = runpy.run_path(str(observer_path))
    base, _, _, _, manifest, starting_lua, identity = runner["load"]()
    receipt = runner["get"](runner["REPORT"], runner["PROOF_SHA"])
    package, case = runner["PACKAGE"], runner["CASE"]
    version = manifest["version"]
    require(version == "1.0.0-scene.14" and observer["PACKAGES"][version]["case"] == case
            and case.parent == base.OUTPUT_ROOT and len(starting_lua) == 21, "Ordinary trial identity")
    archive = Path(receipt["archiveFile"])
    check = observer["check_payload"]
    require(check(package, package / "core/GameDir", archive) == receipt and case != archive.parents[1],
            "Separate private archive, gameplay case and all scripts")
    try:
        check(package, package / "core/GameDir", earlier_archive)
    except ValueError as error:
        require("archive differs" in str(error), "Unrelated archive error")
    else:
        raise ValueError("Preceding same-size archive was accepted for the kick")
    old_runner = previous / "Trial-Training-Handoff.py"
    require(digest(old_runner) == "432f748a8fe8a20c665032d2c6609b0d4c5966be37ac95ca8d18ced8dade59ab", "Previous trial driver")
    before, after = functions(old_runner), functions(runner_path)
    require(before["archive_ops"].replace("cqc-punch-", "cqc-audience-") == after["archive_ops"], "Scope label is the only archive authority change")
    require(before.keys() == after.keys() and {name for name in before if before[name] != after[name]} == {"load", "prepare", "archive_ops"},
            "Preserve launch, restore, archive, Lua ownership and all prior-owner checks")
    verifier = runner["check_restored_parent"]
    old_case = Path("E:/MGSV Modding/Private-Trials/scmusterc1r2-20261111")
    correct = runner["get"](old_case/"RESTORE-VERIFIED.json", "584463b4f94cac2fb3cef9bf08968a8ee677bcf92c0485bddddb3adcce69aec1")
    prior_stage = runner["get"](old_case/"Stage-Receipt.json")
    journal = runner["get"](sorted((old_case/"transaction-events").glob("*.json"))[-1])
    facing = Path("E:/MGSV Modding/Private-Trials/sccqcface1-20261118")
    facing_stage = runner["get"](facing/"Stage-Receipt.json", runner["PRIOR_FACING_STAGE"])
    require(prior_stage["candidateSHA"] == facing_stage["candidateSHA"], "Physical cross-trial control")
    verifier(correct, journal, prior_stage, runner["PARENT_SHA"], prior_stage["candidateSHA"], starting_lua, identity, base.same_physical)
    try:
        verifier(correct, journal, facing_stage, runner["PARENT_SHA"], runner["PRIOR_FACING_CANDIDATE"], starting_lua, identity, base.same_physical)
    except RuntimeError as error:
        require("journal" in str(error), "Unrelated owner error")
    else:
        raise ValueError("A different trial claimed the open facing installation")
    controller = observer["VERSION"]
    review = observer["terminal_reviewer"]
    ground = json.loads(grounded_fixture.read_bytes())
    ground_result = review("grounded_counter", controller)(ground, ground["epoch"])
    require(ground_result["matchedActionEnds"] == 64, "Grounded counter ends on both stations")
    punch_packet = json.loads(punch_fixtures.read_bytes())
    require(punch_packet.get("version") == version and punch_packet.get("simulatedEngine") is True
            and set(punch_packet["cases"]) == {"animated_root", "translated_arrival", "incompatible_spacing"},
            "Standing-punch events from this staged release")
    punch = punch_packet["cases"]["animated_root"]
    punch_result = review("punch_counter", controller)(punch, punch["rehearsal"]["ends"][0]["epoch"])
    require(tuple(punch_result[k] for k in ("people", "stations", "rounds", "cycles", "distinctRoleEnds")) == (4, 2, 4, 2, 16),
            "Standing punch role swaps")
    second_arrival = punch_packet["cases"]["translated_arrival"]
    second_punch = review("punch_counter", controller)(second_arrival, second_arrival["rehearsal"]["ends"][0]["epoch"])
    require(tuple(second_punch[k] for k in ("people", "stations", "rounds", "cycles", "distinctRoleEnds"))
            == (4, 2, 4, 2, 16), "Standing punch from offset arrival")
    require(not punch_packet["cases"]["incompatible_spacing"]["rehearsal"]["ends"],
            "Incompatible marks must have no completed actions")
    packet = json.loads(kick_fixtures.read_bytes())
    outcomes = json.loads(kick_outcomes.read_bytes())
    require(packet["version"] == outcomes["sourceVersion"] == version and packet["simulatedEngine"]
            and outcomes["fixtureSHA256"] == digest(kick_fixtures), "Fresh staged controller fixtures")
    kick = review("kick_cycle", controller, work/"KICK-HANDOFF-MARKS.PRIVATE.json")
    checked = {}
    for scenario, expected in outcomes["validSessions"].items():
        record = packet["cases"][scenario]
        actual = kick(record, record["rehearsal"]["ends"][0]["epoch"])
        require(actual == expected and (actual["actors"], actual["stations"], actual["roundsPerPair"], actual["cyclesPerPair"],
                actual["distinctActionEnds"], actual["matchedSwapHolds"]) == (4, 2, 4, 2, 64, 12)
                and len(actual["receiverHandoffsForVisualReview"]) == 24, "Kick role swaps in " + scenario)
        checked[scenario] = {"roundsPerStation": actual["roundsPerPair"], "cyclesPerStation": actual["cyclesPerPair"]}
    require(len(checked) == 6 and len(outcomes["interruptedSessions"]) == 3 and len(outcomes["alteredSessions"]) == 11,
            "Complete, interrupted and malformed kick sessions")
    drill_checks = json.loads((grounded_fixture.parent/"THREE-TRAINING-DRILLS.PRIVATE.json").read_bytes())
    regression = json.loads((package/"SCENE-REGRESSION.json").read_bytes())
    require(drill_checks["sourceLuaSHA256"] == regression["luaSHA256"]
            and (drill_checks["groundedCases"], drill_checks["walkedPunchCases"], drill_checks["walkedKickCases"]) == (24,3,15),
            "All movement cases ran on the actual staged scripts")
    crowd = json.loads((package/"AUDIENCE-QA.PRIVATE.json").read_bytes())
    normal = crowd["results"]["ordinary"]
    require(normal["audience"]["arrived"] == normal["audience"]["returned"] == 4
            and crowd["results"]["unreachable"]["cycles"] == 2, "Spectators can attend and leave independently")
    member = {"id":7,"staff":89,"name":"watcher_89","slot":1,"station":2,"arrived":True,"turns":1}
    state = {"actors":[{"id":7,"nativeStaffId":89,"name":"watcher_89","real":True,"x":1.2,"y":0,"z":3.4}],
             "trainingAudience":{"epoch":"one","members":[member]},"lastTrainingAudience":{"epoch":"older","members":[]}}
    projection = observer["audience_frame"]
    require(projection(state,"another") is None and projection(state,"one",terminal=True) is None
            and projection(state,"one")["members"][0]["observedPosition"]=={"x":1.2,"y":0,"z":3.4},
            "Record real spectator identity and position from the same drill epoch")
    state["actors"][0]["nativeStaffId"] = 999
    require("observedPosition" not in projection(state,"one")["members"][0], "A replacement staff member inherited an observation")
    prior_restore = runner["previous_facing_restore"](base, starting_lua, identity) if (facing/"RESTORE-VERIFIED.json").is_file() else None
    result = dict(status="PRIVATE_THREE_DRILL_AUDIENCE_LAUNCHER_VERIFIED_OFFLINE", packageVersion=version, stagedManifest=runner["MANIFEST_SHA"],
                  gameArchiveSha256=receipt["archiveSHA256"], launcherSha256=digest(runner_path), observerSha256=digest(observer_path),
                  sameSizeParentArchiveRejected=True, foreignRestoreRejected=True, unchangedInstallOwnership=True,
                  punchFixtureSha256=digest(punch_fixtures), groundedFixtureSha256=digest(grounded_fixture),
                  kickSessions=checked, receiverCutsForVideoPerKickSession=24, punchRoundsPerPair=punch_result["rounds"],
                  groundedMatchedEnds=ground_result["matchedActionEnds"], facingTrialOwnRestore=prior_restore,
                  audienceCasesVerified=len(crowd["results"]), identityAndEpochProjection=True,
                  nativeGameRun=False, installed=False)
    with destination.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
    print(version, "three drills, four soldiers, two stations, six kick scenarios; facing restore", bool(prior_restore))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("work", "previous", "kick_fixtures", "kick_outcomes", "punch_fixtures", "grounded_fixture",
                "earlier_archive", "destination"):
        parser.add_argument(key, type=Path)
    verify(**vars(parser.parse_args()))
