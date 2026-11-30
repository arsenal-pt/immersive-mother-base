"""Export the four staged Command 1 walk-ins from their packed route and Lua profile."""
import argparse
import hashlib
import json
import math
from pathlib import Path

PROFILE_SHA = "cb0da1453de3f34d643c300401535838f557eaa52a8263edd91ad7f6a2427ef7"
ROUTES_SHA = "e0e66963dca3422b990f93bc59232be6f6a0df929c373de3b088bb92a217dd2b"
GEOMETRY_SHA = "fc2c688b5c5d9d73c44402699113864a0b6d90a9188b1774d9cf310095756b79"
PLATFORM = "ly003:0"
MAIN = PLATFORM + ":nav-y:-0.05065632"

def read_pinned(path, expected):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f"Unrecognized input: {path.name}")
    return json.loads(raw)

def station_overlay(profile_path, routes_path):
    profile = read_pinned(profile_path, PROFILE_SHA)
    record = read_pinned(routes_path, ROUTES_SHA)
    packed = record["reopenedFRT"]
    if not record["physicalFPKReopened"] or packed["sha256"] != record["candidateFRT"]["sha256"]:
        raise ValueError("Missing physical route readback")
    if record["candidateFPK"]["sha256"] != profile["provenance"]["routeFPKSHA256"]:
        raise ValueError("The controller and route package differ")
    routes = {route["name"]: route for route in record["routes"]}
    features = []
    walk_ins = []
    for number, station in enumerate(profile["stations"], start=1):
        for side, mark in zip(("a", "b"), station["marks"], strict=True):
            route = routes.pop(mark["name"])
            sample = route["readback"]
            stand = [sample[axis] for axis in "xyz"]
            start = [sample["start" + axis.upper()] for axis in "xyz"]
            if (route["station"], route["frame"], route["routePoint"], route["terminalPoint"]) != (number, side, 0, 1):
                raise ValueError("Station or node binding differs")
            yaw = math.degrees(mark["heading"]) % 360
            if mark["xyz"] != stand or abs(math.remainder(yaw - sample["decodedYawDegreesSigned"], 360)) > 0.002:
                raise ValueError("Standing mark or facing differs from Lua")
            if abs(math.dist(start, stand) - record["approachMetres"]) > 0.00001:
                raise ValueError("Unexpected walk-in length")
            slot = str(number) + side.upper()
            prefix = "arm-check-" + slot.lower()
            for tag, node, degrees, label in (
                ("approach", start, sample["approachBearingDegreesSigned"] % 360, "Walk-in"),
                ("stand", stand, yaw, "Standing mark"),
            ):
                detail = ("Start of the final approach. The soldier walks toward the standing mark."
                          if tag == "approach" else "The soldier keeps this side when the pair exchanges roles. The arrow shows his starting facing.")
                features.append({
                    "id": prefix + "-" + tag, "label": "CQC " + slot + " · " + label, "kind": "point",
                    "category": "cqc", "layer": "mod", "layoutId": "3", "platformId": PLATFORM, "floorId": MAIN,
                    "worldY": node[1], "heading": degrees, "vertices": [dict(zip("xyz", node, strict=True))],
                    "radius": 0, "slots": [], "trainingSlot": slot, "stationNode": tag, "showLabel": False,
                    "source": "Staged scene.17 · Command 1 arm check", "description": detail + " In-game movement awaits review.",
                })
            walk_ins.append({"approach": prefix + "-approach", "stand": prefix + "-stand"})
    if routes or len(walk_ins) != 4:
        raise ValueError("Expected four distinct walks on two stations")
    return {"schema": 1, "geometryRevision": GEOMETRY_SHA, "features": features, "walkIns": walk_ins}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("profile", "routes", "out"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    data = json.dumps(station_overlay(args.profile, args.routes), ensure_ascii=False, indent=2) + "\n"
    args.out.write_text(data, encoding="utf-8")

if __name__ == "__main__":
    main()
