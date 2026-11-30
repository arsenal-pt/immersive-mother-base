"""Compare solved Soldier2 bodies and weighted foot meshes, then inspect the role-swap cycle."""
import hashlib
import json
from pathlib import Path
import runpy
import sys

import numpy as np


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def new_json(path, obj):
    with path.open("x", encoding="utf8") as f:
        json.dump(obj, f, indent=2)


def main(base, work, rig):
    prior = base/"whole-loop/continuous-motions"
    fitted = work/"candidate2/solver"
    pose_file = "CONTINUOUS-POSES.PRIVATE.json"
    old = json.loads((prior/"solver"/pose_file).read_bytes())
    new = json.loads((fitted/pose_file).read_bytes())
    assert digest(rig) == "d4f92e666997e888fa4605fa786c456adc8c884e8b89d9189ec5048725b369b6"
    legs = {13, 17}
    protected = []
    for row in json.loads(rig.read_bytes())["fmdlBoneHierarchy"]:
        idx = row["boneIndex"]
        if idx in legs or row["parentIndex"] in legs:
            legs.add(idx)
        else:
            protected.append(idx)
    assert len(protected) == 83 and len(legs) == 13 and {8,12}.issubset(protected)
    report = {}
    with np.load(work/"before/SHOE-VERTICES.PRIVATE.npz") as before, np.load(work/"supported/SHOE-VERTICES.PRIVATE.npz") as after:
        for role in old:
            orig = np.asarray(old[role]["world"])
            updated = np.asarray(new[role]["world"])
            assert orig.shape == updated.shape == (305,96,7)
            assert np.array_equal(orig[:,protected],updated[:,protected])
            assert np.array_equal(orig[0],updated[0]) and np.array_equal(orig[208:],updated[208:])
            assert old[role]["roots"] == new[role]["roots"]
            xmin = np.linalg.norm((updated-orig)[:,[15,19]][:,:,[0,2]],axis=2).max()*1000
            assert xmin < .001
            role_report = {}
            supports = [[],[]]
            for side in ("left","right"):
                key = role+"_"+side
                a, b = before[key], after[key]
                horiz = (b-a)[:,:,[0,2]]
                surface = np.minimum(a[:,:,1],b[:,:,1]) <= .012
                mm = float(np.linalg.norm(horiz,axis=2)[surface].max()*1000)
                vel = float(np.linalg.norm(np.diff(horiz,axis=0),axis=2)[surface[1:] & surface[:-1]].max()*1000)
                old_h, new_h = [v[:,:,1].min(axis=1)*1000 for v in (a,b)]
                supports[0].append(old_h); supports[1].append(new_h)
                stance = (abs(old_h)<20) & (abs(new_h)<20)
                step = stance[1:] & stance[:-1]
                peak_v = [float(np.abs(np.diff(y))[step].max()) for y in (old_h,new_h)]
                assert new_h.min() > -2.5 and mm < .08 and vel < .08 and peak_v[1] <= peak_v[0]+.02
                role_report[side] = dict(beforeMinimumMm=float(old_h.min()),afterMinimumMm=float(new_h.min()),
                    peakNearFloorHorizontalChangeMm=mm,peakAddedHorizontalVelocityMmPerFrame=vel,
                    peakNearFloorVerticalSpeedMmPerFrameBeforeAfter=peak_v,
                    framesBelow3mmBeforeAfter=[int((y < -3.).sum()) for y in (old_h,new_h)])
            support = [float(np.min(v,axis=0).max()) for v in supports]
            assert abs(support[0]-support[1]) < .001
            report[role] = dict(feet=role_report,highestNearestBootMmBeforeAfter=support,
                identicalNonlegBones=len(protected), identicalActorRootAllFrames=True, unchangedHandPosesAllFrames=True,
                peakAnkleHorizontalChangeMm=float(xmin), identicalOriginalAndSwappedHolds=True, identicalWalkingSamples=97)
    cycle = work/"cycle"
    cycle.mkdir()
    parts = json.loads((prior/"cycle/SECTIONS-FROM-CONTINUOUS-BODIES.PRIVATE.json").read_bytes())
    for role,names in (("drill_lead",("punch","stagger","return_stagger")),("drill_partner",("recoil","counter","return_counter"))):
        full = new[role]
        for name,first,last in zip(names,(0,61,208),(61,208,304)):
            parts[name] = dict(frames=last-first,sha256=full["sha256"],roots=full["roots"][first:last+1],world=full["world"][first:last+1])
    allparts = cycle/"FITTED-SECTIONS.PRIVATE.json"
    new_json(allparts,parts)
    wrap = cycle/"CHECKED-WRAP.PRIVATE.json"
    runpy.run_path(str(base/"whole-loop/Check-Whole-Loop.py"))["main"](allparts,wrap,cycle/"CYCLE-POSES.npz")
    with np.load(prior/"cycle/CYCLE-POSES.npz") as a, np.load(cycle/"CYCLE-POSES.npz") as b:
        assert np.array_equal(a["phase"],b["phase"]) and np.array_equal(a["marks"],b["marks"])
        changed = np.any(a["world"]!=b["world"],axis=(1,2,3))
        assert np.array_equal(a["world"][:,:,protected],b["world"][:,:,protected])
        idx = np.flatnonzero(changed).tolist()
    new_json(cycle/"CHANGED-FRAMES.PRIVATE.json",idx)
    new_json(work/"FITTED-CONTACT-ACCEPTANCE.PRIVATE.json",dict(roles=report,referenceDeckY=0,
        decodedSource=digest(prior/"solver"/pose_file), decodedCandidate=digest(fitted/pose_file),wrapReceipt=digest(wrap),
        distinctChangedFramesOf620=len(idx),solverGameplay=False,ordinaryGameVerification=False))
    print(json.dumps(report))


if __name__=="__main__":
    main(*(Path(x).resolve() for x in sys.argv[1:]))
