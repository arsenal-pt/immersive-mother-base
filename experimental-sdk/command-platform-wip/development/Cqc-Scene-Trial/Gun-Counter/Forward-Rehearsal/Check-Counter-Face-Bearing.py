"""Measure the fitted face direction of both DD soldiers during their upright role changes."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import runpy
import sys

for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[variable] = "1"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def head_landmarks(mesh, bind_forward, np):
    vertices = mesh["points"]
    width, height, _ = np.ptp(vertices, axis=0)
    bottom = vertices[:, 1].min()
    # Use the central forward surface in the middle of the head. Take both side landmarks
    # at that same height so nodding does not read as horizontal turning.
    band = (vertices[:, 1] > bottom + .40*height) & (vertices[:, 1] < bottom + .72*height)
    central = band & (np.abs(vertices[:, 0]) <= .12*width)
    depth = vertices @ bind_forward
    front = np.flatnonzero(central & (depth >= depth[central].max() - .002))
    level = vertices[front, 1].mean()
    same_level = np.abs(vertices[:, 1] - level) <= .04*height
    x = vertices[:, 0]
    left = np.flatnonzero(same_level & (x <= x[same_level].min() + .003))
    right = np.flatnonzero(same_level & (x >= x[same_level].max() - .003))
    groups = [front, left, right]
    centres = [vertices[ids].mean(axis=0) for ids in groups]
    direction = centres[0] - (centres[1] + centres[2])/2
    horizontal = direction[[0, 2]]
    width_at_level = float(centres[2][0] - centres[1][0])
    bind_agreement = float(horizontal @ bind_forward[[0, 2]] / np.linalg.norm(horizontal))
    if min(map(len, groups)) == 0 or width_at_level < .10 or direction @ bind_forward < .05 or bind_agreement < .995:
        raise ValueError("No stable frontal reference across this head")
    subsets = [{key: mesh[key][ids] for key in ("local", "target", "w")} for ids in groups]
    return groups, subsets, {"vertexIds": [ids.tolist() for ids in groups], "lateralSpanMetres": width_at_level,
                             "bindAngleFromForwardDegrees": math.degrees(math.acos(min(1., bind_agreement)))}


def diagnostic(path, meshes, landmarks, np):
    from PIL import Image, ImageDraw
    image = Image.new("RGB", (900, 480), (24, 31, 39))
    draw = ImageDraw.Draw(image)
    for i, (mesh, indices) in enumerate(zip(meshes, landmarks)):
        verts = mesh["points"]
        triangles = np.asarray(mesh["faces"], dtype=int)
        for col, (horizontal, depth) in enumerate(((0, 2), (2, 0))):
            x0, y0 = 225 + col*450, 204 + i*228
            def project(point):
                return (round(x0 + 490*point[horizontal]), round(y0 - 490*(point[1]-.255)))
            for tri in triangles[np.argsort(verts[triangles, depth].mean(axis=1))]:
                v = verts[tri]
                normal = np.cross(v[1]-v[0], v[2]-v[0])
                shade = int(75 + 95*abs(normal[depth]) / max(1e-12, np.linalg.norm(normal)))
                draw.polygon([project(p) for p in v], fill=(shade, shade, shade))
            for ids, colour in zip(indices, ("#ffcc44", "#48d3ca", "#48d3ca")):
                px, py = project(verts[ids].mean(axis=0))
                draw.ellipse([px-3,py-3,px+3,py+3], fill=colour)
            draw.text((22+450*col, 8+228*i), f"Soldier {'AB'[i]}   " + ("Front" if col==0 else "Profile"), fill="white")
    draw.text((22,459), "Gold: forward facial surface. Teal: sides of the same head at the same height.", fill="white")
    image.save(path)


def run(native, project, cycle, chest_file, destination):
    sys.path.insert(0, str(project.parent / "python-libs"))
    import numpy as np
    renderer = native/"imb-counter-pair-loop-20261119/Render-Counter-Cycle.py"
    if sha(renderer) != "7c63eada6addd64360bfec3ad6e629ea2b12a7d30b07e5ff321d1146aa3a761c":
        raise ValueError("Unexpected fitted-model reader")
    library = runpy.run_path(str(renderer))
    pair = native/"motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification"
    reader = native/"asset-tool-stable-execution-20261026/prepared-shared233-r2/public/tools/asset-reference-pipeline/decoder/FmdlReader.py"
    parts, _, _, skin = library["read_meshes"](pair, reader)
    heads = [actor[-1] for actor in parts]
    if tuple(len(m["points"]) for m in heads) != (758, 744):
        raise ValueError("The two fitted DD heads differ from the preview")
    rig = pair/"DDS3-RIG-JOIN.PRIVATE.json"
    chest = json.loads(chest_file.read_bytes())
    if sha(rig) != chest["rigSha256"] or sha(cycle/"TWO-ROUND-CONTINUITY.PRIVATE.json") != chest["cycleReportSha256"]:
        raise ValueError("The torso and face checks refer to different actors or motions")
    bind = np.asarray([r["modelPosition4f"][:3] for r in json.loads(rig.read_bytes())["fmdlBoneHierarchy"]])
    toes = bind[[16,20]] - bind[[15,19]]
    toes[:, 1] = 0
    toes /= np.linalg.norm(toes, axis=1)[:, None]
    if toes[0] @ toes[1] < .999:
        raise ValueError("The neutral feet disagree about forward")
    forward = toes[0]
    if abs(forward[0]) > .001:
        raise ValueError("The fitted heads use a different left-right alignment")
    ledger = json.loads((cycle/"TWO-ROUND-CONTINUITY.PRIVATE.json").read_bytes())
    if ledger["twoRoundIntervals"] != 1376 or ledger["cutsAfterIntervals"] != [592,688,1280,1376]:
        raise ValueError("Unexpected two-round sequence")
    starts = (592, 1280)
    frames = np.asarray([j % 1376 for first in starts for j in range(first, first+97)])
    surface, bind_groups, references = {}, [], {}
    for who, mesh, model in zip("AB", heads, library["HEADS"]):
        groups, subsets, info = head_landmarks(mesh, forward, np)
        bind_groups.append(groups)
        row = ledger["outputs"][who]
        file = cycle/(who+".two-rounds.world.f32")
        data = file.read_bytes()
        if row["file"] != file.name or row["samples"] != 1376 or hashlib.sha256(data).hexdigest() != row["sha256"]:
            raise ValueError("The actor track changed")
        poses = np.frombuffer(data, dtype="<f4").reshape(1376, 96, 7)
        coords = []
        for frame in frames:
            pose = poses[frame].astype(float)
            matrices = library["rotations"](pose[:,3:])
            coords.append([skin(subset, matrices, pose[:,:3]).mean(axis=0) for subset in subsets])
        surface[who] = np.asarray(coords)
        references[who] = {**info, "headModel": model, "headSha256": sha(pair/model), "trackSha256": row["sha256"]}

    actors = {}
    for who, teammate in (("A","B"),("B","A")):
        groups = surface[who]
        facing = (groups[:,0] - (groups[:,1] + groups[:,2])/2)[:,[0,2]]
        toward = (surface[teammate][:,0] - groups[:,0])[:,[0,2]]
        flength, tleng = np.linalg.norm(facing,axis=1), np.linalg.norm(toward,axis=1)
        if min(flength) < .025 or min(tleng) < .05:
            raise ValueError("The horizontal face bearing is unresolved at a sample")
        cosine = (facing*toward).sum(axis=1)/(flength*tleng)
        angles = np.degrees(np.arccos(np.clip(cosine,-1,1)))
        actors[who] = []
        for cut, first in enumerate(starts):
            begin = cut*97
            values = angles[begin:begin+97]
            torso = chest["actors"][who][cut]
            if torso["firstCycleFrame"] != first:
                raise ValueError("The face and torso intervals do not align")
            actors[who].append({"firstFrame":first, "samples":len(values), "atRecoveryEndDegrees":float(values[0]),
                                "atNextOpeningDegrees":float(values[-1]), "worstDuringWalkDegrees":float(values.max()),
                                "worstAtApproachFrame":int(np.argmax(values)), "partnerBehindFaceAtFrames":np.flatnonzero(values>90).tolist(),
                                "torsoAtNextOpeningDegrees":torso["atNextOpeningDegrees"]})
    figure = destination.with_suffix(".png")
    if destination.exists() or figure.exists():
        raise FileExistsError("Use a fresh face-review destination")
    diagnostic(figure, heads, bind_groups, np)
    result = {"references":references, "faceMeshes":2, "posesPerPhysicalSoldier":len(frames),
              "rigSha256":sha(rig), "cycleSha256":chest["cycleReportSha256"], "torsoReviewSha256":sha(chest_file),
              "actors":actors, "neutralHeadDiagnostic":str(figure), "diagnosticSha256":sha(figure),
              "scope":"Horizontal direction of the fitted frontal head surface toward the other fitted face through both upright role changes. Eye gaze, procedural looking, gameplay and the contact phase have separate evidence."}
    with destination.open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2,allow_nan=False)
        f.write("\n")
    print(json.dumps(actors))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("native", "project", "cycle", "chest_file", "destination"):
        parser.add_argument(name,type=Path)
    run(**vars(parser.parse_args()))

