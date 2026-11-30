"""Validate the recording verdict against the real Lua controller's offline terminal records."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import runpy


def native_table(value):
    if not hasattr(value,"items"):
        return value
    rows=dict(value.items())
    if rows and set(rows)==set(range(1,len(rows)+1)):
        return [native_table(rows[key]) for key in range(1,len(rows)+1)]
    return {key:native_table(item) for key,item in rows.items()}


def run(package,facing_tools,old_tests,placement,controls,lua_libs):
    root=Path(__file__).parent
    verify=runpy.run_path(str(root/"Observe-Scene-Trial.py"))["terminal_evidence"]
    regress=runpy.run_path(str(root/"Test-Punch-Cycles.py"))["run"]
    passed,held={},{}
    accepted=None
    def capture(scenario,lua_last):
        nonlocal accepted
        last=native_table(lua_last)
        epoch=last["rehearsal"]["ends"][0]["epoch"]
        if scenario in ("animated_root","common_origin","role_entry"):
            passed[scenario]=verify(last,"punch",epoch)
            accepted=accepted or last
        else:
            try:
                verify(last,"punch",epoch)
            except ValueError:
                held[scenario]=last["reason"]
            else:
                raise AssertionError("Interrupted rehearsal passed: "+scenario)
    result=regress(package,facing_tools,old_tests,placement,controls,lua_libs,terminal_sink=capture)
    if len(passed)!=3 or len(held)!=8:
        raise AssertionError("One or more terminal scenarios were missed.")
    epoch=accepted["rehearsal"]["ends"][0]["epoch"]
    def duplicate_staff(doc):
        doc["rehearsal"]["ends"][0]["staff"]=doc["rehearsal"]["ends"][1]["staff"]
    def wrong_round(doc):
        doc["rehearsal"]["ends"][-1]["round"]=1
    def swapped_station(doc):
        doc["rehearsal"]["ends"][-1]["slot"]=3-doc["rehearsal"]["ends"][-1]["slot"]
    def missing_arrival(doc):
        doc["rehearsal"]["returns"].pop()
    def distant_arrival(doc):
        doc["rehearsal"]["returns"][0]["arrived"]["x"]+=2
    def wrong_epoch(doc):
        doc["rehearsal"]["ends"][-1]["epoch"]="other"
    rejected=[]
    for fault in (duplicate_staff,wrong_round,swapped_station,missing_arrival,distant_arrival,wrong_epoch):
        damaged=deepcopy(accepted);fault(damaged)
        try:
            verify(damaged,"punch",epoch)
        except (ValueError,KeyError):
            rejected.append(fault.__name__)
        else:
            raise AssertionError("The observer credited altered evidence: "+fault.__name__)
    from lupa.lua51 import LuaRuntime
    old=runpy.run_path(str(old_tests/"Test-Scene-Trial.py"))
    harness=old["pinned"](facing_tools/"Test-Cqc-Facing.lua",old["HARNESS_SHA"]).decode()
    setup=harness.partition("api.Start(roster,observations(),4,false,true)")[0]
    arm_suite=(old_tests/"Test-Scene-Trial.lua").read_text(encoding="utf8")
    marker="local last=assert(api.Snapshot().last,"
    if arm_suite.count(marker)!=1:
        raise ValueError("The original one-pass fixture changed.")
    lua=LuaRuntime(unpack_returned_tuples=True)
    mod=package/"core/GameDir/mod"
    lua.globals().read_module=lambda name:(mod/"nlab"/Path(name).name).read_text(encoding="utf-8-sig")
    lua.globals().read_adapter=lambda:(mod/"modules/NpcLife.lua").read_text(encoding="utf-8-sig")
    lua.globals().scenario="complete"
    arm=native_table(lua.execute(setup+"\n"+arm_suite.partition(marker)[0]+"\nreturn assert(api.Snapshot().last)"))
    arm_receipt=verify(arm,"arm_check",arm["rehearsal"]["ends"][0]["epoch"])
    return {"status":"OBSERVATION_CLASSIFIER_VERIFIED_OFFLINE","complete":passed,"onePassArmCheck":arm_receipt,
            "interrupted":held,"alteredReceiptsRejected":rejected,"realGameCaptured":False,
            "regression":result["cycles"]["animated_root"]}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("package","facing_tools","old_tests","placement","controls","lua_libs"):
        parser.add_argument(key,type=Path)
    print(json.dumps(run(**vars(parser.parse_args())),indent=2))
