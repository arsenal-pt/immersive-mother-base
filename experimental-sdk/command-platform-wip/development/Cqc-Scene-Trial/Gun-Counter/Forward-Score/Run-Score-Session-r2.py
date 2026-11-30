"""Run the real Lua5.1 session against a modeled ordinary engine boundary. No native API."""
from pathlib import Path
import argparse
import hashlib
import json
import sys

CASE = Path(__file__).resolve().parent
sys.path.insert(0, "G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/python-libs")
from lupa.lua51 import LuaRuntime


def plain(value):
    if hasattr(value, "items"):
        data = {key: plain(item) for key, item in value.items()}
        if data and set(data) == set(range(1, len(data) + 1)):
            return [data[index] for index in range(1, len(data) + 1)]
        return data
    return value


def sha(data):
    return hashlib.sha256(data).hexdigest()


def run(candidate, baseline, output):
    output.mkdir(exist_ok=False)
    source = candidate.read_bytes()
    original = baseline.read_bytes()
    assert sha(original) == "0668b8991e4ea4b75579d9b8b38329f78c4e7adf7f5e71e5e9eb02b99538e232"
    fixture = (CASE / "Test-Score-Session-r4.lua").read_bytes()
    cases = {
        "normal": {}, "60hz": {"cadence": 1/60}, "100ms": {"cadence": .1}, "500ms": {"cadence": .5},
        "slow_station1": {"delay": 1.25, "faultStation": 1}, "slow_station2": {"delay": 1.25, "faultStation": 2},
        "missing5_station1": {"missingPhase": 5, "faultStation": 1}, "missing5_station2": {"missingPhase": 5, "faultStation": 2},
        "missing10_station1": {"missingPhase": 10, "faultStation": 1}, "missing10_station2": {"missingPhase": 10, "faultStation": 2},
        "late_station1": {"latePhase": 3, "faultStation": 1}, "late_station2": {"latePhase": 3, "faultStation": 2},
        "stale_duplicate": {"stale": True}, "cancel_return": {"cancel": True}, "context_change": {"context": True},
        "foreign_ownership": {"foreign": True}, "replacement_identity": {"identity": True}, "yield_muster": {"muster": True, "delay": 1.25, "faultStation": 2},
        "resume_muster": {"muster": True, "resume": True},
        "four_actor_barrier": {"aggregate": True, "delayPhase": 5, "delay": .75},
    }
    legacy = {"kick": {"score": "kick_cycle"}, "kick_missing": {"score": "kick_cycle", "missingPhase": 2},
        "continuous": {"score": "plain", "continuous": True}, "ordinary_rest": {"score": "plain", "rest": 1}}
    results = {}
    errors = {}

    def execute(raw, options):
        runtime = LuaRuntime(unpack_returned_tuples=True)
        assert runtime.eval("_VERSION") == "Lua 5.1"
        return plain(runtime.execute(fixture.decode("utf-8"))(raw.decode("utf-8-sig"), runtime.table_from(options)))

    def save(name, value):
        path = output / (name + ".PRIVATE.json")
        with path.open("x", encoding="utf-8") as stream:
            json.dump(value, stream, indent=2)
        return {"path": str(path), "sha256": sha(path.read_bytes()), "bytes": path.stat().st_size}

    for name, options in cases.items():
        try:
            value = execute(source, options)
            results[name] = {"status": "PASS", "receipt": save(name, value), "summary": value["summary"]}
        except Exception as error:
            errors[name] = str(error)
            save(name + "-FAILURE", {"status": "FAILED_PRESERVED", "error": str(error), "options": options, "native": False})
    for name, options in legacy.items():
        try:
            old = execute(original, options)
            new = execute(source, options)
            assert new == old, "Existing public-session behavior changed"
            results["legacy_" + name] = {"status": "BYTE_VALUE_EQUIVALENT", "receipt": save("legacy_" + name, {"baseline": old, "candidate": new})}
        except Exception as error:
            errors["legacy_" + name] = str(error)
    for invalid in ("continuous", "single", "rest", "one_round", "unknown"):
        try:
            execute(source, {"invalid": invalid})
            errors["refuse_" + invalid] = "Invalid coupled mode accepted"
        except Exception as error:
            results["refuse_" + invalid] = {"status": "EXPECTED_REFUSAL", "error": str(error)}
    assert candidate.read_bytes() == source and baseline.read_bytes() == original
    packet = {"status": "PASS" if not errors else "FAILED_PRESERVED", "results": results, "errors": errors,
        "candidateSHA256": sha(source), "baselineSHA256": sha(original), "fixtureSHA256": sha(fixture),
        "driverSHA256": sha(Path(__file__).read_bytes()), "lua": "Lua5.1/lupa.lua51", "native": False,
        "providerEnabledOrChanged": False, "bankOrGameRead": False, "sourceUnchangedDuringRun": True,
        "scope": "Actual public session API; modeled clock/readiness/identity/engine port, no foot-contact or native animation proof"}
    save("SCORE-SESSION-REGRESSION", packet)
    print(json.dumps({"status": packet["status"], "passed": len(results), "errors": errors, "candidateSHA256": sha(source)}, indent=2))
    if errors:
        raise SystemExit(1)
    return packet


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", type=Path, default=CASE / "candidate/CqcDrillSession.lua")
    parser.add_argument("--baseline", type=Path, default=CASE / "baseline/CqcDrillSession.lua")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    run(args.candidate, args.baseline, args.out)
