"""Check station and role continuity in game-compatible telemetry using the actual Lua controller."""
from pathlib import Path
from copy import deepcopy
import argparse
import json
import runpy

def run(package,facing,previous,placement,opening,reply,lua_libs):
    here=Path(__file__).resolve().parent
    observe=runpy.run_path(str(here/"Observe-Scene-Trial.py"))["terminal_evidence"]
    regress=runpy.run_path(str(here/"Test-Punch-Counter.py"))["run"]
    convert=runpy.run_path(str(previous/"Test-Scene-Observer.py"))["native_table"]
    accepted,interrupted={},{}
    example=None
    def capture(scenario,value):
        nonlocal example
        doc=convert(value);epoch=doc["rehearsal"]["openingEnds"][0]["epoch"]
        if scenario in ("animated_root","common_origin","role_entry"):
            accepted[scenario]=observe(doc,"punch_counter",epoch)
            if example is None:example=doc
        else:
            try:observe(doc,"punch_counter",epoch)
            except ValueError:interrupted[scenario]=doc["reason"]
            else:raise ValueError("Accepted interrupted session "+scenario)
    regress(package,facing,previous,placement,opening,reply,lua_libs,terminal_sink=capture)
    assert len(accepted)==3 and len(interrupted)==8
    epoch=example["rehearsal"]["openingEnds"][0]["epoch"]
    rejected=[]
    for why in ("missing_open","wrong_person","older_open","swapped_slot","wrong_motion","command_reused",
                "early_reply","different_starts","missing_observation","missing_return"):
        copy=deepcopy(example);trial=copy["rehearsal"];first=trial["openingEnds"][0]
        if why=="missing_open":trial["openingEnds"].pop()
        elif why=="wrong_person":first["staff"]+=1
        elif why=="older_open":first["epoch"]="previous"
        elif why=="swapped_slot":first["slot"]=3-first["slot"]
        elif why=="wrong_motion":first["path"]=trial["ends"][0]["path"]
        elif why=="command_reused":first["commandId"]=trial["ends"][0]["commandId"]
        elif why=="early_reply":first["replySentAt"]=first["receivedAt"]-.1
        elif why=="different_starts":
            pair=[r for r in trial["openingEnds"] if (r["slot"],r["round"])==(first["slot"],first["round"])]
            earliest=min(pair,key=lambda x:x["receivedAt"])
            earliest["replySentAt"]-=.1
        elif why=="missing_observation":del first["reportedPosition"]
        elif why=="missing_return":trial["returns"].pop()
        try:observe(copy,"punch_counter",epoch)
        except (ValueError,KeyError):rejected.append(why)
        else:raise ValueError("Accepted corrupted telemetry "+why)
    return dict(complete=accepted,interrupted=interrupted,alteredReceiptsRejected=rejected,nativeRun=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("package","facing","previous","placement","opening","reply","lua_libs","out"):p.add_argument(name,type=Path)
    a=vars(p.parse_args());out=a.pop("out");r=run(**a)
    with out.open("x",encoding="utf8") as f:json.dump(r,f,indent=2)
    print(len(r["complete"]),"success cases,",len(r["interrupted"]),"interruptions,",len(r["alteredReceiptsRejected"]),"damaged receipts rejected")
