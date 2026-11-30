"""Derive two alternating, fixed sets of walk-in marks for the stock gun counter.

Coordinates stay in the recorded motion's horizontal plane. The second layout
turns the entire pair through half a turn. With that angle fixed, the mean of
the two required translations minimizes the squared walking distances.
This emits walk targets, never animation commands or corrections to a pose.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path


ROLES = ("player2", "soldier2")
MARKS_DIGEST = "2de0c794997fc02368f625ff67d52dac47fded102658c76e620361db7820b5cc"


def yaw(pose):
    x, y, z, w = pose["quaternionXYZW"]
    if abs(x) + abs(z) > 0.00001:
        raise ValueError("The recorded action root is outside a horizontal turning frame")
    return math.degrees(2 * math.atan2(y, w)) % 360


def arrange(pose, layout, translation):
    x, y, z = pose["xyz"]
    if layout == 0:
        return {"position": [x, y, z], "yawDegrees": yaw(pose)}
    return {"position": [translation[0] - x, y, translation[1] - z],
            "yawDegrees": (yaw(pose) + 180) % 360}


def walking_join(start, target):
    delta = (target["yawDegrees"] - start["yawDegrees"] + 180) % 360 - 180
    return {"afterAction": start, "nextWalkTarget": target,
            "distanceMetres": math.dist(start["position"], target["position"]),
            "signedTurnDegrees": delta}


def plan(source):
    data = source.read_bytes()
    if hashlib.sha256(data).hexdigest() != MARKS_DIGEST:
        raise ValueError("The stock action marks have changed")
    measured = json.loads(data)
    opening, ending = measured["marks"]
    if [opening["frame"], ending["frame"]] != [0, 135]:
        raise ValueError("Unexpected stock motion endpoints")
    heights = [frame[role]["xyz"][1] for frame in (opening, ending) for role in ROLES]
    if max(heights) - min(heights) > .00001:
        raise ValueError("The two layouts require the same deck elevation")
    # For each swapped role the half-turn gives -opening + translation.
    # The two translations that would put one soldier exactly on their next
    # mark are ending[player] + opening[soldier] and the opposite pairing.
    translation = [sum(frame[role]["xyz"][axis] for role in ROLES
                       for frame in (opening, ending))/2 for axis in (0, 2)]
    layouts, transitions = [], []
    for layout in (0, 1):
        order = ROLES if layout == 0 else tuple(reversed(ROLES))
        starts = {actor: arrange(opening[role], layout, translation)
                  for actor, role in zip(("A", "B"), order)}
        ends = {actor: arrange(ending[role], layout, translation)
                for actor, role in zip(("A", "B"), order)}
        for poses, frame in ((starts, opening), (ends, ending)):
            separation = math.dist(poses["A"]["position"], poses["B"]["position"])
            if abs(separation-frame["rawRootSeparationMetres"]) > 1e-7:
                raise ValueError("A layout changed the stock partner spacing")
        layouts.append({"layout": layout, "roles": dict(zip(("A", "B"), order)),
                        "opening": starts, "ending": ends})
    for layout in (0, 1):
        next_layout = 1-layout
        routes = {actor: walking_join(layouts[layout]["ending"][actor],
                                      layouts[next_layout]["opening"][actor]) for actor in ("A", "B")}
        transitions.append({"fromLayout": layout, "toLayout": next_layout, "actors": routes})
    distances = [r["distanceMetres"] for t in transitions for r in t["actors"].values()]
    if max(distances)-min(distances)>1e-7:
        raise ValueError("An alternating walk did not return symmetrically to the two fixed layouts")
    return {"marksSHA256": MARKS_DIGEST, "method": "Two fixed stock pair layouts, alternate roles every round",
            "space": "Source action plane; an actual platform and its walkable approaches still need testing",
            "layout1HalfTurnTranslationXZMetres": translation, "layouts": layouts,
            "walksAtRoleChanges": transitions, "repeatLayoutAfterTwoRounds": 0,
            "actorTransformsIssued": False, "clipsChanged": False, "clearanceTestedInGame": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("marks", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report = plan(args.marks)
    data = (json.dumps(report, indent=2, allow_nan=False)+"\n").encode("utf-8")
    if args.output.exists():
        if args.output.read_bytes()!=data:
            raise ValueError("Output already has a different set of marks")
    else:
        with args.output.open("xb") as stream:
            stream.write(data)
    for edge in report["walksAtRoleChanges"]:
        print(edge["fromLayout"], edge["toLayout"], [(who, j["distanceMetres"], j["signedTurnDegrees"]) for who,j in edge["actors"].items()])
    print(args.output.name, hashlib.sha256(data).hexdigest())
