"""Exercise NpcLife's public update and mission save with exact numeric staff identities under Lua 5.1."""
import argparse
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import sys


def digest(data):
    return hashlib.sha256(data).hexdigest()


def capture_roster(status, output):
    before = status.stat()
    data = status.read_bytes()
    after = status.stat()
    if (before.st_size, before.st_mtime_ns) != (len(data), after.st_mtime_ns) or len(data) > 2 * 1024**2:
        raise ValueError("The status file changed during the read")
    world = json.loads(data, parse_float=Decimal)
    rows = []
    for actor in world["actors"]:
        name = actor.get("name", "")
        match = re.fullmatch(r"mb_staff_([0-9]+)", name)
        if match and actor.get("real") is True and actor.get("nativeStaffId") is not None:
            literal = match.group(1)
            if not 0 < int(literal) <= 2**53 - 1:
                raise ValueError("Unexpected native staff identifier range")
            rows.append({"nameId": literal, "reportedId": str(actor["nativeStaffId"])})
    if not rows or len({row["nameId"] for row in rows}) != len(rows):
        raise ValueError("Expected distinct ordinary staff identities")
    value = {"sourceSha256": digest(data), "mtimeNs": before.st_mtime_ns, "sourceBytes": len(data),
             "observedTick": str(world["realTime"]), "rows": rows,
             "different": sum(Decimal(row["reportedId"]) != int(row["nameId"]) for row in rows)}
    if output.exists():
        if json.loads(output.read_bytes()) != value:
            raise ValueError("A different native sample already occupies this path")
    else:
        with output.open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(value, indent=2) + "\n")
    return value


def parse_status(raw):
    duplicates = []
    def pairs(items):
        value = {}
        for key, member in items:
            if key in value:
                duplicates.append(key)
            value[key] = member
        return value
    return json.loads(raw, parse_float=Decimal, object_pairs_hook=pairs), duplicates


def check(source, project, sample=None, terminal=None, reviewer=None, profile=None):
    sys.path.insert(0, str(project.parent / "python-libs"))
    from lupa.lua51 import LuaRuntime
    vm = LuaRuntime(unpack_returned_tuples=True)
    adapter = Path(__file__).with_name("Exercise-Staff-Identity.lua")
    exercise = vm.execute(adapter.read_bytes())
    observed = json.loads(sample.read_bytes())["rows"] if sample else []
    boundary = ["0", "1", "-1", "99999999999999", "100000000000000", "100000000000001",
                "-100000000000001", "9007199254740990", "9007199254740991"]
    inputs = list(dict.fromkeys([row["nameId"] for row in observed] + boundary))
    body = source.read_bytes()
    training = None
    if terminal:
        if not (reviewer and profile and len(observed) >= 4):
            raise ValueError("A cycle check needs its profile, reviewer and four observed identities")
        original = json.loads(terminal.read_bytes())["terminal"]
        identities = {}
        for station in original["pairSessions"]:
            for route in station["last"]["forwardGun"]["routes"].values():
                identities[route["identity"]] = int(observed[len(identities)]["nameId"])
        def with_staff(node):
            if isinstance(node, list):
                return [with_staff(item) for item in node]
            if not isinstance(node, dict):
                return node
            result = {key: with_staff(value) for key, value in node.items()}
            identity = node.get("identity")
            if identity in identities:
                result["identity"] = "mb_staff_" + str(identities[identity])
                if "staff" in node:
                    result["staff"] = identities[identity]
            return result
        training = vm.table_from({"last": with_staff(original)}, recursive=True)
    raw, saved, ranks = exercise(body, vm.table_from(inputs), training)
    world, duplicates = parse_status(raw)
    status_matches = sum(row["nativeStaffId"] == int(expected) for row, expected in zip(world["actors"], inputs, strict=True))
    key_matches = sum(world["byStaffId"].get(expected) == "mb_staff_" + expected for expected in inputs)
    save_matches = sum(bool(saved[i]) for i in range(1, len(inputs)+1))
    rank_matches = sum(bool(ranks[i]) for i in range(1, len(inputs)+1))
    if world["ordinary"] != {"active": True, "count": 3, "position": Decimal("-14.25"), "label": 'a\nb"c'}:
        raise ValueError("Unrelated JSON fields changed")
    result = {"source": digest(body), "fixture": digest(adapter.read_bytes()), "staffFromSnapshot": len(observed),
              "inputs": len(inputs), "jsonValuesExact": status_matches, "jsonKeysExact": key_matches,
              "luaLifeRoundTrips": save_matches, "luaRankRoundTrips": rank_matches, "duplicateJsonKeys": len(duplicates),
              "statusBytes": len(raw.encode("utf-8")), "nativeGameplay": False}
    if terminal:
        import runpy
        released = world["cqcTraining"]["last"]
        seen = {}
        exact = 0
        for station in released["pairSessions"]:
            event = station["last"]["forwardGun"]
            for row in list(event["routes"].values()) + event["starts"] + event["ends"]:
                if row["staff"] == int(row["identity"].removeprefix("mb_staff_")):
                    exact += 1
            for row in event["routes"].values():
                seen[row["id"]] = row["identity"]
        review = runpy.run_path(str(reviewer))["bind"](profile, project)
        # Game positions are doubles. Decimal is only needed above to measure numeric identity loss.
        runtime_last = json.loads(raw)["cqcTraining"]["last"]
        result["counter"] = review(runtime_last, released["epoch"], seen)
        result["exactCounterStaffFields"] = exact
    result["passed"] = (all(number == len(inputs) for number in [status_matches,key_matches,save_matches,rank_matches])
                        and not duplicates and (not terminal or result["exactCounterStaffFields"] == 164))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    capture = commands.add_parser("capture")
    capture.add_argument("status", type=Path)
    capture.add_argument("output", type=Path)
    run = commands.add_parser("check")
    run.add_argument("source", type=Path)
    run.add_argument("project", type=Path)
    for key in ("sample", "terminal", "reviewer", "profile", "output"):
        run.add_argument("--" + key, type=Path)
    args = parser.parse_args()
    if args.command == "capture":
        result = capture_roster(args.status, args.output)
        print(len(result["rows"]), "distinct staff,", result["different"], "rounded numbers in saved status")
    else:
        result = check(args.source, args.project, args.sample, args.terminal, args.reviewer, args.profile)
        if args.output:
            with args.output.open("x", encoding="utf-8") as stream:
                stream.write(json.dumps(result, indent=2) + "\n")
        print(json.dumps(result))
        raise SystemExit(0 if result["passed"] else 1)
