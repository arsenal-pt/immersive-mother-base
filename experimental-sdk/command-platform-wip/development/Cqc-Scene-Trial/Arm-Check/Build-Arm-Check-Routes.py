"""Append four private Command 1 arm-check approaches and independently reopen them.

No QAR/archive, installed game, actor, native session, canonical file or Git access.
The accepted raw section writer and stock two-node/facing-event grammar are reused.
"""
from pathlib import Path
import ast
import hashlib
import importlib.util
import json
import math
import os
import shutil
import struct
import subprocess
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
PRIVATE = ROOT.parent
PREVIOUS = PRIVATE / "imb-cqc-spectators-20261119"
OUTPUT = ROOT / "build-r1"
MEMBER = Path("Assets/tpp/level/mission2/nlab/nlab_routes.frt")
PARENT_FRT_SHA = "0f7c81c56c6bc9b30d6f44c7e4518eac3869513c3a6393b83ed4b9ad8ecec1ee"
PARENT_FPK_SHA = "16d3779a26d0244101d8987e5e650ef29352f0fc0a339f355ef893004d130b4b"
MARKS_SHA = "1c1dfd71306673c2b0e47c8133403e3f6b003bdd346cd232bc773bf1a999d171"
MANIFEST_SHA = "de6b7b56042d368cc4ddf85dc83db8b5265ee6865c52c64bfe6b9e0bb8dd26c5"
BUILDER_SHA = "05c1fc62a0c39804e2515b925e8f72aa25ec34abf01753277f37f28387d608d9"
PARSER_SHA = "6311b5e72e8191318be29b89b4c7ed79db77d1189e008f43f3f4526cbb425f6d"
VERIFIER_REFERENCE_SHA = "3a1aec0aeec2dec88626d4081d860a7cdf15958d82d8c0ed6515a310561a9ad0"
NAME_REFERENCE_SHA = "dcce9c48252477d95e2afc5ae3882d539e417958824632c2e5ca3799e421a643"
TOOLS_EXPECTED = {
    "GzsTool.exe": "7c36a2b8bae42cea573dd38aa922c9215f1e19f90f08fa943afb6d49af87d809",
    "GzsTool.Core.dll": "bd641918bbcd6d7efcee7f1dcbb8de2879355220ff04d10c5e05e2e31d8449b7",
    "FoxLib.dll": "eaeb00940bffd333a717aca7c3585f6702ff0f520d07cec12b8fe1d5626332da",
    "FSharp.Core.dll": "2eee5b134a56e6316f3b1e903492dad41450968d201e2dccf751cc3c462c02c9",
    "CityHash.dll": "def6c4506d461b65e4059b2936b2cbd5f852ba5d1d8a1a527f1c0e6dc7008c8f",
    "Zlib.Portable.dll": "fe84781ba35ca9cc5ff5f73fd08d2a66c59e5257b4573f5fe59743f30bf78e42",
}
APPROACH_METRES = 0.6

def require(condition, message):
    if not condition:
        raise ValueError(message)

def read(path, cap=8 * 1024 * 1024):
    require(path.is_file() and path.stat().st_size <= cap, "Named input cap: " + str(path))
    return path.read_bytes()

def sha(body):
    return hashlib.sha256(body).hexdigest()

def info(path):
    body = read(path)
    return {"path": str(path), "bytes": len(body), "sha256": sha(body)}

def write_json(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as output:
        output.write(json.dumps(value, indent=2) + "\n")

def signed(degrees):
    return (degrees + 180.0) % 360.0 - 180.0

def float_bits(xyz):
    return struct.unpack("<3I", struct.pack("<3f", *xyz))

def float_xyz(xyz):
    return struct.unpack("<3f", struct.pack("<3f", *xyz))

def run(arguments, label, timeout=60):
    environment = dict(os.environ, TEMP=str(OUTPUT / "temp"), TMP=str(OUTPUT / "temp"),
                       DOTNET_PROCESSOR_COUNT="2")
    with (OUTPUT / (label + ".stdout")).open("xb") as stdout, (OUTPUT / (label + ".stderr")).open("xb") as stderr:
        result = subprocess.run([str(value) for value in arguments], cwd=OUTPUT / "tools",
                                input=b"\n", stdout=stdout, stderr=stderr, timeout=timeout,
                                env=environment, creationflags=subprocess.CREATE_NO_WINDOW)
    require(result.returncode == 0, "Helper failed: " + label)

def compile_source(source, name, city_hash=False):
    tools = OUTPUT / "tools"
    references = ["System.Web.Extensions.dll", str(tools / "FoxLib.dll"), str(tools / "FSharp.Core.dll")]
    if city_hash:
        references.append(str(tools / "CityHash.dll"))
    executable = tools / (name + ".exe")
    run([Path("C:/Windows/Microsoft.NET/Framework64/v4.0.30319/csc.exe"), "/nologo",
         "/out:" + str(executable)] + ["/reference:" + reference for reference in references] + [source],
        "compile-" + name, 30)
    return executable

def load_reference_parser(path):
    spec = importlib.util.spec_from_file_location("arm_route_reference_parser", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def load_raw_writer(path):
    # Execute only the already accepted pure function definition, never its old build/main.
    syntax = ast.parse(read(path).decode("utf-8-sig"))
    function = next(node for node in syntax.body if isinstance(node, ast.FunctionDef) and node.name == "pack_rows")
    namespace = {"struct": struct, "require": require}
    exec(compile(ast.Module(body=[function], type_ignores=[]), str(path), "exec"), namespace)
    return namespace["pack_rows"]

def main():
    require(not OUTPUT.exists(), "Fresh private build output required")
    OUTPUT.mkdir()
    for folder in ("inputs", "tools", "temp", "candidate", "control", "reopen"):
        (OUTPUT / folder).mkdir()

    audience_path = PRIVATE / "imb-drill-audience-20261119/scene.14/AUDIENCE-ROUTES.PRIVATE.json"
    audience = json.loads(read(audience_path))
    require(audience["candidateRoutes"] == 740 and audience["candidateNodes"] == 1495, "Audience parent count")
    parent_frt = Path(audience["candidateFRT"]["path"])
    parent_fpk = Path(audience["candidateFPK"]["path"])
    original = read(parent_frt, 1024 * 1024)
    package = read(parent_fpk, 1024 * 1024)
    require(sha(original) == PARENT_FRT_SHA and sha(package) == PARENT_FPK_SHA, "Accepted parent bytes differ")
    require(len(original) == 145548 and len(package) == 145696, "Accepted parent sizes differ")

    marks_path = PRIVATE / "imb-010060-arm-reset-20261119/ARM-CHECK-MARKS.PRIVATE.json"
    marks_raw = read(marks_path)
    require(sha(marks_raw) == MARKS_SHA, "Arm-check source marks differ")
    marks = json.loads(marks_raw)
    layout_path = PRIVATE / "imb-arm-check-stations-20261119/COMMAND1-ARM-CHECK-POINTS.PRIVATE.json"
    layout = json.loads(read(layout_path))
    require(layout["sourceControlsSha256"] == marks["localControlReceiptSHA256"], "Layout/source controls differ")
    require(len(layout["stations"]) == 2 and [s["slot"] for s in layout["stations"]] == [1, 2],
            "Exactly two real stations required")
    require(abs(marks["spacingM"] - 1.159413241802059) < 1e-12, "Source spacing differs")

    source_manifest_path = PREVIOUS / "SOURCE-AND-BUILD-MANIFEST.PRIVATE.json"
    require(sha(read(source_manifest_path)) == MANIFEST_SHA, "Accepted tool/source manifest differs")
    source_manifest = json.loads(read(source_manifest_path))
    manifest_tools = {Path(item["path"]).name: item for item in source_manifest["tools"]}
    for name, expected in TOOLS_EXPECTED.items():
        require(manifest_tools[name]["sha256"] == expected, "Tool manifest pin differs: " + name)
        source = Path(manifest_tools[name]["path"])
        body = read(source)
        require(sha(body) == expected, "Tool physical bytes differ: " + name)
        target = OUTPUT / "tools" / name
        target.write_bytes(body)
        require(sha(read(target)) == expected, "Tool copy differs: " + name)

    parser_source = PREVIOUS / "Route-Reader.reference.py"
    writer_source = PREVIOUS / "Build-Spectators-R5.py"
    require(sha(read(parser_source)) == PARSER_SHA and sha(read(writer_source)) == BUILDER_SHA,
            "Accepted parser/raw writer source differs")
    verifier_reference = PREVIOUS / "Verify-Spectator-Routes.cs"
    name_reference = PREVIOUS / "Inspect-Spectator-Source-R2.cs"
    require(sha(read(verifier_reference)) == VERIFIER_REFERENCE_SHA and sha(read(name_reference)) == NAME_REFERENCE_SHA,
            "Accepted independent reader or name helper source differs")
    for source, basename in ((verifier_reference, "Verify-Spectator-Routes.reference.cs"),
                             (name_reference, "Inspect-Spectator-Source-R2.reference.cs"),
                             (parser_source, "Route-Reader.reference.py"), (writer_source, "Build-Spectators-R5.py"),
                             (marks_path, "ARM-CHECK-MARKS.PRIVATE.json"), (layout_path, "COMMAND1-ARM-CHECK-POINTS.PRIVATE.json"),
                             (audience_path, "AUDIENCE-ROUTES.PRIVATE.json"), (source_manifest_path, "PARENT-SOURCE-MANIFEST.PRIVATE.json")):
        shutil.copyfile(source, OUTPUT / "inputs" / basename)
    source_frt = OUTPUT / "inputs/nlab_routes.frt"
    source_fpk = OUTPUT / "inputs/nlab_training.fpk"
    source_frt.write_bytes(original)
    source_fpk.write_bytes(package)
    checks = load_reference_parser(OUTPUT / "inputs/Route-Reader.reference.py")
    pack_rows = load_raw_writer(OUTPUT / "inputs/Build-Spectators-R5.py")
    parsed_parent = checks.parse(original)
    rows = parsed_parent["rows"]
    require(len(rows) == 740 and sum(len(r["nodes"]) for r in rows) == 1495, "Parsed parent counts differ")
    require([r["hash"] for r in rows] == sorted(r["hash"] for r in rows), "Parent route order")
    require(pack_rows(rows) == original, "Source inverse does not reconstruct exact parent")
    (OUTPUT / "parent-inverse.frt").write_bytes(pack_rows(rows))

    name_exe = compile_source(ROOT / "Hash-Arm-Route-Names.cs", "HashArmRouteNames", city_hash=True)
    name_file = OUTPUT / "ARM-CHECK-ROUTE-NAMES.PRIVATE.json"
    run([name_exe, source_frt, name_file], "assign-names", 60)
    names = json.loads(read(name_file))
    require(len(names["names"]) == 4 and names["maximumParentHash"] == rows[-1]["hash"], "Actual name result differs")
    print("ARM_CHECK_NAMES_ASSIGNED " + json.dumps(names["names"]), flush=True)

    plan = []
    for station in layout["stations"]:
        a = station["a"]
        b = station["b"]
        yaw = a["yawRadians"]
        local_b = marks["physicalFrames"]["b"]["originXZ"]
        expected_delta = (math.cos(yaw) * local_b[0] + math.sin(yaw) * local_b[2],
                          -math.sin(yaw) * local_b[0] + math.cos(yaw) * local_b[2])
        require(math.dist((b["xyz"][0] - a["xyz"][0], b["xyz"][2] - a["xyz"][2]), expected_delta) < 1e-9,
                "Reviewed station transform differs")
        require(abs(signed(b["yawDegrees"] - a["yawDegrees"] -
                           marks["physicalFrames"]["b"]["yawDegrees"])) < 1e-8, "Physical b heading differs")
        require(abs(math.dist(a["xyz"], b["xyz"]) - marks["spacingM"]) < 1e-9, "Station spacing differs")
        for frame in ("a", "b"):
            target = station[frame]
            name = names["names"][len(plan)]
            x, y, z = target["xyz"]
            heading = target["yawRadians"]
            require(abs(signed(math.degrees(heading) - target["yawDegrees"])) < 1e-10, "Radians/degrees differ")
            plan.append(dict(station=station["slot"], frame=frame, sourceActor="DD2" if frame == "a" else "DD3",
                             name=name["name"], hash=name["hash"], routePoint=0, terminalPoint=1,
                             x=x, y=y, z=z,
                             startX=x - APPROACH_METRES * math.sin(heading), startY=y,
                             startZ=z - APPROACH_METRES * math.cos(heading),
                             yawRadians=heading, yawDegrees=target["yawDegrees"] % 360.0,
                             yawDegreesSigned=signed(target["yawDegrees"]), approachMetres=APPROACH_METRES))
    plan.sort(key=lambda item: item["hash"])
    require(plan[0]["hash"] > rows[-1]["hash"] and len({r["hash"] for r in plan}) == 4,
            "New route would alter existing ordinal or duplicate a name")
    plan_path = OUTPUT / "ARM-CHECK-ROUTE-PLAN.PRIVATE.json"
    write_json(plan_path, plan)

    template = next(row for row in rows if row["hash"] == 4016872311)
    require(len(template["nodes"]) == 2 and not template["nodes"][0]["events"] and
            len(template["nodes"][1]["events"]) == 1, "Accepted two-node template differs")
    walk0 = bytes.fromhex(template["nodes"][0]["edge"])
    walk1 = bytes.fromhex(template["nodes"][1]["edge"])
    stand = bytes.fromhex(template["nodes"][1]["events"][0])
    require(walk0 == walk1 == struct.pack("<11I", 591731182, *([0] * 10)) + b"\0" * 4, "Walking grammar differs")
    require(struct.unpack_from("<2I", stand) == (561913624, 1) and
            struct.unpack_from("<I", stand, 8)[0] & 65535 == 65535 and stand[12:] == b"\0" * 36,
            "Standing grammar or original raw wait differs")
    added = []
    for ordinal, p in enumerate(plan, start=740):
        facing = bytearray(stand)
        struct.pack_into("<I", facing, 8, (round(p["yawDegrees"] / 360.0 * 65535) << 16) | 65535)
        start = tuple(p["start" + axis] for axis in ("X", "Y", "Z"))
        end = tuple(p[axis] for axis in ("x", "y", "z"))
        added.append(dict(ordinal=ordinal, hash=p["hash"], eventCount=3,
                          rawEvents=(walk0 + walk1 + facing).hex(), nodes=[
                              dict(index=0, xyz=start, bits=float_bits(start), table=(1, 0), edge=walk0.hex(), events=[]),
                              dict(index=1, xyz=end, bits=float_bits(end), table=(2, 1), edge=walk1.hex(), events=[facing.hex()])]))
    candidate_raw = pack_rows(rows + added)
    require(len(candidate_raw) == 146332, "Four routes must add exactly 784 bytes")
    candidate = OUTPUT / "candidate/nlab_routes.frt"
    candidate.write_bytes(candidate_raw)
    parsed = checks.parse(candidate_raw)
    require(parsed["rows"][:740] == rows, "Existing logical route records changed")
    require(pack_rows(parsed["rows"][:740]) == original, "Removal inverse differs from parent")
    for section, prefix in parsed_parent["sections"].items():
        require(parsed["sections"][section].startswith(prefix), "Existing raw region changed: " + section)

    verifier = compile_source(ROOT / "Verify-Arm-Routes.cs", "VerifyArmRoutes")
    readback = OUTPUT / "FOX-LIB-ARM-READBACK.PRIVATE.json"
    run([verifier, source_frt, candidate, plan_path, readback], "independent-reader", 60)
    fox = json.loads(read(readback))
    checks.check_fox(original, fox["source"])
    checks.check_fox(candidate_raw, fox["source"] + fox["added"])
    require(len(fox["observations"]) == 4, "Independent four-mark readback absent")
    by_hash = {row["hash"]: row for row in fox["observations"]}
    for p in plan:
        observation = by_hash[p["hash"]]
        p["ordinal"] = observation["ordinal"]
        require(p["ordinal"] >= 740, "New route ordinal overlaps parent")
        p["readback"] = observation
        p["positionQuantizationErrorM"] = math.dist(float_xyz((p["x"], p["y"], p["z"])), (p["x"], p["y"], p["z"]))
        p["angularErrorDegrees"] = abs(signed(observation["decodedYawDegreesSigned"] - p["yawDegreesSigned"]))
        p["approachBearingErrorDegrees"] = abs(signed(observation["approachBearingDegreesSigned"] - p["yawDegreesSigned"]))
        require(p["positionQuantizationErrorM"] < 3e-6, "Mark float32 error exceeds bound")
    for station in (1, 2):
        points = [p["readback"] for p in plan if p["station"] == station]
        width = math.dist(tuple(points[0][axis] for axis in ("x", "y", "z")),
                          tuple(points[1][axis] for axis in ("x", "y", "z")))
        require(abs(width - marks["spacingM"]) < 3e-6, "Readback station spacing differs")

    # Unpack only the supplied small parent FPK. No physical QAR/game archive is read.
    run([OUTPUT / "tools/GzsTool.exe", source_fpk], "parent-fpk-reopen", 60)
    index = OUTPUT / "inputs/nlab_training.fpk.xml"
    require(read(OUTPUT / "inputs/nlab_training_fpk" / MEMBER) == original, "Physical parent FPK member differs")
    require(len(ET.parse(index).getroot().findall(".//Entry")) == 1, "Expected one-member FPK")
    for folder, body in ((OUTPUT / "control", original), (OUTPUT / "candidate", candidate_raw)):
        target = folder / "nlab_training_fpk" / MEMBER
        target.parent.mkdir(parents=True)
        target.write_bytes(body)
        shutil.copyfile(index, folder / "nlab_training.fpk.xml")
        run([OUTPUT / "tools/GzsTool.exe", folder / "nlab_training.fpk.xml"], folder.name + "-fpk-pack", 60)
    require(read(OUTPUT / "control/nlab_training.fpk") == package, "Parent FPK control is not byte-exact")
    candidate_fpk = OUTPUT / "candidate/nlab_training.fpk"
    shutil.copyfile(candidate_fpk, OUTPUT / "reopen/nlab_training.fpk")
    run([OUTPUT / "tools/GzsTool.exe", OUTPUT / "reopen/nlab_training.fpk"], "candidate-fpk-reopen", 60)
    reopened = OUTPUT / "reopen/nlab_training_fpk" / MEMBER
    require(read(reopened) == candidate_raw, "Independent FPK reopen differs")
    require(read(OUTPUT / "reopen/nlab_training.fpk.xml") == read(index), "FPK identity/order/references differ")
    members = sorted(p.relative_to(OUTPUT / "reopen/nlab_training_fpk").as_posix()
                     for p in (OUTPUT / "reopen/nlab_training_fpk").rglob("*") if p.is_file())
    require(members == [MEMBER.as_posix()], "An unrelated FPK member was introduced")
    require(read(parent_frt) == original and read(parent_fpk) == package, "Accepted parent changed")

    report = dict(status="PRIVATE_FOUR_ARM_CHECK_APPROACHES_VERIFIED_NATIVE_OPEN",
                  sourceRoutes=740, candidateRoutes=744, sourceNodes=1495, candidateNodes=1503,
                  sourceFRT=info(parent_frt), sourceFPK=info(parent_fpk),
                  candidateFRT=info(candidate), candidateFPK=info(candidate_fpk), reopenedFRT=info(reopened),
                  layout=info(layout_path), sourceMarks=info(marks_path), sourceAcceptance=info(audience_path),
                  original740RoutesAndSpectatorsByteExact=True, originalOrdinalsAndDerivedParametersExact=True,
                  originalIdNodeTableEventRegionsExactPrefixes=True,
                  definitionOffsets="Required structural rebasing; removal of four routes reconstructs exact parent bytes.",
                  sourceInverseExact=True, removalInverseExact=True,
                  fullIndependentFoxLibReadback=True, originalRawWaitLowWord=65535,
                  fourWalkingBearingsMatchOwnHeadings=True, independentSignedYawReadback=True,
                  parentFPKControlExact=True, physicalFPKReopened=True, members=members,
                  approachMetres=APPROACH_METRES,
                  nativeGameplay=False, navigationReachabilityVerified=False, floorCollisionVerified=False,
                  motionPoseJoinVerified=False, installed=False, physicalQarReadOrWritten=False,
                  gameProcessAccess=False, canonicalOrGitEdits=False, routes=plan)
    report_path = OUTPUT / "ARM-CHECK-ROUTES-VERIFIED.PRIVATE.json"
    write_json(report_path, report)
    manifest = dict(authored=[info(ROOT / name) for name in
                             ("Build-Arm-Check-Routes.py", "Hash-Arm-Route-Names.cs", "Verify-Arm-Routes.cs")],
                    tools=[info(OUTPUT / "tools" / name) for name in TOOLS_EXPECTED],
                    inputs=[info(path) for path in sorted((OUTPUT / "inputs").glob("*")) if path.is_file()],
                    outputs=[info(path) for path in (name_file, plan_path, readback, report_path, candidate, candidate_fpk)],
                    reusedWriter="Pinned pure pack_rows function only; stalled FoxLib writer is never executed.",
                    references=[
                        "https://github.com/youarebritish/FoxLib/blob/fc2cef2a00116e488dc96d692fbbf58b8b7d21f7/FoxLib/RouteSet/TppRouteSet.fs",
                        "https://github.com/WannabeCoderLuc/foxre-wiki/blob/f14a8a1575671e483d66a613b9a8d2c2c42d3d72/docs/formats/frt.md"])
    manifest_path = OUTPUT / "SOURCE-AND-BUILD-MANIFEST.PRIVATE.json"
    write_json(manifest_path, manifest)
    closed = dict(status=report["status"], writerClosed=True, noFurtherWritesPlanned=True,
                  verification=info(report_path), manifest=info(manifest_path),
                  candidateFRT=info(candidate), candidateFPK=info(candidate_fpk),
                  names=info(name_file), routes=plan,
                  boundaries="Actual FRT/FPK and readback verified offline. Native route following, deck collision and animation handoff remain pending.")
    closed_path = ROOT / "CLOSED-ARM-CHECK-ROUTES.PRIVATE.json"
    write_json(closed_path, closed)
    require(json.loads(read(closed_path))["writerClosed"], "Closing receipt readback")
    print(json.dumps({"closed": info(closed_path), "candidateFRT": info(candidate),
                      "candidateFPK": info(candidate_fpk), "routes": plan}, indent=2), flush=True)

if __name__ == "__main__":
    main()

