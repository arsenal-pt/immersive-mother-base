"""Exercise normal Command 1 kick, recovery, role exchanges and fault cleanup using Lua 5.1."""
import hashlib
import json
import math
from pathlib import Path
import sys

CASES = ("animated_root", "role_mark", "section_entry", "translated_arrival", "staggered_callbacks",
         "narrow_arrival", "missing_end", "late_end", "wrong_end", "cancel", "foreign_owner", "departure", "urgent_need")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def simulation_points(layout, receipt, translated):
    delta = [a-b for a,b in zip(receipt["sectionRootVectors"]["fall"]["horizontalOffset"],
                                 receipt["sectionRootVectors"]["kick"]["horizontalOffset"])]
    width = math.hypot(delta[0],delta[2])
    dx, dz = -.17362592122731257, 1.0863476799495402
    spacing = math.hypot(dx,dz)
    result = {}
    for round_number in range(1,5):
        result[round_number] = {}
        for slot in (1,2):
            seed = layout["gather"]["sites"][slot]["formations"]["2"][1]
            mx = seed["x"]+dx/2 + (.12 if translated else 0)
            mz = seed["z"]+dz/2 - (.07 if translated else 0)
            half = (width/2) * (1 if round_number%2 else -1)
            first = [mx-half*dx/spacing, seed["y"], mz-half*dz/spacing]
            second = [mx+half*dx/spacing, seed["y"], mz+half*dz/spacing]
            heading = math.atan2(second[0]-first[0],second[2]-first[2])-math.atan2(delta[0],delta[2])
            h = math.atan2(math.sin(heading), math.cos(heading))
            points = {"yaw":h}
            for role, mark in (("kick",first),("fall",second)):
                def rotate(v):
                    return dict(x=mark[0]+math.cos(h)*v[0]+math.sin(h)*v[2],
                                y=mark[1]+v[1],z=mark[2]-math.sin(h)*v[0]+math.cos(h)*v[2])
                halves = receipt["sectionRootVectors"][role]["sections"]
                points[role]={"mark":dict(zip("xyz",mark)), "sections":[
                    {"start":rotate(s["localizedStartRoot"]), "end":rotate(s["localizedEndRoot"])} for s in halves]}
            result[round_number][slot] = points
    return result


def main(candidate, phasefile, facing, libraries, dest):
    sys.path.insert(0,str(libraries))
    from lupa.lua51 import LuaRuntime
    packet=phasefile.read_bytes()
    assert digest(packet)=="21c0afee8f774e4530dde061c7fb259358cdeabcb81cef7b5e902dd1571cdd49"
    proof=json.loads(packet)
    nlab=candidate/"core/GameDir/mod/nlab"
    original=(facing/"Test-Cqc-Facing.lua").read_bytes()
    assert digest(original)=="744094559e946754288633f3148b3b110d55a00e8a42d8da984a92945f0fcfdd"
    entry="api.Start(roster,observations(),4,false,true)"
    assert original.count(entry.encode())==1
    fixture=original.decode().partition(entry)[0]+Path(__file__).with_name("Test-Kick-Station-R2.lua").read_text("utf8")
    def module(name):
        if Path(name).name!=name or not name.endswith(".lua"):
            raise ValueError(name)
        return (nlab/name).read_text("utf-8-sig")
    good,failed={},{}
    for case in CASES:
        L=LuaRuntime(unpack_returned_tuples=True)
        L.globals().scenario=case
        L.globals().read_module=module
        L.globals().read_adapter=lambda:(nlab.parent/'modules/NpcLife.lua').read_text("utf-8-sig")
        layout=L.execute(module("LifeLayout.lua"))
        L.globals().proof_points=L.table_from(simulation_points(layout,proof,case=="translated_arrival"),recursive=True)
        try:
            good[case]=dict(L.execute(fixture).items())
        except Exception as exc:
            failed[case]=str(exc)
    if failed:
        raise RuntimeError(json.dumps(failed,indent=2))
    result={"cases":good,"fixture":"normal NpcLife.Command with simulated engine events, positions and clock",
            "productionFiles":{n:digest((nlab/n).read_bytes()) for n in ("CqcDrillSession.lua","NativeCqcTraining.lua","../modules/NpcLife.lua")},
            "native":False}
    with dest.open("x",encoding="utf8") as f:
        json.dump(result,f,indent=2)
    print(json.dumps(good,indent=2))


if __name__=="__main__":
    main(*(Path(v).resolve() for v in sys.argv[1:]))
