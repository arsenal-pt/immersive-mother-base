"""Correct only the saved last-step constraints; actual packed FK remains required.

The source action, endpoint pre-roll, first three supports and station bases are
immutable. Shoe prediction here uses the already solved ankle/shin positions.
"""
from pathlib import Path
import copy
import hashlib
import json
import os
import runpy
import sys

for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[variable] = "1"
sys.path.insert(0, "G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/python-libs")
import numpy as np

CASE = Path(__file__).resolve().parent
N = CASE.parent.parent
OLD = CASE.parent / "approach-marked-r3-20261124"
OLD_HASH = "b96c227741a4e74753099ebe04a1f8957cfb4349aced598d2dc47ed61da1da6a"


def identity(path):
    data = path.read_bytes()
    return {"path": str(path), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def main():
    target = CASE / "CORRECTED-APPROACH-CONTROLS-R5.PRIVATE.json"
    assert not target.exists()
    source = OLD / "MARKED-APPROACH-CONTROLS-R3.PRIVATE.json"
    assert identity(source)["sha256"] == OLD_HASH
    before = json.loads(source.read_bytes())
    after = copy.deepcopy(before)
    lib = runpy.run_path(str(OLD / "Author-Marked-Approach-r3.py"))
    station = runpy.run_path(str(N / "imb-cqc-return-20261118/Author-Station-Return.py"))
    mul, inv, rot = lib["mul"], lib["inverse"], lib["rotate"]
    norm, logq, h, qb = lib["normalize"], lib["logq"], lib["hermite"], lib["qbezier"]
    weights_path = N / "imb-cqc-soldier-counter-20261118/counter-ground/SOLE-WEIGHTS.PRIVATE.json"
    weights = json.loads(weights_path.read_bytes())["feet"]["left"]
    old_world = np.memmap(OLD / "fk-check-r2/output/round1_A.quarter.world.f32", dtype="<f4", mode="r", shape=(385, 96, 7))
    old_soles = np.memmap(OLD / "fk-check-r2/output/round1_A.quarter.soles.f32", dtype="<f4", mode="r", shape=(385, 2, 142, 3))

    def skin(pose):
        return np.array([sum((w["weight"] * (rot(pose[w["bone"], 3:], np.array(w["local"])) + pose[w["bone"], :3]) for w in vertex), np.zeros(3)) for vertex in weights])

    reconstruction_error = max(float(np.max(np.linalg.norm(skin(old_world[f * 4]) - old_soles[f * 4, 0], axis=1))) for f in (72, 80, 84, 88, 92, 94, 96))
    assert reconstruction_error < 0.000002, "Saved weighted sole reconstruction"
    trials = []
    frame_rows = after["cases"]["round1_A"]["frames"]
    frames = [[np.array(value, dtype=float) for value in row["controls"]] for row in frame_rows]
    plant_world = norm(mul(frames[72][0], frames[72][18]))
    finish_world = norm(mul(frames[94][0], frames[94][18]))
    next_world = norm(mul(frames[95][0], frames[95][18]))
    incoming_world = logq(mul(inv(finish_world), next_world))
    incoming_toe = logq(mul(inv(frames[94][22]), frames[95][22]))
    baseline_frames = copy.deepcopy(frames)
    for turn_at in (86, 88, 90, 92):
        trial = copy.deepcopy(baseline_frames)
        for f in range(73, 94):
            if f <= turn_at:
                foot_world = plant_world
                toe = frames[72][22]
            else:
                u = (f - turn_at) / (94 - turn_at)
                foot_world = qb(plant_world, finish_world, np.zeros(3), incoming_world, u, 94 - turn_at, station["slerp"])
                toe = qb(frames[72][22], frames[94][22], np.zeros(3), incoming_toe, u, 94 - turn_at, station["slerp"])
            trial[f][18] = norm(mul(inv(trial[f][0]), foot_world))
            trial[f][22] = toe.copy()
        lows = []
        for f in range(73, 94):
            pose = np.array(old_world[f * 4], dtype=float)
            old_ankle_q = pose[15, 3:].copy()
            local_toe_p = rot(inv(old_ankle_q), pose[16, :3] - pose[15, :3])
            local_toe_q = norm(mul(inv(old_ankle_q), pose[16, 3:]))
            toe_delta = norm(mul(inv(baseline_frames[f][22]), trial[f][22]))
            new_ankle_q = norm(mul(trial[f][0], trial[f][18]))
            pose[15, 3:] = new_ankle_q
            pose[16, :3] = pose[15, :3] + rot(new_ankle_q, local_toe_p)
            pose[16, 3:] = norm(mul(new_ankle_q, mul(local_toe_q, toe_delta)))
            lows.append((f, float(skin(pose)[:, 1].min())))
        trials.append({"turnStartFrame": turn_at, "predictedLowestYmm": min(value for f, value in lows) * 1000, "worstFrame": min(lows, key=lambda row: row[1])[0]})
        if turn_at == 90:
            frames = trial
    for f, values in enumerate(frames):
        frame_rows[f]["controls"] = [value.tolist() for value in values]

    # The prior proxy imposed a discontinuity at 80. Restore the real end goal
    # there, then ease continuously to the unchanged native pre-roll at 94.
    for name in ("round1_A", "round1_B"):
        rows = after["cases"][name]["frames"]
        start = np.array(rows[79]["controls"][19], dtype=float)
        end = np.array(rows[94]["controls"][19], dtype=float)
        speed = np.array(rows[95]["controls"][19], dtype=float) - end
        for f in range(80, 94):
            rows[f]["controls"][19] = h(start, end, np.zeros(3), speed, (f - 80) / 14, 14).tolist()
        after["cases"][name]["rightPivotIsRigidProxy"] = False
        after["cases"][name]["actualWeightedPivotFitRequired"] = True
    for dst, src in (("round2_B", "round1_A"), ("round2_A", "round1_B")):
        for row, original_row in zip(after["cases"][dst]["frames"], after["cases"][src]["frames"]):
            values = [np.array(value) for value in original_row["controls"]]
            row["controls"] = [value.tolist() for value in lib["transformed"](values)]
    # Retain the original authored endpoints and all source pre-roll keys exactly.
    protected = []
    for name in after["cases"]:
        for f in list(range(73)) + [94, 95, 96]:
            after["cases"][name]["frames"][f] = copy.deepcopy(before["cases"][name]["frames"][f])
            assert after["cases"][name]["frames"][f] == before["cases"][name]["frames"][f]
        protected.append({"case": name, "framesExactlyUnchanged": "0..72 and 94..96, all56 controls"})
    after["schema"] = "corrected-marked-gun-approach-control-candidate-v5"
    after["status"] = "PENDING_ACTUAL_WEIGHTED_FK"
    after["baselineControlPacket"] = identity(source)
    after["lightPrediction"] = {"savedSoleReconstructionMaxMm": reconstruction_error * 1000, "trials": trials, "selectedTurnStart": 90, "scope": "Integer saved shin/ankle positions; distal orientation prediction only, actual solver required"}
    after["protectedControls"] = protected
    after["physicalAcceptance"] = False
    after["newBodiesEncoded"] = False
    after["fullFKRun"] = False
    after["sourcePlaneClearanceAccepted"] = False
    with target.open("x", encoding="utf-8") as stream:
        json.dump(after, stream, indent=2)
    print(json.dumps({"output": identity(target), "prediction": after["lightPrediction"]}, indent=2))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        raise SystemExit(1)
