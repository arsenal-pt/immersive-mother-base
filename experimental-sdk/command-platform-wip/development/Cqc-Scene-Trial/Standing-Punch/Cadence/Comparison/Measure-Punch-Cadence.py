"""Compare real Lua requests/accepted callbacks in the closed simulated shift packets.

No game, transforms, assets, or clock rates are measured by this program.
"""
from pathlib import Path
import hashlib
import json

Q = Path(__file__).resolve().parent
SHA = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()


def read_packet(name):
    p = Q / name
    return p, json.loads(p.read_text(encoding="utf-8"))


def bounds(values):
    return {"count": len(values), "min": min(values), "max": max(values)}


def measure(name):
    p, data = read_packet(name)
    terminal_record = next(t for t in data["terminals"]
                           if isinstance(t["terminal"].get("rehearsal"), dict)
                           and t["terminal"]["rehearsal"].get("technique") == "punch_counter")
    t = terminal_record["terminal"]
    assert t["state"] == "FINISHED" and t["cleanupComplete"]
    assert t["completedRounds"] == 4 and t["completedCycles"] == 2
    starts = t["rehearsal"]["continuousStarts"]
    ends = {row["commandId"]: row for row in t["rehearsal"]["ends"]}
    ledger = {row["command"]: row for row in data["callbackLedger"]}
    by_round_actor = {(row["round"], row["id"]): row for row in starts}
    assert len(starts) == len(ends) == 16
    rows = []
    for start in sorted(starts, key=lambda row: (row["round"], row["slot"], row["id"])):
        full = ledger[start["commandId"]]
        end = ends[start["commandId"]]
        hold = ledger[start["holdCommandId"]]
        assert end["id"] == start["id"] == full["id"] == hold["id"]
        assert full["path"] == start["path"] == end["path"]
        assert hold["path"] == start["holdPath"]
        assert end["receivedAt"] == full["firstDeliveredAt"]
        assert start["sentAt"] == full["issuedAt"]
        assert hold["firstDeliveredAt"] <= start["sentAt"]
        nominal = start["sentAt"] + full["frames"] / 30
        row = {"actor": start["id"], "slot": start["slot"], "round": start["round"],
               "fullCommandId": start["commandId"], "holdCommandId": start["holdCommandId"],
               "holdRequestAt": hold["issuedAt"], "holdCallbackAt": hold["firstDeliveredAt"],
               "fullRequestAt": start["sentAt"], "fullNominalEndAt": nominal,
               "fullMatchingCallbackAt": end["receivedAt"],
               "holdCallbackToFullRequest": start["sentAt"] - hold["firstDeliveredAt"],
               "nominalToMatchingCallback": end["receivedAt"] - nominal}
        if start["round"] < 4:
            following = by_round_actor[start["round"] + 1, start["id"]]
            next_hold = ledger[following["holdCommandId"]]
            required = [ends[s["commandId"]]["receivedAt"] for s in starts
                        if s["round"] == start["round"]]
            assert len(required) == 4 and next_hold["issuedAt"] >= max(required)
            row.update(nextHoldRequestAt=next_hold["issuedAt"],
                       allFourRequiredCallbacksAt=max(required),
                       fullCallbackToNextHold=next_hold["issuedAt"] - end["receivedAt"],
                       lastRequiredCallbackToNextHold=next_hold["issuedAt"] - max(required),
                       fullNominalEndToNextHold=next_hold["issuedAt"] - nominal)
        rows.append(row)
    classes = [{"scene": c["scene"], "start": c["at"], "end": c["endedAt"],
                "duration": c["endedAt"] - c["at"]} for c in data["classes"]]
    spacings = [classes[i]["start"] - classes[i-1]["end"] for i in range(1, 4)]
    assert all(abs(value - 1200) < 1e-7 for value in spacings)
    final_ends = [e["receivedAt"] for e in ends.values() if e["round"] == 4]
    return {"input": p.name, "sha256": SHA(p), "rows": rows, "classes": classes,
            "fullCallbackToNextHold": bounds([r["fullCallbackToNextHold"] for r in rows
                                              if "fullCallbackToNextHold" in r]),
            "holdCallbackToFullRequest": bounds([r["holdCallbackToFullRequest"] for r in rows]),
            "lastRequiredEndToCleanup": terminal_record["at"] - max(final_ends),
            "classSpacingSeconds": spacings, "prepareActivityCalls": len(data["prepareActivityCalls"]),
            "nominalTimingAssumption": "fixture only: 30 intervals/s; 50 ms delivery steps; 250 ms ordinary update",
            "acceptedFullCallbackTimestampsMatchFirstActualDelivery": True}


def main():
    baseline = measure("baseline-focus-r2.PRIVATE-normal.PRIVATE.json")
    candidate = measure("candidate-r3-focus-r2.PRIVATE-normal.PRIVATE.json")
    for old, new in zip(baseline["classes"], candidate["classes"]):
        assert old["scene"] == new["scene"]
        if old["scene"] != "punch_counter":
            assert abs(old["duration"] - new["duration"]) < 1e-7
    old_mod = Q / "baseline/core/GameDir/mod"
    new_mod = Q / "candidate-r3/core/GameDir/mod"
    old_files = {str(p.relative_to(old_mod)): SHA(p) for p in old_mod.rglob("*.lua")}
    new_files = {str(p.relative_to(new_mod)): SHA(p) for p in new_mod.rglob("*.lua")}
    assert len(old_files) == len(new_files) == 21 and old_files.keys() == new_files.keys()
    changes = [p for p in old_files if old_files[p] != new_files[p]]
    assert changes == [str(Path("nlab/NativeCqcTraining.lua"))]
    assert new_files[changes[0]] == "8e6c775c7a4378c2ba42fbd4b003020743724422b085c24efd8c5c1aa3ca4d8b"
    tests = {}
    for variant in ["baseline", "candidate-r3"]:
        tests[variant] = {}
        for suffix in ["focus-r2", "focus-r4"]:
            path, report = read_packet(variant + "-" + suffix + ".PRIVATE.json")
            assert not report["errors"]
            for case, row in report["cases"].items():
                assert case not in tests[variant]
                raw_path, raw = read_packet(path.stem + "-" + case + ".PRIVATE.json")
                delivered = {r["command"]: r for r in raw["callbackLedger"]}
                accepted = 0
                for saved in raw["terminals"]:
                    rehearsal = saved["terminal"].get("rehearsal")
                    if not isinstance(rehearsal, dict) or rehearsal.get("technique") != "punch_counter":
                        continue
                    for end in rehearsal["ends"] or []:
                        assert end["receivedAt"] == delivered[end["commandId"]]["firstDeliveredAt"]
                        accepted += 1
                tests[variant][case] = {"input": path.name, "sha256": SHA(path),
                                       "fixture": report["fixture"], "classes": row["classes"],
                                       "fullCommands": row["fullCommands"],
                                       "raw": raw_path.name, "rawSHA256": SHA(raw_path),
                                       "acceptedPunchEndTimestampsIndependentlyMatched": accepted,
                                       "foreignWrites": row.get("foreignWrites", [])}
        assert len(tests[variant]) == 10
    before = next(c["duration"] for c in baseline["classes"] if c["scene"] == "punch_counter")
    after = next(c["duration"] for c in candidate["classes"] if c["scene"] == "punch_counter")
    out = {"status": "PASS_OFFLINE_ONLY", "native": False,
           "baseline": baseline, "candidate": candidate,
           "punchClassSecondsSaved": before - after,
           "otherClassRelativeDurationsUnchanged": True,
           "physicalSource": {"changed": changes, "baseline": old_files, "candidate": new_files},
           "tests": tests,
           "limits": ["Real Lua controller, session, normal provider and core; engine transforms, routes, callbacks and clock are simulated.",
                      "One original four-actor punch session remains a four-actor barrier; no new per-pair scheduling.",
                      "No native timing, blend, foot-contact, root-motion, displacement, or visual continuity proof.",
                      "Assets, marks, deadlines, ordinary update cadence, other drills and 1200-second class spacing unchanged.",
                      "Initial three focused cases precede the trace-only fixture correction; hashes distinguish both fixture revisions."]}
    target = Q / "PUNCH-CADENCE-COMPARISON.PRIVATE.json"
    target.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps({"output": str(target), "sha256": SHA(target),
                      "savedSeconds": before-after,
                      "baselineFullAckToHold": baseline["fullCallbackToNextHold"],
                      "candidateFullAckToHold": candidate["fullCallbackToNextHold"],
                      "baselineHoldAckToFull": baseline["holdCallbackToFullRequest"],
                      "candidateHoldAckToFull": candidate["holdCallbackToFullRequest"],
                      "baselineFinalAckToCleanup": baseline["lastRequiredEndToCleanup"],
                      "candidateFinalAckToCleanup": candidate["lastRequiredEndToCleanup"]}, indent=2))


if __name__ == "__main__":
    main()
