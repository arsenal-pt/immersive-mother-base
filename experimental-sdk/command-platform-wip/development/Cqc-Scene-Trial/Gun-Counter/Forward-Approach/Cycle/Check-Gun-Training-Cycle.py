"""Follow the same two soldiers through two forward counters and both changes of role."""
import argparse
import hashlib
import json
import os
from pathlib import Path

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np


LAYOUT_SHIFT = np.array([-.12239178456366062, 0.0, 1.760846734046936])
NAMES = {"A": ("gun_player", "gun_soldier"), "B": ("gun_soldier", "gun_player")}
JOINTS = 96


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read_frames(path, samples, ledger, expected=None):
    raw = path.read_bytes()
    actual = digest(raw)
    if expected is not None and expected != actual:
        raise ValueError(f"Unexpected decoded poses at {path}")
    if len(raw) != samples * JOINTS * 7 * 4:
        raise ValueError(f"Unexpected number of decoded joints at {path}")
    poses = np.frombuffer(raw, dtype="<f4").reshape(samples, JOINTS, 7)
    if not np.isfinite(poses).all():
        raise ValueError(f"Nonfinite joint at {path}")
    ledger[path.name] = {"bytes": len(raw), "sha256": actual}
    return poses


def turn_layout(poses):
    # The opposite opening is the saved 180-degree yaw about the station midpoint.
    moved = np.empty_like(poses)
    moved[..., :3] = poses[..., :3] * (-1, 1, -1) + LAYOUT_SHIFT
    x, y, z, w = poses[..., 3:].transpose(2, 0, 1)
    moved[..., 3:] = np.stack((z, w, -x, -y), axis=-1)
    return moved


def pose_error(left, right):
    residual = np.linalg.norm(left[:, :3].astype(float) - right[:, :3], axis=1)
    a, b = left[:, 3:].astype(float), right[:, 3:].astype(float)
    a /= np.linalg.norm(a, axis=1)[:, None]
    b /= np.linalg.norm(b, axis=1)[:, None]
    b *= np.where(np.sum(a*b, axis=1) < 0, -1.0, 1.0)[:, None]
    angle = 4*np.arctan2(np.linalg.norm(a-b, axis=1), np.linalg.norm(a+b, axis=1))
    return {"maxMm": float(residual.max()*1000), "maxDegrees": float(np.degrees(angle).max())}


def measure_join(previous, following):
    error = pose_error(previous[-1], following[0])
    if error["maxMm"] > .002 or error["maxDegrees"] > .0002:
        raise ValueError(f"Physical actor changes pose across the join {error}")
    incoming = previous[-1, :, :3].astype(float) - previous[-2, :, :3]
    outgoing = following[1, :, :3].astype(float) - following[0, :, :3]
    speed_change = 1000*np.linalg.norm(outgoing - incoming, axis=1)
    return dict(error, maxOneFrameVelocityChangeMm=float(speed_change.max()),
                ankleVelocityChangeMm=[float(speed_change[i]) for i in (15, 19)])


def check(recovery, approach, expected_report, destination, write_frames):
    report_file = approach/"MARKED-APPROACH-FK.PRIVATE.json"
    raw = report_file.read_bytes()
    if digest(raw) != expected_report:
        raise ValueError("Unexpected approach report")
    report = json.loads(raw)
    rows = {r["name"]: r for r in report["results"]}
    if len(rows) != 4 or report["source135IntervalsChanged"] or report["sourcePairPlacementChanged"]:
        raise ValueError("Expected the original stock counter and both fixed layouts")
    selected = json.loads((recovery/"DECODED-PAIR-FRAMES.PRIVATE.json").read_bytes())
    ledger, stock = {}, {}
    for row in selected["roles"]:
        name = row["role"]
        if name not in NAMES["A"] or row["frames"] != 593:
            raise ValueError("Unexpected action or recovery length")
        source = recovery/(name+".cycle.world.f32")
        if Path(row["file"]["path"]).resolve() != source.resolve():
            raise ValueError("The recovery receipt belongs to another file")
        stock[name] = read_frames(source, 593, ledger, row["file"]["sha256"])
    if set(stock) != set(NAMES["A"]):
        raise ValueError("Both recovery roles are required")

    checks, films = {}, {}
    for actor, (first, second) in NAMES.items():
        approaches = []
        for number, (old, new) in enumerate(((first, second), (second, first)), 1):
            name = f"round{number}_{actor}"
            row = rows[name]
            if (row["previousRole"], row["nextRole"], row["samples"], row["fixedPairBasisAcrossCut"]) != (old, new, 385, True):
                raise ValueError(f"Wrong role or layout for {name}")
            full_clock = read_frames(approach/(name+".quarter.world.f32"), 385, ledger)
            approaches.append(full_clock[::4])
        parts = [stock[first], approaches[0], turn_layout(stock[second]), approaches[1]]
        cuts = [measure_join(parts[i], parts[(i+1) % 4]) for i in range(4)]
        cycle = np.concatenate([parts[0]] + [part[1:] for part in parts[1:]])
        if len(cycle) != 1377:
            raise ValueError("Expected 1,376 forward intervals and the closing pose")
        wrong = pose_error(parts[0][-1], parts[1][-1])
        if wrong["maxMm"] < 10:
            raise ValueError("Reversed approach was indistinguishable from the correct cut")
        films[actor] = cycle
        checks[actor] = {"roles": [first, second], "cutsInOrder": cuts,
                         "backwardFirstApproachRejectedByMm": wrong["maxMm"]}
    destination.mkdir()
    outputs = {}
    if write_frames:
        for actor, data in films.items():
            # The endpoint repeats the opening. Display it once across consecutive loops.
            raw = data[:-1].astype("<f4", copy=False).tobytes()
            file = destination/(actor+".two-rounds.world.f32")
            with file.open("xb") as out:
                out.write(raw)
            outputs[actor] = {"file": file.name, "sha256": digest(raw), "samples": 1376}
    result = {
        "sourceReport": {"path": str(report_file), "sha256": expected_report},
        "inputs": ledger, "actors": checks, "twoRoundIntervals": 1376,
        "cutsAfterIntervals": [592, 688, 1280, 1376], "fullSourceIntervalsPerRound": 135,
        "outputs": outputs, "playbackRate": "30 fps only when used in a preview",
        "scope": "Pose continuity and one-frame velocities in fixed layouts. Shoe-contact quality, deck collision, held props and native gameplay have separate evidence.",
    }
    with (destination/"TWO-ROUND-CONTINUITY.PRIVATE.json").open("x", encoding="utf-8") as out:
        json.dump(result, out, indent=2, allow_nan=False)
        out.write("\n")
    print(json.dumps(checks))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("recovery", "approach"):
        parser.add_argument(key, type=Path)
    parser.add_argument("report_sha256")
    parser.add_argument("destination", type=Path)
    parser.add_argument("--write-frames", action="store_true")
    args = parser.parse_args()
    check(args.recovery, args.approach, args.report_sha256, args.destination, args.write_frames)

