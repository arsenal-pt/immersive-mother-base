"""Validate pose-matched telemetry against real Lua fixtures and corrupted copies."""
from argparse import ArgumentParser
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import runpy

HOLD_RUNTIME = "5e774187b1cb2187cc70d7edf31a7b3815b1e39c004198e2f92232b272004802"
HOLD_REGRESSION = "a71d727fa8e757c6f82267e2b128b497e2dd3112475e22d9547fea7668167f0b"
OLD_OBSERVER = "72a5a78073cefb694de3f6a57db36738759d0eab50db81d59ac20b16fdddb049"
OLD_RETURN_REGRESSION = "205c680cd1af952a110891500de4d11a75f0d60f38595444203471caf6189106"
REJECTED = (ValueError, KeyError, TypeError)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pinned(path, expected):
    if sha(path) != expected:
        raise ValueError(f"Unexpected source {path}")
    return path


def epoch_of(last):
    trial = last["rehearsal"]
    rows = trial.get("openingEnds") or trial["ends"]
    return rows[0]["epoch"] if rows else "no-completions"


def outcome(observer, last, controller):
    try:
        return observer(last, "punch_counter", epoch_of(last), controller)
    except REJECTED as error:
        return {"rejected": type(error).__name__, "reason": str(error)}


def run(lua_libs):
    here = Path(__file__).resolve().parent
    work = here.parents[1]
    croot = work.parent
    facing = croot / "imb-cqc-facing-20261118"
    previous = croot / "imb-scene-cycles-20261118"
    runtime = work / "whole-loop/runtime"
    hold_test = work / "whole-loop/hold-test-r2"
    paths = [
        facing, previous, facing / "scene-recovery/TWO-STATION-PLACEMENT.PRIVATE.json",
        facing / "punch-screen/PUNCH-PAIR-CONTROLS.PRIVATE.json",
        previous / "reply-bodies/REPLY-PAIR-CONTROLS.PRIVATE.json",
        work / "RETURN-CONTROLS-R3.PRIVATE.json", lua_libs,
    ]
    observer_path = here / "Observe-Scene-Trial.py"
    mod = runpy.run_path(str(observer_path))
    observe = mod["terminal_evidence"]
    hold_controller, return_controller = mod["HOLD_CONTROLLER"], mod["RETURN_CONTROLLER"]
    original_path = pinned(work / "return-command-r3/Observe-Scene-Trial.py", OLD_OBSERVER)
    original = runpy.run_path(str(original_path))["terminal_evidence"]
    convert = runpy.run_path(str(previous / "Test-Scene-Observer.py"))["native_table"]
    runtime_controller = pinned(runtime / "core/GameDir/mod/nlab/NativeCqcTraining.lua", HOLD_RUNTIME)
    archived_hold = pinned(hold_test / "ROLE-HOLD-REGRESSION.PRIVATE.json", HOLD_REGRESSION)
    archive = json.loads(archived_hold.read_bytes())
    assert archive["controller"] == HOLD_RUNTIME and archive["nativeGameplay"] is False

    captured, archived = {}, {}
    def check_hold(name, last, dest):
        result = outcome(observe, last, hold_controller)
        if last["state"] == "FINISHED":
            assert result.get("verifiedPoseMatchedHolds") == 12 and result["verifiedSwapArrivals"] == 12, (name, result)
            assert result["openingRoleEnds"] == result["replyRoleEnds"] == result["standingReturnEnds"] == 16
            assert result["visualReview"] == "pending"
        else:
            assert "rejected" in result, (name, result)
        dest[name] = result

    for name, terminal in archive["terminalEvidence"].items():
        check_hold(name, terminal, archived)
    case = archive["terminalEvidence"]["animated_root"]
    assert all("holdPath" in row for row in case["rehearsal"]["returns"])

    hold_suite_path = hold_test / "Test-Matched-Holds.py"
    hold_suite = runpy.run_path(str(hold_suite_path))["run"]
    hold_result = hold_suite(runtime, *paths, terminal_sink=lambda name, last: check_hold(name, convert(last), captured))
    assert set(captured) == set(hold_result["scenarios"]) == set(archive["scenarios"])
    assert "rejected" not in captured["translated_arrival"] and "rejected" in captured["incompatible_spacing"]

    altered = []
    faults = (
        "missing_hold", "wrong_hold_role", "generic_held_pose", "nonfinite_heading", "both_headings_rotated",
        "role_facing_instead_of_scene_heading", "common_xz_used_for_receiver", "receiver_local_y_in_hold_anchor",
        "ground_y_shift", "unbound_previous_endpoint", "same_pose_at_displaced_mark", "horizontal_arrival_over_2cm",
        "vertical_arrival_over_2cm", "nonfinite_arrival", "previous_round_arrival_time", "after_opening_arrival_time",
        "reuse_opening_command", "missing_arrival", "duplicate_arrival",
    )
    for fault in faults:
        last = deepcopy(case)
        trial = last["rehearsal"]
        row = next(r for r in trial["returns"] if r["holdPath"].endswith("_hold_recoil.gani"))
        partner = next(r for r in trial["returns"] if (r["round"], r["slot"]) == (row["round"], row["slot"]) and r is not row)
        prior = next(r for r in trial["ends"] if (r["round"], r["slot"], r["id"]) == (row["round"]-1, row["slot"], row["id"]))
        opening = next(r for r in trial["openingEnds"] if (r["round"], r["slot"], r["id"]) == (row["round"], row["slot"], row["id"]))
        if fault == "missing_hold":
            del row["holdPath"]
        elif fault == "wrong_hold_role":
            row["holdPath"] = partner["holdPath"]
        elif fault == "generic_held_pose":
            row["holdPath"] = opening["path"]
        elif fault == "nonfinite_heading":
            row["holdHeading"] = math.nan
        elif fault == "both_headings_rotated":
            row["holdHeading"] += .1
            partner["holdHeading"] += .1
        elif fault == "role_facing_instead_of_scene_heading":
            row["holdHeading"] = math.atan2(partner["requested"]["x"]-row["requested"]["x"],
                                            partner["requested"]["z"]-row["requested"]["z"])
        elif fault == "common_xz_used_for_receiver":
            row["holdAnchor"]["x"] = partner["holdAnchor"]["x"]
            row["holdAnchor"]["z"] = partner["holdAnchor"]["z"]
        elif fault == "receiver_local_y_in_hold_anchor":
            row["holdAnchor"]["y"] = row["requested"]["y"]
        elif fault == "ground_y_shift":
            row["holdAnchor"]["y"] += .01
        elif fault == "unbound_previous_endpoint":
            row["previousAnimatedEnd"]["x"] += .001
        elif fault == "same_pose_at_displaced_mark":
            for key in ("holdAnchor", "requested", "arrived"):
                row[key]["x"] += .004
        elif fault == "horizontal_arrival_over_2cm":
            row["arrived"]["x"] = row["requested"]["x"] + .021
        elif fault == "vertical_arrival_over_2cm":
            row["arrived"]["y"] = row["requested"]["y"] + .021
        elif fault == "nonfinite_arrival":
            row["arrived"]["y"] = math.inf
        elif fault == "previous_round_arrival_time":
            row["arrivedAt"] = prior["receivedAt"] - .01
        elif fault == "after_opening_arrival_time":
            row["arrivedAt"] = opening["sentAt"] + .01
        elif fault == "reuse_opening_command":
            row["commandId"] = opening["commandId"]
        elif fault == "missing_arrival":
            trial["returns"].remove(row)
        elif fault == "duplicate_arrival":
            trial["returns"].append(deepcopy(row))
        result = outcome(observe, last, hold_controller)
        assert "rejected" in result, (fault, result)
        altered.append({"case": fault, **result})

    valid = deepcopy(case)
    row = valid["rehearsal"]["returns"][0]
    row["arrived"] = {**row["requested"], "x": row["requested"]["x"] + .019}
    row["holdHeading"] += math.tau
    boundary = outcome(observe, valid, hold_controller)
    assert math.isclose(boundary["maximumHoldArrivalHorizontalMetres"], .019, abs_tol=1e-9)

    old_cases = {}
    archived_return = pinned(work / "return-test/THREE-BEAT-REGRESSION.PRIVATE.json", OLD_RETURN_REGRESSION)
    for name, last in json.loads(archived_return.read_bytes())["terminalEvidence"].items():
        old_result = outcome(original, last, return_controller)
        assert old_result == outcome(observe, last, return_controller), name
        assert (last["state"] != "FINISHED") == ("rejected" in old_result)
        old_cases[name] = old_result

    older_cases = {}
    counter_version = "0.3.0-scene-counter"
    counter_source = previous / "counter-command"
    old_suite = runpy.run_path(str(counter_source / "Test-Punch-Counter.py"))["run"]
    def compare_counter(name, last):
        last = convert(last)
        baseline = outcome(original, last, counter_version)
        assert baseline == outcome(observe, last, counter_version), name
        assert (last["state"] != "FINISHED") == ("rejected" in baseline)
        older_cases[name] = baseline
    old_suite(counter_source / "scene.3", *paths[:5], lua_libs, terminal_sink=compare_counter)
    assert len(older_cases) == 11
    assert "rejected" in outcome(observe, json.loads(archived_return.read_bytes())["terminalEvidence"]["animated_root"], hold_controller)

    return {
        "status": "OWNED_POSE_MATCHED_HOLD_OBSERVER_VERIFIED_OFFLINE",
        "observerSha256": sha(observer_path), "previousObserverSha256": sha(original_path),
        "holdRuntimeSha256": sha(runtime_controller), "holdRegressionSha256": sha(archived_hold),
        "holdSuitePythonSha256": sha(hold_suite_path), "holdSuiteLuaSha256": sha(hold_suite_path.with_name("Test-Matched-Holds.lua")),
        "historicalReturnReceiptSha256": sha(archived_return),
        "controller": hold_controller, "archivedTerminals": archived,
        "replayedTerminals": captured, "modifiedReceiptsRejected": altered, "acceptedNearBoundAndWrappedHeading": boundary,
        "historicalReturnCases": old_cases, "historicalCounterCases": older_cases,
        "nativeRun": False, "visualReview": "pending",
    }


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("lua_libs", type=Path)
    args = parser.parse_args()
    result = run(args.lua_libs)
    with Path(__file__).with_name("HOLD-OBSERVER-REGRESSION.PRIVATE.json").open("x", encoding="utf8") as stream:
        json.dump(result, stream, indent=2)
    for key in ("archivedTerminals", "replayedTerminals", "modifiedReceiptsRejected", "historicalReturnCases", "historicalCounterCases"):
        print(key, len(result[key]))