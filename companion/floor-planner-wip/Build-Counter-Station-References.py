"""Project the mounted Command 1 walk-ins and the two counter openings onto the planning map."""
import argparse
import hashlib
import json
import math
from pathlib import Path


GEOMETRY = "fc2c688b5c5d9d73c44402699113864a0b6d90a9188b1774d9cf310095756b79"
ROUTES = "a949000b80ff4ed244d163adea441bc230455a5afd44d6a5f239323cc266c3ff"
OPENINGS = "333faa8c49b3baaa8d53e12286205aaabcc5701490ebb40c657a4b0864d3ca0c"
PACKAGE = "873c8177e57bd03e3f68fbb02d9aa34151a9bf0d66c0ebde8bcf1c97e46d9072"
PROFILE = "212189dfb3ad3cf99d406b513e0a3a2d517285db0a540fb9d3225707e7f671c8"


def read(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("Different counter source at " + str(path))
    return json.loads(data)


def point(record, walked=False):
    return {axis: record["start" + axis.upper() if walked else axis] for axis in ("x", "y", "z")}


def distance(a, b):
    return math.dist([a[k] for k in ("x", "y", "z")], [b[k] for k in ("x", "y", "z")])


def build(routes_path, openings_path, profile_path, package):
    trial = read(package / "SCENE-TRIAL-VERIFIED.json", PACKAGE)
    archive = read(package / "FORWARD-COUNTER-ARCHIVE.PRIVATE.json", trial["archiveProofSha256"])
    route = read(routes_path, ROUTES)
    marks = read(openings_path, OPENINGS)
    profile = json.loads(profile_path.read_bytes())
    if (archive["routeReceipt"] != ROUTES or route["sourceOpening"]["sha256"] != OPENINGS
            or trial["archiveSHA256"] != archive["sha256"] or profile["routesSHA256"] != ROUTES
            or profile["sourceOpeningsSHA256"] != OPENINGS or profile["luaSHA256"] != PROFILE
            or profile["registeredActorPaths"] != 20 or profile["observedRouteNames"] != 4):
        raise ValueError("The route and actor-motion packages disagree")
    stations = {row["station"]: row for row in marks["placements"]}
    observed = {(row["station"], row["frame"]): row for row in route["observations"]}
    checked = {(row["station"], row["actor"]): row["round1Round2AndReturnErrorMetres"] for row in profile["worldReadback"]}
    slots = {(site, actor) for site in (1, 2) for actor in "AB"}
    if set(stations) != {1, 2} or set(observed) != slots or set(checked) != slots:
        raise ValueError("Both complete stations are required")
    features, walks = [], []
    for site, actor in sorted(slots):
        slot = str(site) + actor
        row = observed[site, actor]
        start, stand = point(row, True), point(row)
        first, second = (entry[actor] for entry in stations[site]["actorOriginsByRound"])
        swap = point(second)
        if (len(checked[site, actor]) != 3 or max(checked[site, actor]) > 1e-5
                or abs(distance(start, stand) - .6) > 1e-5 or distance(stand, first) > 1e-5
                or not 1.53 < distance(stand, swap) < 1.54):
            raise ValueError("The actual walk-in or the second-round pose differs at " + slot)
        identifier = "gun-counter-" + slot.lower() + "-"
        movement = (("approach", "Walk-in", start, row["approachBearingDegreesSigned"],
                     "The short walk starts at the first node in the mounted Command route."),
                    ("stand", "Round 1", stand, row["decodedYawDegreesSigned"],
                     "This is the route's terminal mark. The arrow shows its decoded facing direction."),
                    ("swap", "Round 2", swap, second["actorYawDegrees"],
                     "This soldier begins the opposite role here after the landing, rise and forward steps."))
        for kind, label, location, heading, description in movement:
            features.append({"id": identifier + kind, "label": f"Counter {slot} · {label}", "kind": "point",
                             "category": "cqc", "layer": "mod", "layoutId": "3", "platformId": "ly003:0",
                             "floorId": "ly003:0:nav-y:-0.05065632", "worldY": location["y"], "heading": heading % 360,
                             "vertices": [location], "radius": 0, "slots": [], "trainingSlot": slot,
                             "stationNode": kind, "trainingDrill": "gun-counter", "showLabel": False,
                             "source": "Private scene.25 · Command 1 counter rehearsal", "description": description})
        walks.append({"approach": identifier + "approach", "stand": identifier + "stand"})
    return {"schema": 1, "geometryRevision": GEOMETRY, "features": features, "walkIns": walks}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("routes", "openings", "profile", "package", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    overlay = build(args.routes, args.openings, args.profile, args.package)
    with args.output.open("x", encoding="utf-8", newline="\n") as out:
        json.dump(overlay, out, ensure_ascii=False, indent=2, allow_nan=False)
        out.write("\n")
