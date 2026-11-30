"""Pair-clock evidence from actual Lua requests and simulated matching deliveries."""
from pathlib import Path
import argparse
import hashlib
import json

sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()


def normal_commands(aggregate):
    path = Path(aggregate).with_name(Path(aggregate).stem + "-normal.PRIVATE.json")
    raw = json.loads(path.read_text())
    rows = {}
    fields = ["path", "hold", "frames", "slot", "startPos", "startRot", "startFrame", "interpFrame"]
    for scene in ["punch_counter", "kick_cycle"]:
        for actor in range(1, 5):
            commands = [r for r in raw["callbackLedger"] if r["scene"] == scene and r["id"] == actor]
            commands.sort(key=lambda r: r["issuedAt"])
            rows[scene + ":" + str(actor)] = [{k: r.get(k) for k in fields} for r in commands]
    return path, rows


def compare_normal(baseline, candidate):
    old_path, old = normal_commands(baseline)
    new_path, new = normal_commands(candidate)
    assert old == new, {key: {"baseline": old[key], "candidate": new[key]}
                        for key in old if old[key] != new[key]}
    return {"baseline": str(old_path), "baselineSHA256": sha(old_path),
            "candidate": str(new_path), "candidateSHA256": sha(new_path),
            "allActorOrderedSpatialRequestsExact": True,
            "commands": sum(len(value) for value in old.values()),
            "fields": ["path", "hold", "frames", "physical station", "startPos", "startRot", "startFrame", "interpFrame"],
            "scope": "Actual request fields, per physical actor. IDs and wall times intentionally differ; no inferred yaw or native skeleton placement."}


def measure(aggregate, expected):
    aggregate = Path(aggregate)
    packet = json.loads(aggregate.read_text())
    assert not packet["errors"]
    result = {}
    for case in packet["cases"]:
        if "_slow_" not in case:
            continue
        path = aggregate.with_name(aggregate.stem + "-" + case + ".PRIVATE.json")
        raw = json.loads(path.read_text())
        selected = raw["delayRecord"]
        scene, slow_slot = selected["scene"], selected["slot"]
        ledger = [r for r in raw["callbackLedger"] if r["scene"] == scene and not r["hold"]]
        by_station = {}
        for slot in [1, 2]:
            first = [r for r in ledger if r["slot"] == slot and r["ordinal"] == 1]
            following = [r for r in ledger if r["slot"] == slot and r["ordinal"] == 2]
            assert len(first) == len(following) == 2
            for r in first:
                assert r["firstDeliveredAt"] < r["deadline"]
            by_station[slot] = {"actors": [r["id"] for r in first],
                                "firstRequests": first, "nextRequests": following,
                                "bothFirstCallbacksAt": max(r["firstDeliveredAt"] for r in first),
                                "nextActionAt": min(r["issuedAt"] for r in following)}
            timeline = []
            for ordinal in sorted({r["ordinal"] for r in ledger if r["slot"] == slot}):
                action = [r for r in ledger if r["slot"] == slot and r["ordinal"] == ordinal]
                assert len(action) == 2
                timeline.append({"ordinal": ordinal, "phase": action[0]["phase"],
                                 "requestsAndCallbacks": action,
                                 "bothCallbacksAt": max(r["firstDeliveredAt"] for r in action)})
            by_station[slot]["allActionClocks"] = timeline
            by_station[slot]["lastMatchingCallbackAt"] = timeline[-1]["bothCallbacksAt"]
        slow, fast = by_station[slow_slot], by_station[3-slow_slot]
        blocked = fast["nextActionAt"] >= slow["bothFirstCallbacksAt"]
        if expected == "shared":
            assert blocked, (case, "baseline unexpectedly independent")
            assert abs(fast["nextActionAt"] - slow["nextActionAt"]) < 1e-7
        elif expected == "independent":
            assert not blocked, (case, "fast pair waited for other station")
        expected_per_actor = 4 if scene == "punch_counter" else 16
        for actor in range(1, 5):
            rows = [r for r in ledger if r["id"] == actor]
            assert len(rows) == expected_per_actor
            assert all(r.get("firstDeliveredAt") is not None for r in rows)
        result[case] = {"raw": str(path), "sha256": sha(path), "scene": scene,
                        "slowSlot": slow_slot, "delaySeconds": selected["extraDelay"],
                        "stationClocks": by_station,
                        "fastWaitedForSlowCallback": blocked,
                        "fastNextMinusSlowCallback": fast["nextActionAt"] - slow["bothFirstCallbacksAt"],
                        "eachStationFourRoundsTwoCycles": True,
                        "classes": raw["classes"]}
    assert len(result) == 4
    return {"status": "PASS_OFFLINE_ONLY", "expected": expected,
            "aggregate": str(aggregate), "aggregateSHA256": sha(aggregate),
            "cases": result, "native": False,
            "scope": "Real Lua normal scheduled controller/provider/Core. Simulated engine, route arrivals, 30 fps clip timing and callback delivery; no native visuals/contact proof."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("aggregate", type=Path)
    parser.add_argument("--expect", choices=["shared", "independent"], required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--compare-baseline", type=Path)
    args = parser.parse_args()
    report = measure(args.aggregate, args.expect)
    if args.compare_baseline:
        report["normalSpatialComparison"] = compare_normal(args.compare_baseline, args.aggregate)
    args.out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"output": str(args.out), "sha256": sha(args.out),
                      "cases": {k: {"slowSlot": v["slowSlot"],
                                     "fastNextMinusSlowCallback": v["fastNextMinusSlowCallback"],
                                     "stationTimes": {s: {"first": c["firstRequests"][0]["issuedAt"],
                                                           "bothCallbacks": c["bothFirstCallbacksAt"],
                                                           "next": c["nextActionAt"]}
                                                      for s, c in v["stationClocks"].items()}}
                                for k, v in report["cases"].items()}}, indent=2))
