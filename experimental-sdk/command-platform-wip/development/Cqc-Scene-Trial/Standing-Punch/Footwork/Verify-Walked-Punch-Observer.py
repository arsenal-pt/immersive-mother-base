from pathlib import Path
import copy
import hashlib
import json
import runpy
import sys


def result(observer, last, controller):
    epoch = (last["rehearsal"].get("ends") or [{"epoch": "unstarted"}])[0]["epoch"]
    try:
        report = observer["terminal_evidence"](last, "punch_counter", epoch, controller)
        return {"accepted": True, "result": report}
    except (ValueError, KeyError, TypeError) as exc:
        return {"accepted": False, "error": str(exc)}


def main(current_source, previous_source, current_fixtures, previous_fixtures, output):
    current = runpy.run_path(str(current_source))
    previous = runpy.run_path(str(previous_source))
    cases = json.loads(current_fixtures.read_bytes())["cases"]
    checks = {name: result(current, last, current["WALKED_CONTROLLER"]) for name, last in cases.items()}
    prior = result(previous, cases["animated_root"], previous["CONTINUOUS_CONTROLLER"])
    print("Previous runtime check", prior)
    print([(k, v.get("accepted"), v.get("error")) for k, v in checks.items()])
    if set(k for k,v in checks.items() if v["accepted"]) != {"animated_root", "translated_arrival"} or prior["accepted"]:
        raise ValueError("Current arrivals and incompatible spacing must be distinguished")
    legacy = json.loads(previous_fixtures.read_bytes())["terminalEvidence"]
    for name, last in legacy.items():
        if result(previous,last,previous["CONTINUOUS_CONTROLLER"]) != result(current,last,current["CONTINUOUS_CONTROLLER"]):
            raise ValueError("Earlier observer behavior changed for " + name)
    faults = {}
    for mode in ("reverse_start", "moved_mark", "changed_heading", "changed_staff", "missing_hold", "translated_starts", "early_end"):
        bad = copy.deepcopy(cases["animated_root"])
        trial = bad["rehearsal"]
        start = next(x for x in trial["continuousStarts"] if x["round"] == 2 and x["role"] == "receiver")
        end = next(x for x in trial["ends"] if x["commandId"] == start["commandId"])
        hold = next(x for x in trial["returns"] if x["commandId"] == start["holdCommandId"])
        if mode == "reverse_start":
            start["startFrame"] = 304
        elif mode == "moved_mark":
            hold["holdAnchor"]["x"] += .05
        elif mode == "changed_heading":
            start["heading"] += .35
        elif mode == "changed_staff":
            start["staff"] += 1
        elif mode == "missing_hold":
            trial["returns"].remove(hold)
        elif mode == "translated_starts":
            for row in trial["continuousStarts"]:
                if row["round"] == 1:
                    row["anchor"]["x"] += .25
        elif mode == "early_end":
            end["receivedAt"] = end["sentAt"] + 1
        outcome = result(current, bad, current["WALKED_CONTROLLER"])
        if outcome["accepted"]:
            raise ValueError("Accepted a broken loop: " + mode)
        faults[mode] = outcome["error"]
    report = dict(nativeGameplay=False, actualVersion=current["WALKED_CONTROLLER"], original=prior, results=checks,
                  previousFixturesMatched=len(legacy), faultsRejected=faults, sourceSha256=hashlib.sha256(current_source.read_bytes()).hexdigest())
    with output.open("x", encoding="utf8") as stream:
        json.dump(report, stream, indent=2)
    print("Preserved", len(legacy), "earlier expectations and rejected",len(faults),"altered loops")


if __name__ == "__main__":
    main(*(Path(arg) for arg in sys.argv[1:]))
