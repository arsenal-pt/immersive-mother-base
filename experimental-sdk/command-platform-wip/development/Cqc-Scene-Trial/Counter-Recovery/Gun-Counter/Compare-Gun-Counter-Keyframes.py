"""Compare the native gun-counter motion-point keys to both decoded action roots.

Evaluate only original key times, in the recorded coordinates. No placement
fit, resampling, or ownership assumption enters this comparison.
"""
import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path
import statistics
import struct


def sha(data):
    return hashlib.sha256(data).hexdigest()


def components(value, count):
    if isinstance(value, dict):
        lower = {key.lower(): number for key, number in value.items()}
        value = [lower[k] for k in "xyzw"[:count]]
    if len(value) != count or not all(math.isfinite(x) for x in value):
        raise ValueError("Unexpected or nonfinite point key")
    return tuple(value)


def rotation_error(a, b):
    length = math.sqrt(sum(v*v for v in a) * sum(v*v for v in b))
    if not length:
        raise ValueError("Invalid root or point rotation")
    dot = abs(sum(x*y for x,y in zip(a,b))) / length
    return math.degrees(2 * math.acos(min(1, dot)))


def compare(curve, roots):
    frames = list(itertools.accumulate(curve["deltas"]))
    kind = curve["segmentType"]
    rotation = kind == "Quat"
    if kind not in ("Vector3", "Quat"):
        raise ValueError("Unknown motion point segment: " + kind)
    keys = [components(v, 4 if rotation else 3) for v in curve["values"]]
    if len(keys) != len(frames) or not keys or frames[0] < 0 or frames[-1] >= len(roots):
        raise ValueError("Point keys fall outside the 136 physical root samples")
    if any(a >= b for a,b in zip(frames,frames[1:])):
        raise ValueError("Expected monotonically increasing source times")
    error = rotation_error if rotation else lambda a,b: 1000 * math.dist(a,b)
    observed = [row[3:] if rotation else row[:3] for row in roots]
    values = [error(key, observed[frame]) for frame,key in zip(frames,keys)]
    worst = max(range(len(values)), key=values.__getitem__)
    return dict(sourceKeys=len(keys), interval=[frames[0],frames[-1]],
                units="degrees" if rotation else "mm", firstError=values[0], lastError=values[-1],
                worstKeyFrame=frames[worst], maximumError=values[worst], medianError=statistics.median(values),
                rmsError=math.sqrt(sum(v*v for v in values)/len(values)),
                measuredKeyTravel=sum(error(a,b) for a,b in zip(keys,keys[1:])))


def review(points_path, motion_case):
    source = points_path.read_bytes()
    if sha(source) != "b12a3e490cae9e8d602537e748cd82bfe8d0343acf3a0faaa36a42155b2dc0f4":
        raise ValueError("Unexpected native key readback")
    points = json.loads(source)
    closed_bytes = (motion_case / "CLOSED-STOCK-GUN-MOTION.PRIVATE.json").read_bytes()
    if sha(closed_bytes) != "b974bf44f6b4a51d540d690e370bd8b3e7beb79ff72c26b52276530bc4b6dae9":
        raise ValueError("Unexpected DD motion source")
    digests, roots = {}, {}
    for role in ("player2","soldier2"):
        path = motion_case / "poses" / (role + ".on-dds3.root.pq.f32")
        data = path.read_bytes()
        digests[role] = sha(data)
        if len(data) != 28 * 136 or digests[role].encode() not in closed_bytes:
            raise ValueError("Action root differs from the validated motion source")
        roots[role] = list(struct.iter_unpack("<7f", data))
    rows = []
    for role in points:
        for curve in role["decoded"]["decoded"]:
            rows.append(dict(role=role["role"],point=curve["nameHash"],kind=curve["segmentType"],
                             rootComparisons={key: compare(curve,path) for key,path in roots.items()}))
    if len(rows) != 8:
        raise ValueError("Expected two point units with position and rotation per actor")
    return dict(pointsSHA256=sha(source), rootSHA256=digests, rows=rows, sourceKeyTimesOnly=True,
                coordinateOffsetsApplied=False, synchronizedEnginePlaybackObserved=False,
                attachmentSemanticsObserved=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--points", type=Path, required=True)
    cli.add_argument("--motion", type=Path, required=True)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    report = review(args.points,args.motion)
    with args.out.open("x",encoding="utf-8") as output:
        json.dump(report, output, indent=2, allow_nan=False)
        output.write("\n")
    for row in report["rows"]:
        print(row["role"],row["point"],row["kind"],
              {role:(values["sourceKeys"], round(values["maximumError"],4), round(values["rmsError"],4))
               for role,values in row["rootComparisons"].items()})
