"""Independent measurements on reopened buffers. No solver, asset or source changes."""
from pathlib import Path
import hashlib
import importlib.util
import json
import math
import os
import sys
for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"
CASE = Path(__file__).resolve().parent
N = CASE.parent.parent
sys.path.insert(0, "G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/python-libs")
import numpy as np
spec = importlib.util.spec_from_file_location("screen", CASE.parent / "Screen-Gun-Recovery-Feet.py")
screen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(screen)

def record(path):
    data = path.read_bytes()
    return {"path": str(path), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

def yaw(q):
    z = screen.rotate(q, np.array([0., 0., 1.]))
    return np.degrees(np.arctan2(z[..., 0], z[..., 2]))

def qmul(a, b):
    return np.concatenate((a[..., 3:] * b[..., :3] + b[..., 3:] * a[..., :3] + np.cross(a[..., :3], b[..., :3]),
        a[..., 3:] * b[..., 3:] - np.sum(a[..., :3] * b[..., :3], axis=-1, keepdims=True)), axis=-1)

def moved(pose, q, p):
    out = pose.copy()
    out[..., :3] = screen.rotate(q, pose[..., :3]) + p
    out[..., 3:] = qmul(q, pose[..., 3:])
    return out

def difference(a, b):
    qa = a[:, 3:] / np.linalg.norm(a[:, 3:], axis=1, keepdims=True)
    qb = b[:, 3:] / np.linalg.norm(b[:, 3:], axis=1, keepdims=True)
    angle = np.degrees(2*np.arccos(np.clip(np.abs((qa*qb).sum(axis=1)), 0, 1)))
    pos = np.linalg.norm(a[:, :3]-b[:, :3], axis=1)*1000
    return {"all96MaxPositionMm": float(pos.max()), "all96MaxOrientationDegrees": float(angle.max()),
        "wristPositionMm": pos[[8,12]].tolist(), "anklePositionMm": pos[[15,19]].tolist(),
        "pelvisPositionMm": float(pos[0]), "pelvisHeightDifferenceMm": float(1000*(b[0,1]-a[0,1]))}

def main():
    output = CASE / "FORWARD-RECOVERY-MEASUREMENTS.PRIVATE.json"
    assert not output.exists()
    data_dir = CASE / "bridge-r1"
    report = json.loads((data_dir / "RECOVERY-BRIDGE-READBACK.PRIVATE.json").read_bytes())
    weights_path = N / "imb-cqc-soldier-counter-20261118/counter-ground/SOLE-WEIGHTS.PRIVATE.json"
    weights = json.loads(weights_path.read_bytes())
    inputs = [record(weights_path), record(data_dir / "RECOVERY-BRIDGE-READBACK.PRIVATE.json")]
    poses, measurements = {}, []
    for role in ("gun_player", "gun_soldier"):
        world = data_dir / (role + ".cycle.world.f32")
        sole_file = data_dir / (role + ".quarter.soles.f32")
        body = np.fromfile(world, dtype="<f4").reshape(593,96,7).astype(np.float64)
        shoe = np.fromfile(sole_file, dtype="<f4").reshape(2369,2,142,3).astype(np.float64)
        assert np.isfinite(body).all() and np.isfinite(shoe).all()
        inputs.extend([record(world), record(sole_file)])
        independent = screen.soles(body, weights)
        skin_error = np.linalg.norm(independent-shoe[::4], axis=-1).max()*1000
        phases = []
        for phase, first, last in (("stock_action",0,135),("authored_bridge",135,159),("recovery_a",159,362),("recovery_b",362,592)):
            sample = shoe[first*4:last*4+1]
            low = sample[:,:,:,1].min(axis=2)*1000
            displacement = np.linalg.norm(sample[:,:,:,[0,2]]-sample[0][:,:,[0,2]],axis=-1)*1000
            phases.append({"phase":phase,"first":first,"last":last,
                "minSoleMm":low.min(axis=0).tolist(),"maxMinSoleMm":low.max(axis=0).tolist(),
                "highestOfLowerShoeMm":float(low.min(axis=1).max()),
                "maxMaterialHorizontalTravelMm":displacement.max(axis=(0,2)).tolist(),
                "leastMovingMaterialMaxTravelMm":displacement.max(axis=0).min(axis=1).tolist(),
                "bodySupportWarning":"Sole height alone is not force or support evidence, especially during a roll/fall."})
        joins = []
        for at in (135,159,362):
            before = (body[at,:,:3]-body[at-1,:,:3])*30
            after = (body[at+1,:,:3]-body[at,:,:3])*30
            selected = [0,3,4,8,12,15,19]
            joins.append({"frame":at,"units":"m/s at assumed30FPS, adjacent integer secants",
                "denseBone":[{"dense":i,"in":before[i].tolist(),"out":after[i].tolist(),
                    "velocityChangeMmPerSecond":float(np.linalg.norm(after[i]-before[i])*1000)} for i in selected]})
        poses[role] = body
        measurements.append({"role":role,"independentIntegerWeightedSkinMaxErrorMm":float(skin_error),
            "phases":phases,"joins":joins,
            "bridgePelvisXZTravelMm":float(np.linalg.norm(body[135:160,0][:,[0,2]]-body[135,0,[0,2]],axis=1).max()*1000),
            "bridgePelvisYawRangeDegrees":float(np.ptp(np.unwrap(np.radians(yaw(body[135:160,0,3:]))))*180/math.pi),
            "entryPose":body[0,[0,3,8,12,15,19]].tolist(),"finalPose":body[-1,[0,3,8,12,15,19]].tolist()})
    layouts_path = N / "imb-stock-gun-counter-review-20261120/ALTERNATING-WALK-TARGETS.PRIVATE.json"
    layouts = json.loads(layouts_path.read_bytes())
    inputs.append(record(layouts_path))
    # Exact saved layout1 transform. These are source-plane marks, not native approaches.
    shift = np.array([-.12239178456366062,0,1.760846734046936])
    halfturn = np.array([0.,1.,0.,0.])
    next_opening = []
    for role, opposite in (("gun_player","gun_soldier"),("gun_soldier","gun_player")):
        end = poses[role][-1]
        target = moved(poses[opposite][0],halfturn,shift)
        delta = difference(end,target)
        angle = float(yaw(end[0,3:])-yaw(target[0,3:]))
        h = math.radians(angle)/2
        q = np.array([0.,math.sin(h),0.,math.cos(h)])
        translation = end[0,:3]-screen.rotate(q,target[0,:3])
        translation[1] = 0
        registered = moved(target,q,translation)
        next_opening.append({"actorFinishes":role,"nextRole":opposite,
            "actualSavedAlternateMarkComparison":delta,"remainingShapeGapAfterYawXZPelvisRegistration":difference(end,registered),
            "roleRootOrNavWalkNotProved":True})
    result = {"schema":"forward-gun-recovery-measurement-v1","status":"OFFLINE_RECOVERY_PROTOTYPE_WITH_OPEN_SOURCE_FOOTING_AND_NEXT_ENTRY",
        "inputs":inputs,"roles":measurements,"nextOpening":next_opening,"nativeGameplay":False,
        "timing":"135 unchanged action intervals +24 authored bridge +433 retained watch/rise intervals. Video30FPS is an assumption, not measured native timing.",
        "metadataCorrection":"November20 INTEGER-FOOT-SCREEN rootExcludedEndpoints actually used .motion buffers including action root; numerical values unchanged.",
        "noCyclicQualification":True,"noWeaponTransfer":True}
    with output.open("x",encoding="utf-8") as stream:
        json.dump(result,stream,indent=2)
    print(json.dumps({"output":record(output),"weightedAgreementMm":[r["independentIntegerWeightedSkinMaxErrorMm"] for r in measurements],
        "nextOpening":next_opening},indent=2))
if __name__=="__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        raise SystemExit(1)
