"""Exercise three-beat native observation against real Lua controller outputs and damaged variants."""
from pathlib import Path
import argparse
from copy import deepcopy
import json
import runpy

def run(package,facing,previous,placement,opening,reply,returns,lua_libs,observer_path,suite_path):
    mod=runpy.run_path(str(observer_path))
    observe=mod["terminal_evidence"];expected=mod["RETURN_CONTROLLER"]
    suite=runpy.run_path(str(suite_path))["run"]
    convert=runpy.run_path(str(previous/"Test-Scene-Observer.py"))["native_table"]
    complete={};interrupted={};examples=[]
    def capture(name,last):
        if not isinstance(last,dict):last=convert(last)
        trial=last["rehearsal"]
        epoch=(trial["openingEnds"] or trial["ends"])[0]["epoch"]
        if last["state"]=="FINISHED":
            evidence=observe(last,"punch_counter",epoch,expected)
            assert evidence["openingRoleEnds"]==evidence["replyRoleEnds"]==evidence["standingReturnEnds"]==16
            assert evidence["verifiedSwapArrivals"]==12 and evidence["cycles"]==2 and evidence["visualReview"]=="pending"
            complete[name]=evidence
            if not examples:examples.append((last,epoch))
        else:
            try:observe(last,"punch_counter",epoch,expected)
            except (ValueError,KeyError,TypeError):interrupted[name]=last["reason"]
            else:raise AssertionError("Accepted interrupted rehearsal "+name)
    suite(package,facing,previous,placement,opening,reply,returns,lua_libs,terminal_sink=capture)
    assert {"animated_root","common_origin","role_entry"}<=set(complete) and len(interrupted)>=6
    sample,epoch=examples[0]
    failures=[]
    for fault in ("missing_response","old_two_beat_graph","wrong_staff","wrong_station","repeat_command","early_return",
                  "different_pair_start","missing_station_position","out_of_order","wrong_return_clip","missing_final","missing_arrival"):
        last=deepcopy(sample);t=last["rehearsal"];actor=t["replyEnds"][0]
        if fault=="missing_response":t["replyEnds"].pop()
        elif fault=="old_two_beat_graph":del t["replyEnds"]
        elif fault=="wrong_staff":actor["staff"]=-1
        elif fault=="wrong_station":actor["slot"]=3-actor["slot"]
        elif fault=="repeat_command":actor["commandId"]=t["openingEnds"][0]["commandId"]
        elif fault=="early_return":actor["returnSentAt"]=actor["receivedAt"]-.05
        elif fault=="different_pair_start":
            partner=next(r for r in t["replyEnds"] if r["slot"]==actor["slot"] and r["round"]==actor["round"] and r["id"]!=actor["id"])
            actor["returnSentAt"]=partner["returnSentAt"]+.001
        elif fault=="missing_station_position":del actor["reportedPosition"]
        elif fault=="out_of_order":actor["receivedAt"]=actor["sentAt"]-1.
        elif fault=="wrong_return_clip":t["ends"][0]["path"]=t["replyEnds"][0]["path"]
        elif fault=="missing_final":t["ends"].pop()
        else:t["returns"].pop()
        try:observe(last,"punch_counter",epoch,expected)
        except (ValueError,KeyError,TypeError):failures.append(fault)
        else:raise AssertionError("Accepted corrupt terminal "+fault)
    return dict(complete=complete,interrupted=interrupted,modifiedReceiptsRejected=failures,controller=expected,nativeRun=False)
if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ("package","facing","previous","placement","opening","reply","returns","lua_libs","observer_path","suite_path","out"):ap.add_argument(k,type=Path)
    args=vars(ap.parse_args());out=args.pop("out");result=run(**args)
    with out.open("x",encoding="utf8") as f:json.dump(result,f,indent=2)
    print(len(result["complete"]),"accepted simulations,",len(result["interrupted"]),"interruptions,",len(result["modifiedReceiptsRejected"]),"corrupt receipts rejected.")
