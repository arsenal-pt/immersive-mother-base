"""Register both rounds of the gun counter on each Command 1 training site."""
import argparse
import ctypes
import hashlib
import json
import math
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import time

for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[variable] = "1"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verified(path, expected):
    data = path.read_bytes()
    if digest(data) != expected:
        raise ValueError(f"Source changed: {path}")
    return data


def xz(position):
    return position[0], position[2]


def midpoint(points):
    a, b = points
    return [(u + v) / 2 for u, v in zip(a, b)]


def bearing(a, b):
    return math.atan2(b[0] - a[0], b[1] - a[1])


def actor_heading(quaternion):
    x, y, z, w = quaternion
    if abs(x) + abs(z) > 1e-5 or abs(sum(v*v for v in quaternion) - 1) > 1e-5:
        raise ValueError("Unknown actor opening rotation")
    return math.degrees(math.atan2(2*w*y, 1-2*y*y))


def rigid_station(station, edges, bounds):
    marks = {m["side"]: m["nodes"][m["standingNode"]] for m in station["marks"]}
    if set(marks) != {"lead", "partner"}:
        raise ValueError("Incomplete punch standing pair")
    prior = [(marks[key]["x"], marks[key]["z"]) for key in ("lead", "partner")]
    entry = [xz(edges["round2_to_round3", actor]["rootXYZ"]) for actor in "AB"]
    center = midpoint(entry)
    pivot = midpoint(prior)
    anchor = station["originalAnchor"]
    if math.dist(pivot, (anchor["x"], anchor["z"])) > 1e-5:
        raise ValueError("Standing route marks do not share their recorded center")
    yaw = bearing(*prior) - bearing(*entry)
    c, s = math.cos(yaw), math.sin(yaw)

    def transform(point):
        x, z = point[0] - center[0], point[1] - center[1]
        return {"x": pivot[0]+c*x+s*z, "y": anchor["y"], "z": pivot[1]-s*x+c*z}

    origins = []
    for cut in ("round2_to_round3", "round1_to_round2"):
        row = {}
        for actor in "AB":
            edge = edges[cut, actor]
            point = transform(xz(edge["rootXYZ"]))
            point["actorYawDegrees"] = (math.degrees(yaw) + actor_heading(edge["rootQuaternionXYZW"]) + 180) % 360 - 180
            row[actor] = point
        origins.append(row)
    width = math.dist(*entry)
    prior_width = math.dist(*prior)
    for row in origins:
        if abs(math.dist([row["A"][v] for v in "xz"], [row["B"][v] for v in "xz"]) - width) > 1e-6:
            raise ValueError("Rigid placement changed stock partner spacing")
    outer = []
    if bounds is not None:
        min_x, min_z, max_x, max_z = bounds
        outer = [transform((x, z)) for x,z in ((min_x,min_z),(max_x,min_z),(max_x,max_z),(min_x,max_z))]
    return {"station": station["station"], "standingAnchor": anchor, "yawDegrees": math.degrees(yaw),
            "openingSourceCenterXZ": center, "openingDeckCenterXZ": pivot,
            "punchMarkSeparationMetres": prior_width, "gunOpeningSeparationMetres": width,
            "openingMarkOffsetMetres": {actor: math.dist(prior[i], [origins[0][actor][v] for v in "xz"])
                                        for i,actor in enumerate("AB")},
            "actorOriginsByRound": origins, "twoRoundEnvelope": outer}


def motion_envelope(native, cycle, ledger, adapter, np):
    mesh_reader = native/"imb-counter-pair-loop-20261119/Render-Counter-Cycle.py"
    verified(mesh_reader, "7c63eada6addd64360bfec3ad6e629ea2b12a7d30b07e5ff321d1146aa3a761c")
    verified(adapter, "5999391735b9218f6031c64ebb738d4280efd587178ac41b4638720142833995")
    memory = runpy.run_path(str(adapter))["MemoryStatus"]
    start = time.monotonic()

    def resources(initial=False):
        status = memory()
        status.length = ctypes.sizeof(status)
        ok = ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
        space = {drive: shutil.disk_usage(drive+":/").free for drive in ("C", "E", "J")}
        if not ok or status.availablePhysical < (9 if initial else 4)*1024**3:
            raise RuntimeError("Insufficient available memory for private mesh inspection")
        if any(value < (11 if initial and drive=="J" else 10)*1024**3 for drive, value in space.items()):
            raise RuntimeError("Insufficient disk reserve for private mesh inspection")
        if time.monotonic()-start > 150:
            raise TimeoutError("Private mesh inspection exceeded its time limit")

    resources(True)
    lib = runpy.run_path(str(mesh_reader))
    pair = native/"motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification"
    reader = native/"asset-tool-stable-execution-20261026/prepared-shared233-r2/public/tools/asset-reference-pipeline/decoder/FmdlReader.py"
    actors, _, _, skin = lib["read_meshes"](pair, reader)
    lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
    counts = {}
    for i,actor in enumerate("AB"):
        row = ledger["outputs"][actor]
        if row["file"] != actor+".two-rounds.world.f32" or row["samples"] != 1376:
            raise ValueError("Wrong identity or duration")
        raw = verified(cycle/row["file"], row["sha256"])
        frames = np.frombuffer(raw, dtype="<f4").reshape(1376,96,7)
        counts[actor] = sum(len(part["points"]) for part in actors[i])
        for k,pose in enumerate(frames):
            if k % 96 == 0:
                resources()
            pose = pose.astype(float)
            rotations = lib["rotations"](pose[:, 3:])
            for part in actors[i]:
                vertices = skin(part, rotations, pose[:, :3])
                lo = np.minimum(lo, vertices.min(axis=0))
                hi = np.maximum(hi, vertices.max(axis=0))
    if not np.isfinite([lo,hi]).all():
        raise ValueError("Deformed mesh produced nonfinite positions")
    resources()
    return [float(lo[0]),float(lo[2]),float(hi[0]),float(hi[2])], counts


def main(args):
    native, project, cycle = args.native, args.project, args.cycle
    report = json.loads(verified(cycle/"TWO-ROUND-CONTINUITY.PRIVATE.json", args.cycle_sha))
    if report["twoRoundIntervals"] != 1376 or report["cutsAfterIntervals"] != [592,688,1280,1376]:
        raise ValueError("Wrong forward training sequence")
    stations_path = native/"imb-punch-station-placement-20261120/PUNCH-PLACEMENT-BASELINE-FINAL.PRIVATE.json"
    stations = json.loads(verified(stations_path, "8c65447f5d7d27091f74b1e2fbae222f9e668a902f6c18ec4977dce18d8764c7"))["stations"]
    if {x["station"] for x in stations} != {1,2}:
        raise ValueError("Both Command 1 standing sites are required")
    source_path = native/"imb-gun-counter-forward-recovery-20261120/resume-20261124/NEXT-FORWARD-APPROACH-R2.PRIVATE.json"
    source = json.loads(verified(source_path, "25c6d06bef8ae43edcbc63bcf6ad75a93907364298355a0be55ae89ef9f78bc4"))
    edges = {(e["cut"],e["physicalActor"]):e["ownedTarget"] for e in source["edges"]}
    if len(edges) != 4:
        raise ValueError("Missing one of the four physical openings")
    bounds, counts = None, {}
    if args.verify_dressed_mesh:
        sys.path.insert(0, str(project.parent/"python-libs"))
        import numpy as np
        bounds, counts = motion_envelope(native, cycle, report, args.adapter, np)
    placed = [rigid_station(st, edges, bounds) for st in stations]
    planner = native/"motherbase-floorplanner-20261110"
    live_run = Path((planner/"CURRENT-RUN.txt").read_text(encoding="utf-8-sig").strip())
    launch = json.loads((live_run/"LAUNCH.json").read_bytes().decode("utf-8-sig"))
    if int(launch["port"]) != 8786:
        raise ValueError("Unexpected planner workspace")
    state = Path(launch["stateRoot"])
    if state.resolve() != (native/"motherbase-floorplanner-20261103/user-plan").resolve() or not state.is_dir():
        raise ValueError("Unexpected planner draft directory")
    draft = state/"floor-planner-draft.json"

    def saved_draft():
        try:
            return draft.read_bytes()
        except FileNotFoundError:
            return None

    before = saved_draft()
    saved = {"revision":0, "draft":{"annotations":[], "geometryRevision":"fc2c688b5c5d9d73c44402699113864a0b6d90a9188b1774d9cf310095756b79"}} if before is None else json.loads(before)
    annotations = saved["draft"]["annotations"]
    if saved["draft"]["geometryRevision"] != "fc2c688b5c5d9d73c44402699113864a0b6d90a9188b1774d9cf310095756b79":
        raise ValueError("The saved draft references a different survey")
    geometry = native/"motherbase-floorplanner-20261103/geometry/planner-geometry.json"
    verified(geometry, "fc2c688b5c5d9d73c44402699113864a0b6d90a9188b1774d9cf310095756b79")
    for name, pin in {
            "map-geometry.js":"5bcc0a89473cc045c6d7bd1900c9c4105527e21d8949193b97ca19835ba402ee",
            "polygon-clipping.js":"de2bdc061b61d537f7d12f6519f46e35113f0f246b6a06293a08b615454946cf",
            "workspace-references.json":"6d35d5fc9e7d2825ee2793b3ac7407b1b1b6196b4a149c15db7f8e43759ea20d"}.items():
        verified(planner/"source"/name, pin)
    checker = project/"source-review/floor-planner-20261110-workspace/Station-Placement/Check-Station-Footprint.cjs"
    verified(checker, "cdcda3da3f12c3420e7becc7884ea385ce89e297011f40a46a7fc9e4aa109d3e")
    request = {"source":str(planner/"source"), "geometry":str(geometry), "annotations":annotations,
               "platformId":"ly003:0", "floorId":"ly003:0:nav-y:-0.05065632"}

    def deck_check(station_points):
        request["stations"] = station_points
        check = subprocess.run(["node",str(checker)],input=json.dumps(request),text=True,capture_output=True,timeout=45)
        if check.returncode:
            raise ValueError(check.stderr.strip())
        return json.loads(check.stdout)

    pairs = []
    for round_index in (0,1):
        pairs.append(deck_check([{"slot":st["station"],"kind":"standing-pair",
                                  "points":list(st["actorOriginsByRound"][round_index].values())} for st in placed]))
    opening_coverage = deck_check([{"slot":st["station"], "points":[pt for row in st["actorOriginsByRound"] for pt in row.values()]}
                                   for st in placed])
    areas = None
    if bounds is not None:
        areas = deck_check([{"slot":st["station"],"points":st["twoRoundEnvelope"]} for st in placed])
    if saved_draft() != before:
        raise ValueError("The user's placement draft was edited during the comparison")
    result = {"cycleSHA256":args.cycle_sha, "privateActorModels":counts, "meshFramesMeasuredPerActor":1376 if bounds is not None else 0,
              "envelopeSourceXZ":bounds, "placements":placed, "standingPairCoverageByRound":pairs,
              "fourOpeningMarksCoverage":opening_coverage, "wholeMotionDeckCoverage":areas, "liveDraftPath":str(draft),"liveDraftSHA256":digest(before) if before is not None else None,
              "draftRevision":saved["revision"], "draftAnnotations":len(annotations), "spacingScale":1, "registration":"Single rigid transform per station for both complete rounds.",
              "scope":"This checks mapped space for both round openings. When present the mesh envelope includes the dressed body and head at each whole source frame. Loaded collision, reachability, the weapon and gameplay remain unverified."}
    with args.output.open("x",encoding="utf-8") as out:
        json.dump(result, out, indent=2, allow_nan=False)
    print(json.dumps({"placements":[{key:s[key] for key in ("station","openingMarkOffsetMetres","yawDegrees")} for s in placed],
                      "fourOpeningMarksCoverage":opening_coverage, "wholeMotionDeckCoverage":areas}, allow_nan=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("native","project","cycle","adapter","output"):
        parser.add_argument(name,type=Path)
    parser.add_argument("--cycle-sha",required=True)
    parser.add_argument("--verify-dressed-mesh",action="store_true",help="Measure the entire skinned movement in addition to registering the two openings.")
    main(parser.parse_args())
