"""Check torso pose, facing and continuity on decoded forward DD arm-check rounds."""
from pathlib import Path
import argparse
import hashlib
import json
import numpy as np

def read_json(path):
    return json.loads(path.read_bytes())

def pose_stats(angles, first_sample, oversample):
    peak = int(np.argmax(angles))
    return {
        "medianDegrees": float(np.median(angles)),
        "p95Degrees": float(np.percentile(angles, 95)),
        "maxDegrees": float(angles[peak]),
        "maxAtLocalFrame": (first_sample + peak) / oversample,
        "entryDegrees": float(angles[0]),
        "exitDegrees": float(angles[-1]),
    }

def compare_join(previous, following, hz):
    before = previous[-1] - previous[-2]
    after = following[1] - following[0]
    return {
        "poseDifferenceDegrees": float(following[0] - previous[-1]),
        "incomingDegreesPerSecond": float(before * hz),
        "outgoingDegreesPerSecond": float(after * hz),
        "changeDegreesPerSecond": float((after - before) * hz),
    }

def planar_front(left, right):
    lateral = left - right
    return np.stack((-lateral[..., 2], lateral[..., 0]), axis=-1)

def transform(points, yaw, origin):
    cosine, sine = np.cos(yaw), np.sin(yaw)
    rotate = np.array([[cosine, 0, sine], [0, 1, 0], [-sine, 0, cosine]])
    return points @ rotate.T + np.asarray(origin)

def check_rest_orientation(rig):
    raw = rig.read_bytes()
    expected = "d4f92e666997e888fa4605fa786c456adc8c884e8b89d9189ec5048725b369b6"
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Expected the joined ordinary DD skeleton")
    bones = json.loads(raw)["fmdlBoneHierarchy"]
    bind = np.array([bone["modelPosition4f"][:3] for bone in bones])
    # Upper arms originate at the visible shoulders. Confirm the normal's sign
    # independently using both ankle-to-toe directions on the neutral model.
    if (bones[6]["parentIndex"], bones[10]["parentIndex"]) != (5, 9):
        raise ValueError("Unexpected DD shoulder hierarchy")
    normal = planar_front(bind[6], bind[10])
    for ankle, toe in ((15, 16), (19, 20)):
        direction = (bind[toe] - bind[ankle])[[0, 2]]
        if bones[toe]["parentIndex"] != ankle or normal @ direction <= 0:
            raise ValueError("Unable to establish the forward half-plane")

def statistics(angles, oversample):
    return {
        "readyDegrees": float(angles[0]), "finishDegrees": float(angles[-1]),
        "medianDegrees": float(np.median(angles)), "maxDegrees": float(np.max(angles)),
        "maxAtLocalFrame": int(np.argmax(angles)) / oversample,
        "awaySamples": int(np.count_nonzero(angles > 90)), "totalSamples": len(angles),
    }

def facing_angles(actor, partner):
    direction = (partner[:, 0] - actor[:, 0])[:, [0, 2]]
    front = planar_front(actor[:, 6], actor[:, 10])
    norm = np.linalg.norm(direction, axis=1) * np.linalg.norm(front, axis=1)
    if np.min(norm) < 1e-5:
        raise ValueError("Partner line or shoulder plane is degenerate")
    return np.degrees(np.arccos(np.clip(np.sum(front * direction, axis=1) / norm, -1, 1)))

def measure(controls_path, packed, rig):
    check_rest_orientation(rig)
    profile = read_json(controls_path)
    first, last = profile["sourceFramesInclusive"]
    if first > last or profile["authoredReturnIntervals"] <= 0:
        raise ValueError("Expected forward source frames and a walking return")
    labels = {row["name"] for row in profile["unitContract"]}
    if not {"RIG_SKL_000_WAIST", "RIG_SKL_002_CHEST"} <= labels:
        raise ValueError("Expected the DD waist and chest control slots")
    frames = profile["physicalActorFrames"]
    bodies = {}
    roots = {}
    lean = {}
    summary = {}
    joins = {}
    for round_number in (1, 2):
        folder = packed / f"round{round_number}-readback"
        manifest = read_json(folder / "PACKED-ARM-SHOES.PRIVATE.json")
        scale = manifest["samplesPerInterval"]
        hz = scale * manifest["chosenIntervalsPerSecond"]
        split = (last - first) * scale
        for record in manifest["records"]:
            name = record["name"]
            side = name.split("_", 1)[0]
            if name != f"{side}_round{round_number}" or side not in {"a", "b"}:
                raise ValueError(f"Unexpected participant for {name}")
            n = record["samples"]
            expected = last - first + profile["authoredReturnIntervals"]
            if n != expected * scale + 1 or record["frames"] != expected:
                raise ValueError(f"Incorrect number of frames for {name}")
            for suffix, count in (("world", 96), ("roots", 1)):
                raw = (folder / f"{name}.{suffix}.f32").read_bytes()
                if hashlib.sha256(raw).hexdigest() != record[suffix + "Sha256"]:
                    raise ValueError(f"Unrecognized {suffix} readback for {name}")
                rows = np.frombuffer(raw, dtype="<f4").reshape(n, count, 7)
                if not np.isfinite(rows).all():
                    raise ValueError(f"Invalid floats for {name}")
                if suffix == "roots":
                    roots[name] = rows[:, 0].astype(float)
                else:
                    frame = frames[side]
                    bodies[name] = transform(rows[:, :, :3], frame["yawRadians"], frame["originXZ"])
            torso = bodies[name][:, 2] - bodies[name][:, 0]
            if np.min(torso[:, 1]) <= 0:
                raise ValueError(f"Invalid waist/chest vertical range for {name}")
            angle = np.degrees(np.arctan2(np.hypot(torso[:, 0], torso[:, 2]), torso[:, 1]))
            lean[name] = angle
            summary[name] = {"packedSHA256": record["sourceSha256"], "sampleHz": hz, "samples": n,
                             "stockLean": pose_stats(angle[:split + 1], 0, scale),
                             "recoveryLean": pose_stats(angle[split:], split, scale),
                             "stockToRecoveryLean": compare_join(angle[:split + 1], angle[split:], hz)}
        for side, other in (("a", "b"), ("b", "a")):
            name = f"{side}_round{round_number}"
            angle = facing_angles(bodies[name], bodies[f"{other}_round{round_number}"])
            summary[name]["stockFacing"] = statistics(angle[:split + 1], scale)
            summary[name]["recoveryFacing"] = statistics(angle[split:], scale)
    for side in "ab":
        for a, b in ((1, 2), (2, 1)):
            name, following = f"{side}_round{a}", f"{side}_round{b}"
            before, after = roots[name][-1], roots[following][0]
            q0, q1 = before[3:], after[3:]
            dot = abs(q0 @ q1) / (np.linalg.norm(q0) * np.linalg.norm(q1))
            joins[f"{name}-to-{following}"] = {
                "rootGapMm": float(1000 * np.linalg.norm(before[:3] - after[:3])),
                "rootRotationGapDegrees": float(np.degrees(2 * np.arccos(np.clip(dot, 0, 1)))),
                "facingGapDegrees": abs(summary[name]["recoveryFacing"]["finishDegrees"] -
                                        summary[following]["stockFacing"]["readyDegrees"]),
                "lean": compare_join(lean[name], lean[following], summary[name]["sampleHz"])}
    return {"sourceFramesInclusive": [first, last], "returnIntervals": profile["authoredReturnIntervals"],
            "roles": summary, "physicalRoleJoins": joins, "nativeGameplay": False,
            "interpretation": "Inclination uses waist 0 to chest 2 against vertical. Facing uses the forward shoulder-plane normal (upper-arm joints 6/10, sign confirmed on both neutral feet) against the line to the moving partner's waist, in the common physical frame. A deliberate angled guard can face the partner. The close-up native camera and actual game deck require their own review."}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("controls", type=Path)
    parser.add_argument("packed", type=Path)
    parser.add_argument("rig", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    result = measure(args.controls, args.packed, args.rig)
    raw = (json.dumps(result, indent=2, allow_nan=False) + "\n").encode()
    if args.out.exists():
        if args.out.read_bytes() != raw:
            raise SystemExit("Different measurement already exists at the output path")
    else:
        with args.out.open("xb") as stream:
            stream.write(raw)
    for name, row in result["roles"].items():
        print(name, "stock/recovery peak off-partner degrees", round(row["stockFacing"]["maxDegrees"], 2),
              round(row["recoveryFacing"]["maxDegrees"], 2), "away samples",
              row["stockFacing"]["awaySamples"] + row["recoveryFacing"]["awaySamples"])
    for name, row in result["physicalRoleJoins"].items():
        print(name, "root gap mm and degrees", row["rootGapMm"], row["rootRotationGapDegrees"],
              "inclination velocity before/after", round(row["lean"]["incomingDegreesPerSecond"], 2),
              round(row["lean"]["outgoingDegreesPerSecond"], 2))
