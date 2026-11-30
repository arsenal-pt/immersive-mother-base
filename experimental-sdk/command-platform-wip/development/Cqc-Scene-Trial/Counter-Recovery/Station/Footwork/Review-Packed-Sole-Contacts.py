"""Measure the movement of the same boot material against a fixed deck through a packed DD drill."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


# Retain coherent horizontal translation only while the same outsole patch stays low and level.
# The floor is the solo drill's authored deck at y=0. Fall and recovery flags require visual review.
SAMPLES_PER_INTERVAL = 4
WINDOW = 24
WINDOWS = (WINDOW, 60, 120)
SOLE_BAND = 0.012
DECK_BAND = 0.027
VERTICAL_RANGE = 0.010
MAX_DIFFERENTIAL = 0.009
MIN_ADVANCE = 0.025
MIN_PATCH_WIDTH = 0.020
SIDES = ("left", "right")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def patch_motion(vertices):
    height = vertices[:, :, 1]
    floor = height.min(axis=1)
    if np.any(np.abs(floor) > DECK_BAND) or np.ptp(floor) > VERTICAL_RANGE:
        return None
    low = (height <= floor[:, None] + SOLE_BAND).all(axis=0)
    low &= np.ptp(height, axis=0) <= VERTICAL_RANGE
    if np.count_nonzero(low) < 3:
        return None
    patch = vertices[:, low][:, :, [0, 2]]
    if np.linalg.norm(np.ptp(patch[0], axis=0)) < MIN_PATCH_WIDTH:
        return None
    movement = patch - patch[0]
    common = np.median(movement, axis=1)
    differential = np.linalg.norm(movement - common[:, None, :], axis=2)
    if np.quantile(differential, 0.9, axis=1).max() > MAX_DIFFERENTIAL:
        return None
    distance = float(np.linalg.norm(common[-1]))
    # A heel/toe pivot can leave a stationary point within the contact patch.
    # Do not flag the boot if a material point stays planted through the movement.
    fixed = float(np.linalg.norm(movement, axis=2).max(axis=0).min())
    return distance, fixed, int(low.sum())


def scan(vertices):
    events = []
    eligible = 0
    for width in WINDOWS:
        for first in range(0, len(vertices) - width, SAMPLES_PER_INTERVAL):
            sample = patch_motion(vertices[first:first + width + 1])
            if sample is None:
                continue
            eligible += 1
            travel, least, count = sample
            if min(travel, least) <= MIN_ADVANCE:
                continue
            events.append((first // SAMPLES_PER_INTERVAL, (first + width) // SAMPLES_PER_INTERVAL,
                           travel, least, count))
    events.sort()
    return eligible, events


def episodes(events):
    intervals = []
    for start, end, travel, least, count in events:
        if not intervals or start > intervals[-1]["lastInterval"]:
            intervals.append(dict(firstInterval=start, lastInterval=end, peakTranslationMm=0.0))
        item = intervals[-1]
        item["lastInterval"] = max(end, item["lastInterval"])
        if travel * 1000 > item["peakTranslationMm"]:
            item.update(peakTranslationMm=round(travel * 1000, 3), peakWindow=[start, end],
                        leastMaterialTravelMm=round(least * 1000, 3), persistentVertices=count)
    return intervals


def sole_travel(frames):
    low = frames[0, :, 1] <= frames[0, :, 1].min() + 0.020
    horizontal = (frames[:, low] - frames[0, low])[:, :, [0, 2]]
    return float(1000 * np.linalg.norm(horizontal, axis=-1).max())


def sources():
    forward = ("counter", "watch_a", "watch_b", "step_lead")
    received = ("fall", "recover_a", "recover_b", "step_partner")
    return forward, received


def fixed_samples(packed, row):
    path = packed / (row["name"] + ".soles.f32")
    if digest(path) != row["sampleSha256"]:
        raise ValueError(f"Changed physical material record {path}")
    data = np.fromfile(path, dtype="<f4").reshape(row["samples"], 2, 142, 3)
    if not np.isfinite(data).all():
        raise ValueError(f"Nonfinite outsole position in {path}")
    return data


def controls():
    rng = np.random.default_rng(9376)
    boot = np.zeros((WINDOW + 1, 142, 3), dtype=float)
    boot[:, :, 0] = rng.uniform(-0.045, 0.045, 142)
    boot[:, :, 2] = rng.uniform(-0.12, 0.12, 142)
    curve = np.linspace(0, 1, WINDOW + 1)
    slides = boot.copy()
    slides[:, :, 0] += 0.09 * curve[:, None]
    swing = slides.copy()
    swing[:, :, 1] += (0.065 * np.sin(curve * np.pi))[:, None]
    roll = boot.copy()
    # Toe planted at the forward end, ankle and heel rise and advance naturally.
    for i, angle in enumerate(curve * 0.72):
        z = boot[0, :, 2] - 0.12
        roll[i, :, 1] = -z * np.sin(angle)
        roll[i, :, 2] = 0.12 + z * np.cos(angle)
    pivot = boot.copy()
    for i, angle in enumerate(curve * 0.68):
        x, z = boot[0, :, 0], boot[0, :, 2]
        pivot[i, :, 0] = x * np.cos(angle) + z * np.sin(angle)
        pivot[i, :, 2] = z * np.cos(angle) - x * np.sin(angle)
    slow = np.repeat(boot[:1], 121, axis=0)
    slow[:, :, 0] += np.linspace(0, 0.040, len(slow))[:, None]
    checks = {}
    for label, data, expected in (("flatPlanted", boot, False), ("flatSlide90mm", slides, True),
                                  ("slowSlide40mmInOneSecond", slow, True),
                                  ("liftedStep", swing, False), ("rollingToe", roll, False),
                                  ("turnOnPlantedBoot", pivot, False)):
        flagged = bool(scan(data)[1])
        if flagged != expected:
            raise ValueError(f"Wrong contact classification for {label}")
        checks[label] = flagged
    return checks


def main(packed, step_file, output):
    receipt = json.loads((packed / "PACKED-SHOE-SAMPLES.PRIVATE.json").read_bytes())
    if receipt["sampleRate"] != 120 or receipt["order"] != list(SIDES) or receipt["positionsPerSole"] != 142:
        raise ValueError("Unexpected shoe geometry or time base")
    recipe = json.loads(step_file.read_bytes())
    rows = {r["name"].removeprefix("ddwalk_"): r for r in receipt["records"]}
    forward, received = sources()
    wanted = set(forward + received + ("ready_lead", "ready_partner"))
    if set(rows) != wanted:
        raise ValueError("Incomplete drill")
    phase = {name: fixed_samples(packed, row) for name, row in rows.items()}
    results = {}
    controls_found = controls()
    for name, poses in phase.items():
        feet = {}
        for side, samples in zip(SIDES, poses.transpose(1, 0, 2, 3)):
            eligible, flags = scan(samples)
            feet[side] = dict(eligibleWindows=eligible, slidingWindows=len(flags), episodes=episodes(flags))
            if name.startswith(("ready_", "watch_")):
                feet[side]["wholeHoldMaterialTravelMm"] = sole_travel(samples)
        results[name] = feet
    known = {}
    for phase_name, role in (("step_lead", "counter"), ("step_partner", "risen")):
        contacts = []
        for interval in recipe["actors"][role]["supportIntervals"]:
            side = interval["support"]
            a, b = int(interval["first"]), int(interval["last"])
            window = phase[phase_name][a*4:b*4+1, SIDES.index(side)]
            contacts.append(dict(foot=side, first=a, last=b, travelMm=sole_travel(window)))
        if len(contacts) != 6:
            raise ValueError(f"Incomplete planted-foot schedule for {role}")
        known[role] = contacts
    if max(x["travelMm"] for arm in known.values() for x in arm) >= 2:
        raise ValueError("Packed walked return lost its calibrated support foot")
    boundaries = []
    pivot = np.asarray(recipe["mirroredStationTranslation"])
    for path, next_role in ((("ready_lead",) + forward, received[0]), (("ready_partner",) + received, forward[0])):
        for index, (before, after) in enumerate(zip(path, path[1:] + (next_role,))):
            previous, upcoming = phase[before], phase[after]
            swaps_role = index == len(path) - 1
            if swaps_role:
                upcoming = upcoming.copy()
                upcoming[..., 0] = pivot[0] - upcoming[..., 0]
                upcoming[..., 2] = pivot[2] - upcoming[..., 2]
            middle = min(max(WINDOWS),len(previous)-1)
            joined = np.concatenate((previous[-middle-1:], upcoming[1:max(WINDOWS)+1]))
            for side, samples in zip(SIDES, joined.transpose(1, 0, 2, 3)):
                covered, hits = scan(samples)
                crossing = [e for e in hits if e[0] < middle//4 < e[1]]
                foot = SIDES.index(side)
                jump = np.linalg.norm(previous[-1,foot] - upcoming[0,foot],axis=-1).max()
                boundaries.append(dict(before=before, after=after, swapsRole=swaps_role, foot=side,
                                       seamMaterialMm=1000*float(jump), windowsIncludingNeighbors=covered,
                                       acrossJoin=episodes(crossing)))
    report = dict(scope="Packed phase trajectories reconstructed in the station frame, with both sides on the authored deck",
                  nativeGameplay=False, floorYMetres=0.0, sampleRate=120, windowSeconds=[w/120 for w in WINDOWS],
                  criteria=dict(deckBandMm=DECK_BAND*1000, soleBandMm=SOLE_BAND*1000, maximumHeightChangeMm=VERTICAL_RANGE*1000,
                                maximumDifferentialMm=MAX_DIFFERENTIAL*1000, minimumCommonTravelMm=MIN_ADVANCE*1000),
                  note="A detected patch is a visible-translation candidate. Low boots during the authored fall or get-up may intentionally drag. This screen cannot measure the engine's runtime action anchor.",
                  sourceManifestSha256=digest(packed / 'PACKED-SHOE-SAMPLES.PRIVATE.json'), stepRecipeSha256=digest(step_file),
                  detectorControls=controls_found, phases=results, namedSupportIntervals=known, boundaries=boundaries)
    with output.open("x", encoding="utf-8") as file:
        json.dump(report, file, indent=2, allow_nan=False)
    for name, feet in results.items():
        print(name, {s:(r["slidingWindows"], [(e["firstInterval"],e["lastInterval"],e["peakTranslationMm"]) for e in r["episodes"]]) for s,r in feet.items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for item in ("packed","step_file","output"):
        parser.add_argument(item,type=Path)
    main(**vars(parser.parse_args()))
