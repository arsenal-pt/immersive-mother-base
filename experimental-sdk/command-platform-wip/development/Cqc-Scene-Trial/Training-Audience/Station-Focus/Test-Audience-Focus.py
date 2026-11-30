"""Exercise spectator routes while two real Lua station controllers finish at different times."""
from pathlib import Path
import argparse
import hashlib
import json
import math
import runpy
import struct
import sys


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def once(text, before, after):
    if text.count(before) != 1:
        raise ValueError("Unexpected fixture at " + before[:100])
    return text.replace(before, after)


def native_routes(bank_path, lookup_path, marks):
    if sha(bank_path)!="245256c9f5314c78619bec04da4e90fc2442f0c152483724f44a112297568cac":
        raise ValueError("Unexpected scene.20 native route bank")
    if sha(lookup_path)!="61544141adc5f9348afdc41236a895a5339746ca165cb1c49a5cd556053647d4":
        raise ValueError("Changed kick route name and hash evidence")
    refs={m["name"]:m for m in json.loads(lookup_path.read_bytes())["routes"]}
    bank=bank_path.read_bytes()
    magic,version,count,names,definitions,*_=struct.unpack_from("<4sHH5I",bank)
    assert (magic,version,count)==(b"ROUT",3,744)
    ids=struct.unpack_from(f"<{count}I",bank,names)
    stations=[]
    for s in marks["stations"]:
        pair={}
        for side in ("initiator","receiver"):
            name=s[side+"Route"]
            ref=refs[name]
            ordinal=ids.index(ref["hash"])
            base=definitions+ordinal*16
            nodes,_,_,length,_=struct.unpack_from("<3I2H",bank,base)
            assert length==2
            points=[struct.unpack_from("<3f",bank,base+nodes+12*i) for i in range(length)]
            assert max(abs(a-ref[k]) for a,k in zip(points[0],"xyz"))<0.00001
            pair[side]={"name":name,"nodes":points}
        stations.append(pair)
    return stations


def kick_geometry(marks, routes):
    delta = marks["receiverMinusInitiatorAtOpening"]
    cuts = {role: [x for x in marks["cuts"] if x["role"] == role] for role in ("kick", "fall")}
    goals, rounds = {}, {}
    for round_number in range(1, 5):
        stations = {}
        for slot, pair in enumerate(routes, 1):
            for side in ("initiator", "receiver"):
                mark = pair[side]
                goals[mark["name"]] = dict(zip("xyz", mark["nodes"][0]))
            walking = [pair[side]["nodes"][0] for side in ("initiator", "receiver")]
            first, second = walking if round_number % 2 else reversed(walking)
            yaw = math.atan2(second[0]-first[0], second[2]-first[2]) - math.atan2(delta[0], delta[2])
            station = {}
            for role, mark in (("kick", first), ("fall", second)):
                def endpoint(cut):
                    x, y, z = cut["sectionEndRelativeToWalkedMark"]
                    return dict(x=mark[0]+math.cos(yaw)*x+math.sin(yaw)*z, y=mark[1]+y,
                                z=mark[2]-math.sin(yaw)*x+math.cos(yaw)*z)
                station[role] = {"mark": dict(zip("xyz", mark)), "sections": [{"end":endpoint(c)} for c in cuts[role]]}
            stations[slot] = station
        rounds[round_number] = stations
    return rounds, goals


def fixture(project, evidence):
    helpers = runpy.run_path(str(project/"Cqc-Scene-Trial/Training-Audience/Test-Training-Audience.py"))
    engine = evidence/"imb-cqc-facing-20261118/Test-Cqc-Facing.lua"
    source = helpers["fixture_text"](project/"Cqc-Scene-Trial/Training-Handoff/Test-Training-Duty-Changes.lua", engine)
    source = once(source, 'actors[id].y=test_case=="upper_deck" and 8 or 0',
                  'actors[id].y=join_late and 8 or 0')
    source = once(source, 'message.isReturn=index==4', '''message.isReturn=index==4
 if index and slot==slow_station then message.due=message.due+.70 end''')
    marker='  if not displacedId and snap.trainingAudience and now>=9 then'
    source=once(source, marker, '''  local training=snap.cqcTraining.active
  if training and training.pairSessions then
   local one,two=training.pairSessions[1],training.pairSessions[2]
   local single
   if one.active and two.last and not two.active and two.last.cleanupComplete then single=1 end
   if two.active and one.last and not one.active and one.last.cleanupComplete then single=2 end
   if single then
    report_focus(now,single,snap.trainingAudience and snap.trainingAudience.members or {})
    if join_late then
     -- The fixture streams optional staff onto this deck only after the first pair is back on duty.
     for id=5,8 do
      if actors[id].y==8 then
       local mark=watch_entrances[id-4]
       actors[id].x,actors[id].y,actors[id].z=mark.x,mark.y,mark.z+.55
      end
     end
    end
   end
  end
'''+marker)
    return helpers["json_table"], source


def run(args):
    parent, project, evidence = args.parent, args.project, args.evidence
    sys.path.insert(0,str(project.parent/"python-libs"))
    from lupa.lua51 import LuaRuntime
    plain, source = fixture(project,evidence)
    modules = {f.name:f for f in (parent/"core/GameDir/mod").glob("*/*.lua")}
    assert len(modules)==21
    if args.overlay:
        for name in ("NpcLifeCore.lua","NativeCqcTraining.lua"):
            modules[name]=args.overlay/name
    inputs=evidence/"imb-command-station-clocks-20261120"
    marks_file=inputs/"native-handoff/KICK-HANDOFF-MARKS.PRIVATE.json"
    assert sha(marks_file)=="0883277d35b693a400437b826c4dbdde1e537ce6da70c3da70edf0a8879c1c43"
    marks=json.loads(marks_file.read_bytes())
    routes=native_routes(args.routes,evidence/"mbkickroutes/verified/ROUTE-READBACK.PRIVATE.json",marks)
    points,goals=kick_geometry(marks,routes)
    seats=json.loads((parent/"AUDIENCE-SEATS.PRIVATE.json").read_bytes())["seats"]
    seat_routes={}
    for seat in seats:
        for route in seat["routes"]:
            name=route["name"]
            goals[name]={axis:seat[axis] for axis in "xyz"}
            seat_routes[name]=(seat["id"],route["station"],goals[name])
    assert len(seat_routes)==8
    report={"gameplay":False,"engine":"Lua 5.1; actual provider, roster, life update and independent Command stations; engine movement and messages simulated.",
            "scripts":{k:sha(modules[k]) for k in ("NativeCqcTraining.lua","NpcLifeCore.lua","NpcLife.lua","NpcSoldiers.lua","LifeLayout.lua")},
            "cases":{}}
    with args.output.open("x",encoding="utf-8") as dest:
        try:
            for slow in (1,2):
                for late in (False,True):
                    name=("late" if late else "already_watching")+"_"+str(slow)
                    samples=[]
                    runtime=LuaRuntime(unpack_returned_tuples=True)
                    api=runtime.globals()
                    api.read_module=lambda key:modules[key].read_text(encoding="utf-8-sig")
                    api.read_optional=lambda key:modules[key].read_text(encoding="utf-8-sig") if key in modules else None
                    api.proof_points=runtime.table_from(points,recursive=True)
                    api.route_dest=runtime.table_from(goals,recursive=True)
                    api.watch_entrances=runtime.table_from([{k:s[k] for k in "xyz"} for s in seats],recursive=True)
                    api.test_drill=True; api.staff_count=8; api.test_case="focus"; api.initial_clock=12*3600
                    api.expected_bell=-1; api.join_late=late; api.slow_station=slow
                    api.report_focus=lambda tm,slot,members: samples.append((round(tm,3),int(slot),list((plain(members) or []))))
                    row=plain(runtime.execute(source))
                    assert samples and {s[1] for s in samples}=={slow}, (name,"missing independent finish")
                    split,until=samples[0][0],samples[-1][0]
                    assert until-split>=4, (name,split,until)
                    snapshot=row["audience"]
                    assert row["cleanup"] and row["state"]=="FINISHED" and row["rounds"]==4 and row["cycles"]==2
                    assert row["starts"]==row["ends"]==64 and row["retainedUnarmed"]==row["remainingLogicalOwners"]==0
                    assert snapshot["invited"]==snapshot["arrived"]==snapshot["returned"]==4 and not snapshot["members"],(name,snapshot)
                    errors=[]; changes=[]; by_actor={}
                    for order in row["routeTrace"]:
                        if order["route"] not in seat_routes:continue
                        sid,focus,xyz=seat_routes[order["route"]]
                        actor=order["id"]
                        assert 5<=actor<=8 and order["staff"]==100+actor and not order["owned"]
                        previous=by_actor.get(actor)
                        if previous:
                            assert previous[0]==sid and previous[1]!=focus, (name,"repeated route",order)
                            assert max(abs(order[k]-xyz[k]) for k in "xyz")<=.42,(name,"turned before reaching mark",order)
                        if late and order["time"]>=split and focus!=slow and not previous:
                            errors.append({"time":order["time"],"actor":actor,"problem":"invited facing the cleared station"})
                        if split+1.1<=order["time"]<=until and focus!=slow:
                            errors.append({"time":order["time"],"actor":actor,"problem":"ordered to look at the cleared station"})
                        changes.append({"time":round(order["time"],3),"actor":actor,"seat":sid,"focus":focus,"first":previous is None})
                        by_actor[actor]=(sid,focus)
                    assert len(by_actor)==4
                    final=samples[-1][2]
                    assert len(final)==4 and all(m["arrived"] for m in final), (name,final)
                    for m in final:
                        if m["station"]!=slow:
                            errors.append({"actor":m["id"],"problem":"still watching the cleared station"})
                    report["cases"][name]={"remainingStation":slow,"onlyOneActiveSeconds":[split,until],
                                          "routes":changes,"lastObservedViewers":final,"issues":errors,"roundsPerPair":4,
                                          "roleCyclesPerPair":2,"returned":snapshot["returned"],"turns":snapshot["turns"]}
            if args.baseline:
                assert all(c["issues"] for c in report["cases"].values()),"expected pre-fix behavior"
            else:
                assert all(not c["issues"] for c in report["cases"].values()),"spectators still face a cleared station"
            report["passed"]=True
        except Exception as exc:
            report["error"]=str(exc)
            raise
        finally:
            json.dump(report,dest,indent=2)
    print({k:(len(v["issues"]),v["onlyOneActiveSeconds"],v["returned"]) for k,v in report["cases"].items()})


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("project","evidence","parent","routes","output"):
        parser.add_argument("--"+name,required=True,type=Path)
    parser.add_argument("--overlay",type=Path)
    parser.add_argument("--baseline",action="store_true")
    run(parser.parse_args())
