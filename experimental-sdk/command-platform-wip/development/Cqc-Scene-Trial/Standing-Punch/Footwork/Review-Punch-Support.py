"""Review ground support, protected movements and the two punch role exchanges on packed DD meshes."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_poses(folder):
    data = {}
    file = folder / "PACKED-PUNCH-SHOES.PRIVATE.json"
    manifest = json.loads(file.read_bytes())
    if (manifest["samplesPerInterval"], manifest["selectedIntervalsPerSecond"], manifest["positionsPerSole"]) != (4, 30, 142):
        raise ValueError("Unknown packed-pose sample layout")
    if manifest["order"] != ["left", "right"]:
        raise ValueError("Unexpected shoe order")
    for record in manifest["records"]:
        role = record["name"]
        if role in data or role not in ("drill_lead", "drill_partner") or (record["frames"], record["samples"]) != (304, 1217):
            raise ValueError("Wrong punch body or duration")
        parts = {"soles": ("sampleSha256", (1217, 2, 142, 3)),
                 "world": ("worldSha256", (1217, 96, 7)), "roots": ("rootsSha256", (1217, 7))}
        samples = {}
        for kind, (pin, shape) in parts.items():
            path = folder / (role + "." + kind + ".f32")
            if file_hash(path) != record[pin]:
                raise ValueError("Packed sample digest changed: " + str(path))
            values = np.fromfile(path, dtype="<f4").reshape(shape)
            if not np.isfinite(values).all():
                raise ValueError("Non-finite sample in " + str(path))
            samples[kind] = values
        data[role] = samples
    if len(data) != 2:
        raise ValueError("Missing partner")
    return data, file_hash(file)


def ground_heights(samples):
    # For each instant, take the lowest true mesh vertex of either shoe.
    nearest = samples["soles"][:, :, :, 1].min(axis=(1, 2)).astype(float) * 1000
    regions = {"exchange": nearest[:833], "walkBack": nearest[832:]}
    return {name: dict(samples=len(values), minimumMm=float(values.min()),
                       highestNearestSoleMm=float(values.max()), medianMm=float(np.median(values)),
                       bothSolesAbove10mm=int(np.count_nonzero(values > 10)), bothSolesAbove20mm=int(np.count_nonzero(values > 20)))
            for name, values in regions.items()}


def quat_gap_degrees(a, b):
    a = a.astype(float); b = b.astype(float)
    a /= np.linalg.norm(a, axis=-1, keepdims=True)
    b /= np.linalg.norm(b, axis=-1, keepdims=True)
    b = b * np.where((a * b).sum(axis=-1, keepdims=True) < 0, -1., 1.)
    return np.degrees(4 * np.arctan2(np.linalg.norm(a-b, axis=-1), np.linalg.norm(a+b, axis=-1)))


def exchanges(data):
    # The next punch round turns the common frame through pi about the real Y axis.
    offset = data["drill_partner"]["roots"][0, :3].astype(float).copy()
    offset[1] = 0.
    turn = np.asarray([-1., 1., -1.])
    result = []
    for before, after in (("drill_lead", "drill_partner"), ("drill_partner", "drill_lead")):
        end = data[before]["world"][-1]
        start = data[after]["world"][0]
        dest = start[:, :3] * turn + offset
        # q_y(pi) * q, using XYZW storage.
        rotated = start[:, [5, 6, 3, 4]].astype(float) * [1., 1., -1., -1.]
        old_sole = data[before]["soles"][-1]
        new_sole = data[after]["soles"][0] * turn + offset
        result.append(dict(previous=before, following=after, maximumBoneGapMm=float(np.linalg.norm(end[:, :3]-dest, axis=-1).max()*1000),
                           maximumBoneTurnDegrees=float(quat_gap_degrees(end[:, 3:], rotated).max()),
                           maximumSoleGapMm=float(np.linalg.norm(old_sole-new_sole, axis=-1).max()*1000)))
    return result


def compare(parent, updated):
    before, before_pin = read_poses(parent)
    after, after_pin = read_poses(updated)
    result = {}
    for role in before:
        old, new = before[role], after[role]
        # The skeleton's pelvis, spine, head, arm chains and hands are indices 0 through 12.
        old_upper, new_upper = old["world"][:, :13], new["world"][:, :13]
        checks = {kind: bool(np.array_equal(old[kind][832:], new[kind][832:])) for kind in old}
        result[role] = dict(parentSupport=ground_heights(old), revisedSupport=ground_heights(new),
                            actorRootEqualAtEverySample=bool(np.array_equal(old["roots"], new["roots"])),
                            upperBodyPositionGapMm=float(np.linalg.norm(old_upper[:, :, :3]-new_upper[:, :, :3], axis=-1).max()*1000),
                            upperBodyRotationGapDegrees=float(quat_gap_degrees(old_upper[:, :, 3:],new_upper[:, :, 3:]).max()),
                            entryEqualAcrossAllBones=bool(np.array_equal(old["world"][0],new["world"][0])),
                            walkingReturnIdentical=checks)
    return dict(previousReadback=before_pin, revisedReadback=after_pin, samplesPerRole=1217, roles=result,
                previousRoleSeams=exchanges(before), revisedRoleSeams=exchanges(after), referenceDeckY=0,
                authoredIntervalsPerSecond=30, nativeGameplay=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("parent", "updated", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    report = compare(args.parent, args.updated)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
    print(json.dumps(report, indent=2, allow_nan=False))
