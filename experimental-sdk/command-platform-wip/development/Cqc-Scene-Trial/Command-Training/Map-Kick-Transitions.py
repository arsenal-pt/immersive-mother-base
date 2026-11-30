"""Locate the role-specific kick handoffs to compare with actual Command-platform footage."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_evidence(path, expected):
    if digest(path) != expected:
        raise ValueError("Source differs at " + str(path))
    return json.loads(path.read_bytes())


def lua_vector(fields):
    components = dict(pair.split("=") for pair in fields.split(","))
    return [float(components[axis]) for axis in "xyz"]


def inspect(package, phases, routes, output):
    manifest = read_evidence(package / "installer/package-manifest.json",
                             "33fc65c3d5bb6b10f1ec6ae5afec7d28bd4777555f273a8c5b24afa066b7be31")
    phase_proof = read_evidence(phases, "21c0afee8f774e4530dde061c7fb259358cdeabcb81cef7b5e902dd1571cdd49")
    route_map = read_evidence(routes, "bd7d0518e0c9f3a5053b3d9b042bc636012240f994c18cf4cbdf1a330f6bbc4f")
    lua_entry, = [item for item in manifest["files"] if item["target"] == "mod/nlab/NativeCqcTraining.lua"]
    source = package / lua_entry["source"]
    if digest(source) != lua_entry["sha256"] or digest(Path(route_map["decodedRouteFile"])) != route_map["decodedRouteSha256"]:
        raise ValueError("Staged Lua or decoded route points differ")
    code = source.read_text(encoding="utf-8-sig")
    for expression in ('actionStart and a.expectedNeutralAnchor', 'startPos=not counterChild and paired and Vector3(startPoint.x,startPoint.y,startPoint.z)or nil',
                       'startRot=not counterChild and paired and a.pair.heading or nil', 'interpFrame=0,startFrame=0'):
        if expression not in code:
            raise ValueError("The native motion request changed")
    pattern = (r'\{name="([^"]+)",frames=(\d+),initiator=\{path=kickPrefix\.\."([^"]+)",entry=\{([^}]*)\},finish=\{([^}]*)\}\},'
               r'receiver=\{path=kickPrefix\.\."([^"]+)",entry=\{([^}]*)\},finish=\{([^}]*)\}\}')
    rows = re.findall(pattern, code)
    if [row[0] for row in rows] != ["strike", "watch", "rise", "return"]:
        raise ValueError("Expected the four ordered actions from the normal kick command")
    marks = route_map["drills"]["kick_cycle"]
    if len(marks) != 2:
        raise ValueError("Two ordinary Command stations required")
    coordinates = phase_proof["sectionRootVectors"]
    records = []
    elapsed = 0
    previous = {}
    for index, (name, intervals, ia, ie, io, ra, re_, ro) in enumerate(rows):
        phase = phase_proof["phases"][index]
        if phase["first"] != elapsed or phase["frames"] != int(intervals) or phase_proof["timing"]["selectedRate"] != 30:
            raise ValueError("The controller and the reviewed cut times differ")
        for role, filename, entry_literal, exit_literal in (("kick", ia, ie, io), ("fall", ra, re_, ro)):
            sample = coordinates[role]["sections"][index]
            entry = lua_vector(entry_literal)
            finish = lua_vector(exit_literal)
            if (filename != f"{role}_{name}.gani" or math.dist(entry, sample["localizedStartRoot"]) > 1e-10
                    or math.dist(finish, sample["localizedEndRoot"]) > 1e-10):
                raise ValueError("The controller and decoded motion disagree at " + filename)
            if index and math.dist(entry, previous[role]) > 1e-10:
                raise ValueError("The two packed role-root positions differ at " + filename)
            previous[role] = finish
            opening = phase_proof["phases"][0]["motionRootQuaternions"][role]["start"]
            entered = phase["motionRootQuaternions"][role]["start"]
            cosine = sum(a*b for a,b in zip(opening, entered)) / (math.hypot(*opening)*math.hypot(*entered))
            turn = math.degrees(2 * math.acos(min(1.0, abs(cosine))))
            records.append(dict(role=role, action=name, filename=filename, fromFirstActionIntervals=elapsed,
                                secondsAtAuthored30Hz=elapsed / 30, sectionStartRelativeToWalkedMark=entry,
                                sectionEndRelativeToWalkedMark=finish,
                                distanceIfSkeletonSnappedToMarkMetres=math.hypot(entry[0], entry[2]),
                                angleIfSkeletonReturnedToOpeningDegrees=turn))
        elapsed += int(intervals)
    if elapsed != 966 or any(math.dist(vector, (0, 0, 0)) > 1e-10 for vector in previous.values()):
        raise ValueError("The full round or role exchange differs")
    station_rows = []
    for index, pair in enumerate(marks, 1):
        lead = pair["initiator"]["nodes"][0]
        partner = pair["receiver"]["nodes"][0]
        station_rows.append(dict(slot=index, initiatorRoute=pair["initiator"]["name"], receiverRoute=pair["receiver"]["name"],
                                 horizontalSpacingMetres=math.hypot(partner[0]-lead[0],partner[2]-lead[2])))
    offset = [b-a for a,b in zip(coordinates["kick"]["horizontalOffset"], coordinates["fall"]["horizontalOffset"])]
    packet = dict(version=manifest["version"], scriptSha256=lua_entry["sha256"], phasesSha256=digest(phases),
                  receiverMinusInitiatorAtOpening=offset,
                  routesSha256=digest(routes), intervalsPerRound=elapsed, stations=station_rows, cuts=records,
                  sourceRoleRootSeamsMatch=True, sourceRoundReturnsToWalkedMarks=True, nativeGameplay=False,
                  captureInstruction="Compare the same person's last visible pose before the real action-end callback with the first pose after it. Navigation reports can continue to show the walked mark throughout the action. Use the video to establish visible movement.",
                  measuredQuantity="Horizontal distance from the section's decoded role-root entry to that person's walked mark. It predicts the size of a snap only if the displayed skeleton is reset to that mark.")
    with output.open("x", encoding="utf-8") as handle:
        json.dump(packet, handle, indent=2)
        handle.write("\n")
    for row in records:
        if row["role"] == "fall" and row["action"] != "strike":
            print(row["action"], round(row["secondsAtAuthored30Hz"], 3), "s", round(row["distanceIfSkeletonSnappedToMarkMetres"], 4), "m")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("package", "phases", "routes", "output"):
        parser.add_argument(name, type=Path)
    inspect(**vars(parser.parse_args()))
