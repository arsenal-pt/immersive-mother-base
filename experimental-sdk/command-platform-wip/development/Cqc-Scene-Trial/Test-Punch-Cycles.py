"""Exercise the ordinary punch command with two pairs in real Lua 5.1 and explicit native doubles."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import runpy
import sys


def run(package, facing_tools, old_tests, placement, controls, lua_libs, terminal_sink=None):
    previous = runpy.run_path(str(old_tests / "Test-Scene-Trial.py"))
    regression = previous["run"](package, facing_tools, placement, lua_libs)
    fixture = previous["pinned"](facing_tools / "Test-Cqc-Facing.lua", previous["HARNESS_SHA"]).decode()
    setup = fixture.partition("api.Start(roster,observations(),4,false,true)")[0]
    original = previous["pinned"](controls, "2f08e4ec666522073013752c793446bc7d71055d8388261cb7ab6a7bf47a9cf5")
    source = json.loads(original)["actors"]
    assert len(source["punch"]["frames"]) == len(source["recoil"]["frames"]) == 62
    starts = {k: v["frames"][0]["controls"][1] for k, v in source.items()}
    ends = {k: v["frames"][-1]["controls"][1] for k, v in source.items()}
    assert starts["punch"] == [0,0,0]
    mod = package / "core/GameDir/mod"
    body = (Path(__file__).parent / "Test-Punch-Cycles.lua").read_text(encoding="utf8")
    from lupa.lua51 import LuaRuntime

    def module(name):
        if Path(name).name != name or not name.endswith(".lua"):
            raise ValueError(name)
        return (mod / "nlab" / name).read_text(encoding="utf-8-sig")

    results = {}
    for scenario in ("animated_root","common_origin","role_entry","older_end","missing","late",
                     "cancel_swap","staff_change","drift","urgent","leave_after_end"):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.globals().read_module = module
        lua.globals().read_adapter = lambda: (mod/"modules/NpcLife.lua").read_text(encoding="utf-8-sig")
        def table(obj):
            if isinstance(obj, dict):
                return lua.table_from({k: table(v) for k,v in obj.items()})
            return obj
        layout = lua.execute(module("LifeLayout.lua"))
        by_round = {}
        for rnd in range(1,5):
            stations = {}
            for slot in (1,2):
                a = layout["gather"]["sites"][slot]["formations"]["2"][1]
                first = [a[c] for c in "xyz"]
                second = [first[0]-.17362592122731257,first[1],first[2]+1.0863476799495402]
                if rnd % 2 == 0:
                    first,second = second,first
                delta = starts["recoil"]
                axis = math.atan2(second[0]-first[0],second[2]-first[2])
                yaw = axis - math.atan2(delta[0],delta[2])
                yaw = math.atan2(math.sin(yaw),math.cos(yaw))
                def rotate(p):
                    c,s = math.cos(yaw),math.sin(yaw)
                    return [c*p[0]+s*p[2],p[1],c*p[2]-s*p[0]]
                direction = rotate(delta)
                anchor = [(first[0]+second[0]-direction[0])/2,(first[1]+second[1])/2,
                          (first[2]+second[2]-direction[2])/2]
                def endpoint(vector):
                    return dict(zip("xyz",(u+v for u,v in zip(anchor,rotate(vector)))))
                stations[slot] = dict(yaw=yaw,origin=endpoint(starts["punch"]),initiator=endpoint(starts["punch"]),
                    receiver=endpoint(delta),punchEnd=endpoint(ends["punch"]),recoilEnd=endpoint(ends["recoil"]),
                    initiatorYaw=axis,receiverYaw=math.atan2(-math.sin(axis),-math.cos(axis)))
            by_round[rnd] = stations
        lua.globals().points = table(by_round)
        lua.globals().scenario = scenario
        if terminal_sink is not None:
            lua.globals().terminal_sink = lambda last: terminal_sink(scenario,last)
        ans = lua.execute(setup+"\n"+body)
        results[scenario] = dict(ans.items())
    return {"status":"OFFLINE_LUA51", "priorRegression":regression, "cycles":results,
            "sourceControlsSHA256":hashlib.sha256(original).hexdigest(), "ordinaryGameRun":False}


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for word in ("package","facing_tools","old_tests","placement","controls","lua_libs"):
        parser.add_argument(word,type=Path)
    args=parser.parse_args()
    print(json.dumps(run(**vars(args)),indent=2))
