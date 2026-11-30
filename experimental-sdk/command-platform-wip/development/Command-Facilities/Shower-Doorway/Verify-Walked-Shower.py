"""Compare the original and revised doorway adapter using the packaged scheduler and stock route layout."""
import argparse
import hashlib
import json
from pathlib import Path
import sys


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def exercise(runtime_type, inputs, suite_text):
    runtime = runtime_type(unpack_returned_tuples=True)
    samples = []

    def record(x, y, z, door_x, door_y, door_z, start_x, start_y, start_z, yaw, frame):
        forced = [start_x, start_y, start_z] if start_x is not None else None
        distance = sum((a - b) ** 2 for a, b in zip(forced, [x, y, z])) ** 0.5 if forced else 0
        samples.append(dict(observed=[x, y, z], doorway=[door_x, door_y, door_z], commandStart=forced,
                            forcedYaw=yaw, forcedTranslationM=distance, firstFrame=frame))

    env = runtime.table_from({name: data.decode("utf-8-sig") for name, data in inputs.items()})
    env.recordDoorway = record
    results = runtime.execute(suite_text).Run(env)
    rows = [dict(name=row.name, passed=bool(row.passed), error=row.error)
            for _, row in sorted(results.results.items())]
    return dict(passed=sum(r["passed"] for r in rows), failed=sum(not r["passed"] for r in rows),
                cases=rows, dispatches=samples)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("candidate", type=Path, help="Proposed modules/NpcLife.lua")
    parser.add_argument("output", type=Path)
    parser.add_argument("--suite", type=Path, default=Path(__file__).with_name("ServiceAdapterTests.lua"))
    parser.add_argument("--lua-libraries", type=Path)
    args = parser.parse_args()
    if args.lua_libraries:
        sys.path.insert(0, str(args.lua_libraries))
    from lupa.lua51 import LuaRuntime

    root = args.package / "core/GameDir/mod"
    sources = {"core": "nlab/NpcLifeCore.lua", "registry": "nlab/NpcRegistry.lua",
               "layout": "nlab/LifeLayout.lua", "soldier": "modules/NpcSoldiers.lua",
               "wrapper": "modules/NpcLife.lua", "observer": "nlab/NativeMotionObserver.lua"}
    inputs = {k: (root / path).read_bytes() for k, path in sources.items()}
    original = digest(inputs["wrapper"])
    suite = args.suite.read_bytes()
    before = exercise(LuaRuntime, inputs, suite.decode("utf-8-sig"))
    inputs["wrapper"] = args.candidate.read_bytes()
    after = exercise(LuaRuntime, inputs, suite.decode("utf-8-sig"))
    report = {"parentManifestSha256": digest((args.package / "scene-runtime.json").read_bytes()),
              "originalAdapterSha256": original, "suiteSha256": digest(suite),
              "sourceSha256": {sources[k]: digest(v) for k, v in inputs.items()},
              "before": before, "after": after, "engine": "Lua 5.1; simulated engine calls, actual life modules",
              "gameplayObserved": False}
    raw = (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.output.exists() and args.output.read_bytes() != raw:
        raise SystemExit("Choose a fresh report path to preserve the preceding result.")
    if not args.output.exists():
        with args.output.open("xb") as stream:
            stream.write(raw)
    print("Original and revised cases", (before["passed"], before["failed"]), (after["passed"], after["failed"]))
    for row in after["cases"]:
        if not row["passed"]:
            print(row["name"], row["error"])
    if not before["failed"] or after["failed"] or not after["dispatches"]:
        raise SystemExit(1)
    if max(row["forcedTranslationM"] for row in before["dispatches"]) < .25:
        raise SystemExit("Original displacement was not reproduced.")
    if any(row["commandStart"] is not None or row["forcedYaw"] is not None or row["firstFrame"] != 0
           for row in after["dispatches"]):
        raise SystemExit("A revised dispatch still overrides the visitor's transform or first frame.")


if __name__ == "__main__":
    main()
