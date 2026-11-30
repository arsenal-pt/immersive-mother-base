"""Lift each penetrating DDS3 sole through its own vertical Soldier2 IK control."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

SOURCE = "7b65ac6708890ccb14188de94f895d0ccd89847bce824943c534df5157101e1d"
POSES = "48bd024cc4b17f272a48469a54ceb1e436b3b818ae1f5fe6b158bc6a80c64069"


def fit(heights):
    # Build a local upper envelope from true skin contact. The window tapers before a
    # foot reaches the floor so a one-frame low vertex cannot cause a one-frame pop.
    height_mm = heights * 1000.
    demand = np.where(height_mm < -2.5, -1.65 - height_mm, 0.)
    demand[208:] = 0.
    extent = 7
    envelope = np.zeros_like(demand)
    for frame in np.flatnonzero(demand):
        first = max(0, frame - extent)
        last = min(len(demand), frame + extent + 1)
        u = np.abs(np.arange(first,last) - frame) / extent
        weight = (1 + np.cos(np.pi * u)) / 2.
        envelope[first:last] = np.maximum(envelope[first:last], demand[frame] * weight)
    # A 3-point weighted average of a radius-one upper envelope still meets demand.
    pad = np.pad(envelope, 1)
    upper = np.maximum(np.maximum(pad[:-2], pad[1:-1]), pad[2:])
    lift = np.convolve(upper, [.25,.50,.25], "same")
    # Frame 208 and the whole following walking return must match the retained return.
    lift[205:209] *= np.array([1., .93, .66, 0.])
    lift[208:] = 0.
    # Give a boot that is about to carry weight its original ground contact.
    # Bounding total sole height also leaves airborne feet on their recorded paths.
    lift = np.minimum(lift, np.maximum(0., 1.0 - height_mm))
    assert lift[0] == 0 and lift[-1] == 0 and lift.max() < 20.
    return lift / 1000.


def main(original, survey, out):
    raw = original.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == SOURCE
    assert json.loads((survey/"SHOE-SURVEY.PRIVATE.json").read_bytes())["posesSha256"] == POSES
    data = json.loads(raw)
    changes = {}
    with np.load(survey/"SHOE-VERTICES.PRIVATE.npz", allow_pickle=False) as feet:
        for role, rec in data["actors"].items():
            for side, slot in (("left",16),("right",19)):
                key = role + "_" + side
                lift = fit(feet[key][:,:,1].min(axis=1))
                for frame in np.flatnonzero(lift):
                    rec["frames"][int(frame)]["controls"][slot][1] += float(lift[frame])
                changes[key] = dict(frames=int((lift > 0).sum()), peakMm=float(lift.max()*1000),
                                    maxSpeedMmPerFrame=float(np.abs(np.diff(lift)).max()*1000))
    out.mkdir()
    with (out/"FITTED-CONTROLS.PRIVATE.json").open("x", encoding="utf8") as stream:
        json.dump(data, stream, separators=(",",":"), allow_nan=False)
    with (out/"FIT-EDITS.PRIVATE.json").open("x", encoding="utf8") as stream:
        json.dump(changes, stream, indent=2)
    print(changes)


if __name__ == "__main__":
    main(*(Path(a).resolve() for a in sys.argv[1:]))
