"""Build private Command 1 paired training routes and the matching controller from a Floor Planner draft."""
import argparse
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import uuid

GEOMETRY = "fc2c688b5c5d9d73c44402699113864a0b6d90a9188b1774d9cf310095756b79"
LUA = "43e50a66034b5646aaa7a2fe2f27d937ca0d5a6af829428e50f572ac8626019e"
FRT = "245256c9f5314c78619bec04da4e90fc2442f0c152483724f44a112297568cac"
FPK = "ba6be74e5aa70609441b708860910ab4ce8b0a94374c22adf708dc61fd28300f"
PUNCH_OVERLAY = "5b7ccfe64447846c11a9ba35fd1bdeb6409887a6727ddd948c1a48b0442de9c7"
PUNCH_READER = "9f03e7e535de11aec9d1d42811f7a1ac23fd96d0b08cdbb5b52f3049b8f030a6"
OLD_RECEIPT = "9b1ef41fc8f640d1ac5d78a89f5d7ce3c79b82b422a19592623a91dd97a9aad6"
PLATFORM = "ly003:0"
FLOOR = PLATFORM + ":nav-y:-0.05065632"
MEMBER = Path("Assets/tpp/level/mission2/nlab/nlab_routes.frt")
PRIVATE_ROOT = Path(__file__).resolve().parent.parent
DATA_FILES = {
    "training-stations.json": "2b4cb1cec3aec7384ccdbc4a4c175866573a4a5916a662479492c36227180a2a",
    "workspace-references.json": "6d35d5fc9e7d2825ee2793b3ac7407b1b1b6196b4a149c15db7f8e43759ea20d",
    "map-geometry.js": "5bcc0a89473cc045c6d7bd1900c9c4105527e21d8949193b97ca19835ba402ee",
    "polygon-clipping.js": "de2bdc061b61d537f7d12f6519f46e35113f0f246b6a06293a08b615454946cf",
}
TOOLS = {
    "VerifyArmRoutes.exe": "32ca59fb1bd16b6920779abb7208575373621386442524ca1090df9eada7e95a",
    "GzsTool.exe": "7c36a2b8bae42cea573dd38aa922c9215f1e19f90f08fa943afb6d49af87d809",
    "GzsTool.Core.dll": "bd641918bbcd6d7efcee7f1dcbb8de2879355220ff04d10c5e05e2e31d8449b7",
    "FoxLib.dll": "eaeb00940bffd333a717aca7c3585f6702ff0f520d07cec12b8fe1d5626332da",
    "FSharp.Core.dll": "2eee5b134a56e6316f3b1e903492dad41450968d201e2dccf751cc3c462c02c9",
    "CityHash.dll": "def6c4506d461b65e4059b2936b2cbd5f852ba5d1d8a1a527f1c0e6dc7008c8f",
    "Zlib.Portable.dll": "fe84781ba35ca9cc5ff5f73fd08d2a66c59e5257b4573f5fe59743f30bf78e42",
}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def verified(path, pin):
    raw = path.read_bytes()
    need(digest(raw) == pin, "Different source version: " + str(path))
    return raw


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n")


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def get_annotations(document):
    draft = document.get("draft", document)
    need(draft.get("schema") == 1 and draft.get("geometryRevision") == GEOMETRY, "Wrong draft or survey revision")
    rows = draft.get("annotations")
    need(isinstance(rows, list), "Use Export draft JSON so protected outlines accompany the edit")
    ids = [row.get("id") for row in rows]
    need(all(isinstance(k, str) for k in ids) and len(ids) == len(set(ids)), "Repeated or invalid draft ID")
    return rows


def edited_station(rows, originals, drill):
    selected = {}
    prefix = "edit-" + drill + "-"
    pattern = re.compile(re.escape(prefix) + r"([12])([ab])-(stand|approach)")
    for row in rows:
        key = row["id"]
        if not key.startswith(prefix):
            continue
        match = pattern.fullmatch(key)
        need(match and key[5:] in originals, "Unrecognized " + drill + " node " + key)
        need((row.get("layoutId"), row.get("platformId"), row.get("floorId"), row.get("kind")) ==
             ("3", PLATFORM, FLOOR, "point"), "The training station belongs to the surveyed Command 1 main deck")
        pts = row.get("vertices")
        need(isinstance(pts, list) and len(pts) == 1, "A standing or approach mark requires one vertex")
        vertex = pts[0]
        need(all(finite(vertex.get(k)) for k in "xyz") and finite(row.get("heading"))
             and finite(row.get("worldY")), "Invalid training vertex or heading")
        need(abs(vertex["y"]) <= 1e-5 and abs(row["worldY"]) <= 1e-5, "The training route and motion must use the same deck height")
        binding = row.get("binding")
        if binding is not None:
            need(binding.get("geometryRevision") == GEOMETRY and binding.get("matrix") == [1,0,0,1,0,0],
                 "Stale survey or platform transform in the saved binding")
            local = binding.get("localVertices")
            need(isinstance(local, list) and len(local) == 1 and all(finite(local[0].get(k)) for k in "xz")
                 and math.hypot(local[0]["x"] - vertex["x"], local[0]["z"] - vertex["z"]) < 0.001,
                 "Local and world coordinates disagree in the saved binding")
        saved = originals[key[5:]]
        baseline = saved["vertices"][0]
        if math.hypot(vertex["x"]-baseline["x"], vertex["z"]-baseline["z"]) < 1e-7 and abs(math.remainder(row["heading"]-saved["heading"],360)) < 1e-7:
            continue
        selected.setdefault(int(match[1]), []).append(row)
    return selected


def placed_point(point, change):
    origin, placed = change["originalAnchor"], change["placedAnchor"]
    angle = math.radians(change["rotationDegrees"])
    dx, dz = point["x"] - origin["x"], point["z"] - origin["z"]
    return {"x": placed["x"] + dx*math.cos(angle) + dz*math.sin(angle),
            "y": placed["y"] + point["y"] - origin["y"],
            "z": placed["z"] - dx*math.sin(angle) + dz*math.cos(angle)}


def station_transforms(rows, original, drill):
    transforms = {}
    for station, edits in sorted(edited_station(rows, original, drill).items()):
        standing = sorted((row for row in edits if row["id"].endswith("-stand")), key=lambda row:row["id"])
        need(standing, "Move a standing mark to place the pair; a walk-in alone does not define its facing")
        anchor = standing[0]
        base = original[anchor["id"][5:]]
        change = dict(anchor=base["id"], originalAnchor=base["vertices"][0], placedAnchor=anchor["vertices"][0],
                      rotationDegrees=math.remainder(anchor["heading"] - base["heading"], 360))
        for row in edits:
            old = original[row["id"][5:]]
            placed = placed_point(old["vertices"][0], change)
            new = row["vertices"][0]
            need(math.hypot(placed["x"]-new["x"], placed["z"]-new["z"]) <= .001
                 and abs(math.remainder(old["heading"]+change["rotationDegrees"]-row["heading"], 360)) <= .002,
                 "Conflicting points would change pair spacing, approach or facing in station " + str(station))
        transforms[station] = change
    return transforms


def rigid_placements(rows, overlay, source_plan):
    original = {row["id"]:row for row in overlay["features"]}
    transforms = station_transforms(rows, original, "arm-check")
    plan, headings = copy.deepcopy(source_plan), {}
    for mark in plan:
        station = mark["station"]
        if station not in transforms:
            continue
        change = transforms[station]
        for prefix in ("", "start"):
            keys = [prefix + axis.upper() if prefix else axis for axis in "xyz"]
            point = placed_point(dict(zip("xyz",(mark[key] for key in keys))), change)
            for key, axis in zip(keys,"xyz"):
                mark[key] = point[axis]
        turn = change["rotationDegrees"]
        mark["yawDegreesSigned"] = math.remainder(mark["yawDegreesSigned"] + turn, 360)
        mark["yawDegrees"] = mark["yawDegreesSigned"] % 360
        mark["yawRadians"] = math.radians(mark["yawDegreesSigned"])
        source = original[f"arm-check-{station}{mark['frame']}-stand"]
        headings[mark["name"]] = math.radians(math.remainder(source["heading"] + turn, 360))
    return plan, headings, transforms


def punch_placement(rows, overlay, frt, lua):
    import punch_placement as punch

    originals = {mark["id"]:mark for mark in overlay["features"]}
    transforms = station_transforms(rows, originals, "standing-punch")
    if not transforms:
        return {}, None
    changes = []
    for station in (1, 2):
        a, b = [originals[f"standing-punch-{station}{side}-stand"]["vertices"][0] for side in "ab"]
        midpoint = {axis:(a[axis]+b[axis])/2 for axis in "xyz"}
        change = transforms.get(station)
        changes.append({"station":station, "originalAnchor":midpoint,
                        "placedAnchor":placed_point(midpoint,change) if change else midpoint,
                        "rotationDegrees":change["rotationDegrees"] if change else 0.0})
    return transforms, punch.compile_punch_plan(changes, frt, lua)


def positions(mark):
    return [[mark["start" + k.upper()] for k in "xyz"], [mark[k] for k in "xyz"]]


def update_routes(original, plan, transforms):
    bank = bytearray(original)
    magic, version, count, names, definitions, *_ = struct.unpack_from("<4sHH5I", bank)
    need((magic, version, count) == (b"ROUT", 3, 744), "Unexpected route bank")
    route_ids = struct.unpack_from(f"<{count}I", bank, names)
    for mark in plan:
        if mark["station"] not in transforms:
            continue
        ordinal = route_ids.index(mark["hash"])
        need(740 <= ordinal < count, "Point does not belong to an arm-check route")
        base = definitions + ordinal * 16
        nodes, tables, events, n, ev = struct.unpack_from("<3I2H", bank, base)
        need((n,ev) == (2,3) and struct.unpack_from("<4H",bank,base+tables) == (1,0,2,1), "Unexpected two-node route")
        facing = base + events + 2 * 48
        event, mode, word = struct.unpack_from("<3I",bank,facing)
        need((event,mode,word & 65535) == (561913624,1,65535), "Unexpected standing event")
        for index, point in enumerate(positions(mark)):
            struct.pack_into("<3f",bank,base+nodes+12*index,*point)
        struct.pack_into("<I",bank,facing+8,(round(mark["yawDegrees"]/360*65535)<<16) | 65535)
    return bytes(bank)


def update_controller(raw, plan, headings, observations, package_hash, proof_hash):
    text = raw.decode("utf-8")
    for mark in plan:
        name = mark["name"]
        if name not in headings:
            continue
        lookup = re.search(r'(\["name"\]="'+re.escape(name)+r'",\s*\["xyz"\]=\{\s*\[1\]=)([^,]+)(,\s*\[2\]=)([^,]+)(,\s*\[3\]=)([^,]+)(,\s*\},\s*\["heading"\]=)([^,]+)(,)', text)
        need(lookup and text.count('["name"]="'+name+'",') == 1, "Expected one runtime standing frame: " + name)
        actual = observations[mark["hash"]]
        values = [actual[k] for k in "xyz"] + [headings[name]]
        updated = "".join(lookup[i] + str(values[i//2]) for i in (1,3,5,7)) + lookup[9]
        text = text[:lookup.start()] + updated + text[lookup.end():]
    for key, old, new in (("routeFPKSHA256",FPK,package_hash),("routeReceiptSHA256",OLD_RECEIPT,proof_hash)):
        field = f'["{key}"]="{old}"'
        need(text.count(field) == 1, "Expected one route provenance field")
        text = text.replace(field,f'["{key}"]="{new}"')
    return text.encode("utf-8")


def run_tool(exe, args, directory):
    completed = subprocess.run([exe, *map(str,args)],cwd=directory,input=b"\n",capture_output=True,timeout=60,
                               env=dict(os.environ,TEMP=str(directory),TMP=str(directory),DOTNET_PROCESSOR_COUNT="2"))
    need(completed.returncode == 0 and not completed.stderr.strip(),
         Path(exe).name + " failed: " + (completed.stderr + completed.stdout).decode(errors="replace")[-650:])


TRAINING_PACKAGES = {
    "1.0.0-scene.20": ("imb-command-station-clocks-20261120/scene.20",
                       "0547df5c0f64414c62759803dad5c3644e34de0deac0d1a53b6687929353def0", LUA),
    "1.0.0-scene.21": ("imb-training-crowd-focus-20261120/scene.21",
                       "87c493b4f6b7854fed0d42a2453b687dd2923886d6498c91ad0bc8e2df6d077b",
                       "8f89ef4c51da88393f582da231dc029efa7c1a52cea725ee86500d410c11070e"),
    "1.0.0-scene.23": ("imb-standing-ready-handoff-stage-20261120/scene.23",
                       "abb24a9f7bb3f9f5e148216be5c8bb33729b8a3d5b1fa236d0e5ab15f28b98f4",
                       "fca6a99cc96867f5640b47b3e5bfa9b08b7f99378270c5449518f3564e0ab353"),
}


def training_controller(private, selected):
    if selected is None:
        selected = next((version for version, (rel, _, _) in reversed(TRAINING_PACKAGES.items())
                         if (private / rel).is_dir()), None)
    need(selected in TRAINING_PACKAGES, "A reviewed private CQC package is required")
    rel, proof_sha, controller_sha = TRAINING_PACKAGES[selected]
    package = private / rel
    receipt = json.loads(verified(package / "SCENE-TRIAL-VERIFIED.json", proof_sha))
    need(receipt["version"] == selected and receipt["controllerSha256"] == controller_sha,
         "The training package and controller differ")
    controller = verified(package / "core/GameDir/mod/nlab/NativeCqcTraining.lua", controller_sha)
    return selected, controller_sha, controller


def verify_punch_routes(private, route_build, physical_view, plan, work):
    reader_dir = work/"punch-reader"
    reader_dir.mkdir()
    executable = reader_dir/"Read-Punch-Placement.exe"
    reader = private/"imb-punch-station-placement-20261120/tools"/executable.name
    executable.write_bytes(verified(reader,PUNCH_READER))
    for name in ("FoxLib.dll", "FSharp.Core.dll"):
        (reader_dir/name).write_bytes(verified(route_build/"tools"/name,TOOLS[name]))
    report = work/"punch-foxlib-readback.json"
    run_tool(executable,[route_build/"candidate/nlab_routes.frt",physical_view,report],work)
    data = json.loads(report.read_bytes())
    need(data["reader"] == "FoxLib.Tpp.RouteSet.Read" and data["routeCount"] == 744
         and data["unowned740TypedRoutesExact"], "Independent punch route decode failed")
    observed = {r["data"]["hash"]:r for r in data["selected"]}
    wanted = [m for station in plan["stations"] for m in station["marks"]]
    need(set(observed) == {m["hash32"] for m in wanted}, "Punch station binding differs")
    for mark in wanted:
        record = observed[mark["hash32"]]
        nodes = record["data"]["nodes"]
        need(record["ordinal"] == mark["ordinal"] and len(nodes) == 2, "Punch route ordinal or node count differs")
        for n, pt in zip(nodes,mark["nodes"]):
            expected = struct.unpack("<3I",struct.pack("<3f",*[pt[axis] for axis in "xyz"]))
            need(tuple(n[axis+"b"] for axis in "xyz") == expected, "Punch route coordinate bits differ")
        events = nodes[mark["standingNode"]]["events"]
        need(len(events) == 1 and events[0]["type"] == 561913624 and events[0]["p1"] == 1 and
             events[0]["p2"] == (mark["facingWordUnsigned"] << 16 | 65535), "Punch standing direction differs")
    return dict(readerSha256=PUNCH_READER,readbackSha256=digest(report.read_bytes()),
                memberViewSha256=digest(physical_view.read_bytes()),stationRoutes=len(wanted),
                scope="Physically reopened FRT with any separately verified arm-check edits inverted.")


def compile_station(args):
    private = args.assets.resolve()
    source = (getattr(args, "planner_source", None) or private/"motherbase-floorplanner-20261110/source").resolve()
    geometry = private/"motherbase-floorplanner-20261103/geometry/planner-geometry.json"
    route_build = private/"imb-arm-check-approaches-20261119/build-r1"
    for name,pin in DATA_FILES.items():
        verified(source/name,pin)
    verified(geometry,GEOMETRY)
    version, baseline_sha, old_lua = training_controller(private, getattr(args, "training_version", None))
    old_frt = verified(route_build/"candidate/nlab_routes.frt",FRT)
    old_fpk = verified(route_build/"candidate/nlab_training.fpk",FPK)
    before_plan = json.loads(verified(route_build/"ARM-CHECK-ROUTE-PLAN.PRIVATE.json","20262af8b592d5570462eab39a3f30e9602d1c5761801524c00e46328a7d39f9"))
    raw_draft = args.draft.read_bytes()
    rows = get_annotations(json.loads(raw_draft))
    overlay = json.loads((source/"training-stations.json").read_bytes())
    plan, headings, transforms = rigid_placements(rows,overlay,before_plan)
    punch_changes, punch_plan = {}, None
    if any(row["id"].startswith("edit-standing-punch-") for row in rows):
        need(version == "1.0.0-scene.23", "Standing-punch placements require the scene.23 controller and motion archive")
        punch_overlay = json.loads(verified(source/"standing-punch-stations.json", PUNCH_OVERLAY))
        punch_changes, punch_plan = punch_placement(rows, punch_overlay, old_frt, old_lua)
    need(transforms or punch_changes, "The draft contains no moved Command 1 arm-check or standing-punch standing mark")

    def check_footprint(stations):
        command = ["node", str(Path(__file__).with_name("Check-Station-Footprint.cjs"))]
        request = dict(source=str(source), geometry=str(geometry), annotations=rows, stations=stations,
                       platformId=PLATFORM, floorId=FLOOR)
        check = subprocess.run(command,input=json.dumps(request,allow_nan=False),text=True,capture_output=True,timeout=45)
        need(check.returncode == 0, check.stderr.strip() or "Map check failed")
        return json.loads(check.stdout)

    coverage = {}
    if transforms:
        coverage["arm-check"] = check_footprint([
            {"slot":slot,"points":[dict(zip("xyz",point)) for mark in plan if mark["station"] == slot for point in positions(mark)]}
            for slot in (1,2)])
    if punch_plan:
        coverage["standing-punch"] = check_footprint([
            {"slot":station["station"],"kind":"standing-pair","points":[m["nodes"][m["standingNode"]] for m in station["marks"]]}
            for station in punch_plan["stations"]])
    if args.review:
        return dict(trainingVersion=version,stations=transforms,standingPunchStations=punch_changes,
                    footprints=coverage.get("arm-check") or coverage["standing-punch"],drillFootprints=coverage,
                    routePlan=plan,punchPlan=punch_plan and punch_plan["stations"],sourceDraftSHA256=digest(raw_draft))
    dest = args.output.resolve()
    need(not dest.exists() and dest.parent.is_dir(),"Choose a new private output directory")
    # All inputs stay immutable. Publish the candidate only after its package and both paired routes reopen.
    work = dest.parent/("station-"+uuid.uuid4().hex[:12])
    work.mkdir()
    tools = route_build/"tools"
    for name,pin in TOOLS.items():
        verified(tools/name,pin)
    pack, reopen, backup = [work/name for name in ("pack","reopen","baseline")]
    for folder in (pack,reopen,backup):
        folder.mkdir()
    (backup/"NativeCqcTraining.lua").write_bytes(old_lua)
    (backup/"nlab_training.fpk").write_bytes(old_fpk)
    package = pack/"nlab_training.fpk"
    package.write_bytes(old_fpk)
    gzs = tools/"GzsTool.exe"
    run_tool(gzs,[package],work)
    component = pack/"nlab_training_fpk"/MEMBER
    need(component.read_bytes() == old_frt,"Real baseline package member differs")
    raw = update_routes(old_frt,plan,transforms)
    if punch_plan:
        import punch_placement as punch
        punch_source = dict(reference_frt=old_frt,reference_lua=old_lua)
        raw = punch.apply_route_edits(raw,punch_plan,**punch_source)
    component.write_bytes(raw)
    run_tool(gzs,[pack/"nlab_training.fpk.xml"],work)
    new_fpk = package.read_bytes()
    (reopen/package.name).write_bytes(new_fpk)
    run_tool(gzs,[reopen/package.name],work)
    rebuilt = reopen/"nlab_training_fpk"/MEMBER
    need(rebuilt.read_bytes() == raw and (pack/"nlab_training.fpk.xml").read_bytes() ==
         (reopen/"nlab_training.fpk.xml").read_bytes(),"Independent physical FPK reopen differs")
    write_json(work/"route-plan.json",plan)
    readback = work/"foxlib-readback.json"
    parent_frt = route_build/"inputs/nlab_routes.frt"
    verified(parent_frt,"0f7c81c56c6bc9b30d6f44c7e4518eac3869513c3a6393b83ed4b9ad8ecec1ee")
    arm_view = rebuilt
    punch_observations = None
    if punch_plan:
        # Each independent decoder verifies the original bank outside its own drill.
        # Remove exactly the other drill's fields from the physical reopened member.
        composite = rebuilt.read_bytes()
        arm_view = work/"arm-reader-view.frt"
        arm_view.write_bytes(punch.apply_route_edits(composite,punch_plan,reverse=True,**punch_source))
        punch_view = rebuilt
        if transforms:
            punch_view = work/"punch-reader-view.frt"
            punch_view.write_bytes(update_routes(composite,before_plan,transforms))
        need(punch.apply_route_edits(arm_view.read_bytes(),punch_plan,**punch_source) == composite and
             update_routes(punch_view.read_bytes(),plan,transforms) == composite,
             "The two route changes did not compose back to the physically reopened member")
        punch_observations = verify_punch_routes(private,route_build,punch_view,punch_plan,work)
    run_tool(tools/"VerifyArmRoutes.exe",[parent_frt,arm_view,work/"route-plan.json",readback],work)
    fox = json.loads(readback.read_bytes())
    obs = {q["hash"]:q for q in fox["observations"]}
    need(len(obs)==4 and fox["candidateRouteCount"]==744 and fox["allExistingOrdinalsAndCoordinateBitsExact"],
         "Independent route reader did not confirm the original 740 plus four matched routes")
    records = []
    for slot in (1,2):
        owned = [m for m in plan if m["station"]==slot]
        old = [m for m in before_plan if m["station"]==slot]
        actual = [obs[m["hash"]] for m in owned]
        measured = math.dist(*[[m[k] for k in "xyz"] for m in actual])
        wanted = math.dist(*[[m[k] for k in "xyz"] for m in old])
        need(abs(measured-wanted)<4e-6,"Decoded partner spacing differs")
        for m,q in zip(owned,actual):
            length = math.dist(*positions(q))
            need(abs(length-.60)<4e-6,"Decoded walk-in length differs")
            if m["name"] in headings:
                need(abs(math.remainder(math.degrees(headings[m["name"]])-q["decodedYawDegreesSigned"],360))<.006,
                     "Controller facing does not match the packed terminal event")
        records.append(dict(station=slot,partnerSpacingMetres=measured,approachMetres=[math.dist(*positions(m)) for m in actual]))
    proof = dict(draftSHA256=digest(raw_draft),geometrySHA256=GEOMETRY,transforms=transforms,
                 mappedFootprints=coverage.get("arm-check") or coverage["standing-punch"],drillFootprints=coverage,measurements=records,
                 standingPunch=punch_observations,baselineFPK=FPK,routeFPK=digest(new_fpk),
                 routeFRT=digest(raw),foxlibSHA256=digest(readback.read_bytes()),unchangedRoutes=744-len(headings)-2*len(punch_changes))
    write_json(work/"placement.json",proof)
    candidate = update_controller(old_lua,plan,headings,obs,digest(new_fpk),digest((work/"placement.json").read_bytes()))
    if punch_plan:
        before_punch = candidate
        candidate = punch.apply_lua_edits(before_punch,punch_plan,**punch_source)
        need(punch.apply_lua_edits(candidate,punch_plan,reverse=True,**punch_source) == before_punch,
             "Punch controller inverse did not return the matching arm/provenance edits")
        write_json(work/"punch-plan.json",punch_plan)
    (work/"NativeCqcTraining.lua").write_bytes(candidate)
    # Reconstitute the input bank from the candidate, then repack it and compare with the original physical FPK.
    inverse = update_routes(raw,before_plan,transforms)
    if punch_plan:
        inverse = punch.apply_route_edits(inverse,punch_plan,reverse=True,**punch_source)
    need(inverse == old_frt,"Inverse route change did not reproduce all source bytes")
    inverse_dir = work/"inverse"
    target = inverse_dir/"nlab_training_fpk"/MEMBER
    target.parent.mkdir(parents=True)
    target.write_bytes(inverse)
    shutil.copyfile(pack/"nlab_training.fpk.xml",inverse_dir/"nlab_training.fpk.xml")
    run_tool(gzs,[inverse_dir/"nlab_training.fpk.xml"],work)
    need((inverse_dir/"nlab_training.fpk").read_bytes()==old_fpk,"Inverse FPK differs from original")
    receipt = dict(geometryRevision=GEOMETRY,draftSHA256=digest(raw_draft),stations=records,
                   changedStations=sorted(transforms),changedPunchStations=sorted(punch_changes),unchangedRoutes=proof["unchangedRoutes"],
                   controllerSHA256=digest(candidate),routeFPKSHA256=digest(new_fpk),baselineControllerSHA256=baseline_sha,trainingVersion=version,
                   baselineRouteFPKSHA256=FPK,rollbackFPKByteExact=True,nativeTested=False,installed=False)
    write_json(work/"candidate.json",receipt)
    work.rename(dest)
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("draft",type=Path,help="Saved or exported Floor Planner draft JSON")
    parser.add_argument("--assets",type=Path,default=PRIVATE_ROOT,help="Directory holding the private planner and staged training packages")
    parser.add_argument("--planner-source",type=Path,help="Reviewed private planner source and survey directory")
    parser.add_argument("--training-version", choices=tuple(TRAINING_PACKAGES), help="Use a specific reviewed training package; defaults to the latest one present")
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--review",action="store_true",help="Print the paired route proposal and mapped coverage")
    group.add_argument("--output",type=Path,help="New local directory for a reversible route and controller candidate")
    try:
        print(json.dumps(compile_station(parser.parse_args()),indent=2,allow_nan=False))
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
