"""Run normal staff and daily-life updates across a CQC role change on the shipped Lua modules."""
from pathlib import Path
import argparse
import hashlib
import json
import runpy
import sys


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def run(package, support, route_file, phase_file, facing, libraries, fixture, destination):
    sys.path.insert(0, str(libraries))
    from lupa.lua51 import LuaRuntime
    setup_file = facing / "Test-Cqc-Facing.lua"
    if digest(setup_file) != "744094559e946754288633f3148b3b110d55a00e8a42d8da984a92945f0fcfdd":
        raise ValueError("Engine fixture revision changed")
    before = setup_file.read_text(encoding="utf-8-sig").split("local soldiers = {", 1)[0]
    payload = before + fixture.read_text(encoding="utf8")
    modules = package / "core/GameDir/mod"
    files = {p.name: p for sub in ["modules", "nlab"] for p in (modules / sub).glob("*.lua")}
    if len(files) != 21 or digest(phase_file) != "21c0afee8f774e4530dde061c7fb259358cdeabcb81cef7b5e902dd1571cdd49":
        raise ValueError("Incomplete Lua package or unsupported action phases")
    routes = json.loads(route_file.read_bytes())
    if digest(Path(routes["decodedRouteFile"])) != routes["decodedRouteSha256"]:
        raise ValueError("Decoded Command navigation changed")
    helpers = runpy.run_path(str(support / "Test-Walked-Training-Routes.py"))
    stations, goals = helpers["positions"](routes, json.loads(phase_file.read_bytes()), "animated_root")
    simulations = {}

    def execute(name, clock, drill, bell=-1):
        runtime = LuaRuntime(unpack_returned_tuples=True)
        shared = runtime.globals()
        shared.read_module = lambda n: files[n].read_text(encoding="utf-8-sig")
        shared.read_optional = lambda n: files[n].read_text(encoding="utf-8-sig") if n in files else None
        shared.proof_points = runtime.table_from(stations, recursive=True)
        shared.route_dest = runtime.table_from(goals, recursive=True)
        shared.test_drill = drill
        shared.initial_clock = clock
        shared.expected_bell = bell
        item = dict(runtime.execute(payload).items())
        trace = item.pop("routeTrace")
        item["routeTrace"] = [dict(trace[i].items()) for i in range(1, len(trace)+1)]
        simulations[name] = item
        return item

    ordinary = execute("ordinary", 12*3600, True)
    assert ordinary["rounds"] == 4 and ordinary["cycles"] == 2 and ordinary["cleanup"]
    assert ordinary["starts"] == ordinary["ends"] == 64 and ordinary["holds"] == 16
    assert ordinary["retainedPhysicalOwners"] == ordinary["retainedUnarmed"] == ordinary["foreignRoutesWhileOwned"] == 0
    for h, swap in [(6, "actualSecondHold"), (18, "actualThirdHold")]:
        clock = h*3600 - ordinary[swap]
        execute(f"muster_{h:02}_while_swapping", clock, True, ordinary[swap])
        execute(f"muster_{h:02}_without_training", clock, False, ordinary[swap])
    execute("muster_during_strike", 6*3600-8, True, 8)
    execute("muster_during_rise", 18*3600-24, True, 24)
    if (package/"MUSTER-MODULES.PRIVATE.json").is_file():
        for name, item in simulations.items():
            if name == "ordinary":
                continue
            assert item["musterRouteRecipients"] == 5 and item["remainingLogicalOwners"] == 0, name
            assert item["retainedPhysicalOwners"] == item["retainedUnarmed"] == item["foreignRoutesWhileOwned"] == 0, name
            if name.endswith("without_training"):
                assert item["state"] == "NO_DRILL" and item["scheduledMusterAt"] > 0, name
            else:
                assert item["state"] == "INTERRUPTED" and item["reason"] == "scheduled muster" and item["cleanup"], name
                assert item["starts"] == item["ends"] == item["rounds"]*16, name
                for person in range(1,5):
                    handoff=[entry["route"] for entry in item["routeTrace"] if entry["id"]==person and abs(entry["time"]-item["scheduledMusterAt"])<1e-5]
                    assert len(handoff)==1 and "muster" in handoff[0], (name,person,handoff)
                assert 0 <= item["scheduledMusterAt"]-item["lastWalkedReturn"] <= 1.5, name
        for name, label in [("muster_during_strike","strike"), ("muster_during_rise","rise")]:
            assert set(simulations[name]["phaseAtBell"].split(",")) == {label}, name
        assert simulations["muster_during_strike"]["scheduledMusterAt"] > 8
        assert simulations["muster_during_rise"]["scheduledMusterAt"] > 24
    report = dict(package=str(package), lua={k:digest(v) for k,v in files.items()},
                  scope="Real game Lua staff, duty and drill modules; simulated engine, walking, action callbacks and clock.",
                  nativeGameplay=False, results=simulations)
    with destination.open("x", encoding="utf-8") as out:
        json.dump(report, out, indent=2)
    for name, item in simulations.items():
        print(name, {k:v for k,v in item.items() if k != "routeTrace"})


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    for name in ("package","support","route_file","phase_file","facing","libraries","fixture","destination"):
        args.add_argument(name, type=Path)
    run(**vars(args.parse_args()))
