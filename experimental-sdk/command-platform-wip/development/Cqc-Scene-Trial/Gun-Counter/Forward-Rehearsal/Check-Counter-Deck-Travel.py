"""Check the sampled paths of the two counter performers against both surveyed stations."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct
import subprocess


# The decoded ordinary DD skeleton uses joint 0 for the hips. The two ankle/toe pairs
# are the fitted joints used in the four-step recovery review.
FEET = {15, 16, 19, 20}
JOINTS = 96
POSE = struct.Struct("<3f16x")
OPENINGS = "333faa8c49b3baaa8d53e12286205aaabcc5701490ebb40c657a4b0864d3ca0c"
GEOMETRY = "fc2c688b5c5d9d73c44402699113864a0b6d90a9188b1774d9cf310095756b79"
CHECKER = "cdcda3da3f12c3420e7becc7884ea385ce89e297011f40a46a7fc9e4aa109d3e"
MAP_SOURCES = {
    "map-geometry.js": "5bcc0a89473cc045c6d7bd1900c9c4105527e21d8949193b97ca19835ba402ee",
    "polygon-clipping.js": "de2bdc061b61d537f7d12f6519f46e35113f0f246b6a06293a08b615454946cf",
    "workspace-references.json": "6d35d5fc9e7d2825ee2793b3ac7407b1b1b6196b4a149c15db7f8e43759ea20d",
}


def verified(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("Different input at " + str(path))
    return data


def project(point, station):
    x, z = (value - origin for value, origin in zip(point, station["openingSourceCenterXZ"]))
    angle = math.radians(station["yawDegrees"])
    c, s = math.cos(angle), math.sin(angle)
    px, pz = station["openingDeckCenterXZ"]
    return {"x": px + c*x + s*z, "y": station["standingAnchor"]["y"], "z": pz - s*x + c*z}


def add(bounds, x, z):
    bounds[0] = min(bounds[0], x)
    bounds[1] = min(bounds[1], z)
    bounds[2] = max(bounds[2], x)
    bounds[3] = max(bounds[3], z)


def station_areas(bounds, stations):
    left, bottom, right, top = bounds
    corners = ((left, bottom), (right, bottom), (right, top), (left, top))
    return [{"slot": site["station"], "points": [project(p, site) for p in corners]} for site in stations]


def run(cycle, openings, source, geometry, checker, draft, destination):
    marks = json.loads(verified(openings, OPENINGS))
    ledger = json.loads(verified(cycle / "TWO-ROUND-CONTINUITY.PRIVATE.json", marks["cycleSHA256"]))
    sites = marks["placements"]
    samples = ledger["twoRoundIntervals"]
    if samples != 1376 or ledger["cutsAfterIntervals"] != [592, 688, 1280, 1376]:
        raise ValueError("Unexpected counter duration or phase order")
    if [s["station"] for s in sites] != [1, 2] or set(ledger["outputs"]) != {"A", "B"}:
        raise ValueError("Both station transforms and both physical soldiers are required")
    tracks = {}
    limits = {key: [math.inf, math.inf, -math.inf, -math.inf] for key in ("feet", "skeleton")}
    opening_errors = []
    for actor, row in ledger["outputs"].items():
        if row["file"] != actor + ".two-rounds.world.f32" or row["samples"] != samples:
            raise ValueError("Unexpected actor or number of poses")
        data = verified(cycle / row["file"], row["sha256"])
        if len(data) != samples * JOINTS * POSE.size:
            raise ValueError("Incomplete joint track for " + actor)
        tracks[actor] = row["sha256"]
        for idx, (x, y, z) in enumerate(POSE.iter_unpack(data)):
            if not all(math.isfinite(v) for v in (x, y, z)):
                raise ValueError("Nonfinite position in " + actor)
            frame, joint = divmod(idx, JOINTS)
            add(limits["skeleton"], x, z)
            if joint in FEET:
                add(limits["feet"], x, z)
            if joint == 0 and frame in (0, 688):
                for site in sites:
                    predicted = project((x, z), site)
                    mark = site["actorOriginsByRound"][int(frame == 688)][actor]
                    opening_errors.append(math.hypot(predicted["x"] - mark["x"], predicted["z"] - mark["z"]))
    if len(opening_errors) != 8 or max(opening_errors) > 0.000001:
        raise ValueError("A projected actor does not match its own measured standing mark")
    verified(geometry, GEOMETRY)
    verified(checker, CHECKER)
    for name, pin in MAP_SOURCES.items():
        verified(source / name, pin)
    draft_bytes = draft.read_bytes()
    layout = json.loads(draft_bytes)
    if layout["draft"]["geometryRevision"] != GEOMETRY:
        raise ValueError("The saved draft uses a different survey")
    request = {"geometry": str(geometry), "source": str(source), "platformId": "ly003:0",
               "floorId": "ly003:0:nav-y:-0.05065632", "annotations": layout["draft"]["annotations"]}

    def compare(stations):
        return subprocess.run(["node", str(checker)], input=json.dumps({**request, "stations": stations}),
                              capture_output=True, text=True, timeout=45)

    coverage = {}
    for kind, bounds in limits.items():
        stations = station_areas(bounds, sites)
        trial = compare(stations)
        if trial.returncode:
            raise ValueError(kind + " bounds: " + trial.stderr.strip())
        coverage[kind] = {"sourceBoundsXZ": bounds, "stationRectangles": stations, "survey": json.loads(trial.stdout)}
    # Two identical sites must be rejected even when every individual point stands on the deck.
    actual = coverage["feet"]["stationRectangles"]
    overlap = compare([actual[0], {**actual[0], "slot": 2}])
    shifted = [{**v, "x": v["x"] + 10000} for v in actual[0]["points"]]
    outside = compare([{**actual[0], "points": shifted}, actual[1]])
    if overlap.returncode != 1 or "footprints overlap" not in overlap.stderr:
        raise ValueError("The deck checker accepted or misidentified coincident stations")
    if outside.returncode != 1 or "deck edge" not in outside.stderr:
        raise ValueError("The deck checker accepted or misidentified an off-platform station")
    if draft.read_bytes() != draft_bytes:
        raise ValueError("The planner draft changed during this check")
    result = {"physicalActors": list(tracks), "trackHashes": tracks, "cycleSha256": marks["cycleSHA256"],
              "openingSha256": OPENINGS, "geometrySha256": GEOMETRY, "checkerSha256": CHECKER,
              "draftRevision": layout["revision"], "draftSha256": hashlib.sha256(draft_bytes).hexdigest(),
              "sourceFramesPerActor": samples, "jointsPerActor": JOINTS, "footJointIds": sorted(FEET),
              "footSamplesAcrossPair": 2 * samples * len(FEET), "jointSamplesAcrossPair": 2 * samples * JOINTS,
              "worstIndependentOpeningErrorMetres": max(opening_errors), "coverage": coverage,
              "negativeChecks": {"overlap": overlap.stderr.strip(), "offDeck": outside.stderr.strip()},
              "scope": "Horizontal rectangles contain all sampled joint positions, including both ankle/toe pairs, across the two-round recording. Skin, props, loaded collision, native foot planting and the game blend into patrol require separate evidence."}
    with destination.open("x", encoding="utf-8") as out:
        json.dump(result, out, indent=2, allow_nan=False)
        out.write("\n")
    print(json.dumps({"footSamples": result["footSamplesAcrossPair"], "jointSamples": result["jointSamplesAcrossPair"],
                      "areasM2": {k: [s["areaM2"] for s in v["survey"]["stations"]] for k, v in coverage.items()},
                      "largestOpeningErrorMm": max(opening_errors)*1000, "negativeChecks": result["negativeChecks"]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("cycle", "openings", "source", "geometry", "checker", "draft", "destination"):
        parser.add_argument(arg, type=Path)
    run(**vars(parser.parse_args()))

