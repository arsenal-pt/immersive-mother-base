"""Build the private Command 1 planner overlay from the measured standing-punch stations."""
import argparse
import hashlib
import json
from pathlib import Path

BASELINE = "8c65447f5d7d27091f74b1e2fbae222f9e668a902f6c18ec4977dce18d8764c7"
GEOMETRY = "fc2c688b5c5d9d73c44402699113864a0b6d90a9188b1774d9cf310095756b79"


def build(baseline):
    raw = baseline.read_bytes()
    if hashlib.sha256(raw).hexdigest() != BASELINE:
        raise ValueError("The standing-punch survey must match the scene.23 route and controller.")
    survey = json.loads(raw)
    features = []
    for station in survey["stations"]:
        for side in station["marks"]:
            letter = {"lead": "A", "partner": "B"}[side["side"]]
            slot = str(station["station"]) + letter
            entry, stand = side["nodes"]
            if entry != stand:
                raise ValueError("This route now has a distinct entrance; review its approach.")
            features.append({
                "id": "standing-punch-" + slot.lower() + "-stand",
                "label": "Standing punch " + slot + " · Standing mark",
                "kind": "point", "category": "cqc", "layer": "mod", "layoutId": "3",
                "platformId": "ly003:0", "floorId": "ly003:0:nav-y:-0.05065632",
                "worldY": stand["y"], "heading": side["routeFacingDegrees"] % 360,
                "vertices": [stand], "radius": 0, "slots": [], "trainingSlot": slot,
                "stationNode": "stand", "trainingDrill": "standing-punch", "showLabel": False,
                "source": "Staged scene.23 · Command 1 standing punch",
                "description": "The arrow shows the route’s standing direction. Both route nodes share this spot. "
                               "The pair changes roles on these marks. A soldier who leaves a mark walks back."
            })
    return {"schema": 1, "geometryRevision": GEOMETRY, "features": features, "walkIns": []}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("survey", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with args.output.open("x", encoding="utf-8", newline="\n") as destination:
        json.dump(build(args.survey), destination, indent=2, ensure_ascii=False, allow_nan=False)
        destination.write("\n")
