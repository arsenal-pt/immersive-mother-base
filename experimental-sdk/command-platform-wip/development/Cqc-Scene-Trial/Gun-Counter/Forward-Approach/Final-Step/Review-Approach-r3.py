"""Review immutable packed approach outputs. No solver, renderer, archive or game."""
from pathlib import Path
import datetime
import hashlib
import json
import math
import os
import sys

for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[key] = "1"
sys.path.insert(0, "G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/python-libs")
import numpy as np

CASE = Path(sys.argv[1]).resolve() if len(sys.argv) >= 2 else Path(__file__).resolve().parent
OUTPUT_RECEIPT = Path(sys.argv[2]).resolve() if len(sys.argv) == 3 else CASE / "APPROACH-COMPARISON.PRIVATE.json"
if len(sys.argv) > 3:
    raise ValueError("Usage: Review-Approach-r3.py [sealed_case [fresh_output_json]]")
PARENT = CASE.parent
N = PARENT.parent
CACHE = {}
READ_BYTES = 0
CAP = 16 * 1024 * 1024


def read(path):
    global READ_BYTES
    path = Path(path)
    if path not in CACHE:
        if READ_BYTES + path.stat().st_size > CAP:
            raise ValueError("Finite saved-evidence read cap before read")
        value = path.read_bytes()
        READ_BYTES += len(value)
        if READ_BYTES > CAP:
            raise ValueError("Finite saved-evidence read cap")
        CACHE[path] = value
    return CACHE[path]


def identity(path):
    value = read(path)
    return {"path": str(path), "bytes": len(value), "sha256": hashlib.sha256(value).hexdigest()}


def save(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2)


def array(path, shape):
    return np.frombuffer(read(path), dtype="<f4").reshape(shape)


def angles(a, b):
    a = a.astype(float)
    b = b.astype(float)
    dot = np.abs(np.sum(a * b, axis=-1) / np.linalg.norm(a, axis=-1) / np.linalg.norm(b, axis=-1))
    return 2 * np.degrees(np.arccos(np.clip(dot, 0, 1)))


def channel_bits(body, slot):
    at = 28 + 4 * slot
    width = body[at]
    offset = at + int.from_bytes(body[at + 1:at + 4], "little")
    key_bits = 39 if width == 12 else 96 if width == 32 else None
    if key_bits is None:
        raise ValueError("Unsupported reached channel width")
    count = 97 * (key_bits + 8) - 8
    return int.from_bytes(body[offset:offset + (count + 7) // 8], "little") & ((1 << count) - 1)


def main():
    job = CASE / "fk-check-r1"
    output = job / "output"
    report_path = output / "MARKED-APPROACH-FK.PRIVATE.json"
    config = json.loads(read(job / "INPUTS.PRIVATE.json"))
    report = json.loads(read(report_path))
    assert identity(report_path)["sha256"] == "fb66d8a4aa7aebfa4a8c5d35001751137e70f43ee80b4a3712f332f3392e7e95"
    previous_path = PARENT / "approach-corrected-r5-20261124/fk-check-r1/output/MARKED-APPROACH-FK.PRIVATE.json"
    previous = json.loads(read(previous_path))
    assert identity(previous_path)["sha256"] == "75691e498862785c79eaf04846c6f4873712374ca481f1c67a61a29f402aaf79"
    first_path = PARENT / "approach-marked-r3-20261124/fk-check-r2/output/MARKED-APPROACH-FK.PRIVATE.json"
    first = json.loads(read(first_path))
    weights_path = N / "imb-cqc-soldier-counter-20261118/counter-ground/SOLE-WEIGHTS.PRIVATE.json"
    weights = json.loads(read(weights_path))
    assert {w["bone"] for v in weights["feet"]["left"] for w in v} == {14, 15, 16}
    rows = []
    for current, old, baseline in zip(report["results"], previous["results"], first["results"]):
        name = current["name"]
        assert name == old["name"] == baseline["name"]
        body = read(Path(current["body"]["path"]))
        old_body = read(Path(old["body"]["path"]))
        bit_checks = [channel_bits(body, slot) == channel_bits(old_body, slot) for slot in range(56) if slot != 19]
        assert all(bit_checks), "Support-only revision altered another packed control"
        world = array(output / (name + ".quarter.world.f32"), (385, 96, 7))
        prior_world = array(previous_path.parent / (name + ".quarter.world.f32"), (385, 96, 7))
        soles = array(output / (name + ".quarter.soles.f32"), (385, 2, 142, 3))
        vertex = current["selectedRightPivotVertex"]
        pivot = soles[:, 1, vertex].astype(float)
        from_end = (pivot - pivot[-1]) * 1000
        locked_bound = float(np.linalg.norm(from_end[376:, [0, 2]], axis=1).max())
        band = np.flatnonzero(soles[288, 1, :, 1] <= soles[288, 1, :, 1].min() + .003)
        travel = np.linalg.norm((soles[288:, 1][:, band][:, :, [0, 2]] - soles[288, 1][band][:, [0, 2]]) * 1000, axis=-1)
        locked_travel = travel[88:].max(axis=0)
        source = current["trueNativeEntry"]
        point0 = np.array(source[0]["selectedRightMaterialXYZ"])
        point_quarter = np.array(source[1]["selectedRightMaterialXYZ"])
        point1 = np.array(source[-1]["selectedRightMaterialXYZ"])
        incoming = (point_quarter - point0) * 4000
        outgoing = (pivot[-1] - pivot[-2]) * 4000
        stock_points = np.array([x["rightVertices"] for x in source], dtype=float)
        stock_band = np.flatnonzero(stock_points[0, :, 1] <= stock_points[0, :, 1].min() + .003)
        stock_travel = np.linalg.norm((stock_points[:, stock_band][:, :, [0, 2]] - stock_points[0, stock_band][:, [0, 2]]) * 1000, axis=-1).max(axis=0)
        foot_turn = angles(world[:-1, [15, 19], 3:], world[1:, [15, 19], 3:]) * 4
        max_turn_at = foot_turn.argmax(axis=0)
        snapshots = []
        for frame in (72, 79.75, 80, 82, 88, 90, 91, 92, 93, 94, 95, 95.75, 96):
            i = round(frame * 4)
            snapshots.append({"frame": frame, "selectedMaterialXYZ": pivot[i].tolist(), "selectedMaterialOffsetFromEndMm": from_end[i].tolist(), "shoeLowYmm": (soles[i, :, :, 1].min(axis=1) * 1000).tolist()})
        rows.append({
            "name": name, "previousRole": current["previousRole"], "nextRole": current["nextRole"],
            "body": current["body"], "intervals": 96, "quarterSamples": 385,
            "firstThreeSupportIntervalsAndNativePrerollBitExact": current["protectedPackedKeys"],
            "all55NonRightGoalControlsBitExactVersusR5": all(bit_checks),
            "leftDriveBoneBuffersBitExactVersusR5": bool(np.array_equal(world[:, 14:17], prior_world[:, 14:17])),
            "leftWeightedMaterialUnchangedReason": "All contributing bone14/15/16 position/quaternion floats remain identical",
            "handPositionDifferenceVersusR5Mm": float(np.linalg.norm(world[:, [8, 12], :3] - prior_world[:, [8, 12], :3], axis=-1).max() * 1000),
            "startError": current["startError"], "endError": current["endError"],
            "selectedRightMaterialTravelMm": {"originalR3": baseline["rightPivotTravelMm"], "R5": old["rightPivotTravelMm"], "R6": current["rightPivotTravelMm"], "R6WorstFrame": current["rightPivotWorstFrame"], "locked94to96AlreadyRequires": locked_bound, "excessAboveLockedBound": current["rightPivotTravelMm"] - locked_bound},
            "rightLow3mmBand": {"vertices": band.tolist(), "maxEachMaterialTravelMm": travel.max(axis=0).tolist(), "locked94to96TravelFrom72Mm": locked_travel.tolist(), "plannedInterval": [72, 96], "largestAdditionalOverProtectedPerVertexMm": float((travel.max(axis=0) - locked_travel).max())},
            "sourceEntryRightMaterial": {"sourceFrames": [0, .25, .5, .75, 1], "selectedVertex": vertex, "selected0to1XYZmm": ((point1 - point0) * 1000).tolist(), "selected0toQuarterXYZmm": ((point_quarter - point0) * 1000).tolist(), "incomingVelocityMmPerSourceFrame": incoming.tolist(), "approachFinalQuarterVelocityMmPerSourceFrame": outgoing.tolist(), "velocityVectorMismatchMmPerSourceFrame": float(np.linalg.norm(outgoing - incoming)), "sourceLow3mmVertexIds": stock_band.tolist(), "source0to1LowestMaterialTravelMm": float(stock_travel.min()), "source0to1HighestBandMaterialTravelMm": float(stock_travel.max()), "sourcePoseInput": "Direct current native evaluator on hash-pinned original action bytes, same DDS3 rig; not saved-pose interpolation"},
            "soleMinimumMm": current["soleMinimumMm"], "soleMinimumAt": current["soleMinimumAt"],
            "addedDepthBelowOwnEndpointEnvelopeMm": current["addedSoleDepthBelowEndpointEnvelopeMm"],
            "plannedSupport": current["plannedSupport"], "minimumKneeBendDegrees": current["minimumKneeBendDegrees"],
            "legReachExcessMm": current["legReachExcessMm"], "IKGoalErrorMm": current["IKGoalErrorMm"],
            "maximumIncomingJointVelocityChangeMmPerFrame": current["maximumIncomingJointVelocityChangeMmPerFrame"],
            "maxLeftRightAnkleDegreesPerFrame": foot_turn.max(axis=0).tolist(),
            "ankleMaxTurnIntervalStart": (max_turn_at / 4).tolist(),
            "trajectory": snapshots,
            "landingOptionNotImplemented": {
                "precedingRightSwingFrames": [48,72],
                "ankle72to94XYZmm": ((world[376,19,:3]-world[288,19,:3])*1000).tolist(),
                "foot72to94Degrees": float(angles(world[288,19,3:],world[376,19,3:])),
                "selectedMaterial72to94XYZmm": ((pivot[376]-pivot[288])*1000).tolist(),
                "meanAllRightMaterial72to94XYZmm": ((soles[376,1]-soles[288,1]).mean(axis=0)*1000).tolist(),
                "scope": "If visible reversal remains unacceptable, land the final airborne right step into a measured pre-entry foot frame rather than translating it after planting. Requires changing current protected48..72 trajectory, fresh IK/weighted solve and visual review; not an accepted or executed correction.",
                "sourcePrereentryIsAuthored": True
            },
            "buffers": {"world": identity(output / (name + ".quarter.world.f32")), "soles": identity(output / (name + ".quarter.soles.f32")), "nativeEntryWorld": identity(output / (name + ".native-entry.world.f32"))},
        })
    receipt = {
        "schema": "gun-counter-forward-approach-correction-review-v1",
        "status": "OFFLINE_CANDIDATE_REDUCED_EXCESS_RETAINS_INCOMING_MOTION",
        "actualPackedReadback": identity(report_path), "previousReadback": identity(previous_path),
        "originalFailureReadback": identity(first_path), "job": identity(job / "JOB-RESULT.PRIVATE.json"),
        "pairManifest": identity(N / "imb-forward-handoff-live-20261124/tangent-bridge/recovery-pair/PAIR-MANIFEST.PRIVATE.json"),
        "controlInput": config["controls"],
        "controlIdentityScope": "Hash verified at actual solver input; reused from its pinned config to avoid duplicate large JSON read",
        "rows": rows, "logicalSavedEvidenceReadsBytes": READ_BYTES,
        "units": "Metres XYZ, quaternion XYZW, source-frame clock; nominal preview30fps is an authored convention",
        "fixedLayouts": {"layout0": "identity", "layout1": {"quaternion": [0,1,0,0], "translation": [-.12239178456366062,0,1.760846734046936]}, "physicalMapping": {"round1_A": "gun_player to layout1(gun_soldier)", "round1_B": "gun_soldier to layout1(gun_player)", "round2_A": "layout1(gun_soldier) to gun_player", "round2_B": "layout1(gun_player) to gun_soldier"}},
        "limits": ["Not a zero-slip or native-floor acceptance", "Original source low-shoe offsets and moving pivot remain", "Protected94/95 are authored tangent pre-roll, not original negative-time source footage", "Left swing clears the model plane allowance but its faster ankle turn needs visual judgment", "Support labels describe geometry; no force, full-triangle collision or gameplay proof", "Original135-frame actions and selected recovery bodies remain byte-identical; no external content, weapon ownership or original paired clock is proved", "No renderer, native game, archive, installation or canonical action in this revision"],
        "sources": [
            {"title": "MGSV Modding Wiki GANI", "revision": "2326cdf753a6fcfefb1867dd66ed97a078d4d114", "url": "https://github.com/mgsvmoddingwiki/mgsvmoddingwiki.github.io/blob/2326cdf753a6fcfefb1867dd66ed97a078d4d114/wiki/GANI.md"},
            {"title": "FoxRE verification baseline", "revision": "f14a8a1575671e483d66a613b9a8d2c2c42d3d72", "url": "https://github.com/WannabeCoderLuc/foxre-wiki/tree/f14a8a1575671e483d66a613b9a8d2c2c42d3d72"},
            {"title": "Fox Parser GANI reader", "revision": "e889474b7aa80a2dacc08e2cca6a997baad2f013", "url": "https://github.com/captainzero93/Fox_Parser/blob/e889474b7aa80a2dacc08e2cca6a997baad2f013/MgsvModBldr.Tools.Anim/AnimBitReader.cs#L55-L66"},
            {"title": "Fox Engine MTAR Blender tools reference", "revision": "7fa90e589349ad4ba87102f0061a8d8d343a8bf4", "url": "https://github.com/mctrollin/fox_engine_mtar_tools_blender/blob/7fa90e589349ad4ba87102f0061a8d8d343a8bf4/README.md"},
        ],
    }
    save(OUTPUT_RECEIPT, receipt)
    print(json.dumps({"report": identity(OUTPUT_RECEIPT), "rows": [{"name": x["name"], "support": x["selectedRightMaterialTravelMm"], "extraDepth": x["addedDepthBelowOwnEndpointEnvelopeMm"], "unchangedLeft": x["leftDriveBoneBuffersBitExactVersusR5"], "sourceVelocityDifference": x["sourceEntryRightMaterial"]["velocityVectorMismatchMmPerSourceFrame"]} for x in rows], "logicalBytes": READ_BYTES}, indent=2))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        raise SystemExit(1)
