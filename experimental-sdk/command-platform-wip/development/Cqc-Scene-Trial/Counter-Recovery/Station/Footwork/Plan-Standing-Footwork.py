"""Place the counter lead's boots using the measured contacts in the packed stock-derived action."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

SIDES = ("left", "right")
# Interval numbers are on ddwalk_counter's forward clock. A stationary shared boundary is double support.
# The broad left-leg sweep keeps its original high arc before its short follow-up placement.
SWINGS = {
    "left": [(0,13,0.043), (27,42,0.075), (77,103,0.095), (105,131,0.072)],
    "right": [(13,27,0.085), (42,77,0.115), (131,156,0.100)]
}


def smooth(t):
    t = max(0.0, min(1.0,t))
    return t*t*t*(10.0 + t*(-15.0 + 6.0*t))


def plant(vertices, first, last, pivot=False):
    subset = vertices[first:last+1]
    relative = subset[:,:,1] - subset[:,:,1].min(axis=1)[:,None]
    if pivot:
        # During the long left-foot pivot the heel rolls. Anchor the outsole material that stays
        # lowest throughout the turn, including the last loaded frames before the swing.
        heights = relative.max(axis=0)
        options = np.flatnonzero(heights <= heights.min() + 0.00012)
    else:
        heights = np.percentile(relative, 75, axis=0)
        options = np.flatnonzero(heights <= heights.min() + 0.008)
    means = subset.mean(axis=0)[:,[0,2]]
    choice = int(options[np.linalg.norm(means[options]-means.mean(axis=0),axis=1).argmin()])
    trace = subset[:,choice][:,[0,2]]
    anchor = trace[0] if first == 0 else trace[-1] if last == len(vertices)-1 else np.median(trace,axis=0)
    return dict(first=first, last=last, vertex=choice, xz=anchor.astype(float).tolist())


def material_offset(vertices, i, rest):
    return np.asarray(rest["xz"]) - vertices[i, rest["vertex"], [0,2]]


def build_roles(original, swings_by_side, pivot_stances=()):
    specs = {}
    for foot, side in enumerate(SIDES):
        vertices = original[:,foot]
        swings = swings_by_side[side]
        still = []
        first = 0
        for a,b,h in swings:
            still.append(plant(vertices,first,a,pivot=(side,first,a) in pivot_stances))
            first = b
        still.append(plant(vertices,first,len(vertices)-1))
        targets = []
        for i in range(len(vertices)):
            source_low = float(vertices[i,:,1].min())
            rest = next((p for p in still if p["first"] <= i <= p["last"]), None)
            if rest:
                index = rest["vertex"]
                dxz = material_offset(vertices,i,rest)
                height = source_low
            else:
                k = next(j for j,(a,b,h) in enumerate(swings) if a<i<b)
                a,b,clearance = swings[k]
                t = (i-a)/(b-a)
                edge = min(6.0,(b-a)/2.0)
                # Easing the contact offsets at either end starts and lands on the same material point.
                dxz = ((1-smooth((i-a)/edge))*material_offset(vertices,i,still[k]) +
                       (1-smooth((b-i)/edge))*material_offset(vertices,i,still[k+1]))
                index = still[k if t<0.5 else k+1]["vertex"]
                height = max(source_low, -0.0015 + clearance*np.sin(np.pi*t)**2)
            target = vertices[i,index].copy()
            target[[0,2]] += dxz
            target[1] = height
            targets.append(dict(vertex=index, target=[float(x) for x in target]))
        specs[side] = dict(swing=[dict(first=a,last=b,clearanceM=h) for a,b,h in swings],
                           planted=still, targets=targets)
    for i in range(len(original)):
        if sum(a<i<b for entries in swings_by_side.values() for a,b,_ in entries)>1:
            raise ValueError(f"Both feet scheduled to swing at {i}")
    return specs


def main(source, output):
    physical = source / "ddwalk_counter.soles.f32"
    manifest = json.loads((source/"PACKED-SHOE-SAMPLES.PRIVATE.json").read_bytes())
    body = next(r for r in manifest["records"] if r["name"] == "ddwalk_counter")
    if body["sourceSha256"] != "2983f0e5529b231054693afafaff1182e795c23c1bea68c150e7a7b9074862ef":
        raise ValueError("Expected the scene.9 standing lead")
    if hashlib.sha256(physical.read_bytes()).hexdigest() != body["sampleSha256"]:
        raise ValueError("Input material record changed")
    original = np.fromfile(physical,dtype="<f4").reshape(741,2,142,3)[::4].astype(float)
    specs = build_roles(original,SWINGS,{("left",42,77)})
    with output.open("x",encoding="utf8") as f:
        json.dump(dict(sourceBody=body["sourceSha256"], originalSoles=body["sampleSha256"],
                       frames=185, sides=specs), f, separators=(",",":"), allow_nan=False)


if __name__ == "__main__":
    main(*(Path(s).resolve() for s in sys.argv[1:]))
