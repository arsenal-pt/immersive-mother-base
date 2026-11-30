"""Read starting and finishing marks in the stock gun-counter action coordinate system."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import struct


def read_digest(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"Unexpected input: {path.name}")
    return data


def marks(point_check, key_csv, poses):
    evidence = json.loads(read_digest(point_check, "6bd4c7ead3bbd49a5a65bb018aa8084e2e3ea9e62e09b64051c15b705e226ff8"))
    keys = csv.DictReader(read_digest(key_csv, "52ecb1db5cda07e3f228de6995f10cc5c5a20cb2ef86e6141b9de72c3df1db9c").decode("utf-8-sig").splitlines())
    roots = {}
    for role, sha in evidence["rootSHA256"].items():
        raw = read_digest(poses / (role + ".on-dds3.root.pq.f32"), sha)
        if len(raw) != 136 * 28:
            raise ValueError("Expected 136 inclusive source poses")
        roots[role] = list(struct.iter_unpack("<7f", raw))
    comparison = next(r["rootComparisons"] for r in evidence["rows"] if
                      (r["role"], r["point"], r["kind"]) == ("soldier2", "ae572766", "Vector3"))
    samples = []
    for row in keys:
        if (row["role"], row["pointNameHash"], row["type"]) == ("soldier2", "ae572766", "Vector3"):
            xyz = tuple(float(row[k]) for k in ("x", "y", "z"))
            frame = int(row["rawFrame"])
            samples.append((frame, {r: math.dist(xyz, path[frame][:3])*1000 for r, path in roots.items()}))
    if len(samples) != 67 or [s[0] for s in samples] != sorted(set(s[0] for s in samples)):
        raise ValueError("Expected 67 distinct native keys")
    for role in roots:
        worst = max(samples, key=lambda s: s[1][role])
        if (worst[0] != comparison[role]["worstKeyFrame"] or
                abs(worst[1][role] - comparison[role]["maximumError"]) > .0001):
            raise ValueError("CSV and native decoded point measurements differ")
    endpoints = []
    for frame in (0, 135):
        player = roots["player2"][frame]
        soldier = roots["soldier2"][frame]
        dot = abs(sum(a*b for a,b in zip(player[3:], soldier[3:])))
        norm = math.sqrt(sum(a*a for a in player[3:]) * sum(b*b for b in soldier[3:]))
        endpoints.append(dict(frame=frame,
                              player2=dict(xyz=player[:3], quaternionXYZW=player[3:]),
                              soldier2=dict(xyz=soldier[:3], quaternionXYZW=soldier[3:]),
                              playerToSoldierXYZ=[b-a for a,b in zip(player[:3],soldier[:3])],
                              rawRootSeparationMetres=math.dist(player[:3], soldier[:3]),
                              rawRootOrientationDifferenceDegrees=math.degrees(2*math.acos(min(1,dot/norm)))))
    return dict(sourceIntervals=135, interpolatedKeyTimesUsed=False, keyedPointCount=len(samples),
                measuredPointHash="ae572766", rmsAgainstPlayerRootMm=comparison["player2"]["rmsError"],
                maximumAgainstPlayerRootMm=comparison["player2"]["maximumError"],
                maximumAtFrame=comparison["player2"]["worstKeyFrame"],
                rmsAgainstSoldierRootMm=comparison["soldier2"]["rmsError"],
                marks=endpoints, coordinates="Recorded action roots prior to any game station placement",
                appliedWorldTransform=False, attachmentRoleConfirmed=False,
                deckClearanceOrFootPlantConfirmed=False, gamePlaybackObserved=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("point-check", "key-csv", "poses", "out"):
        parser.add_argument("--"+name, type=Path, required=True)
    args = parser.parse_args()
    report = marks(args.point_check, args.key_csv, args.poses)
    data = (json.dumps(report, indent=2, allow_nan=False)+"\n").encode("utf-8")
    if args.out.exists():
        if args.out.read_bytes() != data:
            raise ValueError("Existing marks have a different source")
    else:
        with args.out.open("xb") as file:
            file.write(data)
    for mark in report["marks"]:
        print(mark["frame"], mark["rawRootSeparationMetres"], mark["rawRootOrientationDifferenceDegrees"], mark["playerToSoldierXYZ"])
    print(args.out.name, hashlib.sha256(data).hexdigest())
