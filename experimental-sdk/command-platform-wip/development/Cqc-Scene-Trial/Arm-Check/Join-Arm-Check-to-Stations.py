"""Join the checked DD physical frames to the four reopened Command 1 route endpoints."""
from pathlib import Path
import argparse
import hashlib
import json
import math
import numpy as np

def read_json(path):
    return json.loads(path.read_bytes())

def check_file(entry):
    path = Path(entry["path"])
    data = path.read_bytes()
    if len(data) != entry["bytes"] or hashlib.sha256(data).hexdigest() != entry["sha256"]:
        raise ValueError(f"Unexpected contents for {path.name}")
    return data

def to_world(point, yaw, origin):
    x, y, z = point
    return np.asarray(origin) + [math.cos(yaw)*x + math.sin(yaw)*z, y, -math.sin(yaw)*x + math.cos(yaw)*z]

def angle_delta(a, b):
    return (a - b + 180) % 360 - 180

def inspect(closure, controls, bodies):
    receipt = read_json(closure)
    if not receipt["writerClosed"] or len(receipt["routes"]) != 4:
        raise ValueError("Four closed, physically reopened approach routes are required")
    verified = json.loads(check_file(receipt["verification"]))
    for key in ("original740RoutesAndSpectatorsByteExact", "removalInverseExact",
                "fullIndependentFoxLibReadback", "physicalFPKReopened"):
        if not verified[key]:
            raise ValueError(f"Route readback incomplete: {key}")
    for key in ("candidateFRT", "candidateFPK"):
        check_file(receipt[key])
    motion = read_json(controls)
    frames = motion["physicalActorFrames"]
    roots = {}
    for q in (1, 2):
        folder = bodies / f"round{q}-readback"
        for row in read_json(folder / "PACKED-ARM-SHOES.PRIVATE.json")["records"]:
            name = row["name"]
            data = (folder / f"{name}.roots.f32").read_bytes()
            if hashlib.sha256(data).hexdigest() != row["rootsSha256"]:
                raise ValueError(f"Reopened root differs on {name}")
            roots[name] = np.frombuffer(data, dtype="<f4").reshape(row["samples"], 7).astype(float)
    report = {"physicalRouteFPKSHA256": receipt["candidateFPK"]["sha256"],
              "controlsSHA256": hashlib.sha256(controls.read_bytes()).hexdigest(),
              "inputApproachReceiptSHA256": hashlib.sha256(closure.read_bytes()).hexdigest(),
              "stations": [], "nativeGameplay": False}
    for station in (1, 2):
        rows = {r["frame"]: r for r in receipt["routes"] if r["station"] == station}
        if set(rows) != {"a", "b"}:
            raise ValueError("Physical A/B frames required at both stations")
        marks = {}
        for side in "ab":
            route = rows[side]
            read = route["readback"]
            if (route["routePoint"], route["terminalPoint"]) != (0, 1):
                raise ValueError("Expected an approach node and a distinct terminal standing node")
            start = np.array([read["startX"], read["startY"], read["startZ"]])
            end = np.array([read["x"], read["y"], read["z"]])
            yaw = read["decodedYawDegreesSigned"]
            bearing = math.degrees(math.atan2(end[0]-start[0], end[2]-start[2]))
            if abs(np.linalg.norm(end-start)-.6) > 1e-5 or abs(angle_delta(bearing, yaw)) > .001:
                raise ValueError("Walking direction differs from the reopened standing heading")
            marks[side] = {"route": route["name"], "approachNode": 0, "standingNode": 1,
                           "point": end.tolist(), "yawDegrees": yaw}
        a, b = marks["a"], marks["b"]
        source_offset = np.array(frames["b"]["originXZ"]) - frames["a"]["originXZ"]
        predicted_b = to_world(source_offset, math.radians(a["yawDegrees"]), a["point"])
        pos_error = float(np.linalg.norm(predicted_b - b["point"]) * 1000)
        source_yaw = math.degrees(frames["b"]["yawRadians"]-frames["a"]["yawRadians"])
        yaw_error = abs(angle_delta(b["yawDegrees"], a["yawDegrees"] + source_yaw))
        if pos_error > .03 or yaw_error > .001:
            raise ValueError("Reopened station cannot reproduce the two source launch frames")
        joins = {}
        for side, mark in marks.items():
            yaw = math.radians(mark["yawDegrees"])
            for q, next_q in ((1, 2), (2, 1)):
                end = roots[f"{side}_round{q}"][-1]
                start = roots[f"{side}_round{next_q}"][0]
                gap = float(1000*np.linalg.norm(to_world(end[:3],yaw,mark["point"]) -
                                                   to_world(start[:3],yaw,mark["point"])))
                dot = abs(end[3:] @ start[3:])/(np.linalg.norm(end[3:])*np.linalg.norm(start[3:]))
                turn = float(math.degrees(2*math.acos(np.clip(dot,0,1))))
                if gap > .01 or turn > .01:
                    raise ValueError("The physical role swap introduces a root jump")
                joins[f"{side}{q}-to-{side}{next_q}"] = {"rootGapMm": gap, "rootTurnDegrees": turn}
        report["stations"].append({"station": station, "physicalMarks": marks,
            "sourceSeparationErrorMm": pos_error, "relativeHeadingErrorDegrees": yaw_error,
            "roleHandoffs": joins})
    return report

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("closure", "controls", "bodies", "out"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    result = inspect(args.closure, args.controls, args.bodies)
    raw = (json.dumps(result, indent=2, allow_nan=False) + "\n").encode()
    if args.out.exists():
        if args.out.read_bytes() != raw:
            raise SystemExit("Different station join already exists")
    else:
        with args.out.open("xb") as stream:
            stream.write(raw)
    for row in result["stations"]:
        print("Station", row["station"], "relative location error mm", round(row["sourceSeparationErrorMm"], 5),
              "relative heading error degrees", round(row["relativeHeadingErrorDegrees"], 7),
              "largest role change mm", max(j["rootGapMm"] for j in row["roleHandoffs"].values()))
