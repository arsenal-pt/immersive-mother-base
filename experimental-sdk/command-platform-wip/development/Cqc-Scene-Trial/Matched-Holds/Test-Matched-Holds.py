"""Test the normal Command 1 punch-counter command against the stock opening and reply plus the independently verified paired return."""
from pathlib import Path
import argparse
import hashlib
import json
import math
import runpy
import sys

OPEN_SHA="2f08e4ec666522073013752c793446bc7d71055d8388261cb7ab6a7bf47a9cf5"
REPLY_SHA="7773b7be4278dc8b1a4e68fb3858682c67567847444a1f67ca15a29cea267a3f"
RETURN_SHA="c1ba52d6561d690c9e7b84fa4ce2c00c716614ec2937881206b1bb210d117c14"
CONTROLLER_SHA="5e774187b1cb2187cc70d7edf31a7b3815b1e39c004198e2f92232b272004802"
HARNESS_SHA="744094559e946754288633f3148b3b110d55a00e8a42d8da984a92945f0fcfdd"
SCENARIOS = (
    "animated_root", "common_origin", "role_entry", "delayed_station",
    "full_duration_delayed", "full_duration_stress",
    "missing_open", "late_open", "missing_reply", "late_reply",
    "missing_return", "late_return", "departure_at_join",
    "departure_at_return", "bad_return_position", "change_staff",
    "ownership_during_return", "cancel_during_return",
    "translated_arrival", "incompatible_spacing",
)

def pinned(p,expected):
    data=p.read_bytes()
    if hashlib.sha256(data).hexdigest()!=expected:raise ValueError("Unrecognized input "+str(p))
    return data

def station_marks(layout, opening, replies, return_roles):
    vectors=dict(origin=opening["punch"]["frames"][0]["controls"][1],initiator=opening["punch"]["frames"][0]["controls"][1],
                 receiver=opening["recoil"]["frames"][0]["controls"][1])
    for name,role in (opening | replies | return_roles).items():vectors[name]=role["frames"][-1]["controls"][1]
    for first,second in (("punch","stagger"),("recoil","counter")):
        assert opening[first]["frames"][-1]["controls"]==replies[second]["frames"][0]["controls"]
    for first, second in (("stagger", "return_stagger"), ("counter", "return_counter")):
        assert replies[first]["frames"][-1]["controls"] == return_roles[second]["frames"][0]["controls"]
    marks={}
    for rnd in range(1,5):
        stations={}
        for slot in (1,2):
            seed=layout["gather"]["sites"][slot]["formations"]["2"][1]
            a=[seed[c] for c in "xyz"];b=[a[0]-.17362592122731257,a[1],a[2]+1.0863476799495402]
            if rnd%2==0:a,b=b,a
            axis=math.atan2(b[0]-a[0],b[2]-a[2]);delta=vectors["receiver"]
            yaw=axis-math.atan2(delta[0],delta[2]);cos,sin=math.cos(yaw),math.sin(yaw)
            def rotate(v):return [cos*v[0]+sin*v[2],v[1],cos*v[2]-sin*v[0]]
            d=rotate(delta);center=[(a[0]+b[0]-d[0])/2,(a[1]+b[1])/2,(a[2]+b[2]-d[2])/2]
            sites={k:dict(zip("xyz",[x+y for x,y in zip(center,rotate(v))])) for k,v in vectors.items()}
            sites.update(yaw=yaw,initiatorYaw=axis,receiverYaw=math.atan2(-math.sin(axis),-math.cos(axis)))
            stations[slot]=sites
        marks[rnd]=stations
    return marks

def run(package,facing,previous,placement,opening,reply,returns,lua_libs,terminal_sink=None):
    sys.path.insert(0,str(lua_libs))
    from lupa.lua51 import LuaRuntime
    suite=Path(__file__).with_name("Test-Matched-Holds.lua").read_text("utf8")
    base=pinned(facing/"Test-Cqc-Facing.lua",HARNESS_SHA).decode()
    marker="api.Start(roster,observations(),4,false,true)"
    assert base.count(marker)==1
    setup=base.partition(marker)[0]
    op=json.loads(pinned(opening,OPEN_SHA))["actors"];rp=json.loads(pinned(reply,REPLY_SHA))["actors"]
    nlab=package/"core/GameDir/mod/nlab"
    returned = json.loads(pinned(returns, RETURN_SHA))["actors"]
    if set(returned) != {"return_stagger", "return_counter"}:
        raise ValueError("Unexpected paired return roles")
    pinned(nlab / "NativeCqcTraining.lua", CONTROLLER_SHA)
    def read_module(name):
        if Path(name).name!=name or not name.endswith(".lua"):raise ValueError(name)
        return (nlab/name).read_text("utf-8-sig")
    prior=runpy.run_path(str(previous/"Test-Punch-Cycles.py"))["run"](package,facing,previous,placement,opening,lua_libs)
    cases = {}
    failures = {}
    for scenario in SCENARIOS:
        runtime=LuaRuntime(unpack_returned_tuples=True)
        runtime.globals().scenario=scenario
        if terminal_sink is not None:
            runtime.globals().terminal_sink=lambda last:terminal_sink(scenario,last)
        runtime.globals().read_module=read_module
        runtime.globals().read_adapter=lambda:(nlab.parent/"modules/NpcLife.lua").read_text("utf-8-sig")
        layout=runtime.execute(read_module("LifeLayout.lua"))
        runtime.globals().points=runtime.table_from(station_marks(layout, op, rp, returned),recursive=True)
        try:cases[scenario]=dict(runtime.execute(setup+"\n"+suite).items())
        except Exception as error:
            failures[scenario] = str(error)
    if failures:
        failures_text = "\n".join(f"{name}: {error}" for name, error in failures.items())
        raise RuntimeError(failures_text)
    return dict(status="OFFLINE_LUA51_MATCHED_HOLD_COUNTER",priorRegression=prior,scenarios=cases,
                sourceOpening=OPEN_SHA,sourceReply=REPLY_SHA,sourceReturn=RETURN_SHA,controller=CONTROLLER_SHA,nativeGameplay=False)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("package","facing","previous","placement","opening","reply","returns","lua_libs","out"):parser.add_argument(arg,type=Path)
    a = vars(parser.parse_args())
    dst = a.pop("out")
    native_table = runpy.run_path(str(a["previous"] / "Test-Scene-Observer.py"))["native_table"]
    terminals = {}

    def capture(scenario, last):
        doc = native_table(last)
        if scenario == "animated_root" or doc["state"] == "INTERRUPTED":
            terminals[scenario] = doc

    r = run(**a, terminal_sink=capture)
    r["terminalEvidence"] = terminals
    with dst.open("x",encoding="utf8") as f:json.dump(r,f,indent=2)
    for k,v in r["scenarios"].items():print(k,v)
