-- Public four-person manual class. The real roster, session owners, message bus and controller run.
-- Only the engine's ordinary walking, positions, and motion-complete callbacks are modeled.
local profile=assert(loadstring(read_counter_profile(),"@ForwardCounterProfile.lua"))()
local paths, routes, moves, plays, byCommandId, received = {},{},{},{},{},{}
local stationFor, maxHandoff, wrongEnds = {},0,0
local trips,released={},{}
for idx,action in ipairs(profile.actions) do
    for _,side in ipairs({"A","B"}) do
        local clip=action[side]
        paths[clip.path]={index=idx,side=side,frames=action.frames,sourceRole=clip.sourceRole,clip=clip}
    end
end
for index,station in ipairs(profile.stations) do
    for _,side in ipairs({"A","B"}) do
        local spot=station[side]
        routes[spot.route]={slot=index,side=side,mark=spot.mark,heading=spot.walkHeading}
    end
end
local function close(p,q)
    return math.abs(p.x-q.x)<.00001 and math.abs(p.y-q.y)<.00001 and math.abs(p.z-q.z)<.00001
end
local function rootAt(route,offset)
    local c,s=math.cos(route.heading),math.sin(route.heading)
    return {x=route.mark.x+c*offset.x+s*offset.z,y=route.mark.y+offset.y,
            z=route.mark.z-s*offset.x+c*offset.z}
end
local function nearEntry(p,q)
    return math.abs(p.x-q.x)<.003 and math.abs(p.y-q.y)<.003 and math.abs(p.z-q.z)<.003
end
local function listener(id)
    local message=InfMain.messageExecTable[hash("GameObject")]
    message=message and message[hash("SpecialActionEnd")]
    return message and message.sender[id]
end
local oldAction=soldiers.ApplyLifeAction
soldiers.ApplyLifeAction=function(action,...)
    local target=action.target
    if action.kind=="move" and target and routes[target.route] then
        local id=action.actor
        if moves[id] then
            assert(released[id] and moves[id].arrived and moves[id].route.side~=routes[target.route].side,"missing release or physical role swap")
            assert(stationFor[id]==routes[target.route].slot,"changed training station")
        end
        assert(target.trainingCall==(moves[id]==nil),"wrong arrival pace")
        trips[id]=(trips[id] or 0)+1;released[id]=nil
        local site=routes[target.route]
        assert(target.routePoint==0 and close(target,site.mark))
        moves[id]={from=point(actors[id]),route=site,issued=now}
        stationFor[id]=site.slot
    end
    return oldAction(action,...)
end
local send=GameObject.SendCommand
GameObject.SendCommand=function(id,cmd)
    assert(cmd.id~="SetPosition" and cmd.id~="SetRotation" and cmd.id~="Warp","explicit position override")
    if cmd.id=="SpecialAction" and cmd.isDisable then released[id]=true end
    if cmd.id~="SpecialAction" or cmd.isDisable then return send(id,cmd) end
    local spec=assert(paths[cmd.path],"played an unexpected setup or recovery")
    local walk=assert(moves[id])
    local rebased=walk.route.slot==1 and walk.route.side=="B" and spec.index==4
    local last=received[id]
    local atEntry=rebased and last and nearEntry(actors[id],last.finish) or nearEntry(actors[id],rootAt(walk.route,spec.clip.entry))
    assert(walk.arrived and atEntry,
           "motion started away from its observed entry")
    local prior=plays[id] or 0
    local expected=prior%4+1
    assert(spec.index==expected and spec.side==walk.route.side)
    assert(cmd.startFrame==0 and cmd.interpFrame==(expected==1 and 6 or 0))
    assert(cmd.playSpeed==nil or cmd.playSpeed>0)
    assert(cmd.startRot==profile.stations[walk.route.slot].heading and cmd.commandId and not byCommandId[cmd.commandId])
    local p={x=cmd.startPos:GetX(),y=cmd.startPos:GetY(),z=cmd.startPos:GetZ()}
    assert(close(p,walk.route.mark),"animation origin jumped")
    if prior>0 then
        local last=0
        for actor,slot in pairs(stationFor) do
            if slot==walk.route.slot then
                local ack=assert(received[actor])
                assert(ack.ordinal==prior,"motion advanced before partner's current end")
                last=math.max(last,ack.at)
            end
        end
        if expected~=1 then maxHandoff=math.max(maxHandoff,now-last) end
    end
    plays[id]=prior+1
    local item={id=id,ordinal=prior+1,at=now,finish=rootAt(walk.route,spec.clip.finish)}
    if walk.route.slot==1 and walk.route.side=="B" and spec.index==3 then
        -- Captured Command 1 receiver displacement, epoch gun_435083_1.
        item.finish={x=walk.route.mark.x+.036003112793,y=walk.route.mark.y,z=walk.route.mark.z-.063262939454}
    end
    byCommandId[cmd.commandId]=item
    local ok=send(id,cmd)
    assert(pending[#pending].command==cmd.commandId)
    pending[#pending].due=now+spec.frames/30
    return ok
end
local function approach(id,m)
    if m.arrived then return end
    local age=now-m.issued
    local dst=m.route.mark
    local sx,cz=math.sin(m.route.heading),math.cos(m.route.heading)
    local p=actors[id]
    if age<=1 then
        local tx,tz=dst.x-.6*sx,dst.z-.6*cz
        p.x=m.from.x+(tx-m.from.x)*age;p.y=m.from.y+(dst.y-m.from.y)*age;p.z=m.from.z+(tz-m.from.z)*age
    else
        local left=math.max(0,.6-(age-1)*.5)
        local arc=0
        if trips[id]==1 and m.route.slot==1 and m.route.side=="B" then
            -- The receiver entered the lane at 0.594 m, then curved by 0.155 m.
            arc=math.max(0,math.min(.155,(.6-left)*1.2,left*.58))
        elseif trips[id]>1 and m.route.side=="A" then
            -- The Command 1 return visited the entry, then curved sideways by about 11 cm.
            arc=math.max(0,math.min(.115,(.6-left)*.8,left*3))
        end
        p.x=dst.x-left*sx+arc*cz;p.y=dst.y;p.z=dst.z-left*cz-arc*sx
        if left==0 then m.arrived=now end
    end
end
assert(api.Start(roster,observations(),4,false,true,"gun_counter"))
local initial=api.Snapshot()
assert(initial.active and initial.active.rehearsal=="gun_counter" and #initial.active.pairSessions==2)
local terminal
for tick=1,2500 do
    now=tick*.05
    for id,m in pairs(moves) do approach(id,m) end
    for i=#pending,1,-1 do
        local e=pending[i]
        if e.due<=now+1e-8 then
            table.remove(pending,i)
            local item=assert(byCommandId[e.command])
            local actor=actors[e.id]
            actor.x,actor.y,actor.z=item.finish.x,item.finish.y,item.finish.z
            local cb=assert(listener(e.id))
            cb(e.id,0,e.command+991)
            wrongEnds=wrongEnds+1
            cb(e.id,0,e.command)
            received[e.id]={at=now,ordinal=item.ordinal,finish=item.finish}
            cb(e.id,0,e.command)
        end
    end
    if tick%5==0 then
        soldiers.Update({inGame=true,missionCanStart=true},now)
        roster=soldiers.GetRoster()
        for _,a in ipairs(Core.SyncRoster(world,roster,now) or {}) do api.CancelForAction(a);soldiers.ApplyLifeAction(a,now) end
        for _,a in ipairs(Core.Step(world,(clockBase+now)%86400,now,observations()) or {}) do api.CancelForAction(a);soldiers.ApplyLifeAction(a,now) end
        api.Update(roster,observations())
    elseif api.kickHandoffPending then
        api.AdvanceCompletedKickAction()
    end
    local status=api.Snapshot()
    if not status.active then terminal=status.last;break end
end
assert(terminal and terminal.state=="FINISHED","manual class outcome "..tostring(terminal and terminal.reason))
assert(terminal.cleanupComplete and terminal.completedRounds==4 and terminal.completedCycles==2)
assert(#terminal.actionStarts==64 and #terminal.sceneEnds==64)
local stationResults={}
for i,s in ipairs(terminal.pairSessions) do
    local v=s.last
    assert(v.state=="FINISHED" and v.cleanupComplete and v.completedCycles==2 and v.completedRounds==4)
    assert(v.forwardGun and #v.forwardGun.starts==32 and #v.forwardGun.ends==32 and #v.forwardGun.returns==6)
    assert(v.forwardGun.routes.A.observedInwardWalk)
    local arrival=v.forwardGun.routes.B
    if i==1 then
        assert(arrival.visitedEntry and arrival.turningStep and arrival.observedArrival and not arrival.afterCommand)
    else assert(arrival.observedInwardWalk) end
    for _,ending in ipairs(v.forwardGun.ends) do
        local basis=i==1 and ending.side=="B" and ending.actionIndex==3 and "clip_relative_finish" or "animated_finish"
        if basis=="clip_relative_finish" then
            assert(nearEntry(ending.clipRelativeEnd,ending.reportedPosition),"clip rotation does not reproduce the recorded receiver")
        end
        assert(ending.positionBasis==basis and ending.rootTravelHeading==v.forwardGun.routes[ending.side].intendedHeading,
               "receiver travel must follow its own measured approach direction")
    end
    for _,trip in ipairs(v.forwardGun.returns) do
        assert((trip.observedInwardWalk or trip.turningStep) and trip.observedArrival and trip.afterCommand and trip.round>=2,"missing walked handoff")
        if trip.toSide=="A" then
            assert(not trip.observedInwardWalk and trip.visitedEntry and trip.turningStep.time>trip.visitedEntry.time,
                   "a curved swap did not prove both its entry and its later step")
        end
    end
    stationResults[i]={rounds=v.completedRounds,cycles=v.completedCycles,starts=#v.forwardGun.starts,ends=#v.forwardGun.ends}
end
for id=1,4 do
    assert(plays[id]==16 and trips[id]==4 and moves[id].arrived and not listener(id),"incomplete cleanup")
    assert(not info[id].activityOwner and not world.actors[id].activityOwner and info[id].lifeControlled==false)
end
assert(maxHandoff<=.05001,"pair missed the current ordinary handoff update: "..maxHandoff)
return {rounds=terminal.completedRounds,cycles=terminal.completedCycles,stations=stationResults,
        walked=16,starts=#terminal.actionStarts,ends=#terminal.sceneEnds,maxHandoffSeconds=maxHandoff,
        ignoredWrongEnds=wrongEnds,reportedRoot="animated finish in each actor approach frame",nativeGameplay=false}

