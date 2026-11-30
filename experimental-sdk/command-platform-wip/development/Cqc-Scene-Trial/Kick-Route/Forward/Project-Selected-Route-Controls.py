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

    def projected(role, f):
        pose_data = pose(role, f)
        qs, ps = pose_data["rotations"], pose_data["positions"]
        root, rq = pose_data["root"], pose_data["headingQuaternionXyzw"]
        conjugate = lambda q: (-q[0], -q[1], -q[2], q[3])
        relative = lambda a, b: norm(multiply(conjugate(a), b))
        anchor = (0, math.sin(-2.039051740662088/2), 0, math.cos(-2.039051740662088/2))
        origin = (-12.684030294418335, -0.004265308380126953, -10.042672116309404)
        result = [None] * 56
        for unit in controls["unitContract"]:
            typ, slots = unit["type"], unit["slots"]
            if typ == 1:
                result[slots["rotation"]] = norm(multiply(anchor, rq))
                result[slots["position"]] = rotate(anchor, subtract(root, origin))
            elif typ == 7:
                bone = slots["bodyBone"]
                result[slots["rotation"]] = relative(rq, qs[bone])
                result[slots["position"]] = rotate(conjugate(rq), subtract(ps[bone], root))
            elif typ in (2, 4, 11):
                for bone, slot in zip(slots["bodyBones"], slots["rotations"]):
                    result[slot] = relative(rq if typ == 2 else qs[parents[bone]], qs[bone])
            elif typ in (3, 8):
                a,b,z = slots["joints"]
                axis = subtract(ps[z], ps[a])
                axis = scale(axis, 1/math.sqrt(dot(axis,axis)))
                knee = subtract(ps[b], ps[a])
                plane = subtract(knee,scale(axis,dot(knee,axis)))
                plane = rotate(conjugate(rq),scale(plane,1/math.sqrt(dot(plane,plane))))
                result[slots["pole"]] = norm((0,-plane[2],plane[1],1+plane[0]))
                result[slots["effector"]] = rotate(anchor, subtract(ps[z], origin))
                if typ == 8: result[slots["shoulder"]] = relative(rq, qs[slots["shoulderBone"]])
            else: raise ValueError(typ)
        assert all(len(x) in (3,4) for x in result)
        return {"source":f,"controls":result}

    projected_samples = {role:[projected(role,f) for f in sorted(set([*range(2347,2471),3121]))] for role in ROLES}
    max_vector = max_angle = 0
    for role in ROLES:
        for record in projected_samples[role]:
            f = record["source"]
            if FIRST <= f <= JOIN:
                expected = controls["actors"][role]["frames"][f-FIRST]["controls"]
                for actual,wanted in zip(record["controls"],expected):
                    if len(actual)==3:max_vector=max(max_vector,math.dist(actual,wanted))
                    else:max_angle=max(max_angle,rotation_error(actual,wanted))
                record["controls"] = expected
    assert max_vector<.00015 and max_angle<.05, (max_vector,max_angle)
    print("projectionCrosscheck",max_vector,max_angle,flush=True)
    return {"projectedSamples":projected_samples,"projectionCrosscheck":{"peakVectorError":max_vector,"peakAngleDegrees":max_angle},
            "controlSlotTypes":controls["controlSlotTypes"],"geometryBoneIndices":controls["geometryBoneIndices"],
            "sourceAndToolPins":source_pins,"scene":SCENE}

if __name__=="__main__":
    import sys
    result=sweep(Path(sys.argv[1]),Path(sys.argv[2]))
    with Path(sys.argv[3]).open("x",encoding="utf8") as stream: json.dump(result,stream,separators=(",",":"))