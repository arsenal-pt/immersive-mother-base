"""Compare production CQC session timing with and without forward role handoffs."""
from pathlib import Path
import argparse
import hashlib
import json
import sys

def path_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def plain(result):
    return {"state": result["state"], "reason": result["reason"],
            "rounds": result["fullRounds"], "cycles": result["cycles"],
            "releases": result["releases"], "playRounds": result["playRounds"],
            "joins": [{"secondsAfterBothEnd": r["gap"], "secondsAfterSettled": r["afterSettle"]}
                      for _, r in sorted(result["joins"].items())]}

def verify(parent, candidate, fixture, libraries):
    if libraries:
        sys.path.insert(0, str(libraries))
    from lupa.lua51 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    if lua.eval("_VERSION") != "Lua 5.1":
        raise ValueError("Expected the supported game Lua version")
    exercise = lua.execute(fixture.read_text(encoding="utf-8-sig"))
    before = lua.execute(parent.read_text(encoding="utf-8-sig"))
    after = lua.execute(candidate.read_text(encoding="utf-8-sig"))
    report = {"priorSession": path_hash(parent), "candidateSession": path_hash(candidate),
              "portFixture": path_hash(fixture), "nativeGameplay": False, "stations": {}}
    for station in (1, 2):
        records = {}
        for case in ("normal", "walking", "replacement", "missing"):
            original = plain(exercise(before, False, case, station))
            ordinary = plain(exercise(after, False, case, station))
            if original != ordinary:
                raise AssertionError(f"Existing caller changed: station {station}, {case}")
            chained = plain(exercise(after, True, case, station))
            if original["releases"] != 2 or chained["releases"] != 2:
                raise AssertionError("Duty leases were not released")
            if case in ("normal", "walking"):
                if (chained["state"], chained["rounds"], chained["cycles"]) != ("FINISHED", 4, 2):
                    raise AssertionError(f"Four rounds required for station {station}, {case}")
                legacy_gaps = [s["secondsAfterBothEnd"] for s in original["joins"]]
                if not all(g >= 1 for g in legacy_gaps):
                    raise AssertionError("Reference test omitted the original between-round rest")
                for index, handoff in enumerate(chained["joins"]):
                    if case == "walking" and index == 0:
                        if handoff["secondsAfterBothEnd"] < .55 or handoff["secondsAfterSettled"] < 0:
                            raise AssertionError("Started before the displaced actor settled")
                    elif abs(handoff["secondsAfterBothEnd"]) > 1 / 60:
                        raise AssertionError("Unnecessary wait after both genuine motion ends")
            else:
                if chained["state"] != "INTERRUPTED" or chained["playRounds"] != 1:
                    raise AssertionError(f"Invalid continuation for {case}")
                if case == "missing" and chained["rounds"] != 0:
                    raise AssertionError("Missing end credited as a round")
            records[case] = {"unchangedOrdinarySession": ordinary, "forwardRoleChain": chained}
        report["stations"][str(station)] = records
    return report

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prior", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("fixture", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--libraries", type=Path)
    args = parser.parse_args()
    result = verify(args.prior, args.candidate, args.fixture, args.libraries)
    raw = (json.dumps(result, indent=2, allow_nan=False) + "\n").encode()
    if args.out.exists():
        if args.out.read_bytes() != raw:
            raise SystemExit("A different session check exists at the output path")
    else:
        with args.out.open("xb") as stream:
            stream.write(raw)
    for station, records in result["stations"].items():
        print("Station", station)
        for case, record in records.items():
            row = record["forwardRoleChain"]
            print(case, row["state"], row["reason"], row["rounds"], "rounds", row["cycles"], "cycles",
                  [round(s["secondsAfterBothEnd"], 4) for s in row["joins"]])
