-- One stationary reference frame per soldier for the complete two-round sequence.
local Pair = {}

local function copy(p) return {x=p.x, y=p.y, z=p.z} end

local function near(p, q, xz, y)
    return (p.x-q.x)^2 + (p.z-q.z)^2 <= xz^2 and math.abs(p.y-q.y) <= y
end

local function scenePoint(anchor, heading, offset)
    local c,s = math.cos(heading),math.sin(heading)
    return {x=anchor.x+c*offset.x+s*offset.z, y=anchor.y+offset.y,
            z=anchor.z-s*offset.x+c*offset.z}
end

-- The registered final 0.60 m is straight. A stationary navigation point alone
-- cannot show which way the soldier approached it.
local function observeApproach(route, location, p, now)
    local dx,dz=location.mark.x-p.x,location.mark.z-p.z
    local sx,cz=math.sin(location.walkHeading),math.cos(location.walkHeading)
    local left=dx*sx+dz*cz
    local lateral=math.abs(dx*cz-dz*sx)
    if math.abs(p.y-location.mark.y)>.08 or lateral>.065 or left<-.025 or left>.68 then
        route.lastApproachRemaining=nil
        route.approachSample=nil
        route.observedInwardWalk=nil
        return
    end
    local old=route.approachSample
    if route.lastApproachRemaining and left>route.lastApproachRemaining+.025 then
        route.approachSample=nil
        route.observedInwardWalk=nil
        old=nil
    end
    route.lastApproachRemaining=left
    if not old and left>=.12 then
        route.approachSample={position=copy(p),remaining=left,time=now}
    elseif old and left>.025 and old.remaining-left>=.06 then
        -- Require a separate moving sample before arrival as well as the settled end.
        route.observedInwardWalk={from=old.position,via=copy(p),fromAt=old.time,viaAt=now,
                                  progress=old.remaining-left}
    end
end

function Pair.New(profile, stationNumber, run, env)
    local station = assert(profile.stations[stationNumber])
    assert(station.number == stationNumber and #profile.actions == 10, "unbound counter station")
    local adapter, sides, used = {}, {}, {}
    local walk, anchors, previousPosition = {}, {}, {}
    local arranged, stableUpdate = false, nil
    local evidence = {station=stationNumber, epoch=run.epoch, profile=profile.version,
                      fixedHeading=station.heading, routes={}, starts={}, ends={}, nativeContinuityVerified=false}
    adapter.evidence = evidence

    local function owns(a)
        assert(env.owns(a), "counter participant identity or lease changed")
    end

    function adapter.Arrange(round, leases, placements, mode)
        assert(not arranged and mode=="parallel" and #round==1 and not round[1].reverse,
               "counter needs one initial paired arrangement")
        local pair=round[1]
        local a,b=assert(run.byId[pair.initiator]),assert(run.byId[pair.receiver])
        assert(a.id~=b.id and a.identity~=b.identity, "counter requires two distinct soldiers")
        owns(a); owns(b)
        arranged=true
        run.stations={{first=a.id,second=b.id,sourceSlot=stationNumber,anchor=copy(station.A.mark)}}
        run.pairs={{initiator=a.id,receiver=b.id,slot=1,sourceSlot=stationNumber,
                    heading=station.heading,anchor=copy(station.A.mark),reverse=false}}
        env.phase("assembling")
        for i,actor in ipairs({a,b}) do
            local side=i==1 and "A" or "B"
            local location=station[side]
            sides[actor.id]=side
            actor.pair=run.pairs[1]
            local target=env.target(i,location)
            actor.target=target
            actor.stanceHeading=location.walkHeading
            actor.expectedNeutralAnchor=copy(location.mark)
            actor.ended=false; actor.played=false
            walk[side]={id=actor.id, identity=actor.identity, staff=actor.staff, route=location.route,
                        routePoint=location.routePoint, standingNode=location.terminalPoint,
                        intendedHeading=location.walkHeading, registeredMark=copy(location.mark)}
            evidence.routes[side]=walk[side]
            env.walk(actor,target)
            run.assemblyMoves=(run.assemblyMoves or 0)+1
        end
        return true
    end

    function adapter.AlignUpdate()
        if not arranged or run.session.state~="ALIGNING" then return end
        local current={}
        for _,actor in ipairs(run.actors) do
            if not env.owns(actor) then
                stableUpdate=nil
                return
            end
            local side=sides[actor.id]
            current[side]=env.position(actor)
            observeApproach(walk[side],station[side],current[side],env.now())
        end
        local a,b=current.A,current.B
        local da,db=station.A.mark,station.B.mark
        local dx,dz=(b.x-a.x)-(db.x-da.x),(b.z-a.z)-(db.z-da.z)
        local settled=walk.A.observedInwardWalk and walk.B.observedInwardWalk
            and near(a,da,.02,.025) and near(b,db,.02,.025)
            and dx*dx+dz*dz<=.01^2 and math.abs((b.y-a.y)-(db.y-da.y))<=.01
            and previousPosition.A and near(a,previousPosition.A,.002,.002)
            and previousPosition.B and near(b,previousPosition.B,.002,.002)
        stableUpdate=nil
        if settled then
            stableUpdate=env.update()
            for _,side in ipairs({"A","B"}) do
                anchors[side]=copy(current[side])
                walk[side].observedArrival=copy(current[side])
                walk[side].observedAt=env.now()
            end
        end
        previousPosition={A=copy(a),B=copy(b)}
    end

    function adapter.Observe(actor, p, phase, allowed, supported)
        local side=sides[actor.id]
        local aligned=phase=="align" and side and stableUpdate==env.update()
            and anchors[side] and near(p,anchors[side],.002,.002)
        local recovered=false
        if phase=="recover" and actor.ended then
            owns(actor)
            local ended=assert(actor.roleEndProof)
            local motion=assert(actor.lastMotion)
            assert(ended.commandId==motion.commandId and ended.motionRequests==actor.motionRequests,
                   "counter end belongs to a different motion")
            local clip=profile.actions[ended.actionIndex][side]
            local anchor=anchors[side]
            local finish=scenePoint(anchor,station.heading,clip.finish)
            local entry=scenePoint(anchor,station.heading,clip.entry)
            -- Fox may expose the navigation anchor while the render skeleton moves.
            local basis=near(p,finish,.02,.025) and "animated_finish"
                or near(p,entry,.02,.025) and "animated_entry"
                or near(p,anchor,.02,.025) and "navigation_anchor"
            assert(basis,"counter ended outside the observed actor frame")
            ended.reportedPosition=copy(p); ended.sourceTerminal=finish; ended.positionBasis=basis
            actor.sceneExit=copy(p)
            recovered=allowed and supported
        end
        return {identity=actor.identity,available=allowed,supported=supported,
                aligned=allowed and supported and aligned==true,recovered=recovered}
    end

    function adapter.Play(id, identity, role, partner, command, saved, index)
        local actor=assert(run.byId[id])
        local side=assert(sides[id])
        owns(actor)
        local pair=run.pairs[1]
        assert(identity==actor.identity and pair[role]==id
            and pair[role=="initiator" and "receiver" or "initiator"]==partner
            and run.session.actionIndex==index and not used[command],"counter dispatch identity or index changed")
        local iteration=run.session.roundSerial
        local first=iteration==1 and index==1
        local prior=actor.roleEndProof
        local observed=env.position(actor)
        if first then
            assert(stableUpdate==env.update() and not actor.played and not prior
                and near(observed,assert(anchors[side]),.002,.002),"counter walk-in is incomplete")
        else
            local priorIndex=index==1 and 10 or index-1
            local priorRound=index==1 and iteration-1 or iteration
            local motion=assert(actor.lastMotion)
            assert(actor.ended and actor.sceneExit and prior and prior.positionBasis
                and prior.epoch==run.epoch and prior.id==id and prior.identity==identity and prior.staff==actor.staff
                and prior.role==role and prior.round==priorRound and prior.actionIndex==priorIndex
                and prior.path==profile.actions[priorIndex][side].path
                and motion.commandId==prior.commandId and motion.path==prior.path and not motion.disabled
                and actor.motionRequests==prior.motionRequests and command~=prior.commandId
                and near(observed,actor.sceneExit,.005,.01),"counter lost its observed previous phase")
        end
        local action=profile.actions[index]
        local clip=action[side]
        local start={id=id,identity=identity,staff=actor.staff,epoch=run.epoch,slot=1,station=stationNumber,
                     side=side,role=role,sourceRole=clip.sourceRole,sourceRound=action.sourceRound,
                     round=iteration,actionIndex=index,action=action.name,frames=action.frames,path=clip.path,
                     bodySHA256=clip.bodySHA256,commandId=command,priorCommand=prior and prior.commandId,
                     priorEndReceivedAt=prior and prior.receivedAt,anchor=copy(anchors[side]),heading=station.heading}
        used[command]=start
        evidence.starts[#evidence.starts+1]=start
        run.actionStarts[#run.actionStarts+1]=start
        actor.actionStart=start;actor.command=command;actor.ended=false;actor.played=true
        actor.motionOwned=true;actor.info.target=nil;actor.motionStage="forward_counter"
        actor.expectedNeutralAnchor=copy(anchors[side]);actor.sceneExit=nil;actor.roleEndProof=nil
        env.phase("practising")
        env.play(actor,start,first and 6 or 0)
        return true
    end

    function adapter.Receive(actor,id,command)
        local item=used[command]
        if not item or id~=actor.id or item.id~=id or actor.actionStart~=item or item.receivedAt
            or run.session.state~="PLAYING" or run.session.actionIndex~=item.actionIndex
            or run.session.roundSerial~=item.round or actor.command~=command then return end
        if not env.owns(actor) or item.identity~=actor.identity or item.staff~=actor.staff then return end
        local now,motion=env.now(),actor.lastMotion
        if not motion or motion.disabled or motion.commandId~=command or motion.path~=item.path
            or actor.motionRequests~=item.motionRequests or now<motion.sentAt or now>=run.session.phaseDeadline then return end
        if not run.session.OnEnd(id,command) then return end
        item.receivedAt=now
        local ended={id=id,identity=actor.identity,staff=actor.staff,epoch=run.epoch,slot=1,side=item.side,
                     role=item.role,sourceRole=item.sourceRole,round=item.round,actionIndex=item.actionIndex,
                     path=item.path,commandId=command,motionRequests=actor.motionRequests,
                     sentAt=motion.sentAt,receivedAt=now}
        actor.lastEnd={commandId=command,receivedAt=now,stage=actor.motionStage}
        actor.roleEndProof=ended;actor.ended=true;actor.motionStage="scene_ended"
        run.sceneEnds[#run.sceneEnds+1]=ended
        evidence.ends[#evidence.ends+1]=ended
        run.events=run.events+1
        if run.session.pendingActionHandoff then env.pending() end
    end
    return adapter
end

return Pair
