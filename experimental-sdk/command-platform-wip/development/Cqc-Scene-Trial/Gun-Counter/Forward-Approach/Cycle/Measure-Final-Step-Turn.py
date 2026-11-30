"""Compare the timing of both physical boots through the last step of each role change."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
sys.path.insert(0, "G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/python-libs")
import numpy as np


JOINTS = {"leftAnkle": 15, "leftToe": 16, "rightAnkle": 19, "rightToe": 20}


def rotation_step(a, b):
    a = a / np.linalg.norm(a, axis=1)[:, None]
    b = b / np.linalg.norm(b, axis=1)[:, None]
    # b * inverse(a) expresses both angular velocity samples in station space.
    av, aw = -a[:, :3], a[:, 3:]
    bv, bw = b[:, :3], b[:, 3:]
    vec = bw*av + aw*bv + np.cross(bv, av)
    w = (bw*aw).ravel() - np.sum(bv*av, axis=1)
    vec *= np.where(w < 0, -1.0, 1.0)[:, None]
    mag = np.linalg.norm(vec, axis=1)
    radians = 2*np.arctan2(mag, np.abs(w))
    return vec * np.divide(radians, mag, out=np.zeros_like(mag), where=mag>0)[:, None]


def peak(vectors, times, first, last):
    mask = (times >= first) & (times <= last)
    values = np.linalg.norm(vectors[mask], axis=1)
    index = int(np.argmax(values))
    return {"value": float(values[index]), "atSourceFrame": float(times[mask][index])}


def check(directory, expected_hash):
    report = directory/"MARKED-APPROACH-FK.PRIVATE.json"
    if hashlib.sha256(report.read_bytes()).hexdigest() != expected_hash:
        raise ValueError("Unexpected recorded approach")
    output = {}
    for row in json.loads(report.read_bytes())["results"]:
        name = row["name"]
        path = directory/(name+".quarter.world.f32")
        raw = path.read_bytes()
        poses = np.frombuffer(raw, dtype="<f4").reshape(385, 96, 7)
        measurements = {}
        for label, bone in JOINTS.items():
            quaternions = poses[:, bone, 3:].astype(float)
            angular = np.degrees(rotation_step(quaternions[:-1], quaternions[1:])) * 4
            changes = np.diff(angular, axis=0)
            positions = poses[:, bone, :3].astype(float)
            speeds = np.diff(positions, axis=0) * 4000  # millimetres per source frame
            ends = np.arange(1, 385)/4
            measurements[label] = {
                "earlierTurnDegPerFrame": peak(angular, ends, 0, 72),
                "lateTurnDegPerFrame": peak(angular, ends, 72.25, 94),
                "lateChangeInTurnRatePerQuarter": peak(changes, ends[1:], 72.25, 94.25),
                "lateMotionMmPerFrame": peak(speeds, ends, 72.25, 94),
                "finalSourceArrivalDegPerFrame": peak(angular, ends, 94.25, 96),
            }
        output[name] = {"joints": measurements, "bufferSha256": hashlib.sha256(raw).hexdigest()}
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prior", type=Path)
    parser.add_argument("prior_hash")
    parser.add_argument("current", type=Path)
    parser.add_argument("current_hash")
    parser.add_argument("result", type=Path)
    args = parser.parse_args()
    prior, current = check(args.prior, args.prior_hash), check(args.current, args.current_hash)
    receipt = {"priorReportSha256": args.prior_hash, "currentReportSha256": args.current_hash,
               "prior": prior, "current": current,
               "scope": "World ankle/toe angular and linear changes on the decoded model. These values locate motion for visual review."}
    with args.result.open("x", encoding="utf-8") as out:
        json.dump(receipt, out, indent=2, allow_nan=False)
        out.write("\n")
    for name in ("round1_A", "round1_B"):
        for label in JOINTS:
            old = prior[name]["joints"][label]["lateTurnDegPerFrame"]
            new = current[name]["joints"][label]["lateTurnDegPerFrame"]
            print(name, label, round(old["value"], 3), round(new["value"], 3), new["atSourceFrame"])

