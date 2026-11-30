-- Real session and pair adapter with a deterministic engine clock and four ordinary modeled actors.
return function(drill, pairModule, profile, kind)
    local now, visits, queued, children = 0, 0, {}, {}

    local function copy(p) return {x=p.x,y=p.y,z=p.z} end
    local function point(mark, heading, along, side)
        local x,z=math.sin(heading),math.cos(heading)
        return {x=mark.x+along*x+side*z,y=mark.y,z=mark.z+along*z-side*x}
    end
    local function terminal(session)
        return session.state=="FINISHED" or session.state=="INTERRUPTED"
    end
    for number,station in ipairs(profile.stations) do
        local run={epoch="forward-rehearsal-"..number,actors={},byId={},events=0,actionStarts={},sceneEnds={}}
        local child={run=run,station=station,walking=0,restored=0,stableOrigin={},dispatched={},safe=true}
        children[number]=child
        local env={
            owns=function(a) return a.owner==run.epoch end,
            position=function(a) return copy(a.pos) end,
            phase=function(phase) run.phase=phase end,
            now=function() return now end,
            update=function() return visits end,
            target=function(i,spot)
                return {route=spot.route,routePoint=spot.routePoint,standingNode=spot.terminalPoint,
                        x=spot.mark.x,y=spot.mark.y,z=spot.mark.z}
            end,
            walk=function(a,target)
                assert(a.owner==run.epoch and not a.walked,"repeated or unowned walking order")
                assert(target.route==station[a.side].route and target.standingNode==station[a.side].terminalPoint)
                a.walked=true;child.walking=child.walking+1
            end,
            play=function(a,start,blend)
                local ordinal=(child.dispatched[a.id] or 0)+1
                child.dispatched[a.id]=ordinal
                local idx=(ordinal-1)%10+1
                local playsPlayer=(idx<=5)==(a.side=="A")
                local role=playsPlayer and "gun_player" or "gun_soldier"
                local clip=profile.actions[idx][a.side]
                assert(start.path==clip.path and start.bodySHA256==clip.bodySHA256 and start.sourceRole==role)
                assert(start.actionIndex==idx and start.round==math.floor((ordinal-1)/10)+1)
                assert(start.heading==station.heading and blend==(ordinal==1 and 6 or 0))
                if ordinal==1 then
                    assert(a.walked and run.assemblyMoves==2)
                    child.stableOrigin[a.id]=copy(start.anchor)
                else
                    local origin=child.stableOrigin[a.id]
                    assert(start.anchor.x==origin.x and start.anchor.y==origin.y and start.anchor.z==origin.z)
                    assert(start.priorCommand==a.lastMotion.commandId and start.priorEndReceivedAt)
                    for _,mate in ipairs(run.actors) do
                        assert(mate.lastAccepted==ordinal-1,"new action preceded a current end")
                    end
                end
                a.motionRequests=(a.motionRequests or 0)+1
                a.lastMotion={path=start.path,commandId=start.commandId,sentAt=now,disabled=false}
                start.motionRequests=a.motionRequests
                local due=now+profile.actions[idx].frames/30
                if number==1 and a.side=="B" and ordinal==5 and kind=="delay" then due=due+.65 end
                local suppress=number==1 and a.side=="B" and ((kind=="missing_role_change" and ordinal==5) or (kind=="missing_repeat" and ordinal==10))
                queued[#queued+1]={at=due,child=child,actor=a,step=start,ordinal=ordinal,missing=suppress}
            end,
            pending=function() child.wake=(child.wake or 0)+1 end
        }
        child.adapter=pairModule.New(profile,number,run,env)
        for i,side in ipairs({"A","B"}) do
            local id=1000+number*10+i
            local a={id=id,staff=id+7000,identity="dd-"..id,side=side,info={},lastAccepted=0}
            local spot=station[side]
            a.pos=point(spot.mark,spot.walkHeading,-.6,0)
            run.actors[i]=a;run.byId[id]=a
        end
        local a,b=unpack(run.actors)
        local function pairing(i,j)
            return {{initiator=i.id,receiver=j.id,initiatorIdentity=i.identity,receiverIdentity=j.identity}}
        end
        local planner={Build=function()return {mode="parallel",rounds={pairing(a,b),pairing(b,a)},placements={{},{} }} end}
        local port={
            ContextSafe=function()return child.safe end,
            Capture=function(id,identity) return {identity=identity,duty="ordinary-duty-"..id} end,
            Acquire=function(id,identity,saved)
                local actor=run.byId[id]
                assert(actor.identity==saved.identity and identity==actor.identity and actor.owner==nil)
                actor.owner=run.epoch;return true
            end,
            Observe=function(id,identity,phase)
                local actor=run.byId[id]
                return child.adapter.Observe(actor,actor.pos,phase,actor.identity==identity and
                    (phase=="capture" or actor.owner==run.epoch),true)
            end,
            Arrange=child.adapter.Arrange,Play=child.adapter.Play,
            CommandId=function(_,serial,id,index)return number*10000000+serial*100000+id*20+index end,
            Release=function(id,identity,saved)
                local actor=run.byId[id]
                assert(actor.identity==identity and saved.duty=="ordinary-duty-"..id)
                if actor.owner==run.epoch then actor.owner=nil;child.restored=child.restored+1 end
                return true
            end
        }
        run.session=drill.New(planner,run.actors,port,{drillId=run.epoch,actionScore="gun_counter_10",rehearsalRounds=4,
            pairedPlaybackVerified=true,reversibleOwnershipVerified=true,clockKind="monotonic-real-seconds",
            layoutMode="parallel",alignSeconds=12,initialAlignSeconds=12,playSeconds=12,restSeconds=0,
            trainingSeconds=300,totalSeconds=1200})
        assert(run.session.Start(now))
    end
    local function deliver(record)
        local child,a,start=record.child,record.actor,record.step
        local run=child.run
        if terminal(run.session) then return end
        local cur=#run.sceneEnds
        local other=children[child.station.number==1 and 2 or 1]
        child.adapter.Receive(a,a.id,start.commandId+197772)
        child.adapter.Receive(a,a.id+37,start.commandId)
        other.adapter.Receive(other.run.actors[1],a.id,start.commandId)
        assert(#run.sceneEnds==cur,"foreign end accepted")
        local spot=child.station[a.side]
        local clip=profile.actions[start.actionIndex][a.side]
        if kind=="animated_finish" or kind=="animated_entry" then
            local off=kind=="animated_finish" and clip.finish or clip.entry
            a.pos=point(start.anchor,start.heading,off.z,off.x)
            a.pos.y=start.anchor.y+off.y
        end
        if child.station.number==1 and a.side=="B" and record.ordinal==5 and kind=="left_mark" then
            a.pos=point(spot.mark,spot.walkHeading,8,3)
        end
        child.adapter.Receive(a,a.id,start.commandId)
        assert(#run.sceneEnds==cur+1,"owned end rejected")
        child.adapter.Receive(a,a.id,start.commandId)
        assert(#run.sceneEnds==cur+1,"repeated end accepted")
        a.lastAccepted=record.ordinal
    end
    for tick=0,1300 do
        local t=tick/10
        for _,entry in ipairs(queued) do
            if not entry.delivered and not entry.missing and entry.at<=t then
                now=entry.at;deliver(entry);entry.delivered=true
            end
        end
        now=t;visits=visits+1
        for _,child in ipairs(children) do
            local run,station=child.run,child.station
            if run.session.state=="ALIGNING" then
                for _,a in ipairs(run.actors) do
                    local spot=station[a.side]
                    local left=math.min(0,-.6+t*.6)
                    local sideways=0
                    if station.number==1 and a.side=="B" then
                        if kind=="never_arrived" then left=-.3 end
                        if kind=="already_on_mark" then left=0 end
                        if kind=="wrong_way" then left=-left end
                        if kind=="sideways_approach" then sideways=left;left=0 end
                    end
                    a.pos=point(spot.mark,spot.walkHeading,left,sideways)
                end
                child.adapter.AlignUpdate()
            end
            run.session.Tick(now)
        end
        if terminal(children[1].run.session) and terminal(children[2].run.session) then break end
    end
    local rows={}
    local failure=({missing_role_change=5,missing_repeat=10,left_mark=5,never_arrived=0,
                    already_on_mark=0,wrong_way=0,sideways_approach=0})[kind]
    for number,child in ipairs(children) do
        local run=child.run
        local bad=number==1 and failure~=nil
        assert(run.session.state==(bad and "INTERRUPTED" or "FINISHED"),kind.." "..number.." "..tostring(run.session.reason))
        assert(child.walking==2 and child.restored==2,"assembly or duty restoration count")
        local expected=bad and failure or 20
        for _,a in ipairs(run.actors) do assert((child.dispatched[a.id] or 0)==expected,"wrong dispatch count") end
        if not bad then
            assert(run.session.completedRounds==4 and run.session.completedCycles==2 and #run.sceneEnds==40)
            assert(run.events==40 and #run.actionStarts==40)
            assert(child.adapter.evidence.nativeContinuityVerified==false)
        end
        rows[number]={state=run.session.state,reason=run.session.reason,rounds=run.session.completedRounds,
            cycles=run.session.completedCycles,walks=child.walking,restored=child.restored,
            starts=#run.actionStarts,ends=#run.sceneEnds}
    end
    return rows
end
