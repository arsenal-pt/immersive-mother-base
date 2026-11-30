"""Check two persistent Soldier2 actors across a fixed-mark, four-round rehearsal."""
from pathlib import Path
import argparse
import hashlib
import json

import numpy as np


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def checked_json(path, expected):
    if sha(path) != expected:
        raise ValueError(f"Motion receipt differs: {path}")
    return json.loads(path.read_bytes())


def poses(path, count):
    data = np.fromfile(path, dtype="<f4").reshape(count, 96, 7)
    if not np.isfinite(data).all() or np.abs(np.linalg.norm(data[:, :, 3:], axis=-1) - 1).max() > 0.0001:
        raise ValueError(f"Invalid decoded pose in {path}")
    return data


def turn_station(data, translation):
    # A constant half turn of the incoming choreography about the marked pair centre.
    result = data.copy()
    result[..., 0] = translation[0] - data[..., 0]
    result[..., 2] = translation[2] - data[..., 2]
    result[..., 3] = data[..., 5]
    result[..., 4] = data[..., 6]
    result[..., 5] = -data[..., 3]
    result[..., 6] = -data[..., 4]
    return result


def joint_gap(a, b):
    position = np.linalg.norm(a[..., :3] - b[..., :3], axis=-1)
    qa, qb = a[..., 3:].astype(float), b[..., 3:].astype(float)
    qa /= np.linalg.norm(qa, axis=-1, keepdims=True)
    qb /= np.linalg.norm(qb, axis=-1, keepdims=True)
    angle = 2 * np.rad2deg(np.arccos(np.clip(np.abs((qa * qb).sum(axis=-1)), 0, 1)))
    return {"largestJointMm": float(1000 * position.max()), "largestRotationDegrees": float(angle.max()),
            "pelvisMm": float(1000 * position[0]), "anklesMm": [float(1000 * position[j]) for j in (15, 19)]}


def load_actions(contact, watch):
    receipt = checked_json(contact / "FORWARD-CONTACT-READBACK.PRIVATE.json",
        "b834885fd33355441d9afd0d326262f34ed6797ab9da16ba1799dc8fbb10c93e")
    checked_json(watch / "CLOSED-WATCH-HANDOFF.PRIVATE.json",
        "06ad6d9d4a6fc6fdf676ac73e3461bbfa874759537724459c5c914b7fc114f73")
    if not receipt["sourceTimeForward"] or not receipt["fixedActorTransforms"]:
        raise ValueError("Source bodies failed the forward and fixed-mark checks")
    clips, inputs = {}, {}
    for name, row in receipt["outputs"].items():
        body = contact / f"dd-contact-{name}.gani.body"
        if sha(body) != row["bodySha"]:
            raise ValueError(f"Wrong packed source for {name}")
        times = np.asarray(row["sourceTimes"])
        if np.any(np.diff(times) <= 0) or not set(range(row["sourceIntervals"] + 1)).issubset(times.tolist()):
            raise ValueError(f"{name} loses or reverses an original movement interval")
        data = contact / f"{name}-ground.world.f32"
        clips[name] = poses(data, row["authoredIntervals"] + 1)
        inputs[name] = {"packedSha256": row["bodySha"], "decodedSha256": sha(data)}
    data = watch / "run/watch.world.f32"
    standing = poses(data, 452)
    for name, frames, expected in (
        ("watch_a", slice(0, 222), "3c811874a083f460afc02a2841585153da2c079b594b448d8bbac4b80aebc060"),
        ("watch_b", slice(221, None), "74bdfa8c418959ecc78deb1a16b244399a2a17efbfc5bc5faed40efc6e2fc2df"),
    ):
        if sha(watch / f"run/dd-counter-{name}.gani.body") != expected:
            raise ValueError(f"Wrong watch body for {name}")
        clips[name] = standing[frames]
        inputs[name] = {"packedSha256": expected, "combinedDecodedSha256": sha(data)}
    return clips, inputs


def assemble(clips, translation, rounds=4):
    paths = (("counter", "watch_a", "watch_b", "step_counter"),
             ("fall", "recover_a", "recover_b", "step_risen"))
    actors, joins, schedule = [], [], []
    for actor in (0, 1):
        parts, clips_used = [], []
        endpoint = None
        frame = 0
        previous = None
        for round_index in range(rounds):
            path = paths[(round_index + actor) % 2]
            for name in path:
                value = clips[name] if round_index % 2 == 0 else turn_station(clips[name], translation)
                if endpoint is not None:
                    gap = joint_gap(endpoint, value[0])
                    joins.append(dict(actor=actor, at=frame, outgoing=previous, incoming=name, **gap))
                # Keep each raw join measurement. Discard only the second value at the common timestamp.
                parts.append(value if endpoint is None else value[1:])
                clips_used.append(dict(round=round_index + 1, action=name, start=frame, end=frame+len(value)-1))
                frame += len(value) - 1
                endpoint, previous = value[-1], name
        actors.append(np.concatenate(parts))
        schedule.append(clips_used)
    return np.stack(actors), joins, schedule


def check(contact, watch, step_recipe, out):
    steps = checked_json(step_recipe, "d5ebf1701e9a2b191a2f832d4f7f5dadafa2c1363fa96df21e7ec91a27b86e7b")
    translation = np.array(steps["mirroredStationTranslation"], dtype=float)
    clips, inputs = load_actions(contact, watch)
    actors, joins, schedule = assemble(clips, translation)
    if actors.shape != (2, 2857, 96, 7):
        raise ValueError(f"Mismatched actor playback durations: {actors.shape}")
    for table in schedule:
        for number in range(1, 5):
            entries = [i for i in table if i["round"] == number]
            if [entries[0]["start"], entries[1]["end"], entries[2]["end"], entries[3]["end"]] != [
                714*(number-1), 714*(number-1)+388, 714*(number-1)+618, 714*number]:
                raise ValueError("A partner waits or skips an original movement at a common phase boundary")
    boundaries = {str(end): [joint_gap(actor[0], actor[end]) for actor in actors] for end in (1428, 2856)}
    if any(j["largestJointMm"] > 1.8 for j in joins):
        raise ValueError("The pair gained a larger seam than the retained physical fall-to-get-up join")
    if any(g["largestJointMm"] > .001 for pair in boundaries.values() for g in pair):
        raise ValueError("A soldier fails to return to its own start after a complete role cycle")
    step_offsets = [0,714,1428,2142]
    spacing = []
    for start in step_offsets:
        marks = actors[:, start+618:start+715, 0, :3]
        spacing.append(float(np.linalg.norm((marks[0]-marks[1])[:,[0,2]], axis=-1).min()))
    outgoing = np.stack([clips["step_counter"][-1], clips["step_risen"][-1]])
    incoming = [turn_station(clips[n][0], translation) for n in ("fall", "counter")]
    real = [joint_gap(a, b)["largestJointMm"] for a,b in zip(outgoing, incoming)]
    # Reproduce an incorrect opposite-mark restart to establish that the checker detects the jump.
    mistaken = [joint_gap(outgoing[i], clips[n][0])["pelvisMm"] for i,n in enumerate(("fall","counter"))]
    if min(mistaken) < 1000 or max(real) > .001:
        raise ValueError("The fixed-mark role-switch control did not discriminate the two routes")
    evidence = dict(scope="Private offline two-soldier choreography at one stationary pair of marks.",
        timing="Authored common start at 30 intervals/s. The original paired gameplay clock is unverified.",
        rounds=4, completeRoleCycles=2, frameCountPerSoldier=actors.shape[1], roundIntervals=714,
        roundSeconds=23.8, twoCycleSeconds=95.2, originalGameClockProved=False, nativeGameplay=False,
        visiblePropTransferProved=False, unchangedActorIdentity=True, sourceBodiesPlayedForward=True,
        phaseOrder=schedule, allBoundaryMeasurements=joins, cycleClosure=boundaries,
        roleChangeLargestJointMm=real, wrongMarkControlPelvisJumpMm=mistaken,
        minimumXZSpacingOnStepsMetres=spacing, inputs=inputs)
    with out.open("x", encoding="utf-8") as stream:
        json.dump(evidence, stream, indent=2, allow_nan=False)
    print(json.dumps({"actors":2,"rounds":4,"cycleJoinMm":[g["largestJointMm"] for g in boundaries["2856"]],
                      "roleChangeMm":real,"wrongMarkMm":mistaken,"maxAllJoinsMm":max(j["largestJointMm"] for j in joins)}))


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("contact", "watch", "step_recipe", "out"):
        parser.add_argument(key, type=Path)
    check(**vars(parser.parse_args()))
