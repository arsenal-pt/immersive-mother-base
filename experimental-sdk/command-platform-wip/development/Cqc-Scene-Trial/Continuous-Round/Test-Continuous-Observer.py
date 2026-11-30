"""Check continuous rehearsal evidence and preserve the previous observer routes."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import runpy
import sys


HERE = Path(__file__).resolve().parent
WORK = HERE.parents[1]
CONTROLLER_SHA = "ec0c72f180e176aee58ad9e51595b11abfa1950085eeffe626e84c05f6af9dcb"
HOLD_OBSERVER_SHA = "cd66bd50ec08858a634904805e1364a95675b2da87a5e1f211f9dcdc885afbf0"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def epoch(last):
    trial = last["rehearsal"]
    records = trial.get("openingEnds") or trial["ends"] or trial.get("continuousStarts") or []
    return records[0]["epoch"] if records else "no-owned-starts"


def check(observe, last, controller):
    try:
        return observe(last, "punch_counter", epoch(last), controller)
    except (ValueError, TypeError, KeyError) as error:
        return {"error": str(error), "type": type(error).__name__}


def run(receipt):
    observer_path = HERE / "Observe-Scene-Trial.py"
    parent_path = WORK / "whole-loop/hold-observer/Observe-Scene-Trial.py"
    assert sha(parent_path) == HOLD_OBSERVER_SHA
    env = runpy.run_path(str(observer_path))
    observe = env["terminal_evidence"]
    previous = runpy.run_path(str(parent_path))["terminal_evidence"]
    version = env["CONTINUOUS_CONTROLLER"]
    fixture = json.loads(receipt.read_bytes())
    assert fixture["status"] == "OFFLINE_LUA51_CONTINUOUS_COUNTER" and fixture["controller"] == CONTROLLER_SHA
    terminal_cases = fixture["terminalEvidence"]
    assert set(terminal_cases) == set(fixture["scenarios"])
    positive, negative = {}, {}
    for name, last in terminal_cases.items():
        result = check(observe, last, version)
        if last["state"] == "FINISHED":
            assert result["continuousRoleStarts"] == result["continuousRoleEnds"] == result["verifiedUnchangedControllerRequests"] == 16
            assert result["verifiedPoseMatchedHolds"] == 12 and result["framesPerRole"] == 304, (name, result)
            assert result["openingRoleEnds"] == 0 and result["visualReview"] == "pending"
            assert fixture["scenarios"][name]["midClipActorControlCommands"] == 0
            positive[name] = result
        else:
            assert "error" in result
            negative[name] = result
    assert len(positive) == 5 and len(negative) == 8

    sample = terminal_cases["animated_root"]
    rejected = {}
    for fault in (
        "missing_start", "duplicate_start", "spoofed_identity", "different_command", "old_alias",
        "wrong_full_frame_count", "start_at_splice", "blend_inside_flow", "split_reply", "incorrect_request_serial",
        "hidden_extra_request_at_swap", "early_completion", "late_completion", "expanded_deadline",
        "moved_clip_anchor", "rotated_clip_heading", "different_partner_start", "wrong_hold_alias",
        "incorrect_hold_command", "wrong_reported_next_mark", "two_centimetre_limit",
    ):
        invalid = deepcopy(sample)
        trial = invalid["rehearsal"]
        start = next(row for row in trial["continuousStarts"] if row["round"] == 2 and row["role"] == "receiver")
        end = next(row for row in trial["ends"] if row["commandId"] == start["commandId"])
        hold = next(row for row in trial["returns"] if row["commandId"] == start["holdCommandId"])
        if fault == "missing_start":
            trial["continuousStarts"].remove(start)
        elif fault == "duplicate_start":
            trial["continuousStarts"][-1] = deepcopy(trial["continuousStarts"][0])
        elif fault == "spoofed_identity":
            start["identity"] += "-other"
        elif fault == "different_command":
            start["commandId"] += 1
        elif fault == "old_alias":
            start["path"] = start["holdPath"]
        elif fault == "wrong_full_frame_count":
            start["frames"] -= 1
        elif fault == "start_at_splice":
            start["startFrame"] = 61
        elif fault == "blend_inside_flow":
            start["interpFrame"] = 8
        elif fault == "split_reply":
            trial["replyEnds"] = [deepcopy(end)]
        elif fault == "incorrect_request_serial":
            end["motionRequests"] += 1
        elif fault == "hidden_extra_request_at_swap":
            start["motionRequests"] += 1
            end["motionRequests"] += 1
        elif fault == "early_completion":
            end["receivedAt"] = start["sentAt"] + .25
        elif fault == "late_completion":
            end["receivedAt"] = start["phaseDeadline"]
        elif fault == "expanded_deadline":
            start["phaseDeadline"] += 1
        elif fault == "moved_clip_anchor":
            start["anchor"]["x"] += .01
        elif fault == "rotated_clip_heading":
            start["heading"] += .3
        elif fault == "different_partner_start":
            start["sentAt"] += .30
            end["sentAt"] += .30
            end["receivedAt"] += .30
        elif fault == "wrong_hold_alias":
            start["holdPath"] = trial["returns"][0]["holdPath"]
            assert start["holdPath"] != hold["holdPath"]
        elif fault == "incorrect_hold_command":
            start["holdCommandId"] += 3200000
        elif fault == "wrong_reported_next_mark":
            hold["previousAnimatedEnd"]["z"] += .01
        elif fault == "two_centimetre_limit":
            hold["arrived"]["x"] = hold["requested"]["x"] + .021
        result = check(observe, invalid, version)
        assert "error" in result, (fault, result)
        rejected[fault] = result

    historical = {}
    for controller, old in (
        (env["HOLD_CONTROLLER"], WORK / "whole-loop/hold-test-r2/ROLE-HOLD-REGRESSION.PRIVATE.json"),
        (env["RETURN_CONTROLLER"], WORK / "return-test/THREE-BEAT-REGRESSION.PRIVATE.json"),
    ):
        terminals = json.loads(old.read_bytes())["terminalEvidence"]
        for name, last in terminals.items():
            old_result = check(previous, last, controller)
            assert old_result == check(observe, last, controller), (controller, name)
            if last["state"] == "FINISHED":
                assert "error" not in old_result
                assert "error" in check(observe, last, version)
        historical[controller] = {"cases": len(terminals), "previousResultsIdentical": True, "receiptSha256": sha(old)}

    return {
        "status": "CONTINUOUS_REHEARSAL_OBSERVER_VERIFIED_OFFLINE",
        "controller": version, "controllerSha256": CONTROLLER_SHA,
        "observerSha256": sha(observer_path), "priorObserverSha256": HOLD_OBSERVER_SHA,
        "runtimeReceiptSha256": sha(receipt), "complete": positive, "interrupted": negative,
        "modifiedReceiptsRejected": rejected, "historical": historical,
        "nativeRun": False, "visualReview": "pending",
    }


if __name__ == "__main__":
    result = run(Path(sys.argv[1]))
    with Path(sys.argv[2]).open("x", encoding="utf8") as stream:
        json.dump(result, stream, indent=2)
    print(len(result["complete"]), len(result["interrupted"]), len(result["modifiedReceiptsRejected"]), result["historical"])