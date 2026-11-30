"""Run the ordinary soldier provider and CQC command while optional spectators walk, turn and disperse."""
from pathlib import Path
import hashlib
import json
import runpy
import sys

FIXTURE = "f6c34135f6d5a11ea86dec29fb56d586233082a2c9651f887209366304d7c86e"
ENGINE = "744094559e946754288633f3148b3b110d55a00e8a42d8da984a92945f0fcfdd"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def change(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Missing original fixture section: " + old[:80])
    return text.replace(old, new)


def json_table(value):
    if not hasattr(value, "items"):
        return value
    items = [(key, json_table(val)) for key, val in value.items()]
    if items and set(k for k, _ in items) == set(range(1, len(items) + 1)):
        return [dict(items)[i] for i in range(1, len(items) + 1)]
    return dict(items)


def fixture_text(parent_fixture, engine):
    if sha(parent_fixture) != FIXTURE or sha(engine) != ENGINE:
        raise ValueError("Expected the verified game-command fixture")
    prefix = engine.read_text("utf-8-sig").split("local soldiers = {", 1)[0]
    body = parent_fixture.read_text("utf-8")
    body = change(body, "for id=1,5 do", "for id=1,staff_count do")
    body = change(body, ' counts[id]={starts=0,ends=0,holding=0}', '''
 if id>=5 then
  actors[id].x=6+(id-5)*3
  actors[id].y=test_case=="upper_deck" and 8 or 0
  actors[id].z=-31
 end
 counts[id]={starts=0,ends=0,holding=0}''')
    body = change(body, 'if cmd.id=="SetSneakRoute"then', '''
 if id>=5 and (cmd.id=="SpecialAction" or cmd.id=="SetUnarmed") then
  error("Spectator received fighter commands")
 end
 if cmd.id=="SetSneakRoute"then''')
    body = change(body, 'navigation[id]=route_dest[cmd.route]', '''
   local row=routesSent[#routesSent]
   row.x,row.y,row.z=actors[id].x,actors[id].y,actors[id].z
   row.staff=actors[id].staff
   navigation[id]=route_dest[cmd.route]
   if test_case=="unreachable" and id==8 then navigation[id]=nil end''')
    body = change(body, 'local last,firstMuster,terminalAt','local last,firstMuster,terminalAt\nlocal displacedId,priorStaff,changedAt')
    body = change(body, '  if snap.group and snap.group.kind=="MUSTER"', '''
  if not displacedId and snap.trainingAudience and now>=9 then
   for _,member in ipairs(snap.trainingAudience.members)do
    if member.arrived and (test_case=="manual_order" or test_case=="new_identity" or test_case=="foreign_owner")then
     displacedId,priorStaff,changedAt=member.id,actors[member.id].staff,now
     if test_case=="manual_order"then
      NpcLife.Request({kind="native_duty",duty="patrol",actors={member.id},reason="player requested patrol"},now)
     elseif test_case=="new_identity"then
      actors[member.id].staff=priorStaff+400
     else
      -- A foreign provider now owns this physical actor. It is the only source of truth for this seat.
      NpcSoldiers.GetNativeInfo()[member.id].activityOwner="fixture_external_owner"
     end
     break
    end
   end
  end
  if snap.group and snap.group.kind=="MUSTER"''')
    body = change(body, 'phaseAtBell=table.concat(atBell,",")','audience=snap.lastTrainingAudience,displacedId=displacedId,priorStaff=priorStaff,changedAt=changedAt,\n phaseAtBell=table.concat(atBell,",")')
    return prefix + body


def run(package, seats_path, parent_fixture, engine, libraries, helpers_path, routes, phases, destination, baseline=False):
    sys.path.insert(0, str(libraries))
    from lupa.lua51 import LuaRuntime
    payload = fixture_text(parent_fixture, engine)
    files = {f.name:f for f in (package/"core/GameDir/mod").glob("*/*.lua")}
    if len(files) != 21:
        raise ValueError("Incomplete game-script package")
    paths = json.loads(routes.read_bytes())
    if sha(Path(paths["decodedRouteFile"])) != paths["decodedRouteSha256"]:
        raise ValueError("Fighter approach routes changed")
    helpers = runpy.run_path(str(helpers_path))
    points, targets = helpers["positions"](paths, json.loads(phases.read_bytes()), "animated_root")
    geometry = json.loads(seats_path.read_bytes())
    seats = geometry["seats"]
    route_seats = {}
    for seat in seats:
        position = {k:seat[k] for k in "xyz"}
        for idx, direction in enumerate(seat["routes"], 1):
            name = direction["name"]
            targets[name] = dict(position)
            route_seats[name] = (seat["id"], idx, position)
    def execute(name, count=8, bell=None):
        runtime = LuaRuntime(unpack_returned_tuples=True)
        api = runtime.globals()
        api.read_module = lambda key: files[key].read_text("utf-8-sig")
        api.read_optional = lambda key: files[key].read_text("utf-8-sig") if key in files else None
        api.proof_points = runtime.table_from(points, recursive=True)
        api.route_dest = runtime.table_from(targets, recursive=True)
        api.test_drill = True
        api.staff_count = count
        api.test_case = name
        api.initial_clock = (bell * 3600 - 8) if bell else (12 * 3600)
        api.expected_bell = 8 if bell else -1
        row = json_table(runtime.execute(payload))
        events = row.pop("routeTrace")
        turns = []
        navigation_retries = []
        by_actor = {}
        for e in events:
            if e["route"] not in route_seats:
                continue
            assert e["id"] > 4 and not e["owned"], "A fighter was assigned to an audience seat"
            seat, station, xyz = route_seats[e["route"]]
            key = (e["id"], e["staff"])
            if key in by_actor:
                prev_seat, prev_station = by_actor[key]
                assert prev_seat == seat
                if prev_station == station:
                    assert name == "unreachable" and e["id"] == 8 and max(abs(e[k]-xyz[k]) for k in "xyz") > .42
                    navigation_retries.append(dict(id=e["id"], time=e["time"], route=e["route"]))
                    continue
                assert max(abs(e[k]-xyz[k]) for k in "xyz") <= 0.42, "Reorientation began away from the viewing mark"
                turns.append(dict(id=e["id"], staff=e["staff"], time=e["time"], seat=seat, station=station))
            by_actor[key] = seat, station
        row["observedApproaches"] = len(by_actor)
        row["navigationRetriesWhileAway"] = navigation_retries
        row["turnCommandsAtTheSameMark"] = turns
        row["musterOrdersByTraineeOrSpectator"] = {
            str(i):sum(e["id"]==i and "muster" in e["route"] for e in events) for i in range(1,count+1)}
        row["physicalRoster"] = count
        if "displacedId" in row:
            row["ordersToPriorIdentityAfterChange"] = [dict(time=e["time"],route=e["route"]) for e in events
                if e["id"]==row["displacedId"] and e["time"] > row["changedAt"] and e["staff"]==row["priorStaff"]]
        return row
    if baseline:
        sample=execute("baseline")
        assert sample["rounds"]==4 and sample["cycles"]==2 and sample["observedApproaches"]==0 and "audience" not in sample
        results={"baseline":sample}
    else:
        results={name: execute(name,count,bell) for name,count,bell in [
            ("ordinary",8,None),("fighters_only",4,None),("upper_deck",8,None),("unreachable",8,None),
            ("morning_muster",8,6),("evening_muster",8,18),("manual_order",8,None),
            ("new_identity",8,None),("foreign_owner",8,None)]}
        for name,row in results.items():
            scheduled = name.endswith("_muster")
            assert row["cleanup"] and row["rounds"]==(1 if scheduled else 4), name
            assert row["cycles"]==(0 if scheduled else 2) and row["starts"]==row["ends"]==(16 if scheduled else 64), name
            assert row["remainingLogicalOwners"]==row["foreignRoutesWhileOwned"]==row["retainedUnarmed"]==0, name
            summary = row["audience"]
            assert summary["members"]=={} and summary["invited"]==row["observedApproaches"], name
            assert summary["turns"]==len(row["turnCommandsAtTheSameMark"]), name
            if name in ("fighters_only","upper_deck"):
                assert summary["invited"]==0, name
            elif scheduled:
                assert summary["invited"]==4 and summary["yielded"]==4, name
                assert all(v==1 for v in row["musterOrdersByTraineeOrSpectator"].values()), name
            elif name=="unreachable":
                assert summary["invited"]==4 and summary["arrived"]==3 and summary["returned"]==4, name
            elif name=="ordinary":
                assert summary["invited"]==summary["arrived"]==summary["returned"]==4, name
                assert len({t["id"] for t in row["turnCommandsAtTheSameMark"]})==4, name
            elif name=="new_identity":
                assert summary["yielded"]>=1 and not row["ordersToPriorIdentityAfterChange"], name
            else:
                assert summary["invited"]==4 and summary["yielded"]>=1, name
                assert not any(e["route"] in route_seats for e in row["ordersToPriorIdentityAfterChange"]), name
    report=dict(simulatedEngine=True,nativeGameplay=False,sourceModules={k:sha(files[k]) for k in
                ["NativeCqcTraining.lua","NpcLifeCore.lua","NpcLife.lua","LifeLayout.lua","NpcSoldiers.lua"]},
                routeSeatMapSha256=sha(seats_path),results=results)
    with destination.open("x",encoding="utf-8") as dest:
        json.dump(report,dest,indent=2)
    print({k:(v["rounds"],v["cycles"],v["observedApproaches"],len(v["turnCommandsAtTheSameMark"])) for k,v in results.items()})


if __name__ == "__main__":
    argv = sys.argv[1:]
    baseline = argv[-1] == "--baseline"
    run(*(Path(a).resolve() for a in (argv[:-1] if baseline else argv)), baseline=baseline)
