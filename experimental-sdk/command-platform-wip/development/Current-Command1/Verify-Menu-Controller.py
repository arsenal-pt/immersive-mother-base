"""Exercise the real menu, NpcLife dispatch and two-station Lua using owned engine fixtures."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy

def read(path):
    return path.read_text(encoding="utf-8-sig")

def replace_once(text, old, new):
    if text.count(old)!=1:
        raise ValueError("Fixture changed: "+old[:80])
    return text.replace(old,new)

# Keep the shipped text dispatcher. Bind its private registry and training controller
# to the very same four-soldier world that the package fixture advances.
BIND = r'''
local sentMenus,framed,notices,modes={},{},{},{}
local inFrame,frames=false,0
local dispatch=NpcLife.Command
local function bind(fn, key, value)
    for i=1,60 do
        local name=debug.getupvalue(fn,i)
        if name==key then debug.setupvalue(fn,i,value);return end
        if not name then break end
    end
    error("missing NpcLife.Command dependency "..key)
end
bind(dispatch,"initialize",function()return true end)
bind(dispatch,"refreshAssemblyReservation",function()end)
bind(dispatch,"registryApi",{Collect=function()return roster,observations() end})
bind(dispatch,"cqcTraining",api)
NpcLife.Command=function(cmd,...) sentMenus[#sentMenus+1]=cmd;return dispatch(cmd,...) end
NpcLife.GetSnapshot=function()return {cqcTraining=api.Snapshot()} end
vars.playerCameraRotation={[0]=13,[1]=22}
TppUiCommand={AnnounceLogView=function(message)notices[#notices+1]=message end}
Player.SetAroundCameraManualMode=function(active)modes[#modes+1]=active end
Player.SetAroundCameraManualModeParams=function(params)
    assert(params.target and params.distance>=5.5);frames=frames+1
end
Player.UpdateAroundCameraManualModeParams=function()end
local sendBeforeMenu=GameObject.SendCommand
GameObject.SendCommand=function(id,c)
    if inFrame and c.id=="GetPosition" then framed[id]=true end
    return sendBeforeMenu(id,c)
end
local function updateView(t)
    inFrame=true;ImbActivities.Update({inGame=true,missionCanStart=true},t);inFrame=false
end
InfMenu.menuOn=true
if walked_drills then
    local scene=scenario=="forward_native_1" and "gun_counter" or "punch_counter"
    local function direct() return api.Start(roster,observations(),4,false,true,scene) end
    local muster={kind="MUSTER",ids={}}
    world.group=muster
    assert(not pcall(direct) and world.group==muster and not api.Snapshot().active,"muster reservation lost")
    world.group=nil
    world.assemblyReservation={owner="fixture inspection"}
    assert(not pcall(direct) and not api.Snapshot().active,"inspection reservation lost")
    world.assemblyReservation=nil
    world.group={kind="GATHERING",ids={}}
end
choice.OnChange(choice,1,0)
if walked_drills then assert(not world.group and api.Snapshot().active,notices[#notices] or "manual selection did not claim the available training area") end
assert(InfMenu.menuOn and #sentMenus==1,notices[#notices] or "selection closed the menu or failed to dispatch")
updateView(0)
assert(frames==0 and #modes==0 and vars.playerCameraRotation[1]==22,"a direct command took the camera")
ImbActivities.ImbWatchCurrent()
local function viewResult()
    assert(frames>0 and modes[1]==true and modes[#modes]==false,"spectator camera handoff")
    assert(vars.playerCameraRotation[0]==13 and vars.playerCameraRotation[1]==22,"player view was not restored")
    local people=0
    for id in pairs(framed) do assert(actors[id]);people=people+1 end
    assert(people==4,"camera missed a fighter: "..people)
    return {cameraSamples=frames,subjects=people,commands=sentMenus,cameraReleased=true}
end
'''

# First root yaw and native root travel for each authored kick section.
KICK_CLIP_ROOTS = {'kick_strike': {'yaw': -1.005769952979826, 'delta': [0.0, 0.0, 0.0]},
 'kick_watch': {'yaw': -1.005769952979826, 'delta': [0.0, 0.0, 0.0]},
 'kick_rise': {'yaw': -1.005769952979826, 'delta': [0.0, 0.0, 0.0]},
 'kick_return': {'yaw': -1.005769952979826, 'delta': [0.0, 0.0, 0.0]},
 'fall_strike': {'yaw': 1.4630080480698222,
                 'delta': [0.10199815034866333, -0.0035456663463264704, 0.6663548350334167]},
 'fall_watch': {'yaw': -1.1039688036344002,
                'delta': [-0.0029966235160827637, 0.00463365379255265, -0.007566690444946289]},
 'fall_rise': {'yaw': -1.4246491385049909,
               'delta': [-0.10027700301725417, 0.0070104863261803985, 0.08373641967773438]},
 'fall_return': {'yaw': 2.1312198775080944,
                 'delta': [0.0012754761846736073, -0.008098473772406578, -0.7425245642662048]}}

MONTAGE = r'''
local frameSpecs=assert(loadstring(read_frames()))()
local moving,terminal,seen,lastStationRoute={},{},{},{}
local move=soldiers.ApplyLifeAction
soldiers.ApplyLifeAction=function(a,...)
    local result=move(a,...)
    if a.kind=="move" and a.target and a.target.x then
        local pos=actors[a.actor]
        local target=a.target
        local entry
        if walked_drills and registeredWalks[target.route or ""] then
            local data=registeredWalks[target.route]
            if lastStationRoute[a.actor]==target.route then
                return result -- A native standing event already latched on this route does not replay.
            end
            if target.route:find("nlab_c1_kick",1,true) then assert(target.trainingCall==true,"kick return used relaxed patrol") end
            lastStationRoute[a.actor]=target.route
            assert(target.routePoint==0 and target.standingNode==1,"actor was sent straight to the standing node")
            assert((target.x-data.standing[1])^2+(target.z-data.standing[3])^2<.001^2,"route assigned to the wrong role")
            entry={x=data.entry[1],y=data.entry[2],z=data.entry[3]}
        end
        if walked_drills and target.route and target.route:find("nlab_c1_punch",1,true) then
            local dx,dz=0,0
            if target.route:find("s1_lead",1,true) then dx,dz=.003981,-.009595
            elseif target.route:find("s1_partner",1,true) then dx,dz=-.002791,.013050
            elseif target.route:find("s2_lead",1,true) then dx,dz=.000978,-.006825
            elseif target.route:find("s2_partner",1,true) then dx,dz=.010536,.066690 end
            target={x=target.x+dx,y=target.y,z=target.z+dz}
        end
        moving[a.actor]={target=target,entry=entry,start=now,x=pos.x,y=pos.y,z=pos.z}
    end
    return result
end
local send=GameObject.SendCommand
GameObject.SendCommand=function(id,c)
    local result=send(id,c)
    if c.id=="SpecialAction" and not c.isDisable then
        local spec=assert(frameSpecs[c.path],"missing owned frame count for "..tostring(c.path))
        assert(pending[#pending].command==c.commandId)
        pending[#pending].due=now+spec.frames/30
        local key=c.path:match("/nlab_p51_010040_dd_([^/]+)%.gani$")
        local clip=walked_drills and key and kickClipRoots[key]
        if clip then
            local dx,dy,dz=unpack(clip.delta)
            local yaw=c.startRot-clip.yaw
            pending[#pending].kickExit={x=c.startPos:GetX()+math.cos(yaw)*dx+math.sin(yaw)*dz,
                y=c.startPos:GetY()+dy,z=c.startPos:GetZ()-math.sin(yaw)*dx+math.cos(yaw)*dz}
        end
    end
    return result
end
-- MENU_SELECTION
for tick=1,20000 do
    now=tick*0.05
    for id,walk in pairs(moving) do
        local dt=now-walk.start
        local a,t=actors[id],walk.target
        local point={x=walk.x,y=walk.y,z=walk.z}
        local elapsed=dt
        if walk.entry then
            if dt<.50 then t=walk.entry else point=walk.entry;elapsed=dt-.50 end
        end
        local fraction=math.min(1,elapsed/(t==walk.entry and .50 or .70))
        a.x=point.x+(t.x-point.x)*fraction;a.y=point.y+(t.y-point.y)*fraction;a.z=point.z+(t.z-point.z)*fraction
        if fraction==1 and t==walk.target then moving[id]=nil end
    end
    for i=#pending,1,-1 do
        local e=pending[i]
        if e.due<=now+0.000001 then
            table.remove(pending,i)
            local events=InfMain.messageExecTable[hash("GameObject")]
            events=events and events[hash("SpecialActionEnd")]
            local callback=events and events.sender[e.id]
            if e.kickExit then
                local actor=actors[e.id];actor.x,actor.y,actor.z=e.kickExit.x,e.kickExit.y,e.kickExit.z
            end
            if callback then callback(e.id,0,e.command) end
        end
    end
    if tick%5==0 then
        soldiers.Update({inGame=true,missionCanStart=true},now);roster=soldiers.GetRoster()
        for _,order in ipairs(Core.SyncRoster(world,roster,now) or {}) do api.CancelForAction(order);soldiers.ApplyLifeAction(order,now) end
        for _,order in ipairs(Core.Step(world,(clockBase+now)%86400,now,observations()) or {}) do api.CancelForAction(order);soldiers.ApplyLifeAction(order,now) end
        api.Update(roster,observations())
        local last=api.Snapshot().last
        if last and not seen[last.epoch] then
            assert(last.state=="FINISHED" and last.cleanupComplete,last.rehearsal.." "..tostring(last.reason))
            assert(#last.pairSessions==2 and last.completedCycles==2 and last.completedRounds==4)
            if walked_drills then
                for _,station in ipairs(last.pairSessions) do
                    local child=station.last
                    local returns=child.armCycle and child.armCycle.walkedRecoveries or child.rehearsal.returns
                    if last.rehearsal=="punch_counter" then
                        local openings=assert(child.rehearsal.continuousStarts)
                        assert(#openings==8,"missing a standing-strike opening")
                        for _,cmd in ipairs(openings) do
                            local roleYaw=cmd.role=="initiator" and 0 or -2.20870468
                            assert(math.abs(cmd.heading-cmd.sceneHeading-roleYaw)<.00001,
                                   "standing-strike partner lost the first root rotation")
                            assert(cmd.heading==cmd.requestedYaw and math.abs(cmd.sourceRootYaw-roleYaw)<.00001)
                        end
                    end
                    local returned=0
                    local sideByStaff={}
                    for _,record in ipairs(returns or {}) do
                        if record.walkedReturn or record.settledAt then returned=returned+1 end
                        if record.walkedReturn then
                            assert(record.walkedReturn.middle and record.walkedReturn.approach and record.walkedReturn.goal,
                                   "the physical walk lost its registered approach or intermediate sample")
                        end
                        if last.rehearsal=="punch_counter" or last.rehearsal=="kick_cycle" then
                            local w=assert(record.walkedReturn);assert(w.middle and w.goal and w.approach)
                            local lane=assert(registeredWalks[w.route])
                            assert(w.outwardRoute and registeredWalks[w.outwardRoute] and w.outwardRoute~=w.route)
                            assert(w.outwardTurn and (w.outwardTurn.x-w.from.x)^2+(w.outwardTurn.z-w.from.z)^2>.35^2)
                            assert((w.arrived.x-lane.standing[1])^2+(w.arrived.z-lane.standing[3])^2<.075^2)
                            assert((w.approach.x-w.arrived.x)^2+(w.approach.z-w.arrived.z)^2>.40^2)
                            assert((w.approach.x-lane.entry[1])^2+(w.approach.z-lane.entry[3])^2<=.18^2)
                            local previous=sideByStaff[record.id]
                            assert(not previous or previous==w.route,"standing partners crossed onto the opposite physical side")
                            sideByStaff[record.id]=w.route
                            assert((w.arrived.x-record.holdAnchor.x)^2+(w.arrived.z-record.holdAnchor.z)^2<.000001)
                        end
                        if child.armCycle then
                            assert(record.middle and record.middleAt>=record.issuedAt and record.middleAt<=record.settledAt,
                                   "the arm-check reset missed its on-foot approach")
                            local dx,dz=record.arrived.x-record.from.x,record.arrived.z-record.from.z
                            assert(dx*dx+dz*dz>1,"the arm fighters did not exchange the registered sides")
                        end
                    end
                    assert(returned==6,last.rehearsal.." missed a soldier's walked return: "..returned)
                end
            end
            table.insert(terminal,{drill=last.rehearsal,rounds=last.completedRounds,cycles=last.completedCycles,matchedEnds=#last.sceneEnds})
            seen[last.epoch]=true
        end
    elseif api.kickHandoffPending then api.AdvanceCompletedKickAction() end
    updateView(now)
    if #terminal==4 then updateView(now+1);break end
end
assert(#terminal==4,tostring(#terminal).." classes complete; "..tostring(notices[#notices]))
for id=1,4 do assert(not info[id].activityOwner and not world.actors[id].activityOwner) end
return {classes=terminal,view=viewResult()}
'''

def run(native, project, game, handoff, scene23=None, movement_mod=None):
    work=Path(__file__).resolve().parent
    verify=runpy.run_path(str(work/"Verify-Immersive-Menu.py"))
    original=runpy.run_path(str(handoff/"gun-rehearsal/Run-Forward-Counter-Class.py"))
    env=original["pinned"](native/original["BASE_FIXTURE"][0],original["BASE_FIXTURE"][1]).partition("local config=")[0]
    roster=original["pinned"](native/original["ROSTER_FIXTURE"][0],original["ROSTER_FIXTURE"][1]).partition("local specs=")[0]
    addon=work/"ImbActivities.lua"
    results={}
    for label,root,button in (("current",scene23 or game,"ImbWatchMontage"),("forward_counter",handoff/"staff-identity/scene.25/core/GameDir/mod","ImbWatchDisarm")):
        lua,sources=verify["interpreter"](project.parent/"python-libs",root,game,addon)
        lua.globals().wantedButton="ImbActivities."+button
        lua.execute("choice=assert(InfMenu.GetOptionFromRef(wantedButton))")
        def module_text(folder, name):
            override = movement_mod/folder/name if movement_mod else None
            return read(override if override and override.is_file() else root/folder/name)
        lua.globals().read_module=lambda name:module_text("nlab",name)
        lua.globals().read_provider=lambda:module_text("modules","NpcSoldiers.lua")
        lua.globals().walked_drills=movement_mod is not None
        lua.globals().scenario="punch_native_1" if label=="current" else "forward_native_1"
        if label=="current":
            lua.globals().kickClipRoots=lua.table_from(KICK_CLIP_ROOTS,recursive=True)
            lua.globals().registeredWalks=lua.table_from(json.loads((work/"Drill-Approaches.json").read_bytes()),recursive=True)
            frames=native/"imb-punch-station-placement-20261120/Source-Motion-Frames.lua"
            lua.globals().read_frames=lambda:read(frames)
            body=replace_once(MONTAGE,"-- MENU_SELECTION",BIND)
        else:
            baseline=handoff/"gun-rehearsal"
            fixture=baseline/"Exercise-Forward-Counter-Class.lua"
            stamp=json.loads((baseline/"qa-class/FORWARD-COUNTER-CLASS.PRIVATE.json").read_bytes())
            assert hashlib.sha256(fixture.read_bytes()).hexdigest()==stamp["fixtureSHA256"]
            lua.globals().read_counter_profile=lambda:read(handoff/"staff-identity/handoff/ForwardCounterProfile.lua")
            if movement_mod:
                fixture=work/"Exercise-Walked-Counter.lua"
            body=replace_once(read(fixture),'assert(api.Start(roster,observations(),4,false,true,"gun_counter"))',BIND)
            body=replace_once(body,"    local status=api.Snapshot()","    updateView(now)\n    local status=api.Snapshot()")
            body=replace_once(body,"return {rounds=terminal.completedRounds","updateView(now+1)\nreturn {view=viewResult(),rounds=terminal.completedRounds")
        result=original["plain"](lua.execute(env+roster+body,name="@menu-to-packaged-"+label))
        results[label]=result
        print(label, json.dumps(result))
    return {"nativeGameplay":False,"menuSHA256":hashlib.sha256(addon.read_bytes()).hexdigest(),"results":results}

if __name__=="__main__":
    args=argparse.ArgumentParser(description=__doc__)
    for key in ("native","project","game","handoff","output"):
        args.add_argument("--"+key,type=Path,required=True)
    args.add_argument("--scene23", type=Path, help="Archived scene.23 mod directory for the original four-drill montage")
    args.add_argument("--movement-mod",type=Path,help="Staged mod directory with the walked role transitions")
    config=args.parse_args()
    result=run(config.native,config.project,config.game,config.handoff,config.scene23,config.movement_mod)
    config.output.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
