"""Exercise the scene.25 gun counter with ordinary DD spectators at the two real viewing sites."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import sys


def change(text, before, after):
    if text.count(before) != 1:
        raise ValueError("Unexpected fixture section "+before[:80])
    return text.replace(before, after)


def exercise(native, project, work, destination):
    root=work.parent
    prior=root/"gun-rehearsal"
    runtime=root/"staff-identity/scene.25/core/GameDir/mod"
    tools=runpy.run_path(str(prior/"Run-Forward-Counter-Class.py"))
    prefix=tools["pinned"](native/tools["BASE_FIXTURE"][0],tools["BASE_FIXTURE"][1]).partition("local config=")[0]
    roster=tools["pinned"](native/tools["ROSTER_FIXTURE"][0],tools["ROSTER_FIXTURE"][1]).partition("local specs=")[0]
    prefix=change(prefix,"for id=1,4 do","for id=1,8 do")
    origin='  roster[id] = {id=id'
    prefix=change(prefix,origin,'''  if id>=5 then
    actors[id].x=6+(id-5)*3;actors[id].z=-31;actors[id].y=upper_deck and 8 or 0
  end
'''+origin)
    roster=change(roster,"local present,clockBase=4","local present,clockBase=8")
    roster=change(roster,'"fixture_dd_3","fixture_dd_4"}','"fixture_dd_3","fixture_dd_4","fixture_dd_5","fixture_dd_6","fixture_dd_7","fixture_dd_8"}')
    roster=change(roster,"autonomousSocial=false","autonomousSocial=true,trainingAudience=layout.trainingAudience")
    parent=(runtime/"modules/NpcLife.lua").read_text("utf-8-sig")
    start=parent.index(" local cue = cqcTraining and cqcTraining.AudienceCue()")
    end=parent.index(" local scheduledActions=core.Step(",start)
    normal_parent=parent[start:end]
    fixture=prior/"Exercise-Forward-Counter-Class.lua"
    receipt=json.loads((prior/"qa-class/FORWARD-COUNTER-CLASS.PRIVATE.json").read_bytes())
    body=tools["pinned"](fixture,receipt["fixtureSHA256"])
    needle="assert(api.Start(roster,observations(),4,false,true,\"gun_counter\"))"
    harness="""
local seatNames,targets,orders={},{},{}
for _,seat in ipairs(layout.trainingAudience) do
    for i,mark in ipairs(seat.directions) do seatNames[mark.route]={seat=seat.id,station=i} end
end
local apply=soldiers.ApplyLifeAction
soldiers.ApplyLifeAction=function(action,...)
    local target=action.target
    local place=target and seatNames[target.route]
    if place then
        assert(not moves[action.actor] and not info[action.actor].activityOwner)
        assert(action.kind=="move" or action.kind=="hold")
        if action.kind=="move" then
            targets[action.actor]=target
            orders[#orders+1]={id=action.actor,seat=place.seat,station=place.station}
        end
    end
    return apply(action,...)
end
local function ordinaryStep()
    local cqcTraining,NpcSoldiers=api,soldiers
    -- The normal registry assigns the provider name while combining the native roster.
    for _,row in ipairs(roster) do row.provider="soldiers" end
PARENT_CUE
    local a=Core.Step(world,(clockBase+now)%86400,now,observations(),{trainingCue=cue,audienceStaff=audienceStaff})
    for _,order in ipairs(a or {}) do api.CancelForAction(order);soldiers.ApplyLifeAction(order,now) end
end
local function walkSpectators()
    for id,target in pairs(targets) do
        local p=actors[id]
        local dx,dz=target.x-p.x,target.z-p.z
        local distance=math.sqrt(dx*dx+dz*dz)
        if distance>0 then
            local amount=math.min(distance,.05*1.4)/distance
            p.x=p.x+dx*amount;p.z=p.z+dz*amount
        end
    end
end
""".replace("PARENT_CUE", normal_parent)
    body=change(body,needle,harness+needle)
    step="for _,a in ipairs(Core.Step(world,(clockBase+now)%86400,now,observations()) or {}) do api.CancelForAction(a);soldiers.ApplyLifeAction(a,now) end"
    body=change(body,step,"ordinaryStep()")
    body=change(body,"now=tick*.05","now=tick*.05\n    walkSpectators()")
    body=change(body,"pending[#pending].due=now+spec.frames/30","pending[#pending].due=now+spec.frames/30+((walk.route.slot==2 and prior==19) and .8 or 0)")
    # Keep the original class assertions and then let the next ordinary world update
    # process the completed session and the four people's former patrols.
    body=change(body,"return {rounds=terminal.completedRounds",'''
now=now+.25;roster=soldiers.GetRoster();ordinaryStep()
local crowd=world.lastTrainingAudience or {}
if upper_deck then
    assert(#orders==0 and (crowd.invited or 0)==0,"A spectator on another deck received a route")
else
    assert(crowd.scene=="gun_counter" and crowd.invited==4 and crowd.arrived==4 and crowd.returned==4,
        "spectators invited/arrived/returned "..tostring(crowd.invited).."/"..tostring(crowd.arrived).."/"..tostring(crowd.returned))
    assert(crowd.turns>=2 and crowd.yielded==0,"Spectators did not follow station changes")
    for id=5,8 do
        assert(not world.actors[id].watchEpoch and world.actors[id].state~="WATCHING" and not info[id].activityOwner)
    end
end
return {spectatorOrders=#orders,invited=crowd.invited or 0,arrived=crowd.arrived or 0,
        turns=crowd.turns or 0,returned=crowd.returned or 0,rounds=terminal.completedRounds''')
    sys.path.insert(0,str(project.parent/"python-libs"))
    from lupa.lua51 import LuaRuntime
    results={}
    for name in ("on_deck","upper_deck"):
        lua=LuaRuntime(unpack_returned_tuples=True)
        lua.globals().read_module=lambda name:(runtime/"nlab"/name).read_text("utf-8-sig")
        lua.globals().read_provider=lambda:(runtime/"modules/NpcSoldiers.lua").read_text("utf-8-sig")
        lua.globals().read_counter_profile=lambda:(root/"staff-identity/handoff/ForwardCounterProfile.lua").read_text("utf-8-sig")
        lua.globals().scenario="forward_native_1";lua.globals().upper_deck=name=="upper_deck"
        result=tools["plain"](lua.execute(prefix+roster+body,name="@packaged-forward-counter-with-spectators"))
        assert result["cycles"]==2 and result["ends"]==80
        results[name]=result
    record={"cases":results,"nativeGameplay":False,"parentSha256":hashlib.sha256((runtime/"modules/NpcLife.lua").read_bytes()).hexdigest(),
            "scope":"Actual Lua spectator invitations, route requests, station changes and return to duty. Engine walking and completion are modeled."}
    with destination.open("x",encoding="utf8") as f:
        json.dump(record,f,indent=2,allow_nan=False);f.write("\n")
    print(json.dumps(results))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("native","project","work","destination"):
        parser.add_argument(key,type=Path)
    exercise(**vars(parser.parse_args()))
