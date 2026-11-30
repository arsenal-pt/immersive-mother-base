"""Measure real weighted DDS3 boot vertices for both members of the same decoded round."""
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np


def load_skin(pair, helper):
    spec = importlib.util.spec_from_file_location("station_skin", helper)
    skin = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(skin)
    model = skin.loader(pair)
    return skin, model, skin.boot_meshes(model.load_skinned(skin.BODY))


def main(pair, helper, poses, out):
    skin, model, boots = load_skin(pair, helper)
    raw = poses.read_bytes()
    roles = json.loads(raw)
    arrays = {}
    brief = {}
    for role, rec in roles.items():
        poses_world = np.asarray(rec["world"], dtype=np.float32)
        assert poses_world.shape == (305, 96, 7)
        for side, mesh in boots.items():
            samples = []
            for pose in poses_world:
                rotations, positions = skin.transforms(pose)
                samples.append(model.skinned(mesh, rotations, positions))
            xyz = np.stack(samples)
            assert xyz.shape == (305, 142, 3) and np.isfinite(xyz).all()
            key = role + "_" + side
            arrays[key] = xyz
            heights = xyz[:, :, 1].min(axis=1) * 1000
            frame = int(np.argmin(heights))
            brief[key] = dict(minimumMm=float(heights[frame]), frame=frame,
                              deepestVertex=int(xyz[frame, :, 1].argmin()),
                              framesBelow3mm=int((heights < -3).sum()),
                              framesBelow6mm=int((heights < -6).sum()),
                              endsMm=[float(heights[0]), float(heights[-1])])
    with (out/"SHOE-VERTICES.PRIVATE.npz").open("xb") as stream:
        np.savez_compressed(stream, **arrays)
    data = dict(posesSha256=hashlib.sha256(raw).hexdigest(), samples=305,
                shoeVerticesPerFoot=142, referencePlaneY=0, ordinaryGameplay=False, roles=brief)
    with (out/"SHOE-SURVEY.PRIVATE.json").open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2)
    print(json.dumps(brief))


if __name__ == "__main__":
    main(*(Path(x).resolve() for x in sys.argv[sys.argv.index("--") + 1:]))
