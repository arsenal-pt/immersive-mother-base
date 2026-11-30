-- Only the engine-facing port and clock are modeled. Session.New/Start/OnEnd/Tick/Stop are real.
return function(source, options)
    local Module = assert(loadstring(source, "@Actual-CqcDrillSession.lua"))()
    local score = options.score or "gun_counter_10"
    local gun = score == "gun_counter_10"
    local cadence = options.cadence or .25
    local now, records, callbacks, events, children = 0, {}, {}, {}, {}
    local durations = gun and {135,24,203,230,96,135,24,203,230,96} or score == "kick_cycle" and {318,256,145,247} or {304}
    local function event(kind, fields)
        fields = fields or {}
        fields.kind, fields.at = kind, now
        events[#events+1] = fields
    end
    local childCount = options.aggregate and 1 or 2
    for station = 1, childCount do
        local actors = {}
        local count = options.aggregate and 4 or 2
        for i = 1, count do
            local id = 1023 + (station-1)*2 + i
            actors[i] = {id=id,identity="modeled-dd-"..id}
        end
        local native, roles, partner = {}, {}, {}
        for i, actor in ipairs(actors) do
            native[actor.id] = {identity=actor.identity,reference="fixed-reference-"..actor.id}
            roles[actor.id] = i%2==1 and "initiator" or "receiver"
            partner[actor.id] = actors[i%2==1 and i+1 or i-1].id
        end
        local child = {station=station,actors=actors,native=native,arrangeCount=0,captures=0,acquires=0,releases=0,skippedForeign=0,
            safe=true,plays={},pending={},last={},counterEdges={},latencies={},musterPauses={}}
        children[station] = child
        local function round(reverse)
            local out = {}
            for i = 1, #actors, 2 do
                local a, b = actors[i], actors[i+1]
                if reverse then a,b=b,a end
                out[#out+1] = {initiator=a.id,receiver=b.id,initiatorIdentity=a.identity,receiverIdentity=b.identity}
            end
            return out
        end
        local planner = {Build=function()
            local rounds,placements={round(false),round(true)},{{"initial"},{"swapped"}}
            if options.invalid == "one_round" then rounds[2]=nil;placements[2]=nil end
            return {mode="parallel",rounds=rounds,placements=placements}
        end}
        local port = {}
        function port.ContextSafe() return child.safe end
        function port.Observe(id,identity,phase)
            local a = native[id]
            if child.started and a.owner ~= "score-"..station then return nil end
            return {identity=a.identity,available=true,supported=true,aligned=true,recovered=true}
        end
        function port.Capture(id,identity)
            child.captures=child.captures+1
            return {identity=identity,reference=native[id].reference}
        end
        function port.Acquire(id,identity,saved)
            assert(native[id].owner==nil and saved.identity==identity)
            native[id].owner="score-"..station;child.acquires=child.acquires+1
            return true
        end
        function port.Arrange(round,leases,placement,mode)
            child.arrangeCount=child.arrangeCount+1
            if gun then
                assert(child.arrangeCount==1,"gun score re-arranged its physical references")
                assert(round[1].initiator==actors[1].id and round[1].receiver==actors[2].id)
            end
            event("arrange",{station=station,plannerRound=child.session.round})
            return true
        end
        function port.CommandId(epoch,serial,id,index)
            return station*1000000+serial*10000+(index or 0)*10+(id-actors[1].id)
        end
        function port.Play(id,identity,role,other,command,saved,index)
            local session = child.session
            assert(native[id].identity==identity and native[id].owner=="score-"..station)
            assert(saved.reference==native[id].reference,"physical reference changed")
            local count=(child.plays[id] or 0)+1
            child.plays[id]=count
            if gun then
                assert(role==roles[id] and other==partner[id],"fixed physical A/B changed")
                assert(index==((count-1)%10)+1,"wrong forward phase order")
                local expectedRounds={0,0,0,0,0,1,1,1,1,1,2,2,2,2,2,3,3,3,3,3}
                local expectedSource={1,1,1,1,1,2,2,2,2,2,3,3,3,3,3,4,4,4,4,4}
                assert(session.completedRounds==expectedRounds[count],"wrong round credit at phase start")
                assert(session.sourceRoundSerial==expectedSource[count],"source round serial mismatch")
                assert(session.sourceRound==(index<=5 and 1 or 2) and session.round==1)
            end
            local lastEnd
            if count>1 and (gun or index and index>1) then
                for _,actor in ipairs(actors) do
                    local previous=assert(child.last[actor.id])
                    assert(previous.deliveredAt,"next action before every own previous end")
                    lastEnd=math.max(lastEnd or 0,previous.deliveredAt)
                end
            end
            if lastEnd then
                if options.resume and count==11 then
                    child.musterPauses[#child.musterPauses+1]={previousEnd=lastEnd,nextRequest=now,
                        resumeRequestedAt=child.resumeRequestedAt,seconds=now-lastEnd}
                    assert(now-child.resumeRequestedAt<=.5+cadence+.000001,"muster resume missed ordinary resting poll")
                else child.latencies[#child.latencies+1]=now-lastEnd end
            end
            local frameIndex=index or 1
            local rec={station=station,id=id,identity=identity,role=role,partner=other,index=index,ordinal=count,
                serial=session.roundSerial,sourceRound=session.sourceRound,sourceRoundSerial=session.sourceRoundSerial,
                command=command,issuedAt=now,due=now+durations[frameIndex]/30,reference=native[id].reference,deadline=session.phaseDeadline}
            assert(rec.deadline==now+12,"action deadline was changed")
            if station==(options.faultStation or 1) and id==actors[#actors].id and session.roundSerial==1 then
                if index==(options.delayPhase or 3) then rec.due=rec.due+(options.delay or 0) end
                if options.missingPhase and index==options.missingPhase then rec.missing=true end
                if options.latePhase and index==options.latePhase then rec.due=rec.deadline+.01 end
            end
            child.pending[id]=rec
            records[#records+1]=rec
            event("play",{station=station,id=id,index=index,serial=session.roundSerial})
            return true
        end
        function port.Release(id,identity,saved,reason)
            if native[id].identity~=identity or native[id].owner~="score-"..station then
                child.skippedForeign=child.skippedForeign+1
                event("skip_foreign_release",{station=station,id=id})
                return false
            end
            native[id].owner=nil;child.releases=child.releases+1
            event("release",{station=station,id=id,reason=reason})
            return true
        end
        local config={drillId="score-"..station,actionScore=score~="plain" and score or nil,rehearsalRounds=4,
            continuousRoleRounds=options.continuous==true,pairedPlaybackVerified=true,reversibleOwnershipVerified=true,
            clockKind="monotonic-real-seconds",layoutMode="parallel",alignSeconds=12,initialAlignSeconds=12,
            playSeconds=12,restSeconds=options.rest or 0,trainingSeconds=300,totalSeconds=1200}
        if options.invalid=="continuous" then config.continuousRoleRounds=true end
        if options.invalid=="single" then config.singleRehearsal=true end
        if options.invalid=="rest" then config.restSeconds=1 end
        if options.invalid=="unknown" then config.actionScore="gun_counter_11" end
        child.session=Module.New(planner,actors,port,config)
        assert(child.session.Start(0));child.started=true
    end
    local musterInjected,musterResolved=false,false
    local function terminal(s)return s.state=="FINISHED" or s.state=="INTERRUPTED" end
    for tick=0,math.ceil(400/cadence) do
        local time=tick*cadence
        local due={}
        for _,rec in ipairs(records) do
            if not rec.deliveredAt and not rec.missing and rec.due<=time then due[#due+1]=rec end
        end
        table.sort(due,function(a,b)return a.due==b.due and a.id<b.id or a.due<b.due end)
        for _,rec in ipairs(due) do
            now=rec.due
            local child=children[rec.station]
            local priorPlays,priorRounds=#records,child.session.completedRounds
            if options.stale then
                assert(child.session.OnEnd(rec.id,rec.command+777777)==false,"stale command accepted")
                assert(child.session.OnEnd(65000,rec.command)==false,"foreign actor accepted")
                if #children==2 then
                    local other=children[rec.station==1 and 2 or 1]
                    assert(other.session.OnEnd(rec.id,rec.command)==false,"other station consumed callback")
                end
            end
            local accepted=child.session.OnEnd(rec.id,rec.command)
            rec.deliveredAt=now
            if not terminal(child.session) then assert(accepted,"current owned callback rejected") end
            callbacks[#callbacks+1]={station=rec.station,id=rec.id,command=rec.command,at=now,accepted=accepted}
            if options.stale then
                local duplicate=child.session.OnEnd(rec.id,rec.command)
                callbacks[#callbacks+1]={station=rec.station,id=rec.id,command=rec.command,at=now,duplicate=true,accepted=duplicate}
            end
            assert(#records==priorPlays and child.session.completedRounds==priorRounds,"callback dispatched/credited without normal update")
        end
        now=time
        for station,child in ipairs(children) do
            local session=child.session
            if not child.faultInjected and station==(options.faultStation or 1) and session.state=="PLAYING" then
                if options.cancel and session.actionIndex==7 then
                    child.faultInjected=true;assert(session.Stop("fixture cancellation"));assert(session.Stop("duplicate stop"))
                elseif options.context and session.actionIndex==4 then child.faultInjected=true;child.safe=false
                elseif options.foreign and session.actionIndex==4 then child.faultInjected=true;child.native[child.actors[1].id].owner="FOREIGN"
                elseif options.identity and session.actionIndex==4 then child.faultInjected=true;child.native[child.actors[1].id].identity="REPLACEMENT" end
            end
            if options.muster and not musterInjected and session.actionIndex==3 then
                musterInjected=true
                for _,other in ipairs(children)do other.session.yieldToMuster=true end
                event("muster_requested")
            end
            child.last={}
            for id,record in pairs(child.pending)do child.last[id]=record end
            local previousRounds,previousIndex,previousSource=session.completedRounds,session.actionIndex,session.sourceRoundSerial
            session.Tick(now)
            if session.completedRounds~=previousRounds then
                if gun then assert((previousIndex==5 or previousIndex==10) and session.completedRounds==previousRounds+1,"wrong source boundary")end
                child.counterEdges[#child.counterEdges+1]={at=now,endedPhase=previousIndex,endedSourceRoundSerial=previousSource,
                    completedRounds=session.completedRounds,completedCycles=session.completedCycles}
            end
        end
        if options.muster and musterInjected and not musterResolved then
            local held=true
            for _,child in ipairs(children)do held=held and child.session.state=="RESTING"end
            if held then
                musterResolved=true
                local before=#records
                for _,child in ipairs(children)do
                    assert(child.session.completedRounds==2 and child.session.completedCycles==1)
                    child.session.Tick(now)
                    assert(child.session.state=="RESTING" and #records==before,"yield started another score")
                    if options.resume then child.session.yieldToMuster=false;child.resumeRequestedAt=now
                    else assert(child.session.Stop("muster")) end
                end
                event(options.resume and "muster_resume" or "muster_release")
            end
        end
        local done=true
        for _,child in ipairs(children)do done=done and terminal(child.session)end
        if done then break end
    end
    local summary={}
    for station,child in ipairs(children)do
        local s=child.session
        local fault=station==(options.faultStation or 1) and (options.missingPhase or options.latePhase or options.cancel or options.context or options.foreign or options.identity)
        local yielded=options.muster and not options.resume
        if fault or yielded then
            assert(s.state=="INTERRUPTED","fault/yield claimed success")
            if options.missingPhase or options.latePhase then assert(s.reason=="phase deadline" or station~=(options.faultStation or 1))end
        else assert(s.state=="FINISHED",s.reason or s.state);assert(s.completedRounds==4 and s.completedCycles==2)end
        if gun then assert(child.arrangeCount==1,"gun score aligned again")end
        if (options.foreign or options.identity) and station==(options.faultStation or 1) then
            assert(child.skippedForeign==1 and child.releases==#child.actors-1 and #s.cleanupErrors==1)
            if options.foreign then assert(child.native[child.actors[1].id].owner=="FOREIGN","foreign owner overwritten")
            else assert(child.native[child.actors[1].id].identity=="REPLACEMENT","replacement identity overwritten") end
        else assert(child.releases==#child.actors and #s.cleanupErrors==0)end
        local maxLatency=0
        for _,value in ipairs(child.latencies)do maxLatency=math.max(maxLatency,value);assert(value<=cadence+.000001,"missed first normal update")end
        summary[#summary+1]={station=station,state=s.state,reason=s.reason,completedRounds=s.completedRounds,completedCycles=s.completedCycles,
            arrangeCount=child.arrangeCount,captures=child.captures,acquires=child.acquires,releases=child.releases,skippedForeign=child.skippedForeign,
            cleanupErrors=#s.cleanupErrors,scoreSerial=s.roundSerial,sourceRoundSerial=s.sourceRoundSerial,maximumEndToNextRequestSeconds=maxLatency,
            counterEdges=child.counterEdges,plays=child.plays,musterPauses=child.musterPauses}
    end
    if options.muster then assert(musterResolved,"muster never reached complete cycle")end
    if options.delay and not options.aggregate and not options.muster then
        local slowEnd,fastNext
        local slow=options.faultStation or 1
        for _,rec in ipairs(records)do
            if rec.station==slow and rec.serial==1 and rec.index==3 then slowEnd=math.max(slowEnd or 0,rec.deliveredAt)end
            if rec.station~=slow and rec.serial==1 and rec.index==4 then fastNext=math.min(fastNext or math.huge,rec.issuedAt)end
        end
        assert(fastNext<slowEnd,"slow station blocked the other pair")
    end
    return {status="PASS",native=false,realProvider=false,clock="modeled source30fps; real Lua session",score=score,cadence=cadence,
        topology=options.aggregate and "one four-actor barrier" or "two independent two-person children",summary=summary,
        records=records,callbacks=callbacks,events=events,noNativeEngineProvided=true,referencesAreOpaqueFixtureTokens=true}
end
