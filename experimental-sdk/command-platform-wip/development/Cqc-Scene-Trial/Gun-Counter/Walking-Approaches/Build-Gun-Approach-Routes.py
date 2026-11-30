"""Build private Command 1 walking approaches for the two forward counter pairs."""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import shutil
import struct
import subprocess
import xml.etree.ElementTree as ET

BASE = "imb-arm-check-approaches-20261119"
BASE_RECEIPT = "9b1ef41fc8f640d1ac5d78a89f5d7ce3c79b82b422a19592623a91dd97a9aad6"
PARENT_FRT = "245256c9f5314c78619bec04da4e90fc2442f0c152483724f44a112297568cac"
PARENT_FPK = "ba6be74e5aa70609441b708860910ab4ce8b0a94374c22adf708dc61fd28300f"
OPENINGS = "333faa8c49b3baaa8d53e12286205aaabcc5701490ebb40c657a4b0864d3ca0c"
SURVEY = "fc2c688b5c5d9d73c44402699113864a0b6d90a9188b1774d9cf310095756b79"
CHECKER = "cdcda3da3f12c3420e7becc7884ea385ce89e297011f40a46a7fc9e4aa109d3e"
APPROACH = 0.6
MEMBER = Path("Assets/tpp/level/mission2/nlab/nlab_routes.frt")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def pinned(path, expected):
    require(digest(path) == expected, f"Input differs at {path}")
    return path


def read_record(record):
    path = pinned(Path(record["path"]), record["sha256"])
    require(path.stat().st_size == record["bytes"], f"Size differs at {path}")
    return path


def info(path):
    return {"path": str(path), "bytes": path.stat().st_size, "sha256": digest(path)}


def save(path, data):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(data, stream, indent=2)
        stream.write("\n")


def geometry(native, project, marks, work):
    planner = native / "motherbase-floorplanner-20261110/source"
    for name, sha in {
        "map-geometry.js":"5bcc0a89473cc045c6d7bd1900c9c4105527e21d8949193b97ca19835ba402ee",
        "polygon-clipping.js":"de2bdc061b61d537f7d12f6519f46e35113f0f246b6a06293a08b615454946cf",
        "workspace-references.json":"6d35d5fc9e7d2825ee2793b3ac7407b1b1b6196b4a149c15db7f8e43759ea20d"
    }.items():
        pinned(planner / name, sha)
    survey = pinned(native / "motherbase-floorplanner-20261103/geometry/planner-geometry.json", SURVEY)
    draft = Path(marks["liveDraftPath"])
    require(draft.resolve() == (native / "motherbase-floorplanner-20261103/user-plan/floor-planner-draft.json").resolve(),
            "The opening record points at a different planning workspace")
    draft_bytes = draft.read_bytes()
    current = json.loads(draft_bytes)
    require(current["draft"]["geometryRevision"] == SURVEY, "The latest draft uses a different base survey")
    checker = pinned(project / "source-review/floor-planner-20261110-workspace/Station-Placement/Check-Station-Footprint.cjs",
                     CHECKER)
    options = {"source": str(planner), "geometry": str(survey), "annotations": current["draft"]["annotations"],
               "platformId": "ly003:0", "floorId": "ly003:0:nav-y:-0.05065632"}
    segments = {"A": [], "B": []}
    footprints, plan = [], []
    for site in marks["placements"]:
        slot = site["station"]
        opening = site["actorOriginsByRound"][0]
        area = []
        for actor in ("A", "B"):
            pt = opening[actor]
            heading = math.radians(pt["actorYawDegrees"])
            terminal = {axis: pt[axis] for axis in ("x", "y", "z")}
            start = {"x": pt["x"] - APPROACH * math.sin(heading), "y": pt["y"],
                     "z": pt["z"] - APPROACH * math.cos(heading)}
            segments[actor].append({"slot": slot, "kind": "standing-pair", "points": [start, terminal]})
            area.extend([start, terminal])
            plan.append({"station": slot, "frame": actor, **terminal, "startX": start["x"], "startY": start["y"],
                         "startZ": start["z"], "yawDegrees": pt["actorYawDegrees"] % 360,
                         "yawDegreesSigned": (pt["actorYawDegrees"] + 180) % 360 - 180,
                         "animationBasisDegrees": site["yawDegrees"], "approachMetres": APPROACH,
                         "routePoint": 0, "terminalPoint": 1})
        area.extend({axis: pt[axis] for axis in ("x", "y", "z")} for pt in site["actorOriginsByRound"][1].values())
        footprints.append({"slot": slot, "points": area})
    require([(p["station"], p["frame"]) for p in plan] == [(1,"A"),(1,"B"),(2,"A"),(2,"B")],
            "Expected the two physical actors at both Command 1 sites")
    checks = {}
    for key, stations in [*segments.items(), ("combined", footprints)]:
        result = subprocess.run(["node", str(checker)], input=json.dumps({**options, "stations": stations}),
                                text=True, capture_output=True, cwd=work, timeout=45)
        require(result.returncode == 0, f"Mapped {key} route coverage failed: {result.stderr.strip()}")
        checks[key] = json.loads(result.stdout)
    require(draft.read_bytes() == draft_bytes, "The placement draft changed during deck verification")
    return plan, {"surveySha256": SURVEY, "checkerSha256": CHECKER, "draftRevision": current["revision"],
                  "draftSHA256": hashlib.sha256(draft_bytes).hexdigest(), "results": checks}


def route_rows(rows, plan, helper):
    template = next(row for row in rows if row["hash"] == 4016872311)
    nodes = template["nodes"]
    require(len(nodes) == 2 and not nodes[0]["events"] and len(nodes[1]["events"]) == 1, "Walk-to-standing template")
    walk = bytes.fromhex(nodes[0]["edge"])
    stand = bytes.fromhex(nodes[1]["events"][0])
    require(walk.hex() == nodes[1]["edge"] and walk == struct.pack("<12I", 591731182, *([0]*11)),
            "Walking edge grammar changed")
    require(struct.unpack_from("<2I", stand) == (561913624, 1)
            and struct.unpack_from("<I", stand, 8)[0] & 65535 == 65535 and stand[12:] == bytes(36),
            "Terminal facing grammar changed")
    additions = []
    for i, p in enumerate(plan, start=len(rows)):
        wait = bytearray(stand)
        struct.pack_into("<I", wait, 8, round(p["yawDegrees"] * 65535 / 360) << 16 | 65535)
        start = (p["startX"], p["startY"], p["startZ"])
        target = (p["x"], p["y"], p["z"])
        additions.append({"ordinal":i, "hash":p["hash"], "eventCount":3, "rawEvents":(walk+walk+wait).hex(),
                          "nodes":[{"index":0, "xyz":start, "bits":helper.float_bits(start), "table":(1,0),
                                    "edge":walk.hex(), "events":[]},
                                   {"index":1, "xyz":target, "bits":helper.float_bits(target), "table":(2,1),
                                    "edge":walk.hex(), "events":[wait.hex()]}]})
    return additions


def build(native, project, work):
    work.mkdir()
    for name in ("tools","inputs","temp","candidate","control","reopen"):
        (work / name).mkdir()
    base = native / BASE
    marks_file = pinned(native / "imb-forward-handoff-live-20261124/recovery-film/GUN-STANDING-MARKS.PRIVATE.json", OPENINGS)
    marks = json.loads(marks_file.read_bytes())
    plan, coverage = geometry(native, project, marks, work)
    save(work / "WALK-IN-DECK.PRIVATE.json", {"placements": plan, **coverage})
    parent = json.loads(pinned(base / "CLOSED-ARM-CHECK-ROUTES.PRIVATE.json", BASE_RECEIPT).read_bytes())
    manifest = json.loads(read_record(parent["manifest"]).read_bytes())
    library = next(x for x in manifest["authored"] if Path(x["path"]).name == "Build-Arm-Check-Routes.py")
    spec = importlib.util.spec_from_file_location("accepted_routes", read_record(library))
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    helper.OUTPUT = work
    for tool in manifest["tools"]:
        source = read_record(tool)
        pinned(source, helper.TOOLS_EXPECTED[source.name])
        pinned(Path(shutil.copyfile(source, work / "tools" / source.name)), tool["sha256"])
    source_frt = pinned(read_record(parent["candidateFRT"]), PARENT_FRT)
    source_fpk = pinned(read_record(parent["candidateFPK"]), PARENT_FPK)
    local_frt = Path(shutil.copyfile(source_frt, work / "inputs/nlab_routes.frt"))
    local_fpk = Path(shutil.copyfile(source_fpk, work / "inputs/nlab_training.fpk"))
    raw = local_frt.read_bytes()
    writer = helper.load_raw_writer(pinned(base / "build-r1/inputs/Build-Spectators-R5.py", helper.BUILDER_SHA))
    parser = helper.load_reference_parser(pinned(base / "build-r1/inputs/Route-Reader.reference.py", helper.PARSER_SHA))
    original = parser.parse(raw)
    rows = original["rows"]
    require(len(rows) == 744 and sum(len(r["nodes"]) for r in rows) == 1503 and writer(rows) == raw,
            "The accepted parent did not round-trip")
    source_dir = Path(__file__).resolve().parent
    allocator = helper.compile_source(source_dir / "Verify-Gun-Route-Names.cs", "VerifyGunRouteNames", city_hash=True)
    names_file = work / "ROUTE-NAMES.PRIVATE.json"
    helper.run([allocator, local_frt, names_file], "verify-names", 60)
    matched = json.loads(names_file.read_bytes())
    names = matched["names"]
    require(len(names) == 4 and matched["maximumParentHash"] == rows[-1]["hash"], "Four unique tail route names required")
    for p, name in zip(plan, names):
        p.update(name=name["name"], hash=name["hash"])
    plan.sort(key=lambda p:p["hash"])
    require(plan[0]["hash"] > rows[-1]["hash"] and len({p["hash"] for p in plan}) == 4, "Existing ordinal collision")
    plan_path = work / "NAMED-WALK-IN-PLAN.PRIVATE.json"
    save(plan_path, plan)
    candidate = work / "candidate/nlab_routes.frt"
    actual = writer(rows + route_rows(rows, plan, helper))
    require(len(actual) == len(raw) + 784, "Incorrect length for four new two-node walking routes")
    candidate.write_bytes(actual)
    parsed = parser.parse(candidate.read_bytes())
    require(parsed["rows"][:744] == rows and writer(parsed["rows"][:744]) == raw
            and all(parsed["sections"][key].startswith(val) for key,val in original["sections"].items()),
            "Lossless preservation of prior routes failed")
    reader = helper.compile_source(source_dir / "Verify-Gun-Approach-Routes.cs", "VerifyGunApproachRoutes")
    readback = work / "FOX-ROUTES.PRIVATE.json"
    helper.run([reader, local_frt, candidate, plan_path, readback], "independent-readback", 60)
    fox = json.loads(readback.read_bytes())
    parser.check_fox(raw, fox["source"])
    parser.check_fox(actual, fox["source"] + fox["added"])
    require(len(fox["observations"]) == 4 and fox["allExistingOrdinalsAndCoordinateBitsExact"]
            and fox["completeDerivedTypedParametersEqual"], "Independent typed route readback missing")
    gzs = work / "tools/GzsTool.exe"
    helper.run([gzs,local_fpk], "open-parent", 60)
    xml = local_fpk.with_suffix(".fpk.xml")
    require(len(ET.parse(xml).getroot().findall(".//Entry")) == 1
            and (work / "inputs/nlab_training_fpk" / MEMBER).read_bytes() == raw, "Parent FPK member mismatch")
    for folder, content in ((work/"control",raw),(work/"candidate",actual)):
        target = folder/"nlab_training_fpk"/MEMBER
        target.parent.mkdir(parents=True)
        target.write_bytes(content)
        index = Path(shutil.copyfile(xml,folder/"nlab_training.fpk.xml"))
        helper.run([gzs,index], folder.name+"-pack", 60)
    require(digest(work/"control/nlab_training.fpk") == PARENT_FPK, "Physical parent FPK repack differs")
    candidate_fpk = work/"candidate/nlab_training.fpk"
    final = Path(shutil.copyfile(candidate_fpk, work/"reopen/nlab_training.fpk"))
    helper.run([gzs,final], "reopen-added", 60)
    final_tree = work/"reopen/nlab_training_fpk"
    members = [p.relative_to(final_tree) for p in final_tree.rglob("*") if p.is_file()]
    require(members == [MEMBER] and final.with_suffix(".fpk.xml").read_bytes() == xml.read_bytes()
            and (final_tree / MEMBER).read_bytes() == actual, "Physical route package readback mismatch")
    pinned(source_frt,PARENT_FRT)
    pinned(source_fpk,PARENT_FPK)
    result = {"candidateFRT":info(candidate),"candidateFPK":info(final),"registeredRoutes":748,"nodes":1511,
              "originalRoutesAndOrdinalsVerified":744,"originalNodesVerified":1503,"physicalRemovalInverseExact":True,
              "inputFpkRecreatedExactly":True,"sourceOpening":info(marks_file),"walkInCoverage":coverage,
              "names":info(names_file),"plan":plan,"independentReadback":info(readback),
              "observations":fox["observations"],"nativeGameplay":False,"installed":False,
              "purpose":"Only the initial walk-in uses these routes. The steps inside the motion carry the role swap."}
    save(work/"FORWARD-GUN-ROUTES.PRIVATE.json",result)
    print(f"Reopened {final} with four walk-in routes and all 744 parent ordinals preserved.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("native","project","output"):
        cli.add_argument(name,type=Path)
    args=cli.parse_args()
    work=args.output.resolve()
    require(work.is_relative_to(args.native.resolve()) and work.parent.is_dir() and not work.exists(),
            "Choose a fresh private output directory")
    build(args.native.resolve(),args.project.resolve(),work)
