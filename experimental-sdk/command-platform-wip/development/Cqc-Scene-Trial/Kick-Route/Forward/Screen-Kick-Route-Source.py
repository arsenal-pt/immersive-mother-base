"""Measure kick/recovery timing and same-footprint swap gaps from retained DD packets."""
from argparse import ArgumentParser
from bisect import bisect_right
import hashlib
import json
import math
from pathlib import Path
import runpy
import struct

SCENE = "p51_010040_000_final"
ROLES = {"kick": (26, 28), "fall": (23, 25)}
FIRST = 2386
JOIN = 2459
LAST = 3121
BONES = (15, 16, 19, 20)  # left ankle/toe, right ankle/toe
PIN = {
    "PAIR-2026-2304.PRIVATE.json": "3b15ff1d38f572d74cff22a978b2808f73198f4da0572abc585fb8717350872d",
    "PAIR-23-26-KEYS.PRIVATE.json": "7b1b272d6f1a21002028ed2eec1dca339880225289efbbe77ee6e4b14a5131ce",
    "PAIR-CONTINUATION-2459-2999.PRIVATE.json": "954f30d1f6b68a21dd2bdedf7ac7c6004bbb4e1edd01459a9b075b90b4fe49bf",
    "PAIR-RISE-3000-3149.PRIVATE.json": "cadcf4d1dc1cbfadafb744099582e498f0b57e4e957760cfc0ae9d07ed306751",
    "DDS3-RIG-JOIN.PRIVATE.json": "d4f92e666997e888fa4605fa786c456adc8c884e8b89d9189ec5048725b369b6",
    "FOLLOW-THROUGH-POSTURES.PRIVATE.json": "cb4f750837a01d6b0a26976cb802c043318b3f27417f67612be379bc730a1d22",
    "RECEIVER-STANDING-SEARCH.PRIVATE.json": "32e4bcb0f5f7a0056fe5333841177a08052b1ec6340bc6c61cf85b67e5676b0c",
    "GANI2-FULL-CONTROLS.PRIVATE.json": "390441b7f814365a22d475fbe34fb7993e832bef116e9038161cc0920d2e89e0",
    "GANI2-RECOVERY-FORWARD-COMPARISON.PRIVATE.json": "74ce1bd53df39cbd7fa47dcb7642cdcdd38db4cfc02516c99a4e740a77886d1a",
    "TWO-STATION-PLACEMENT.PRIVATE.json": "5914d0afd162d8f9308225ef7c275657e1bf0a03fe3c50c892b1eeb99912f41b",
    "RECOVERY-PREVIEW.PRIVATE.json": "5b5ae1e3753d97850f0ff969d9545c7148734ea8cd8587af9f9392096e8314c7",
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def subtract(a, b):
    return tuple(x - y for x, y in zip(a, b))


def scale(a, by):
    return tuple(x * by for x in a)


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def horizontal(a, b):
    return math.hypot(a[0] - b[0], a[2] - b[2])


def multiply(a, b):
    xyz = add(add(scale(a[:3], b[3]), scale(b[:3], a[3])), cross(a, b))
    return (*xyz, a[3] * b[3] - dot(a[:3], b[:3]))


def rotate(q, v):
    twice = scale(cross(q, v), 2)
    return add(add(v, scale(twice, q[3])), cross(q, twice))


def norm(q):
    return scale(q, 1 / math.sqrt(dot(q, q)))


def slerp(a, b, fraction):
    cosine = dot(a, b)
    if cosine < 0:
        b, cosine = scale(b, -1), -cosine
    if cosine > .99999:
        return norm(add(scale(a, 1 - fraction), scale(b, fraction)))
    angle = math.acos(cosine)
    return add(scale(a, math.sin((1 - fraction) * angle) / math.sin(angle)),
               scale(b, math.sin(fraction * angle) / math.sin(angle)))


def rotation_error(a, b):
    return math.degrees(2 * math.acos(min(1, abs(dot(norm(a), norm(b))))))


def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def sweep(pair, recovery):
    source_pins = {}

    def read(path):
        raw = path.read_bytes()
        actual = digest(raw)
        if actual != PIN[path.name]:
            raise ValueError(f"Source differs from frozen hash: {path}")
        source_pins[path.name] = {"path": str(path), "sha256": actual, "bytes": len(raw)}
        return json.loads(raw)

    documents = [read(recovery.parent / "punch-screen/PAIR-2026-2304.PRIVATE.json"),
                 read(pair / "PAIR-23-26-KEYS.PRIVATE.json"),
                 read(recovery / "PAIR-CONTINUATION-2459-2999.PRIVATE.json"),
                 read(recovery / "PAIR-RISE-3000-3149.PRIVATE.json")]
    assert all(doc["scene"] == SCENE for doc in documents)
    rig = read(pair / "DDS3-RIG-JOIN.PRIVATE.json")
    old = read(recovery / "FOLLOW-THROUGH-POSTURES.PRIVATE.json")
    upright_search = read(recovery / "RECEIVER-STANDING-SEARCH.PRIVATE.json")
    controls = read(pair / "soldier2-binding/inverse-controls/GANI2-FULL-CONTROLS.PRIVATE.json")
    rise = read(recovery / "recover-oracle/GANI2-RECOVERY-FORWARD-COMPARISON.PRIVATE.json")
    placements = read(recovery / "TWO-STATION-PLACEMENT.PRIVATE.json")
    preview = read(recovery / "RECOVERY-PREVIEW.PRIVATE.json")
    assert controls["sourceSampleRangeInclusive"] == [FIRST, JOIN] and controls["frameCount"] == JOIN - FIRST
    assert rise["roles"]["recovery"]["frames"] == LAST - JOIN
    assert rise["fallTerminalToFirstRecovery"] == {"channels": 56, "joinRotation": 0, "joinVector": 0}
    assert preview["nativeGameFps"] is None and preview["previewSourceSamplesPerSecond"] == 60
    assert upright_search["firstSustainedCandidate"] == 3092

    # Use the same audited QUAT18 helper. This imports definitions only, as the original pose replay did.
    dequant_path = pair.parent / "gani-compatibility-check/compare_gani_layout.py"
    raw = dequant_path.read_bytes()
    source_pins[dequant_path.name] = {"path": str(dequant_path), "sha256": digest(raw), "bytes": len(raw)}
    dequant = runpy.run_path(str(dequant_path))["dequant"]

    bones = rig["fmdlBoneHierarchy"]
    assert len(bones) == 96 and [b["boneIndex"] for b in bones] == list(range(96))
    parents = [b["parentIndex"] for b in bones]
    assert [(i, parents[i]) for i in BONES] == [(15, 14), (16, 15), (19, 18), (20, 19)]
    stock = [tuple(map(f32, b["modelPosition4f"][:3])) for b in bones]
    local = [stock[i] if p < 0 else tuple(map(f32, subtract(stock[i], stock[p]))) for i, p in enumerate(parents)]

    packets = {}
    for doc in documents:
        for p in doc["packets"]:
            key = p["startFrame"]
            if key in packets:
                assert all(p[name] == packets[key][name] for name in ("frameCount", "move", "skel", "base")), key
            packets[key] = p
    ordered = sorted(packets)
    assert all(a + packets[a]["frameCount"] == b for a, b in zip(ordered, ordered[1:])), ordered

    def curve(channel, t):
        keys = channel["keys"]
        assert keys and not channel["flags"] & 2, channel
        i = bisect_right(keys, t, key=lambda row: row[0]) - 1
        assert i >= 0
        a = keys[i]
        b = keys[i + 1] if i + 1 < len(keys) else None
        f = (t - a[0]) / (b[0] - a[0]) if b else 0
        if channel["type"] == 0:
            quat = norm(dequant(*a[1:]))
            return slerp(quat, norm(dequant(*b[1:])), f) if f else quat
        vector = tuple(a[1:])
        return add(vector, scale(subtract(b[1:], vector), f)) if f else vector

    def pose(role, frame):
        skel, move = ROLES[role]
        start = ordered[bisect_right(ordered, frame) - 1]
        packet = packets[start]
        t = frame - start
        assert 0 <= t < packet["frameCount"]
        rot, pos = packet["move"][str(move)]
        root = curve(pos, t)
        if pos["flags"] & 4:
            root = add(root, packet["base"])
        world_q = curve(rot, t)
        by_bone = {k["bodyBoneIndex"]: k["channels"] for k in packet["skel"][str(skel)]}
        positions, rotations = [], []
        for i, parent in enumerate(parents):
            pr, pp = (world_q, root) if parent < 0 else (rotations[parent], positions[parent])
            translation, rotation = local[i], (0, 0, 0, 1)
            if i in by_bone:
                channels = by_bone[i]
                rotation = curve(channels[0], t)
                if len(channels) > 1:
                    offset = curve(channels[1], t)
                    translation = offset if parent < 0 else add(translation, offset)
            positions.append(add(pp, rotate(pr, translation)))
            rotations.append(norm(multiply(pr, rotation)))
        return {"root": root, "headingQuaternionXyzw": world_q, "positions": positions, "rotations": rotations}

    def summary(p):
        pts = p["positions"]
        toe = [pts[16], pts[20]]
        ankle = [pts[15], pts[19]]
        lower = min(foot[1] for foot in [*toe, *ankle])
        spine = subtract(pts[4], pts[0])
        return {"root": p["root"], "rootRotationXyzw": p["headingQuaternionXyzw"], "pelvis": pts[0], "upper": pts[4],
                "toePivots": toe, "anklePivots": ankle,
                "lowerFootY": lower, "ankleHeights": [point[1] for point in ankle],
                "pelvisHeightFromFoot": pts[0][1] - lower, "upperHeightFromFoot": pts[4][1] - lower,
                "torsoUpCosine": spine[1] / math.sqrt(dot(spine, spine))}

    metrics, endpoints = {}, {}
    previous_poses = None
    available = (ordered[0], min(ordered[-1] + packets[ordered[-1]]["frameCount"] - 1, 3149))
    assert available[0] <= FIRST and available[1] >= LAST
    for f in range(available[0], available[1] + 1):
        poses = {role: pose(role, f) for role in ROLES}
        metrics[f] = {role: summary(p) for role, p in poses.items()}
        if previous_poses:
            for role, p in poses.items():
                prev = previous_poses[role]
                metrics[f][role].update(rootHorizontalStep=horizontal(p["root"], prev["root"]),
                    maximumAnkleOrToeStep=max(math.dist(p["positions"][b], prev["positions"][b]) for b in BONES))
        if f in (FIRST, JOIN, LAST):
            endpoints[f] = poses
        previous_poses = poses

    # Validate the independent FK adaptation against both sides of the historical rig measurement.
    comparisons = {}
    for label, source, roles in (
        ("bothActorsFollowThrough", old["frames"], {"kick": "initiator", "fall": "receiver"}),
        ("earlierReceiverRiseScreen", upright_search["frames"], {"fall": None}),
    ):
        worst = {"root": {"error": 0}, "pelvis": {"error": 0}, "upper": {"error": 0}}
        compared = 0
        for f, row in source.items():
            if int(f) not in metrics:
                continue
            for role, name in roles.items():
                known = row[name] if name else row
                current = metrics[int(f)][role]
                compared += 1
                for field in worst:
                    error = math.dist(current[field], known[field])
                    if error > worst[field]["error"]:
                        worst[field] = {"error": error, "frame": int(f), "role": role}
        comparisons[label] = {"actorSamples": compared, "peakByPosition": worst}
    print("historicalPositionCrosschecks", comparisons, flush=True)
    # This is an independent double-precision replay of a float32 render/landmark result.
    # Resolve roots to 2 µm and joints to 0.1 mm before making centimetre-scale comparisons.
    assert all(row["peakByPosition"]["root"]["error"] < .000002 for row in comparisons.values()), comparisons
    error = max(record["error"] for row in comparisons.values() for record in row["peakByPosition"].values())
    assert error < .0001, comparisons

    marks = {r: metrics[FIRST][r]["root"] for r in ROLES}
    gaps = {f: {r: horizontal(metrics[f][r]["root"], marks[r]) for r in ROLES}
            for f in range(JOIN, available[1] + 1)}
    def window(first, last):
        frames = list(range(first, last + 1))
        least = min(frames, key=lambda f: max(gaps[f].values()))
        return {"framesInclusive": (first, last), "sampleCount": len(frames), "bestFrame": least,
                "gapsAtBestFrame": gaps[least],
                "simultaneouslyWithin2cm": sum(max(gaps[f].values()) <= .02 for f in frames),
                "simultaneouslyWithin20cm": sum(max(gaps[f].values()) <= .20 for f in frames),
                "simultaneouslyWithin50cm": sum(max(gaps[f].values()) <= .50 for f in frames)}

    def upright(row):
        return row["pelvisHeightFromFoot"] > .84 and row["upperHeightFromFoot"] > 1.28 and row["torsoUpCosine"] > .65

    first_sustained_both = next((f for f in range(JOIN, available[1] - 22)
        if all(upright(metrics[i][r]) for i in range(f, f + 24) for r in ROLES)), None)
    spots = {str(f): {"roles": metrics[f], "pairRootSeparation": horizontal(metrics[f]["kick"]["root"], metrics[f]["fall"]["root"]),
                      "ownOriginalMarkGaps": gaps.get(f)}
             for f in (2340, 2355, 2370, 2385, FIRST, 2404, 2458, JOIN, 2500, 2999, 3000, 3092, 3115, LAST, available[1])}

    half_turn = (0, 1, 0, 0)
    compare = {}
    checked = controls["geometryBoneIndices"]
    assert len(checked) == 53
    for role, next_role in (("kick", "fall"), ("fall", "kick")):
        old_pose = endpoints[LAST][role]
        next_pose = endpoints[FIRST][next_role]
        next_rotation = [multiply(half_turn, rotation) for rotation in next_pose["rotations"]]
        next_root = (marks[role][0], marks[next_role][1], marks[role][2])
        expected_local = [rotate(half_turn, subtract(p, next_pose["root"])) for p in next_pose["positions"]]
        actual_local = [subtract(p, old_pose["root"]) for p in old_pose["positions"]]
        world_errors = [math.dist(subtract(p, next_root), q) for p, q in zip(old_pose["positions"], expected_local)]
        local_errors = [math.dist(p, q) for p, q in zip(actual_local, expected_local)]
        angles = [rotation_error(p, q) for p, q in zip(old_pose["rotations"], next_rotation)]
        compare[role] = {"nextRole": next_role, "physicalNextRoot": next_root,
            "worldPeakBoneGap": max(world_errors), "rootAlignedPeakBoneGap": max(local_errors),
            "peakBoneAngleDegrees": max(angles), "maxPrincipalBoneGap": max(world_errors[i] for i in checked),
            "rootAlignedPeakPrincipalGap": max(local_errors[i] for i in checked),
            "peakPrincipalAngleDegrees": max(angles[i] for i in checked)}

    site_rows = [r for r in placements["candidatePlacements"] if r["technique"] == "kick"]
    assert len(site_rows) == 4
    stationary_window = 8
    pre_entry = range(available[0] + 1, FIRST - stationary_window + 1)
    foot = lambda f, role: metrics[f][role]["maximumAnkleOrToeStep"]
    quiet = min(pre_entry, key=lambda f: max(foot(i, r) for i in range(f, f + stationary_window) for r in ROLES))
    approach = {"sourceCoverageBeforeFirst": [available[0], FIRST - 1],
        "quietestEightFrameWindow": [quiet, quiet + stationary_window - 1],
        "maximumAnkleOrToeStepInQuietWindow": max(foot(i, r) for i in range(quiet, quiet + stationary_window) for r in ROLES),
        "posesAtWindowStart": metrics[quiet], "screenOnly": True}
    # Compact every-frame screening measurements for a finite, repeatable selection.
    floor = (metrics[FIRST]["kick"]["root"][1] + metrics[FIRST]["fall"]["root"][1]) / 2
    screening = {}
    for f in range(available[0] + 1, available[1] + 1):
        per_role = {}
        for role in ROLES:
            row, prev = metrics[f][role], metrics[f - 1][role]
            support = []
            for side, i in (("left", 0), ("right", 1)):
                ankle, toe = row["anklePivots"][i], row["toePivots"][i]
                speed = max(math.dist(ankle, prev["anklePivots"][i]), math.dist(toe, prev["toePivots"][i]))
                support.append(dict(side=side, ankleY=ankle[1]-floor, toeY=toe[1]-floor,
                                    maxPivotTravel=speed, toeXZTravel=horizontal(toe, prev["toePivots"][i])))
            per_role[role] = dict(root=row["root"], rootStep=row["rootHorizontalStep"], feet=support,
                                 torso=row["torsoUpCosine"], pelvisAboveFoot=row["pelvisHeightFromFoot"])
        screening[str(f)] = per_role
    return {"screening":screening, "screeningFloorSourceY":floor, "scene": SCENE, "sourceAndToolPins": source_pins,
            "actorBinding": {"kick": {"actor": "HM_dds3_main0_demo10", "skel": 26, "move": 28},
                             "fall": {"actor": "HM_dds3_main0_demo1", "skel": 23, "move": 25}},
            "sourceIntervals": {"kickFall": JOIN - FIRST, "rise": LAST - JOIN, "combined": LAST - FIRST,
                "referenceStart": FIRST, "join": JOIN, "terminal": LAST,
                "secondsAt30": (LAST - FIRST) / 30, "secondsAt60": (LAST - FIRST) / 60, "nativeFps": None},
            "reopenedReceiverJoin": rise["fallTerminalToFirstRecovery"],
            "receiverOnlyRecoverySHA256": rise["roles"]["recovery"]["sha256"],
            "bodyBoneCount": 96, "maxFKCrosscheckPositionErrorSceneUnits": error, "historicalPositionCrosschecks": comparisons,
            "sourceCoverageInclusive": available, "initialSourceRootSeparation": horizontal(marks["kick"], marks["fall"]),
            "legacyStationSeparation": site_rows[0]["legacyStanceSeparation"],
            "perActorStaticCorrectionAtLegacySpacing": site_rows[0]["perActorAdjustmentFromLegacyInPlan"],
            "entryScreen": approach, "firstSustainedBothUprightLandmarkCandidate": first_sustained_both,
            "markGapWindows": {"throughReceiverRise": window(JOIN, LAST), "sustainedReceiverUprightOnward": window(3092, available[1]),
                               "throughEndOfRetainedPair": window(JOIN, available[1])},
            "poseScreens": spots, "swapAtObservedRiseTerminal": compare,
            "scope": "Stock DDS3 bone and root trajectories. Ankle/toe pivots are support proxies. Boot sole contact, exact physical hit, native rate and unloaded station coordinates remain unmeasured here.",
            "nativeGameplay": False}


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for name in ("pair", "recovery", "output"):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    result = sweep(args.pair, args.recovery)
    with args.output.open("x", encoding="utf8") as stream:
        json.dump(result, stream, indent=2)
    for key in ("sourceCoverageInclusive", "sourceIntervals", "firstSustainedBothUprightLandmarkCandidate", "markGapWindows", "swapAtObservedRiseTerminal",
                "maxFKCrosscheckPositionErrorSceneUnits"):
        print(key, result[key])
    print("preChamber", result["entryScreen"]["quietestEightFrameWindow"],
          result["entryScreen"]["maximumAnkleOrToeStepInQuietWindow"])
    for f in ("2386", "2459", "3092", "3121"):
        row = result["poseScreens"][f]
        print(f, "gap", row["ownOriginalMarkGaps"],
              {r: {k: v[k] for k in ("ankleHeights", "pelvisHeightFromFoot", "torsoUpCosine", "rootHorizontalStep", "maximumAnkleOrToeStep")}
               for r, v in row["roles"].items()})