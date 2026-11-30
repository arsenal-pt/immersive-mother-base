"""Two ordinary-shift reporting models bound to real staged Lua and decoded roles.

No controller edit or motion decode occurs. The retained fixture is reused;
only receipt-supplied endpoint data and extra callback/command audit are added.
"""
from pathlib import Path
import argparse
import difflib
import hashlib
import json
import math
import runpy
import sys

sys.dont_write_bytecode = True
sys.stdout.reconfigure(encoding="utf-8")
CASE = Path(__file__).resolve().parent
N = CASE.parent
PREVIOUS = N / "imb-scene21-offmark-20261120/reporting-comparison-r2/Compare-Position-Reporting.py"
PREVIOUS_PIN = "f649ce1d2ec852e6ca97b56d2fa148aa0e76404b18b4be1a732898f561e189e6"
H = N / "imb-training-crowd-focus-20261120/shift-regression"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pin(path):
    return {"path": str(path), "sha256": sha(path), "bytes": path.stat().st_size}


def save(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(value, f, indent=2, allow_nan=False)
        f.write("\n")


def run(candidate_mod, controller_sha256, binding_path, binding_sha256, output):
    candidate_mod, binding_path, output = map(Path, (candidate_mod, binding_path, output))
    assert output.resolve().is_relative_to(CASE.resolve()) and not output.exists(), "Fresh output child required"
    assert sha(candidate_mod / "nlab/NativeCqcTraining.lua") == controller_sha256
    assert sha(binding_path) == binding_sha256
    assert sha(PREVIOUS) == PREVIOUS_PIN
    before_lua = {str(p.relative_to(candidate_mod)).replace("\\", "/"): sha(p) for p in candidate_mod.rglob("*.lua")}
    assert len(before_lua) == 21 and before_lua["modules/NpcSoldiers.lua"] == "44a3e768e5a8536560bf53d9bbf91591ab5ef69b2442425139cf934a8e5aab57"
    bindings = json.loads(binding_path.read_bytes())
    assert bindings["physicallyReopened"] and bindings["worldPoseAndBootComparisonPassed"]
    assert set(bindings["after"]) == {"drill_lead", "drill_partner", "hold_punch", "hold_recoil"}
    endpoint_map = {}
    for name, role in bindings["after"].items():
        assert role["virtualPath"] == bindings["physicalRoles"][name]["virtualPath"]
        assert role["sha256"] == bindings["physicalRoles"][name]["afterSha"]
        assert role["intervals"] == (6 if name.startswith("hold_") else 304)
        assert len(role["firstRoot"]) == len(role["lastRoot"]) == 3
        assert all(math.isfinite(x) for x in role["firstRoot"] + role["lastRoot"])
        endpoint_map[role["virtualPath"]] = role["lastRoot"]
    output.mkdir()
    previous = runpy.run_path(str(PREVIOUS))
    source = (H / "Exercise-Shift-Cqc.lua").read_text(encoding="utf-8-sig")
    fixture = previous["instrument"](source)
    one, plain = previous["one"], previous["plain"]
    fixture = one(fixture, "offmark.endpointReports={};", "offmark.callbackAudit={};offmark.endpointReports={};")
    fixture = one(fixture, 'id=cmd.id,at=now,path=cmd.path,', 'id=cmd.id,action=cmd.action,at=now,path=cmd.path,')
    fixture = one(fixture, ' assert(leaf.rehearsal==spec.scene,"wrong drill motion")', ' assert(leaf.rehearsal==spec.scene,"wrong drill motion")\n assert(cmd.action=="PlayMotion","non-PlayMotion SpecialAction in rehearsal")')
    fixture = one(fixture, 'rec.deliveredAt=now;callbackCount=callbackCount+1', '''rec.deliveredAt=now;callbackCount=callbackCount+1
   offmark.callbackAudit[#offmark.callbackAudit+1]={id=e.id,command=e.command,path=rec.path,scene=rec.scene,round=rec.round,hold=rec.hold,slot=rec.slot,issuedAt=rec.issuedAt,deliveredAt=now}''')
    (output / "Exercise-Actor-Local.lua").write_text(fixture, encoding="utf-8", newline="\n")
    (output / "FIXTURE-ONLY.diff").write_text("".join(difflib.unified_diff(source.splitlines(True), fixture.splitlines(True), fromfile="retained/Exercise-Shift-Cqc.lua", tofile="test/Exercise-Actor-Local.lua")), encoding="utf-8")
    facing = N / "imb-cqc-facing-20261118/Test-Cqc-Facing.lua"
    assert sha(facing) == "744094559e946754288633f3148b3b110d55a00e8a42d8da984a92945f0fcfdd"
    setup = facing.read_text(encoding="utf-8-sig").partition("local config=")[0]
    frames = (H / "Source-Motion-Frames.lua").read_text(encoding="utf-8-sig")
    routes = (H / "Source-Approach-Routes.lua").read_text(encoding="utf-8-sig")
    sys.path.insert(0, "G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/python-libs")
    from lupa.lua51 import LuaRuntime
    baseline_path = N / "imb-scene21-offmark-20261120/reporting-comparison-r2/POSITION-REPORTING-COMPARISON.PRIVATE.json"
    assert sha(baseline_path) == "c81a864ba137bf2c85df21763f3021b196d2431e8635356edfd11c101e748570"
    baseline = json.loads(baseline_path.read_bytes())
    models = {}
    for model in ("common_origin", "encoded_endpoint"):
        rt = LuaRuntime(unpack_returned_tuples=True)
        assert rt.eval("_VERSION") == "Lua 5.1"
        def read_module(name):
            assert Path(name).name == name and name.endswith(".lua")
            return (candidate_mod / "nlab" / name).read_text(encoding="utf-8-sig")
        rt.globals().read_module = read_module
        rt.globals().read_provider = lambda: (candidate_mod / "modules/NpcSoldiers.lua").read_text(encoding="utf-8-sig")
        rt.globals().read_frames = lambda: frames
        rt.globals().read_routes = lambda: routes
        rt.globals().scenario = "normal"
        rt.globals().position_report_model = model
        rt.globals().punch_root_oracle = rt.table_from(endpoint_map, recursive=True)
        # Check retained timing-map paths/intervals against the actual four bindings.
        timing = rt.execute(frames)
        for role in bindings["after"].values():
            assert timing[role["virtualPath"]]["frames"] == role["intervals"]
        try:
            raw = plain(rt.execute(setup + fixture))
        except Exception as exc:
            save(output / (model + "-FAILURE.PRIVATE.json"), {"error": str(exc), "diagnostic": plain(rt.globals().fixture_diagnostic), "controllerSHA256": controller_sha256, "decodedBindingReceiptSHA256": binding_sha256})
            raise
        save(output / (model + "-RAW.PRIVATE.json"), raw)
        summary = previous["summarize"](raw, model)
        assert raw["fixtureDirectPerClassStartCalls"] == 0 and not raw["prepareActivityCalls"]
        assert len(summary["pairs"]) == 2
        motions = [c for c in raw["commands"] if c.get("path") in endpoint_map and not c["disabled"]]
        assert all(c["action"] == "PlayMotion" and c.get("startFrame") == 0 for c in motions)
        assert not [c for c in raw["commands"] if c["id"] in ("Warp", "SetPosition", "SetRotation")]
        position_deltas = []
        for c in motions:
            assert c["startPos"] is not None
            a, b = c["startPos"], c["position"]
            position_deltas.append({"actor": c["actor"], "at": c["at"], "path": c["path"],
                "horizontalMm": math.hypot(a["x"] - b["x"], a["z"] - b["z"]) * 1000,
                "verticalMm": (a["y"] - b["y"]) * 1000})
        max_xz = max(x["horizontalMm"] for x in position_deltas)
        assert max_xz <= 1, ("punch command requests a horizontal correction", max_xz)
        callbacks = [c for c in raw["offmark"]["callbackAudit"] if c["scene"] == "punch_counter"]
        full = [c for c in callbacks if not c["hold"]]
        assert len(full) == 16 and len({c["command"] for c in callbacks}) == len(callbacks)
        assert all(sum(c["id"] == actor for c in full) == 4 for actor in range(1, 5))
        duty = []
        punch_class = next(c for c in raw["classes"] if c["scene"] == "punch_counter")
        next_class = next(c for c in raw["classes"] if c["scene"] == "kick_cycle")
        for actor in range(1, 5):
            end = max(c["deliveredAt"] for c in full if c["id"] == actor)
            orders = [e for e in raw["providerEvents"] if e["actor"] == actor and e["at"] >= end - 1e-7 and e["at"] < next_class["at"] and e["kind"] == "nativeDuty"]
            patrols = [e for e in raw["commands"] if e["actor"] == actor and e["at"] >= end - 1e-7 and e["at"] < next_class["at"] and e["id"] == "SetSneakRoute" and e.get("route") == "fixture_native_patrol"]
            assert orders and patrols, ("no ordinary duty return captured", actor)
            duty.append({"actor": actor, "lastPunchCallback": end, "ordinaryDutyOrder": orders[0], "nativePatrolCommand": patrols[0]})
        legs = []
        for actor, drift in raw["offmark"]["actors"].items():
            distance = sum(s["distance"] for s in drift["steps"]) * 1000
            assert abs(distance - 120) < .02
            assert drift["nativeRouteCommands"] == 1 and drift["heldAt"] - drift["arrivedAt"] >= .249
            assert math.dist([drift["heldPosition"][k] for k in "xyz"], [drift["order"]["target"][k] for k in "xyz"]) <= .020001
            legs.append({"actor": actor, "station": drift["station"], "preDrift": drift["before"], "afterInjection": drift["after"],
                "injectionXYZ": [drift["after"][k] - drift["before"][k] for k in "xyz"],
                "from": drift["order"]["from"], "target": drift["order"]["target"], "route": drift["order"]["route"], "routePoint": drift["order"]["routePoint"],
                "walkDistanceMm": distance, "providerRouteCommands": drift["nativeRouteCommands"],
                "orderAt": drift["order"]["at"], "arrivedAt": drift["arrivedAt"], "holdAt": drift["heldAt"],
                "settledSeconds": drift["heldAt"] - drift["arrivedAt"], "holdPosition": drift["heldPosition"], "holdPath": drift["holdPath"]})
        summary.update({"routeLegs": sorted(legs, key=lambda x: x["station"]),
            "compiledLuaVersion": "Lua 5.1", "callbacks": {"full": len(full), "allPunch": len(callbacks), "uniqueCommands": len({c["command"] for c in callbacks}), "audit": callbacks},
            "ordinaryDutyReturns": duty, "punchRequestPositionDeltas": position_deltas,
            "maximumRequestedPunchHorizontalCorrectionMm": max_xz, "explicitWarpSetPositionSetRotationCommands": 0})
        save(output / (model + "-RESULT.PRIVATE.json"), summary)
        models[model] = {"result": pin(output / (model + "-RESULT.PRIVATE.json")), "raw": pin(output / (model + "-RAW.PRIVATE.json")),
                         "stations": summary["pairs"], "routeLegs": summary["routeLegs"], "callbacks": {k: v for k, v in summary["callbacks"].items() if k != "audit"},
                         "ordinaryDutyReturns": duty, "maximumRequestedPunchHorizontalCorrectionMm": max_xz, "explicitWarpSetPositionSetRotationCommands": 0}
    after_lua = {str(p.relative_to(candidate_mod)).replace("\\", "/"): sha(p) for p in candidate_mod.rglob("*.lua")}
    assert before_lua == after_lua and sha(binding_path) == binding_sha256
    report = {"status": "PASSED_PRIVATE_ACTOR_LOCAL_TWO_MODEL_ORDINARY_REGRESSION", "writer": "CLOSED",
        "candidateMod": str(candidate_mod), "controllerSHA256": controller_sha256,
        "decodedBindingReceipt": pin(binding_path), "rolesBefore": bindings["before"], "rolesAfter": bindings["after"],
        "physicalPackageBindingsFromReceipt": {k: bindings[k] for k in ("candidateFPK", "candidateMTAR", "bankReadbackSha256", "decodedEndpointSha256")},
        "sourceRoleQualification": {k: bindings[k] for k in ("qualification", "originalOrientationDiagnostic", "movementMetrics", "worldPoseAndBootComparisonPassed", "nativeGameplay", "installed")},
        "models": models, "priorMeasuredComparison": pin(baseline_path),
        "priorCommonOriginReceiverReturnMm": 961.6914451621992,
        "beforeControllerSHA256": baseline["controllerSHA256"], "candidateLuaBeforeAndAfterIdentical": True, "candidate21LuaSHA256": before_lua,
        "source": {"driver": pin(Path(__file__)), "priorFixtureDriver": pin(PREVIOUS), "retainedLua": pin(H / "Exercise-Shift-Cqc.lua"), "motionTimingMap": pin(H / "Source-Motion-Frames.lua"), "routeClassMap": pin(H / "Source-Approach-Routes.lua"), "facingSetup": pin(facing)},
        "verificationScope": {"ordinaryCoreProviderControllerAndCallbacks": True, "nativeGame": False, "newMotionArchiveRigOrModelReads": 0,
            "mockReportingModelsAreConditional": True, "actualGetPositionYawFeetFloorAndFirstTurn": "UNPROVED", "runtimeOrInstalledEdits": False}}
    save(output / "PAIRED-ROLE-REGRESSION.PRIVATE.json", report)
    print(json.dumps({"status": report["status"], "controllerSHA256": controller_sha256, "decodedBindingReceiptSHA256": binding_sha256,
        "models": {m: {"stations": r["stations"], "walkDistanceMm": [x["walkDistanceMm"] for x in r["routeLegs"]],
                      "settledSeconds": [x["settledSeconds"] for x in r["routeLegs"]], "callbacks": r["callbacks"],
                      "dutyReturnedActors": [x["actor"] for x in r["ordinaryDutyReturns"]], "maximumRequestedPunchHorizontalCorrectionMm": r["maximumRequestedPunchHorizontalCorrectionMm"]} for m, r in models.items()}}, indent=2))
    return report


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--mod", required=True, type=Path)
    args.add_argument("--controller-sha", required=True)
    args.add_argument("--bindings", required=True, type=Path)
    args.add_argument("--bindings-sha", required=True)
    args.add_argument("--out", required=True, type=Path)
    a = args.parse_args()
    try:
        run(a.mod, a.controller_sha, a.bindings, a.bindings_sha, a.out)
    except Exception as exc:
        print(type(exc).__name__ + ": " + str(exc), file=sys.stderr)
        raise SystemExit(1)
