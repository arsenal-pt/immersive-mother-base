"""Measure per-frame landmark travel through the two new forward recovery joins."""
from pathlib import Path
import hashlib
import json
import math
import sys


def vector(position):
    return tuple(position[key] for key in ("X", "Y", "Z"))


def delta(start, end):
    return tuple(b - a for a, b in zip(start, end))


def extract(frame):
    return {bone["dense"]: vector(bone["p"]) for bone in frame["bones"]}


def measure(frames, cut, frame_step):
    samples = [frames[cut + offset * frame_step] for offset in range(-4, 5)]
    points = [extract(s) for s in samples]
    keys = set(points[0])
    assert all(set(p) == keys for p in points)
    rows = []
    for key in sorted(keys):
        steps = [delta(a[key], b[key]) for a, b in zip(points, points[1:])]
        changes = [math.dist(a, b) * 1000 / frame_step ** 2 for a, b in zip(steps, steps[1:])]
        rows.append({
            "dense": key,
            "incomingMmPerFrame": round(math.dist(points[3][key], points[4][key]) * 1000 / frame_step, 4),
            "outgoingMmPerFrame": round(math.dist(points[4][key], points[5][key]) * 1000 / frame_step, 4),
            "changeVectorMmPerFrameSquared": round(changes[3], 4),
            "surroundingMaxChangeMmPerFrameSquared": round(max(changes[:3] + changes[4:]), 4),
        })
    return {"cut": cut, "sampleSpacingFrames": frame_step, "poseLabels": [s["phase"] for s in samples[3:6]],
            "landmarksCompared": len(keys), "largestChanges": sorted(rows, key=lambda x: -x["changeVectorMmPerFrameSquared"])[:4],
            "pelvis": next(x for x in rows if x["dense"] == 0)}


if __name__ == "__main__":
    source, dest = map(Path, sys.argv[1:])
    results = {}
    for name in ("gun_soldier", "gun_player"):
        path = source / (name + ".LANDMARKS.PRIVATE.json")
        raw = path.read_bytes()
        decoded = json.loads(raw)
        assert len(decoded) == 2369 and all(f["frame"] == i / 4 for i, f in enumerate(decoded))
        frames = {f["frame"]: f for f in decoded}
        results[name] = {"sourceSha256": hashlib.sha256(raw).hexdigest(), "cuts": [measure(frames, x, spacing) for x in (135, 159, 362) for spacing in (1, 0.25)]}
    result = dict(method="Consecutive decoded model-space landmark positions, per source sample. Fixed pair registration. No native clock or deck contact inferred.", roles=results)
    raw = (json.dumps(result, indent=2) + "\n").encode()
    if not dest.exists():
        with dest.open("xb") as stream: stream.write(raw)
    assert dest.read_bytes() == raw
    for role, data in results.items():
        for row in data["cuts"]:
            lead = row["largestChanges"][0]
            print(role, row["cut"], row["sampleSpacingFrames"], "landmark", lead["dense"], "in/out", lead["incomingMmPerFrame"], lead["outgoingMmPerFrame"], "velocity change", lead["changeVectorMmPerFrameSquared"], "nearby", lead["surroundingMaxChangeMmPerFrameSquared"])
