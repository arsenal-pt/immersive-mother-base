"""Reject bad station geometry while accepting the two saved actor-local controller models."""
from pathlib import Path
import copy
import json
import math
import runpy
import sys


def alter(trial, name):
    evidence = trial["rehearsal"]
    actor = next(row for row in evidence["continuousStarts"] if row["role"] == "receiver" and row["round"] == 4)
    end = next(row for row in evidence["ends"] if row["commandId"] == actor["commandId"])
    if name == "double_partner_offset":
        cosine, sine = math.cos(actor["heading"]), math.sin(actor["heading"])
        x, z = .4806535840034485, .8024905920028687
        end["sourceTerminal"]["x"] += cosine*x + sine*z
        end["sourceTerminal"]["z"] += cosine*z - sine*x
    elif name == "wrong_finish_height":
        end["sourceTerminal"]["y"] += .12
    elif name == "translated_hold":
        hold = next(row for row in evidence["returns"] if row["id"] == actor["id"] and row["round"] == 4)
        hold["holdAnchor"]["x"] += .12
    elif name == "wrong_first_frame":
        actor["startFrame"] = 304
    else:
        raise ValueError(name)


def alter_return_request(trial, name):
    evidence = trial["rehearsal"]
    holds = evidence["returns"]
    if name == "extra_action_on_mark":
        hold = next(row for row in holds if "walkedReturn" not in row)
        start = next(row for row in evidence["continuousStarts"] if row["id"] == hold["id"] and row["round"] == hold["round"])
        end = next(row for row in evidence["ends"] if row["commandId"] == start["commandId"])
        start["motionRequests"] += 1
        end["motionRequests"] += 1
        return
    hold = next(row for row in holds if "walkedReturn" in row)
    walk = hold["walkedReturn"]
    if name == "missing_walk":
        del hold["walkedReturn"]
    elif name == "foreign_route":
        walk["route"] = "wrong_other_soldier_route"
    elif name == "unconfirmed_arrival":
        walk["arrived"]["x"] += .12
    elif name == "reversed_walk_times":
        walk["issued"], walk["held"] = walk["held"], walk["issued"]
    elif name == "unrelated_departure":
        walk["from"]["z"] += 2
    else:
        raise ValueError(name)


def main():
    handoff, directory, destination = map(Path, sys.argv[1:])
    current = runpy.run_path(str(handoff/"Review-Actor-Local-Punch.py"))["terminal_evidence"]
    prior = runpy.run_path(str(handoff/"Review-Station-Punch.py"))["terminal_evidence"]
    results = []
    for model in ("common_origin", "encoded_endpoint"):
        raw = json.loads((directory/(model+"-RAW.PRIVATE.json")).read_bytes())
        packet = next(row["terminal"] for row in raw["terminals"] if row["terminal"]["rehearsal"] == "punch_counter")
        for child in packet["pairSessions"]:
            local = child["last"]
            args = ("punch_counter", local["epoch"], "0.3.0-counter-no-overrides")
            accepted = current(local, *args, local_pair=True)
            assert accepted["rounds"] == 4 and accepted["cycles"] == 2
            try:
                prior(local, *args, local_pair=True)
            except ValueError as exc:
                assert "registered source end" in str(exc)
            else:
                raise AssertionError("The historical control unexpectedly admitted the actor-local role")
            rejected = {}
            for name in ("double_partner_offset", "wrong_finish_height", "translated_hold", "wrong_first_frame"):
                mutated = copy.deepcopy(local)
                alter(mutated, name)
                try:
                    current(mutated, *args, local_pair=True)
                except ValueError as exc:
                    rejected[name] = str(exc)
                else:
                    raise AssertionError(name)
            walk_names = ["extra_action_on_mark"]
            actual_corrections = sum("walkedReturn" in row for row in local["rehearsal"]["returns"])
            assert accepted["witnessedReturnRoutes"] == actual_corrections
            if actual_corrections:
                walk_names += ["missing_walk","foreign_route","unconfirmed_arrival","reversed_walk_times","unrelated_departure"]
            for name in walk_names:
                mutated = copy.deepcopy(local)
                alter_return_request(mutated, name)
                try:
                    current(mutated, *args, local_pair=True)
                except ValueError as exc:
                    rejected[name] = str(exc)
                else:
                    raise AssertionError(name)
            results.append({"model": model, "station": child["station"], "rounds": accepted["rounds"],
                            "documentedWalkingReturns": actual_corrections,
                            "cycles": accepted["cycles"], "rejected": rejected})
    with destination.open("x", encoding="utf-8") as stream:
        json.dump({"offlineSavedControllerData": True, "native": False, "stations": results},
                  stream, indent=2)
    print("Passed", len(results), "station/model combinations and", sum(len(row["rejected"]) for row in results), "adverse cases")


if __name__ == "__main__":
    main()
