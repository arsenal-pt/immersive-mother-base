"""Exercise the kick observer against complete and interrupted records from the normal Lua controller."""
import argparse
from copy import deepcopy
import hashlib
import json
import re
from pathlib import Path
import runpy


def verify(reviewer, fixtures, profile, output):
    review = runpy.run_path(str(reviewer))["review"]
    source = json.loads(fixtures.read_bytes())
    if source.get("simulatedEngine") is not True:
        raise ValueError("Expected a captured Lua 5.1 named-route fixture")
    if source.get("version") == "1.0.0-scene.13":
        differences = source.get("diagnosticLineChanges", {})
        expected_changes = {"foreign_owner", "departure", "urgent_need"}
        if source.get("scenariosCompared") != 15 or set(differences) != expected_changes or len(source["cases"]) != 9:
            raise ValueError("Incomplete scene.13 release comparison")
        for name, change in differences.items():
            if set(change) != {"scene12", "scene13"}:
                raise ValueError("Missing original or revised diagnostic for " + name)
            old, new = change["scene12"], change["scene13"]
            source_line = r"NativeCqcTraining\.lua:\d+:"
            if old == new or re.sub(source_line, "", old, count=1) != re.sub(source_line, "", new, count=1):
                raise ValueError("Diagnostic changed beyond its source line for " + name)
    elif source.get("version") == "1.0.0-scene.14":
        comparison = json.loads((fixtures.parent/"THREE-TRAINING-DRILLS.PRIVATE.json").read_bytes())
        if (not comparison["passed"] or comparison["walkedKickCases"] != 15 or len(source["cases"]) != 9
                or hashlib.sha256(fixtures.read_bytes()).hexdigest() != comparison["kickHistories"]):
            raise ValueError("Missing the staged scene.14 movement comparisons")
    elif source.get("unchanged15Outcomes") is not True:
        raise ValueError("Expected the captured Lua 5.1 named-route fixture")
    motion = json.loads(profile.read_bytes())
    cases = source["cases"]
    successes, failures = {}, {}
    expected = {"animated_root", "role_mark", "section_entry", "asymmetric_arrival", "staggered_callbacks", "translated_arrival"}
    for name, last in cases.items():
        ends = last["rehearsal"]["ends"]
        epoch = ends[0]["epoch"] if ends else "unstarted"
        try:
            result = review(last, epoch, motion)
        except (ValueError, KeyError, TypeError) as error:
            if name in expected:
                raise
            failures[name] = str(error)
        else:
            if name not in expected:
                raise ValueError("Interrupted session was accepted: " + name)
            successes[name] = result
    if (set(successes) != expected or len(failures) != 3
            or any((row["distinctActionEnds"], row["matchedSwapHolds"]) != (64,12) for row in successes.values())
            or successes["animated_root"]["endpointReportsRequiringFootage"]
            or not successes["role_mark"]["endpointReportsRequiringFootage"]
            or not successes["section_entry"]["endpointReportsRequiringFootage"]):
        raise ValueError("Position-report or released-staff control differs")
    faults = {}
    for name in ("missing_end", "duplicate_end", "wrong_epoch", "different_footprint", "reversed_start", "wrong_staff",
                 "wrong_direction", "snap_during_return", "fabricated_position_report", "borrowed_end", "early_handoff"):
        packet = deepcopy(cases["animated_root"])
        trial = packet["rehearsal"]
        start = next(x for x in trial["actionStarts"] if (x["slot"], x["round"], x["role"], x["actionIndex"]) == (1, 2, "receiver", 2))
        end = next(x for x in trial["ends"] if x["commandId"] == start["commandId"])
        epoch = start["epoch"]
        if name == "missing_end":
            trial["ends"].pop()
        elif name == "duplicate_end":
            trial["ends"][0] = trial["ends"][1]
        elif name == "wrong_epoch":
            epoch += "_other_session"
        elif name == "different_footprint":
            start["anchor"]["z"] += .12
        elif name == "reversed_start":
            start["startFrame"] = start["frames"]
        elif name == "wrong_staff":
            start["staff"] = end["staff"] = start["staff"]+100
        elif name == "wrong_direction":
            start["heading"] += .4
        elif name == "snap_during_return":
            trial["returns"][0]["holdAnchor"]["x"] += .30
        elif name == "fabricated_position_report":
            end["reportedPosition"]["x"] += 5
        elif name == "borrowed_end":
            start["fromCommand"] = start["commandId"]
        elif name == "early_handoff":
            start["sentAt"] = end["sentAt"] = start["sentAt"]-.4
        try:
            review(packet, epoch, motion)
        except (ValueError, KeyError, TypeError) as error:
            faults[name] = str(error)
        else:
            raise ValueError("A broken role cycle was accepted: " + name)
    stamp = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    report = dict(nativeGameplay=False, sourceVersion=source["version"], fixtureSHA256=stamp(fixtures), profileSHA256=stamp(profile),
                  reviewerSHA256=stamp(reviewer), validSessions=successes, interruptedSessions=failures, alteredSessions=faults)
    with output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print("Verified",len(successes),"four-round sessions,",len(failures),"interruptions and",len(faults),"changed histories")
    print("Position reports needing footage:", {key: len(row["endpointReportsRequiringFootage"]) for key,row in successes.items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("reviewer", "fixtures", "profile", "output"):
        parser.add_argument(key, type=Path)
    verify(**vars(parser.parse_args()))
