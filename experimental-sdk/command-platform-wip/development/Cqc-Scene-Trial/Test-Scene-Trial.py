"""Check the scene package and run both the original and the standing-pair Lua regressions."""
import hashlib
import json
from pathlib import Path
import runpy
import sys

HARNESS_SHA = "744094559e946754288633f3148b3b110d55a00e8a42d8da984a92945f0fcfdd"
PLACEMENT_SHA = "5914d0afd162d8f9308225ef7c275657e1bf0a03fe3c50c892b1eeb99912f41b"

def pinned(path, digest):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Fixture checksum differs for {path}")
    return data

def run(package, parent_tools, registration, lua_libs):
    sys.path.insert(0, str(lua_libs))
    from lupa.lua51 import LuaRuntime

    legacy = runpy.run_path(str(parent_tools / "Test-Cqc-Facing.py"))["run"](package, None, lua_libs)
    harness = pinned(parent_tools / "Test-Cqc-Facing.lua", HARNESS_SHA).decode("utf-8")
    marker = "api.Start(roster,observations(),4,false,true)"
    if harness.count(marker) != 1:
        raise ValueError("The pooled four-person fixture setup has changed.")
    setup = harness.partition(marker)[0]
    suite = Path(__file__).with_name("Test-Scene-Trial.lua").read_text(encoding="utf-8")
    all_marks = json.loads(pinned(registration, PLACEMENT_SHA))["candidatePlacements"]
    marks = [m for m in all_marks if m["technique"] == "arm-check"]
    assert len(marks) == 4
    mod = package / "core/GameDir/mod"
    base = mod / "nlab"
    def read_module(name):
        if Path(name).name != name or not name.endswith(".lua"):
            raise ValueError(name)
        return (base / name).read_text(encoding="utf-8-sig")
    scenarios = {}
    for scenario in ("complete", "missing", "late", "cancel", "identity_change"):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.globals().read_module = read_module
        lua.globals().read_adapter = lambda: (mod / "modules/NpcLife.lua").read_text(encoding="utf-8-sig")
        lua.globals().scenario = scenario
        expected = lua.table()
        planner = lua.execute(read_module("CqcTrainingPlan.lua"))
        layout = lua.execute(read_module("LifeLayout.lua"))
        for row in marks:
            slot = row["station"]
            a = layout["gather"]["sites"][slot]["formations"]["2"][1]
            b = lua.table_from(dict(x=a["x"]-0.17362592122731257,y=a["y"],z=a["z"]+1.0863476799495402))
            registered = planner.ArmCheckMarks(b,a) if row["currentRolesSwapped"] else planner.ArmCheckMarks(a,b)
            for key,want in (("common",row["approachMarkA"]),("neutral",row["approachMarkB"])):
                assert all(abs(registered[key][component]-target)<1e-8 for component,target in zip("xyz",want))
            assert abs(registered.heading-row["commonYawRadians"])<1e-8
            if not row["currentRolesSwapped"]:
                expected[slot] = lua.table_from(dict(xa=row["approachMarkA"][0],za=row["approachMarkA"][2],
                    xb=row["approachMarkB"][0],zb=row["approachMarkB"][2],yaw=row["commonYawRadians"],
                    headingA=row["partnerHeadingsRadians"][0],headingB=row["partnerHeadingsRadians"][1]))
        lua.globals().expected_marks = expected
        result = lua.execute(setup + "\n" + suite)
        scenarios[scenario] = dict(result.items())
    return dict(legacyThrow=legacy,armCheck=scenarios,sourceRegistrations=4,ordinaryGameplay=False)
