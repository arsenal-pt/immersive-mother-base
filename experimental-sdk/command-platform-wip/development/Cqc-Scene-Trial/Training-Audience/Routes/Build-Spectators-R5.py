"""Build eight private spectator routes from the authenticated scene.13 route bank."""
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess
import xml.etree.ElementTree as ET

import sys
sys.path.insert(0, "G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/python-libs")
from lupa.lua51 import LuaRuntime
import lupa.lua51 as lua51


ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "source"
TOOLS = ROOT / "tools"
MEMBER = Path("Assets/tpp/level/mission2/nlab/nlab_routes.frt")
SOURCE_FPK_HASH = "b4214a4e8361b5f43b992ac2fe752d853f32fb72d12bc5f69df050ca7b1414cf"
ARCHIVE_HASH = "03221f9a62b4cff31437c75db6e8fc7d9028c36d6bcbb02433f7e583fcc9050a"
FOOTPRINT = ROOT.parent / "imbfoot9/station-review/FOUR-DECK-MARKS.PRIVATE.json"
SEAT_SOURCES = (
    ("rear-left", "rl", 4, "3", 2, "nlab_chat_03_3_1"),
    ("rear-right", "rr", 5, "4", 2, "nlab_chat_04_4_1"),
    ("left-flank", "lf", 7, "4", 3, "nlab_chat_06_4_2"),
    ("right-flank", "rf", 3, "4", 2, "nlab_chat_02_4_1"),
)
FIGHTER_NAMES = (
    "nlab_c1_counter_s1_lead_01602",
    "nlab_c1_counter_s1_partner_20508",
    "nlab_c1_counter_s2_lead_25136",
    "nlab_c1_counter_s2_partner_51387",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path, cap=1024 * 1024):
    require(path.is_file() and path.stat().st_size <= cap, f"Input exceeds its named bound: {path}")
    return path.read_bytes()


def digest(body):
    return hashlib.sha256(body).hexdigest()


def info(path, cap=8 * 1024 * 1024):
    body = read(path, cap)
    return {"path": str(path), "bytes": len(body), "sha256": digest(body)}


def write_json(path, value):
    serialized = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
    if path.exists():
        require(path.read_text(encoding="utf-8") == serialized, "Existing private checkpoint differs: " + path.name)
        return
    with path.open("x", encoding="utf-8") as output:
        output.write(serialized)


def invoke(arguments, label, timeout=120):
    environment = dict(os.environ, TEMP=str(ROOT / "temp-r5"), TMP=str(ROOT / "temp"), DOTNET_PROCESSOR_COUNT="2")
    with (ROOT / f"r5-{label}.stdout").open("xb") as stdout, (ROOT / f"r5-{label}.stderr").open("xb") as stderr:
        result = subprocess.run(
            [str(value) for value in arguments],
            cwd=ROOT,
            input=b"\n",
            stdout=stdout,
            stderr=stderr,
            timeout=timeout,
            env=environment,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    require(result.returncode == 0, f"Private helper failed: {label}")


def compile_helper(source, executable, label):
    invoke(
        [
            Path("C:/Windows/Microsoft.NET/Framework64/v4.0.30319/csc.exe"),
            "/nologo",
            "/out:" + str(executable),
            "/reference:System.Web.Extensions.dll",
            "/reference:" + str(TOOLS / "FoxLib.dll"),
            "/reference:" + str(TOOLS / "FSharp.Core.dll"),
            source,
        ],
        label,
        timeout=30,
    )


def pack_rows(rows):
    """Reconstruct every FRT v3 section from the decoded route records."""
    route_count = len(rows)
    node_count = sum(len(route["nodes"]) for route in rows)
    ids_offset = 28
    definitions_offset = ids_offset + 4 * route_count
    nodes_offset = definitions_offset + 16 * route_count
    tables_offset = nodes_offset + 12 * node_count
    events_offset = tables_offset + 4 * node_count
    ids = bytearray()
    definitions = bytearray()
    nodes = bytearray()
    tables = bytearray()
    events = bytearray()
    for ordinal, route in enumerate(rows):
        ids += struct.pack("<I", route["hash"])
        definition_address = definitions_offset + ordinal * 16
        route_events = bytes.fromhex(route["rawEvents"])
        require(len(route_events) == route["eventCount"] * 48, "Decoded route event length differs")
        definitions += struct.pack(
            "<3I2H",
            nodes_offset + len(nodes) - definition_address,
            tables_offset + len(tables) - definition_address,
            events_offset + len(events) - definition_address,
            len(route["nodes"]),
            route["eventCount"],
        )
        for node in route["nodes"]:
            nodes += struct.pack("<3I", *node["bits"])
            tables += struct.pack("<2H", *node["table"])
        events += route_events
    return (
        struct.pack("<4sHH5I", b"ROUT", 3, route_count, ids_offset, definitions_offset,
                    nodes_offset, tables_offset, events_offset)
        + ids + definitions + nodes + tables + events
    )


def build():
    (ROOT / "temp-r5").mkdir()
    (ROOT / "accepted-raw").mkdir()
    failed_runs = []
    for helper, source_code, partial, stdout, stderr in (
        ("tools/AppendSpectators.exe", "Build-Spectators-R3.py", "nlab_routes.frt", "append.stdout", "append.stderr"),
        ("tools/LifeRoutesPrimary.exe", "Build-Spectators-R4.py", "accepted/nlab_routes.frt", "r4-append-original.stdout", "r4-append-original.stderr"),
    ):
        failed_runs.append(dict(helper=info(ROOT / helper), driver=info(ROOT / source_code),
                                partial=info(ROOT / partial), stdout=info(ROOT / stdout), stderr=info(ROOT / stderr),
                                timeoutSeconds=120, parentToolExitCode=1,
                                outcome="Python subprocess timeout terminated and waited for its owned child"))
    write_json(ROOT / "BOUNDED-WRITER-FAILURES.PRIVATE.json", dict(
        status="TWO_BOUNDED_EXECUTIONS_ENDED_WITH_PARTIAL_OUTPUTS_RETAINED",
        executions=failed_runs,
        partialBytesEqual=read(ROOT / "nlab_routes.frt") == read(ROOT / "accepted/nlab_routes.frt"),
        uniqueCause="Unresolved. Both stopped with the same incomplete prefix and empty diagnostics.",
    ))
    source_package = read(SOURCE / "nlab_training.fpk")
    require(digest(source_package) == SOURCE_FPK_HASH, "Authenticated .13 route FPK differs")
    identity = json.loads(read(SOURCE / "SOURCE-QAR-IDENTITY.json"))
    require(
        identity["archiveReportedSha256"] == ARCHIVE_HASH
        and identity["archiveBytes"] == 770438144
        and identity["directoryEntries"] == 1989
        and identity["ordinal"] == 1610
        and identity["hash"] == "5921096277152561294"
        and identity["decodedSha256"] == SOURCE_FPK_HASH,
        "Selected physical .13 QAR member identity differs",
    )
    trial = json.loads(read(SOURCE / "SCENE13-VERIFIED.json"))
    archive = json.loads(read(SOURCE / "SCENE13-ARCHIVE-BUILD.json"))
    require(trial["archiveSHA256"] == archive["candidateSHA256"] == ARCHIVE_HASH
            and archive["unchangedRouteBank"] == SOURCE_FPK_HASH
            and digest(read(SOURCE / "SCENE13-ARCHIVE-BUILD.json")) == trial["archiveProofSha256"],
            "The selected FPK is disconnected from the accepted .13 case")

    spec = importlib.util.spec_from_file_location("original_route_reader", ROOT / "Route-Reader.reference.py")
    checks = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(checks)
    original = read(SOURCE / "nlab_routes.frt")
    decoded = checks.parse(original)
    rows = decoded["rows"]
    require(len(rows) == 732 and sum(len(route["nodes"]) for route in rows) == 1479,
            "Expected current .13 routes and both earlier fighter-walk groups")
    require([route["hash"] for route in rows] == sorted(route["hash"] for route in rows),
            "Source route hashes are unsorted")
    require(pack_rows(rows) == original, "Independent zero-add source reconstruction differs")

    layout = LuaRuntime(unpack_returned_tuples=True).execute(read(SOURCE / "LifeLayout.lua").decode("utf-8-sig"))
    named = json.loads(read(SOURCE / "SOURCE-MARKS.json"))
    marks_by_name = {mark["name"]: mark for mark in named}
    names = json.loads(read(SOURCE / "ROUTE-NAMES.json"))
    require(len(names) == 8, "Exactly eight assigned spectator route names are required")
    assignments = {(row["seat"], row["station"]): row for row in names}
    fighter_marks = []
    for index, name in enumerate(FIGHTER_NAMES):
        mark = marks_by_name[name]
        route = next(row for row in rows if row["hash"] == mark["hash"])
        nodes = route["nodes"]
        require(len(nodes) == 2 and nodes[0]["xyz"] == nodes[1]["xyz"], "Current fighter route must return the same two-node mark")
        position = dict(zip(("x", "y", "z"), nodes[1]["xyz"], strict=True))
        fighter_marks.append(dict(name=name, station=index // 2 + 1, side=("lead", "partner")[index % 2],
                                  hash=mark["hash"], ordinal=mark["ordinal"], **position))
    stations = []
    for station in (1, 2):
        pair = [mark for mark in fighter_marks if mark["station"] == station]
        stations.append(dict(station=station, center={
            axis: sum(mark[axis] for mark in pair) / 2 for axis in ("x", "y", "z")
        }, marks=pair))

    footprint = json.loads(read(FOOTPRINT))
    require(footprint["sampledPosesPerSoldier"] == 2857
            and footprint["deckRouteSha256"] == "cf7fb71cacc733db20183f623cb2d8b53971b180f30037f1ef85b69d48b0cc5d",
            "Counter body-envelope reference differs")
    seats = []
    route_plan = []
    for seat_id, code, site_number, formation, slot_number, source_name in SEAT_SOURCES:
        site = layout["gather"]["sites"][site_number]
        require(site["id"] == site_number, "LifeLayout site index differs from its ID")
        slot = site["formations"][formation][slot_number]
        require(slot["route"] == source_name, "Exact one-based spectator source slot differs")
        source_mark = marks_by_name[source_name]
        require(len(source_mark["nodes"]) == 2, "Existing source standing route differs")
        actual_route = next(row for row in rows if row["hash"] == source_mark["hash"])
        actual = dict(zip(("x", "y", "z"), actual_route["nodes"][-1]["xyz"], strict=True))
        require(all(math.isclose(actual[axis], float(slot[axis]), rel_tol=0, abs_tol=2e-6)
                    for axis in ("x", "y", "z")), "Layout slot and physical source FRT disagree")
        require(actual["y"] == 0 and all(mark["y"] == 0 for mark in fighter_marks), "Shared main-deck source height differs")
        seat = dict(id=seat_id, **actual, source={
            "route": source_name, "hash": source_mark["hash"], "ordinal": source_mark["ordinal"],
            "site": site_number, "formation": int(formation), "slot": slot_number,
            "indexing": "Lua one-based", "sourceYawDegrees": float(slot["yaw"]),
            "layoutPosition": {axis: float(slot[axis]) for axis in ("x", "y", "z")},
        }, routes=[])
        seat["fighterMarkClearanceMetres"] = min(
            math.hypot(actual["x"] - mark["x"], actual["z"] - mark["z"]) for mark in fighter_marks
        )
        projected_point = sum(actual[axis] * component for axis, component in
                              zip(("x", "y", "z"), footprint["normalisedStationAxis"], strict=True))
        seat["pointVsCounterEnvelopeProjectionLowerBoundsMetres"] = [
            max(lower - projected_point, 0, projected_point - upper)
            for lower, upper in footprint["projectionBoundsMetres"]
        ]
        for station in stations:
            target = station["center"]
            dx, dz = target["x"] - actual["x"], target["z"] - actual["z"]
            require(math.hypot(dx, dz) > 0, "Spectator coincides with a station center")
            radians = math.atan2(dx, dz) % (2 * math.pi)
            degrees = math.degrees(radians)
            assignment = assignments[(code, station["station"])]
            direction = dict(
                station=station["station"], name=assignment["name"], hash=assignment["hash"],
                routePoint=0, terminalPoint=1, yawDegrees=degrees, yawRadians=radians,
                targetCenter=target, gameForwardXZ=[math.sin(radians), math.cos(radians)],
            )
            seat["routes"].append(direction)
            route_plan.append(dict(**direction, **actual))
        seats.append(seat)
    require([seat["id"] for seat in seats] == ["rear-left", "rear-right", "left-flank", "right-flank"],
            "Spectator order differs")
    route_plan.sort(key=lambda route: route["hash"])
    require(route_plan[0]["hash"] > rows[-1]["hash"], "New hash would change an existing route ordinal")
    write_json(ROOT / "SPECTATOR-ROUTE-PLAN.json", route_plan)
    seat_manifest = dict(
        status="PRIVATE_SPECTATOR_MARKS_BOUND_TO_SCENE13",
        seats=seats, stations=stations, physicalSource=identity,
        sourceLayout=info(SOURCE / "LifeLayout.lua"), layoutParsing="Existing project Lua 5.1 on the staged layout",
        luaDataReader=info(Path(lua51.__file__)),
        sourceController=info(SOURCE / "NativeCqcTraining.lua"),
        sourceRouteSet=info(SOURCE / "nlab_routes.frt"),
        counterEnvelopeReference=info(FOOTPRINT),
        minimumSpectatorMarkSeparationMetres=min(
            math.hypot(left["x"] - right["x"], left["z"] - right["z"])
            for index, left in enumerate(seats) for right in seats[index + 1:]
        ),
        coordinateSpace="Authored nlab Command 1 local deck coordinates. Apply the existing layout/game transform.",
        facingConvention="+Z forward. Bearing = atan2(targetX-seatX,targetZ-seatZ). Lua yaw is radians. FRT facing is a uint16 turn derived from degrees.",
        timing=dict(walkEvent=591731182, standingEvent=561913624, standParam1=1,
                    waitLowWord=65535, secondsConversion="unverified", rawTimingPreserved=True),
        clearanceScope="Distances cover the spectator endpoint and returned fighter marks. The separate counter envelope is a one-axis conservative projection over 2857 sampled poses per actor. Spectator body extent, approach traffic, walls, optical line of sight and native navigation remain unverified.",
        nativeGameplay=False, installed=False,
    )
    write_json(ROOT / "SPECTATOR-SEATS.PRIVATE.json", seat_manifest)
    print("SOURCE_SEATS_AND_EIGHT_DIRECTIONS_REUSED_EXACTLY", flush=True)

    template = next(route for route in rows if route["hash"] == 4016872311)
    require(len(template["nodes"]) == 2 and not template["nodes"][0]["events"]
            and len(template["nodes"][1]["events"]) == 1, "Proven stock two-node standing template differs")
    walk0 = bytes.fromhex(template["nodes"][0]["edge"])
    walk1 = bytes.fromhex(template["nodes"][1]["edge"])
    stand = bytes.fromhex(template["nodes"][1]["events"][0])
    require(walk0 == walk1 == struct.pack("<11I", 591731182, *([0] * 10)) + b"\0" * 4,
            "Original walking event fields differ")
    require(struct.unpack_from("<2I", stand) == (561913624, 1)
            and struct.unpack_from("<I", stand, 8)[0] & 65535 == 65535
            and stand[12:] == b"\0" * 36, "Original stand timing or unused fields differ")

    added = []
    for ordinal, plan in enumerate(route_plan, start=len(rows)):
        packed_facing = (round(plan["yawDegrees"] / 360 * 65535) << 16) | 65535
        facing = bytearray(stand)
        struct.pack_into("<I", facing, 8, packed_facing)
        position = tuple(plan[axis] for axis in ("x", "y", "z"))
        bits = struct.unpack("<3I", struct.pack("<3f", *position))
        added.append({
            "ordinal": ordinal, "hash": plan["hash"], "eventCount": 3,
            "rawEvents": (walk0 + walk1 + facing).hex(),
            "nodes": [
                {"index": 0, "xyz": position, "bits": bits, "table": (1, 0), "edge": walk0.hex(), "events": []},
                {"index": 1, "xyz": position, "bits": bits, "table": (2, 1), "edge": walk1.hex(), "events": [facing.hex()]},
            ],
        })
    independently_built = pack_rows(rows + added)
    candidate = ROOT / "accepted-raw/nlab_routes.frt"
    require(len(independently_built) == 145548, "Eight route records must add exactly 1568 bytes")
    with candidate.open("xb") as output:
        output.write(independently_built)
    body = read(candidate)
    def verify_route_bytes(value):
        require(value == independently_built, "Original constructor and independent raw section writer disagree")
        require(checks.parse(value)["rows"][:732] == rows, "An existing route changed")
    verify_route_bytes(body)
    parsed = checks.parse(body)
    require(parsed["rows"][:732] == rows, "An existing ordinal, node, event or event order changed")
    require(pack_rows(parsed["rows"][:732]) == original, "Removing only eight spectator additions did not reconstruct source")
    for section, prefix in decoded["sections"].items():
        require(parsed["sections"][section].startswith(prefix), f"Existing {section} raw section changed")
    with (ROOT / "source-inverse-raw.frt").open("xb") as output:
        output.write(pack_rows(rows))
    require(read(ROOT / "source-inverse-raw.frt") == original, "Independent source inverse differs")
    compile_helper(ROOT / "Verify-Spectator-Routes.cs", TOOLS / "VerifySpectators.exe", "compile-reader")
    invoke([TOOLS / "VerifySpectators.exe", SOURCE / "nlab_routes.frt", candidate, ROOT / "FOX-LIB-READBACK.json"],
           "reader-only")
    fox = json.loads(read(ROOT / "FOX-LIB-READBACK.json", 8 * 1024 * 1024))
    checks.check_fox(original, fox["source"])
    checks.check_fox(body, fox["source"] + fox["added"])
    require(len(fox["source"]) == 732 and len(fox["added"]) == 8,
            "Independent reader must inspect all earlier and new records")

    for plan in route_plan:
        route = next(row for row in parsed["rows"] if row["hash"] == plan["hash"])
        require(len(route["nodes"]) == 2, "New route did not retain two nodes")
        for node in route["nodes"]:
            require(node["xyz"] == tuple(plan[axis] for axis in ("x", "y", "z")), "New route drifted from its source standing slot")
        event = bytes.fromhex(route["nodes"][1]["events"][0])
        word = struct.unpack_from("<I", event, 8)[0]
        decoded_degrees = (word >> 16) * 360 / 65535
        angular_error = abs((decoded_degrees - plan["yawDegrees"] + 180) % 360 - 180)
        require(word & 65535 == 65535 and angular_error <= 180 / 65535 + 1e-9,
                "Facing quantization or original raw wait duration changed")
        plan["decodedYawDegrees"] = decoded_degrees
        plan["angularErrorDegrees"] = angular_error

    damaged = bytearray(body)
    damaged[parsed["header"][5]] ^= 1
    try:
        verify_route_bytes(bytes(damaged))
    except ValueError:
        old_negative_rejected = True
    else:
        raise ValueError("Existing coordinate corruption was not rejected")
    corrupt_wait = bytearray(body)
    event_offset = parsed["header"][7] + len(bytes.fromhex("".join(row["rawEvents"] for row in rows)))
    corrupt_wait[event_offset + 2 * 48 + 8] ^= 1
    try:
        verify_route_bytes(bytes(corrupt_wait))
    except ValueError:
        wait_negative_rejected = True
    else:
        raise ValueError("Standing wait-field corruption was not rejected")

    invoke([TOOLS / "GzsTool.exe", SOURCE / "nlab_training.fpk"], "source-fpk-unpack", 60)
    source_inner = SOURCE / "nlab_training_fpk" / MEMBER
    require(read(source_inner) == original, "Physical GZS reopen differs from direct FPK member read")
    source_index = SOURCE / "nlab_training.fpk.xml"
    tree = ET.parse(source_index).getroot()
    entries = tree.findall(".//Entry")
    require(len(entries) == 1, "Source FPK XML must have exactly one member")
    output_folder = ROOT / "accepted-raw/candidate"
    control_folder = ROOT / "accepted-raw/control"
    for folder, payload in ((control_folder, original), (output_folder, body)):
        target = folder / "nlab_training_fpk" / MEMBER
        target.parent.mkdir(parents=True)
        target.write_bytes(payload)
        index = folder / "nlab_training.fpk.xml"
        shutil.copyfile(source_index, index)
        invoke([TOOLS / "GzsTool.exe", index], folder.name + "-pack", 60)
    require(read(control_folder / "nlab_training.fpk") == source_package, "Control FPK is not the exact source bytes")
    reopen = ROOT / "accepted-raw/reopen"
    reopen.mkdir()
    shutil.copyfile(output_folder / "nlab_training.fpk", reopen / "nlab_training.fpk")
    invoke([TOOLS / "GzsTool.exe", reopen / "nlab_training.fpk"], "candidate-fpk-reopen", 60)
    reopened_inner = reopen / "nlab_training_fpk" / MEMBER
    require(read(reopened_inner) == body, "Independent physical FPK reopen changed route bytes")
    require(read(reopen / "nlab_training.fpk.xml") == read(source_index),
            "FPK member path/order/reference index changed")
    actual_members = sorted(path.relative_to(reopen / "nlab_training_fpk").as_posix()
                            for path in (reopen / "nlab_training_fpk").rglob("*") if path.is_file())
    require(actual_members == [MEMBER.as_posix()], "An unrelated FPK member was introduced")
    require(digest(read(SOURCE / "nlab_training.fpk")) == SOURCE_FPK_HASH
            and read(SOURCE / "nlab_routes.frt") == original, "Private source changed")

    report = dict(
        status="PRIVATE_EIGHT_SPECTATOR_ROUTES_VERIFIED_NATIVE_OPEN",
        sourceQarIdentity=identity, sourceFPK=info(SOURCE / "nlab_training.fpk"),
        sourceFRT=info(SOURCE / "nlab_routes.frt"), seats=info(ROOT / "SPECTATOR-SEATS.PRIVATE.json"),
        sourceRoutes=732, candidateRoutes=740, sourceNodes=1479, candidateNodes=1495,
        addedRoutes=8, existingOrdinalsAndFloatBitsExact=True, existingEventsAndRawTimingExact=True,
        oldRawSectionPrefixesExact=True, bothEarlierFighterWalkGroupsPreserved=True,
        independentRawSerializerSourceInverseExact=True, independentRemovalReconstructsSource=True,
        all740RoutesIndependentlyReopened=True, allEightNewRecordsIndependentlyVerified=True,
        originalConstructorAppend="Two bounded attempts timed out with equal 12288-byte outputs",
        completeDerivedTypedParametersEqual=True,
        sourceFPKControlExact=True, physicalFPKReopened=True, FPKMembers=actual_members,
        candidateFRT=info(candidate), candidateFPK=info(output_folder / "nlab_training.fpk"),
        reopenedFRT=info(reopened_inner), fullArchiveWritten=False,
        previousCoordinateCorruptionRejected=old_negative_rejected, changedWaitWordRejected=wait_negative_rejected,
        sourceArchiveFullHashRecomputed=False, nativeGameplay=False, installed=False, routes=route_plan,
    )
    write_json(ROOT / "SPECTATOR-ROUTES-VERIFIED.PRIVATE.json", report)
    authored = [ROOT / name for name in (
        "Inspect-Spectator-Source.cs", "Inspect-Spectator-Source-R2.cs", "Append-Spectator-Routes.cs",
        "Verify-Spectator-Routes.cs", "Build-Spectators.py", "Build-Spectators-R2.py", "Build-Spectators-R3.py", "Build-Spectators-R4.py", "Build-Spectators-R5.py", "LifeRoutes.reference.cs", "Route-Reader.reference.py",
    )]
    manifest = dict(
        artifacts=[info(path) for path in authored],
        tools=[info(TOOLS / name) for name in
               ("GzsTool.exe", "GzsTool.Core.dll", "FoxLib.dll", "FSharp.Core.dll", "CityHash.dll", "Zlib.Portable.dll")],
        luaDataReader=info(Path(lua51.__file__)),
        inputs=[info(SOURCE / name) for name in
                ("SCENE13-VERIFIED.json", "SCENE13-ARCHIVE-BUILD.json", "LifeLayout.lua", "NativeCqcTraining.lua",
                 "SOURCE-QAR-IDENTITY.json", "SOURCE-MARKS.json", "ROUTE-NAMES.json")],
        output=info(ROOT / "SPECTATOR-ROUTES-VERIFIED.PRIVATE.json"),
        failedWriters=info(ROOT / "BOUNDED-WRITER-FAILURES.PRIVATE.json"),
        reproducibility="Use a fresh case, copy the pinned dependencies and source .13 staged inputs, run the R2 source reader, then Build-Spectators-R5.py with the existing pinned project Lua module. Output files are create-new.",
        references=[
            "https://github.com/WannabeCoderLuc/foxre-wiki/blob/f14a8a1575671e483d66a613b9a8d2c2c42d3d72/docs/formats/frt.md",
            "https://github.com/youarebritish/FoxLib/blob/fc2cef2a00116e488dc96d692fbbf58b8b7d21f7/FoxLib/RouteSet/TppRouteSet.fs",
        ],
    )
    write_json(ROOT / "SOURCE-AND-BUILD-MANIFEST.PRIVATE.json", manifest)
    (ROOT / "MODLOG.md").write_text(
        "# Command 1 spectator route build\n\n"
        "Eight private routes use four exact enabled Nlab formation slots. Two facing choices share each endpoint.\n\n"
        "The scene.13 physical QAR member was selected by its named hash and ordinal and matched the accepted route-bank SHA-256. "
        "The first naming pass reached its chosen two-million-suffix bound. The retained source bodies were unchanged. "
        "The second source reader retained the QAR identity and completed the finite naming search. "
        "The first Python driver lacked the project Lua dependency path. The literal-only reader then rejected the existing work-post postamble. "
        "The accepted driver uses the already installed project Lua 5.1 library and retains both failed preflight files. "
        "The wrapped append constructor timed out at its 120-second bound. Its output and logs are retained. "
        "The exact qualified LifeRoutes writer also reached its 120-second bound, with the same 12,288-byte partial output and empty diagnostics. "
        "Both failed executions and their files remain private. The accepted append uses the independently reconstructed raw sections.\n\n"
        "The accepted section writer reproduced the complete source byte for byte before appending. "
        "Removing only the spectator routes reconstructed scene.13. "
        "A separate FoxLib reader checked all 740 records, including existing ordinals, coordinates, event fields and derived parameter types, and all eight new facing records. "
        "GZS repacked the unmodified source byte for byte and reopened the candidate one-member FPK.\n\n"
        "Facing follows +Z-forward atan2(dx,dz). The route stores an unsigned turn derived from degrees. "
        "The original low-word wait value remains 65535. Its conversion to seconds remains unverified.\n\n"
        "The existing main-deck standing endpoints establish source placement. Root-mark distances and the saved counter projection bounds describe limited clearances. "
        "The spectator body envelope, movement traffic, physical deck support, optical line of sight, native approach and actual facing still require gameplay acceptance.\n",
        encoding="utf-8",
    )
    print(json.dumps({key: value for key, value in report.items() if key != "routes"}, indent=2), flush=True)


if __name__ == "__main__":
    build()

