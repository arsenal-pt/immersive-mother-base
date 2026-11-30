"""Measure whether each DD torso faces its partner during both forward role changes."""
import hashlib
import json
import os
from pathlib import Path
import sys

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
sys.path.insert(0, "G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/python-libs")
import numpy as np


def unit_xz(vec):
    horizontal = vec[..., [0, 2]]
    lengths = np.linalg.norm(horizontal, axis=-1, keepdims=True)
    if (lengths < 1e-6).any():
        raise ValueError("Horizontal facing or partner direction is undefined")
    return horizontal / lengths


def chest_plane(p):
    return np.cross(p[..., 6, :] - p[..., 10, :], p[..., 2, :] - p[..., 0, :])


def main(cycle, rig_file, destination):
    rig_bytes = rig_file.read_bytes()
    rig_hash = hashlib.sha256(rig_bytes).hexdigest()
    if rig_hash != "d4f92e666997e888fa4605fa786c456adc8c884e8b89d9189ec5048725b369b6":
        raise ValueError("Unexpected ordinary DD rig")
    rig = json.loads(rig_bytes)["fmdlBoneHierarchy"]
    bind = np.array([row["modelPosition4f"][:3] for row in rig])
    left = unit_xz(bind[16] - bind[15])
    right = unit_xz(bind[20] - bind[19])
    front = unit_xz(chest_plane(bind))
    dots = [float(left @ front), float(right @ front)]
    if min(abs(dot) for dot in dots) < .75 or np.sign(dots[0]) != np.sign(dots[1]):
        raise ValueError("Both bind-pose toes must establish the same frontal side of the chest")
    sign = np.sign(dots[0])
    receipt_file = cycle/"TWO-ROUND-CONTINUITY.PRIVATE.json"
    receipt_bytes = receipt_file.read_bytes()
    receipt = json.loads(receipt_bytes)
    actors = {}
    for who in ("A", "B"):
        item = receipt["outputs"][who]
        data = (cycle/item["file"]).read_bytes()
        if hashlib.sha256(data).hexdigest() != item["sha256"] or item["samples"] != 1376:
            raise ValueError("Unexpected two-round motion for " + who)
        actors[who] = np.frombuffer(data, dtype="<f4").reshape(1376, 96, 7)[..., :3]
    output = {}
    for who, other in (("A", "B"), ("B", "A")):
        intervals = []
        for first in (592, 1280):
            samples = np.arange(first, first+97) % 1376
            me = actors[who][samples].astype(float)
            partner = actors[other][samples].astype(float)
            forward = sign*unit_xz(chest_plane(me))
            toward = unit_xz(partner[:, 0] - me[:, 0])
            cosine = np.sum(forward*toward, axis=1)
            angles = np.degrees(np.arccos(np.clip(cosine, -1, 1)))
            upright = me[:, 2] - me[:, 0]
            lean = np.degrees(np.arctan2(np.linalg.norm(upright[:, [0, 2]], axis=1), upright[:, 1]))
            intervals.append({"firstCycleFrame": first, "sourceFrames": len(samples),
                              "atRecoveryEndDegrees": float(angles[0]), "atNextOpeningDegrees": float(angles[-1]),
                              "worstAngleFromPartnerDegrees": float(angles.max()),
                              "worstAngleAtApproachFrame": int(np.argmax(angles)),
                              "partnerBehindChestAtFrames": np.flatnonzero(cosine < 0).tolist(),
                              "torsoInclinationFromVerticalDegrees": [float(lean.min()), float(lean.max())]})
        output[who] = intervals
    result = {"rigSha256": rig_hash, "cycleReportSha256": hashlib.sha256(receipt_bytes).hexdigest(),
              "bindChestNormalDotLeftRightToeDirections": dots, "actors": output,
              "scope": "Independent chest-plane geometry on both complete 96-interval approaches and both following opening poses. Shoulder line uses rig bones 6 and 10. Waist-to-chest uses 0 and 2. This measures torso bearing, not eye direction or native game placement."}
    with destination.open("x", encoding="utf-8") as out:
        json.dump(result, out, indent=2, allow_nan=False)
        out.write("\n")
    print(json.dumps(output))


if __name__ == "__main__":
    main(*(Path(v) for v in sys.argv[1:]))

