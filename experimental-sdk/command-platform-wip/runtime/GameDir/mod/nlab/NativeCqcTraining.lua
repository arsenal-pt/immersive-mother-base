-- Ambient native CQC rehearsal. No player/camera/pad calls, attacks, spawns or forced realization.
local forwardCounter=(function()
-- The first four forward clips form an exchange. Fox navigation swaps the soldiers between exchanges.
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
    -- A soldier turning round at the entry can arc around the standing partner.
    -- A curved approach requires a visited entry, a later inward step and a planted exit.
    if math.abs(p.y-location.mark.y)<=.08 then
        if not route.visitedEntry and math.abs(left-.6)<=.14 and lateral<=.10 then
            route.visitedEntry={position=copy(p),remaining=left,time=now}
        elseif route.visitedEntry and not route.turningStep and now>route.visitedEntry.time
            and left>=.07 and left<=.45 and lateral<=.18 and route.visitedEntry.remaining-left>=.12 then
            route.turningStep={position=copy(p),remaining=left,time=now}
        end
    end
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
    elseif old and old.remaining-left>=.06 then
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
    local priorExchange = {}
    local evidence = {station=stationNumber, epoch=run.epoch, profile=profile.version,
                      fixedHeading=station.heading, routes={}, returns={}, starts={}, ends={}, nativeContinuityVerified=false}
    adapter.evidence = evidence

    local function owns(a)
        assert(env.owns(a), "counter participant identity or lease changed")
    end

    function adapter.Arrange(round, leases, placements, mode)
        assert(mode=="parallel" and #round==1,"counter needs one paired station")
        local firstAssembly=not arranged
        local pair=round[1]
        -- Validate both completed recoveries before releasing either soldier.
        if not firstAssembly then
            for _,actor in ipairs(run.actors) do
                owns(actor)
                local ended=assert(actor.roleEndProof,"counter recovery has not ended")
                local motion=assert(actor.lastMotion)
                assert(actor.ended and actor.sceneExit and ended.round==run.session.roundSerial-1
                    and ended.actionIndex==4 and ended.id==actor.id and ended.staff==actor.staff
                    and ended.epoch==run.epoch and ended.identity==actor.identity
                    and ended.path==profile.actions[4][sides[actor.id]].path
                    and ended.commandId==motion.commandId and ended.motionRequests==actor.motionRequests
                    and not motion.disabled,"counter exchange no longer owns both recoveries")
                priorExchange[actor.id]=ended
            end
        end
        stableUpdate=nil;previousPosition={};anchors={};walk={}
        local a,b=assert(run.byId[pair.initiator]),assert(run.byId[pair.receiver])
        assert(a.id~=b.id and a.identity~=b.identity, "counter requires two distinct soldiers")
        owns(a); owns(b)
        arranged=true
        if firstAssembly then
            run.stations={{first=a.id,second=b.id,sourceSlot=stationNumber,anchor=copy(station.A.mark)}}
        end
        run.pairs={{initiator=a.id,receiver=b.id,slot=1,sourceSlot=stationNumber,
                    heading=station.heading,anchor=copy(station.A.mark),reverse=pair.reverse}}
        env.phase("assembling")
        for i,actor in ipairs({a,b}) do
            local side=i==1 and "A" or "B"
            local location=station[side]
            sides[actor.id]=side
            actor.pair=run.pairs[1]
            local target=env.target(i,location)
            target.trainingCall=firstAssembly
            actor.target=target
            actor.stanceHeading=location.walkHeading
            actor.expectedNeutralAnchor=copy(location.mark)
            actor.ended=false; actor.played=false; actor.roleEndProof=nil; actor.sceneExit=nil
            walk[side]={id=actor.id, identity=actor.identity, staff=actor.staff, route=location.route,
                        routePoint=location.routePoint, standingNode=location.terminalPoint,
                        intendedHeading=location.walkHeading, registeredMark=copy(location.mark)}
            local trip=walk[side]
            trip.from=copy(env.position(actor));trip.round=run.session.roundSerial;trip.toSide=side
            if firstAssembly then
                evidence.routes[side]=trip;run.assemblyMoves=(run.assemblyMoves or 0)+1
            else
                trip.afterCommand=priorExchange[actor.id].commandId
                evidence.returns[#evidence.returns+1]=trip
            end
            env.walk(actor,target)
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
        local function walked(trip)
            return trip.observedInwardWalk or (trip.visitedEntry and trip.turningStep)
        end
        local settled=walked(walk.A) and walked(walk.B)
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
            -- Fox reports root travel in the incoming soldier’s facing frame. The paired
            -- clips still share their authored playback heading and origin convention.
            local rootHeading=station[side].walkHeading
            local finish=scenePoint(anchor,rootHeading,clip.finish)
            local entry=scenePoint(anchor,rootHeading,clip.entry)
            -- A new PlayMotion can restart the navigation root at the planted anchor.
            -- Its translation is relative to this clip's first root rotation.
            local relativeHeading=rootHeading+profile.actions[1][side].entryRootYaw-clip.entryRootYaw
            local travel=scenePoint(anchor,relativeHeading,{
                x=clip.finish.x-clip.entry.x,y=clip.finish.y-clip.entry.y,z=clip.finish.z-clip.entry.z})
            -- Fox may expose the navigation anchor while the render skeleton moves.
            local basis=near(p,finish,.02,.025) and "animated_finish"
                or near(p,entry,.02,.025) and "animated_entry"
                or near(p,anchor,.02,.025) and "navigation_anchor"
                or near(p,travel,.02,.025) and "clip_relative_finish"
            assert(basis,"counter ended outside the observed actor frame")
            ended.reportedPosition=copy(p); ended.sourceTerminal=finish; ended.positionBasis=basis
            ended.rootTravelHeading=rootHeading
            ended.clipRelativeEnd=travel;ended.clipRelativeHeading=relativeHeading
            actor.sceneExit=copy(p)
            recovered=allowed and supported
        end
        -- The walk to the pads may begin outside the training circle. Contact and
        -- recovery still require ground-deck support, exact arrivals and owned actors.
        local trip=side and walk[side]
        local joining=phase=="align" and trip and not trip.afterCommand and not actor.played
            and not trip.observedArrival and env.owns(actor)
        return {identity=actor.identity,available=allowed,supported=supported or joining==true,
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
        local first=index==1
        local prior=first and priorExchange[id] or actor.roleEndProof
        local observed=env.position(actor)
        if first then
            assert(stableUpdate==env.update() and not actor.played
                and (iteration==1 or prior and prior.round==iteration-1 and prior.role~=role)
                and near(observed,assert(anchors[side]),.002,.002),"counter walk-in is incomplete")
        else
            local priorIndex=index-1
            local priorRound=iteration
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
                     side=side,role=role,sourceRole=clip.sourceRole,sourceRound=action.sourceRound,walkedRound=iteration,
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

end)()
forwardCounter.profile=(function()
return {
  ["version"] = "forward-gun-manual-1",
  ["bankSHA256"] = "36f2d88e85944bda01dd3a2e8fbdfd529a8cf1fcbeb17e3a86b1397662742678",
  ["routePackageSHA256"] = "7c522e7aff653651301994d802fa4af46cd2f188d8df57db202dd3c516a748b3",
  ["actions"] = {
    {
      ["index"] = 1,
      ["name"] = "original_action",
      ["sourceRound"] = 1,
      ["frames"] = 135,
      ["A"] = {
        ["path"] = "/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddgun_a01_original_action.gani",
        ["bodySHA256"] = "13a364a5db2012f91c031c4888e2b43638c02c52a0c24cdb601ff3c04c89e248",
          ["entryRootYaw"] = 0,
        ["sourceRole"] = "gun_player",
        ["entry"] = {
          ["x"] = 0,
          ["y"] = 0,
          ["z"] = 0
        },
        ["finish"] = {
          ["x"] = -0.056684352,
          ["y"] = 0,
          ["z"] = 1.6248432
        }
      },
      ["B"] = {
        ["path"] = "/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddgun_b01_original_action.gani",
        ["bodySHA256"] = "728376a729fd24478ae5ff63134bba7559e0a1e6ec569547e1e145f56fdefb16",
          ["entryRootYaw"] = 3.141592741013,
        ["sourceRole"] = "gun_soldier",
        ["entry"] = {
          ["x"] = 0,
          ["y"] = 0,
          ["z"] = 0
        },
        ["finish"] = {
          ["x"] = -0.5789125,
          ["y"] = 0,
          ["z"] = 1.3807378
        }
      }
    },
    {
      ["index"] = 2,
      ["name"] = "bridge",
      ["sourceRound"] = 1,
      ["frames"] = 24,
      ["A"] = {
        ["path"] = "/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddgun_a02_bridge.gani",
        ["bodySHA256"] = "356aa20653271d2f75c6621cbacef22e27ee45296a73fc1bd21e4e92b8f4772b",
          ["entryRootYaw"] = 0,
        ["sourceRole"] = "gun_player",
        ["entry"] = {
          ["x"] = -0.056684352,
          ["y"] = 0,
          ["z"] = 1.6248432
        },
        ["finish"] = {
          ["x"] = -0.05654648,
          ["y"] = 0,
          ["z"] = 1.6248815
        }
      },
      ["B"] = {
        ["path"] = "/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddgun_b02_bridge.gani",
        ["bodySHA256"] = "cbb342a80cc884602953ad6ca5233cf5f6ac43268309fef4ba34128f6e553396",
          ["entryRootYaw"] = 2.688190936039,
        ["sourceRole"] = "gun_soldier",
        ["entry"] = {
          ["x"] = -0.5789125,
          ["y"] = 0,
          ["z"] = 1.3807378
        },
        ["finish"] = {
          ["x"] = -0.5637127,
          ["y"] = 0,
          ["z"] = 1.3882899
        }
      }
    },
    {
      ["index"] = 3,
      ["name"] = "recovery_a",
      ["sourceRound"] = 1,
      ["frames"] = 203,
      ["A"] = {
        ["path"] = "/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddgun_a03_recovery_a.gani",
        ["bodySHA256"] = "eaa79181e59ec9ba6199c6ab1e3ec1f881c254cb7c8995a933584e9d79b3abcf",
          ["entryRootYaw"] = -0.2631419528828,
        ["sourceRole"] = "gun_player",
        ["entry"] = {
          ["x"] = -0.05654648,
          ["y"] = 0,
          ["z"] = 1.6248815
        },
        ["finish"] = {
          ["x"] = -0.05654648,
          ["y"] = 0,
          ["z"] = 1.6248815
        }
      },
      ["B"] = {
        ["path"] = "/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddgun_b03_recovery_a.gani",
        ["bodySHA256"] = "2807d4353522a7b535e38546fad4a07319e53f0bab76c09fc4a874f128858417",
          ["entryRootYaw"] = 2.712740672924,
        ["sourceRole"] = "gun_soldier",
        ["entry"] = {
          ["x"] = -0.5637127,
          ["y"] = 0,
          ["z"] = 1.3882899
        },
        ["finish"] = {
          ["x"] = -0.61966664,
          ["y"] = 0,
          ["z"] = 1.4347775
        }
      }
    },
    {
      ["index"] = 4,
      ["name"] = "recovery_b",
      ["sourceRound"] = 1,
      ["frames"] = 230,
      ["A"] = {
        ["path"] = "/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddgun_a04_recovery_b.gani",
        ["bodySHA256"] = "5ac1cd28a15436480ddff72a6d85330dc2d715602abfd589331793d276f51efe",
          ["entryRootYaw"] = -0.2631419528828,
        ["sourceRole"] = "gun_player",
        ["entry"] = {
          ["x"] = -0.05654648,
          ["y"] = 0,
          ["z"] = 1.6248815
        },
        ["finish"] = {
          ["x"] = -0.05654648,
          ["y"] = 0,
          ["z"] = 1.6248815
        }
      },
      ["B"] = {
        ["path"] = "/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddgun_b04_recovery_b.gani",
        ["bodySHA256"] = "f9378f4e86324187ce63b84e577b3f3781af2f4bf0474bbe8072781100a8fca7",
          ["entryRootYaw"] = 2.712740672924,
        ["sourceRole"] = "gun_soldier",
        ["entry"] = {
          ["x"] = -0.61966664,
          ["y"] = 0,
          ["z"] = 1.4347775
        },
        ["finish"] = {
          ["x"] = -0.49635616,
          ["y"] = 0,
          ["z"] = 1.7692659
        }
      }
    },
    {
      ["index"] = 5,
      ["name"] = "opposite_role_step",
      ["sourceRound"] = 1,
      ["frames"] = 96,
      ["A"] = {
        ["path"] = "/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddgun_a05_opposite_role_step.gani",
        ["bodySHA256"] = "385a5f8d4361ea1d2fd04bc89f0b5b98566401ed978ba77c370ea93d24357b67",
          ["entryRootYaw"] = -0.2631419528828,
        ["sourceRole"] = "gun_player",
        ["entry"] = {
          ["x"] = -0.05654648,
          ["y"] = 0,
          ["z"] = 1.6248815
        },
        ["finish"] = {
          ["x"] = -0.31779844,
          ["y"] = 0,
          ["z"] = 1.5027905
        }
      },
      ["B"] = {
        ["path"] = "/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddgun_b05_opposite_role_step.gani",
        ["bodySHA256"] = "60b016065fb4905ceb9e9b4d74039747102938f31970b8249b5510de6833f9ec",
          ["entryRootYaw"] = 2.712740672924,
        ["sourceRole"] = "gun_soldier",
        ["entry"] = {
          ["x"] = -0.49635616,
          ["y"] = 0,
          ["z"] = 1.7692659
        },
        ["finish"] = {
          ["x"] = -0.31779844,
          ["y"] = 0,
          ["z"] = 1.5027905
        }
      }
    },
    {
      ["index"] = 6,
      ["name"] = "original_action",
      ["sourceRound"] = 2,
      ["frames"] = 135,
      ["A"] = {
        ["path"] = "/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddgun_a06_original_action.gani",
        ["bodySHA256"] = "15094e7212a2e00580dd03bad0fc3079d3743a9ee39addfd4889343d5c1f6ebc",
          ["entryRootYaw"] = 0,
        ["sourceRole"] = "gun_soldier",
        ["entry"] = {
          ["x"] = -0.31779844,
          ["y"] = 0,
          ["z"] = 1.5027905
        },
        ["finish"] = {
          ["x"] = 0.26111406,
          ["y"] = 0,
          ["z"] = 0.12205267
        }
      },
      ["B"] = {
        ["path"] = "/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddgun_b06_original_action.gani",
        ["bodySHA256"] = "851040c99e7b72fbf1dd99ecf9ab5a343818152dae500a1e60fb7e27db9e5d7c",
          ["entryRootYaw"] = 3.141592741013,
        ["sourceRole"] = "gun_player",
        ["entry"] = {
          ["x"] = -0.31779844,
          ["y"] = 0,
          ["z"] = 1.5027905
        },
        ["finish"] = {
          ["x"] = -0.26111406,
          ["y"] = 0,
          ["z"] = -0.12205279
        }
      }
    },
    {
      ["index"] = 7,
      ["name"] = "bridge",
      ["sourceRound"] = 2,
      ["frames"] = 24,
      ["A"] = {
        ["path"] = "/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddgun_a07_bridge.gani",
        ["bodySHA256"] = "ea2cd2f9039853454ee6466048ccd0af9b8d115579a171ea6e87cd80ce62d0a4",
          ["entryRootYaw"] = -0.453402029363,
        ["sourceRole"] = "gun_soldier",
        ["entry"] = {
          ["x"] = 0.26111406,
          ["y"] = 0,
          ["z"] = 0.12205267
        },
        ["finish"] = {
          ["x"] = 0.24591428,
          ["y"] = 0,
          ["z"] = 0.11450052
        }
      },
      ["B"] = {
        ["path"] = "/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddgun_b07_bridge.gani",
        ["bodySHA256"] = "15c0830c971856f4508809c5c6f7ae65be2607efe3492b426706106026b45e14",
          ["entryRootYaw"] = 3.141592741013,
        ["sourceRole"] = "gun_player",
        ["entry"] = {
          ["x"] = -0.26111406,
          ["y"] = 0,
          ["z"] = -0.12205279
        },
        ["finish"] = {
          ["x"] = -0.26125193,
          ["y"] = 0,
          ["z"] = -0.122091115
        }
      }
    },
    {
      ["index"] = 8,
      ["name"] = "recovery_a",
      ["sourceRound"] = 2,
      ["frames"] = 203,
      ["A"] = {
        ["path"] = "/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddgun_a08_recovery_a.gani",
        ["bodySHA256"] = "4d0abbff9213053ee5fd016d14551480940a7ab062f2a39c74f2a7c9a8c3f26c",
          ["entryRootYaw"] = -0.4288523579557,
        ["sourceRole"] = "gun_soldier",
        ["entry"] = {
          ["x"] = 0.24591428,
          ["y"] = 0,
          ["z"] = 0.11450052
        },
        ["finish"] = {
          ["x"] = 0.3018682,
          ["y"] = 0,
          ["z"] = 0.06801295
        }
      },
      ["B"] = {
        ["path"] = "/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddgun_b08_recovery_a.gani",
        ["bodySHA256"] = "6898f46e5868bb896c352beb9bc26f97c7dcc20396b84ab6c27404ff62433222",
          ["entryRootYaw"] = 2.878450879151,
        ["sourceRole"] = "gun_player",
        ["entry"] = {
          ["x"] = -0.26125193,
          ["y"] = 0,
          ["z"] = -0.122091115
        },
        ["finish"] = {
          ["x"] = -0.26125193,
          ["y"] = 0,
          ["z"] = -0.122091115
        }
      }
    },
    {
      ["index"] = 9,
      ["name"] = "recovery_b",
      ["sourceRound"] = 2,
      ["frames"] = 230,
      ["A"] = {
        ["path"] = "/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddgun_a09_recovery_b.gani",
        ["bodySHA256"] = "36e34ce63a9a46a2d400ad035de7c2307fa00665470e8218f54617f9b6748af2",
          ["entryRootYaw"] = -0.4288523579557,
        ["sourceRole"] = "gun_soldier",
        ["entry"] = {
          ["x"] = 0.3018682,
          ["y"] = 0,
          ["z"] = 0.06801295
        },
        ["finish"] = {
          ["x"] = 0.17855772,
          ["y"] = 0,
          ["z"] = -0.26647544
        }
      },
      ["B"] = {
        ["path"] = "/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddgun_b09_recovery_b.gani",
        ["bodySHA256"] = "5d85ce58325aa898b7d0e7707c5f027a3e0c2b54a49251123457aa7ed7d300aa",
          ["entryRootYaw"] = 2.878450879151,
        ["sourceRole"] = "gun_player",
        ["entry"] = {
          ["x"] = -0.26125193,
          ["y"] = 0,
          ["z"] = -0.122091115
        },
        ["finish"] = {
          ["x"] = -0.26125193,
          ["y"] = 0,
          ["z"] = -0.122091115
        }
      }
    },
    {
      ["index"] = 10,
      ["name"] = "opposite_role_step",
      ["sourceRound"] = 2,
      ["frames"] = 96,
      ["A"] = {
        ["path"] = "/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddgun_a10_opposite_role_step.gani",
        ["bodySHA256"] = "2feea039ffc09152df5821d14d688048288c9606792fdf755577a3501e10e684",
          ["entryRootYaw"] = -0.4288523579557,
        ["sourceRole"] = "gun_soldier",
        ["entry"] = {
          ["x"] = 0.17855772,
          ["y"] = 0,
          ["z"] = -0.26647538
        },
        ["finish"] = {
          ["x"] = 0,
          ["y"] = 0,
          ["z"] = 0
        }
      },
      ["B"] = {
        ["path"] = "/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddgun_b10_opposite_role_step.gani",
        ["bodySHA256"] = "10c1164a6fc278e178f23f1b5e525e7b0f7c0af3b5c72a60b7e31de457872219",
          ["entryRootYaw"] = 2.878450879151,
        ["sourceRole"] = "gun_player",
        ["entry"] = {
          ["x"] = -0.26125196,
          ["y"] = 0,
          ["z"] = -0.122091055
        },
        ["finish"] = {
          ["x"] = 0,
          ["y"] = 0,
          ["z"] = 0
        }
      }
    }
  },
  ["stations"] = {
    {
      ["number"] = 1,
      ["heading"] = -0.06906633156117745,
      ["A"] = {
        ["route"] = "nlab_gun_cycle_19373688",
        ["routePoint"] = 0,
        ["terminalPoint"] = 1,
        ["mark"] = {
          ["x"] = 10.056005025793997,
          ["y"] = 0.0,
          ["z"] = -20.500413954762877
        },
        ["walkHeading"] = -0.06903018877194303
      },
      ["B"] = {
        ["route"] = "nlab_gun_cycle_23324248",
        ["routePoint"] = 0,
        ["terminalPoint"] = 1,
        ["mark"] = {
          ["x"] = 9.770369028161081,
          ["y"] = 0.0,
          ["z"] = -18.713237702341615
        },
        ["walkHeading"] = 3.0725145271867578
      }
    },
    {
      ["number"] = 2,
      ["heading"] = -0.06906600975875501,
      ["A"] = {
        ["route"] = "nlab_gun_cycle_29900334",
        ["routePoint"] = 0,
        ["terminalPoint"] = 1,
        ["mark"] = {
          ["x"] = 14.863377785110169,
          ["y"] = 0.0,
          ["z"] = -20.557936774464682
        },
        ["walkHeading"] = -0.06903018877194303
      },
      ["B"] = {
        ["route"] = "nlab_gun_s2_end_fSsZJqTN_arrive",
        ["routePoint"] = 0,
        ["terminalPoint"] = 1,
        ["mark"] = {
          ["x"] = 14.57774236259491,
          ["y"] = 0.0,
          ["z"] = -18.77076043012516
        },
        ["walkHeading"] = 3.0725145271867578
      }
    }
  }
}

end)()
local stationChildKey={}
local shiftStartKey={}
local shiftTrainingPolicy=(function()
-- Ordinary Command training uses one four-person class at a time. The same
-- selection and session code handles the operator's rehearsal and accepted shifts.
local Training = {}
local classes = {"arm_check_cycle", "punch_counter", "kick_cycle", "grounded_counter"}
local restSeconds = 1200
local retrySeconds = 60

function Training.Accepted(proof)
 if proof.fixedStationSessionVerified ~= true or proof.rumbleVerifiedAbsent ~= true then return false end
 local accepted = proof.scheduledSceneDrills
 if type(accepted) ~= "table" then return false end
 for _, scene in ipairs(classes) do
  if accepted[scene] ~= true then return false end
 end
 return true
end

function Training.Create(api, world, accepted, port)
 local trial = false
 local activeScene, lastReason
 local index, completed = 1, 0
 local training = {}

 local function mode()
  if trial then return "trial" end
  if accepted and api.automatic then return "automatic" end
  return "off"
 end

 function training.Arm()
  if trial then return true end
  assert(api.ready and not api.automatic and not port.busy(), "finish current training before arming a shift trial")
  assert(port.safe(), "shift training requires ordinary offline Command")
  trial, index, completed = true, 1, 0
  lastReason = nil
  api.nextAutomatic = port.now()
  return true
 end

 function training.Disarm(reason)
  if trial then trial = false; lastReason = reason end
 end

 function training.Enabled()
  return mode() ~= "off"
 end

 function training.Snapshot()
  return {mode=mode(), nextScene=classes[index], activeScene=activeScene,
   completedClasses=completed, lastReason=lastReason, nativeScheduleAccepted=accepted}
 end

 local function failed(reason)
  trial = false
  if accepted then api.automatic = false end
  lastReason = reason
 end

 function training.Closed(result)
  if not activeScene then return end
  local scene = activeScene
  activeScene = nil
  api.nextAutomatic = port.now() + restSeconds
  local identity = type(result.rehearsal) == "table" and result.rehearsal.technique or result.rehearsal
  if identity == scene and result.state == "FINISHED" and result.cleanupComplete == true
    and (result.completedRounds or 0) >= 4 and (result.completedCycles or 0) >= 2 then
   completed = completed + 1
   index = index % #classes + 1
   lastReason = "complete"
   if trial and completed >= #classes then trial = false end
  elseif result.reason == "scheduled muster" and result.cleanupComplete == true then
   lastReason = result.reason
  else
   failed(result.reason or "training ended before both pairs completed their cycles and returned to duty")
  end
 end

 function training.Update(roster, observations)
  if not training.Enabled() or activeScene or not roster or not observations then return end
  local now = port.now()
  if now < api.nextAutomatic or not world.config.autonomousDuties then return end
  if not port.onShift() or not port.safe() or world.group or world.assemblyReservation
    or (world.externalActivities or 0) ~= 0 then return end
  api.nextAutomatic = now + retrySeconds
  local cohort, reason = port.select(roster, observations)
  if not cohort or #cohort ~= 4 then lastReason = reason or "four eligible soldiers required"; return end
  activeScene = classes[index]
  local ok, err = pcall(port.start, roster, observations, activeScene, cohort)
  if not ok then
   activeScene = nil
   failed(tostring(err))
  end
 end
 return training
end
return Training
end)()
local M={version="0.3.0-counter-no-overrides"}
function M.Create(core,world,layout,soldiers,proof,stationOptions)
 local root=InfCore.paths.mod.."nlab/"
 local policy=assert(loadfile(root.."CqcRosterPolicy.lua"))()
 local pairs=assert(loadfile(root.."CqcPairPlan.lua"))()
 local formation=assert(loadfile(root.."CqcTrainingPlan.lua"))()
 local drill=assert(loadfile(root.."CqcDrillSession.lua"))()
 local observer=assert(loadfile(root.."NativeMotionObserver.lua"))()
 local counterProfile=(function()
-- Generated only from exact reopened private motion/route evidence. No native acceptance.
return {
 ["version"]="0.3.0-counter-diagnostic",
 ["basis"]="section-local-rigid",
 ["optionalTransformOverrides"]="omitted",
 ["nativeAccepted"]=false,
 ["privateBankSha256"]="5adde079ffd3bbeb164005612e0db2d2f396936ef53fbe1518f33579fda7d46f",
 ["bankReceiptSHA256"]="22f98ddd51dec7e7c5a18e1fa2986ddf985f3100b9e610916f77aee96c2e4067",
 ["coordinatesSHA256"]="71b5d1146fba5d4d82c542b94a470b520b0e3d8f6a686ff174eb1397a937f52f",
 ["approachesSHA256"]="cf7fb71cacc733db20183f623cb2d8b53971b180f30037f1ef85b69d48b0cc5d",
 ["frameIntervals"]={185,203,230,96},
 ["selectedIntervalsPerSecond"]=30,
 ["nativeEffectiveRateVerified"]=false,
 ["rounds"]=4,
 ["cycles"]=2,
 ["readyDelta"]={
  ["x"]=-0.13808567449450493,
  ["y"]=0.0,
  ["z"]=1.5363250374794006
 },
 ["actions"]={{
   ["name"]="contact",
   ["frames"]=185,
   ["initiator"]={
    ["path"]="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddwalk_counter.gani",
    ["bodySHA256"]="2983f0e5529b231054693afafaff1182e795c23c1bea68c150e7a7b9074862ef",
    ["frames"]=185,
    ["entry"]={
     ["x"]=0.0,
     ["y"]=0.0,
     ["z"]=0.0
    },
    ["finish"]={
     ["x"]=0.3430963158607483,
     ["y"]=0.0,
     ["z"]=0.2865593135356903
    },
    ["entryRotation"]={0.0,0.0,0.0,1.0},
    ["exitRotation"]={0.0,-0.3827720582485199,0.0,0.9238427877426147},
    ["exitYawRadians"]=-0.7855900070407642,
    ["sourceEntry"]={
     ["x"]=0.09731582552194595,
     ["y"]=0.0,
     ["z"]=-0.7851952314376831
    },
    ["sourceEntryYawRadians"]=0.0,
    ["roleOpening"]={
     ["x"]=0.09731582552194595,
     ["y"]=0.0,
     ["z"]=-0.7851952314376831
    },
    ["roleOpeningYawRadians"]=0.0
   },
   ["receiver"]={
    ["path"]="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddwalk_fall.gani",
    ["bodySHA256"]="5924e7b57cacc122f62a74b679dc1f43cbef96d1ae47a832303064cdb988e670",
    ["frames"]=185,
    ["entry"]={
     ["x"]=0.0,
     ["y"]=0.0,
     ["z"]=0.0
    },
    ["finish"]={
     ["x"]=0.06963016092777252,
     ["y"]=0.0,
     ["z"]=0.09132979810237885
    },
    ["entryRotation"]={0.0,0.0,0.0,1.0},
    ["exitRotation"]={0.0,-0.9238428473472595,0.0,0.38277196884155273},
    ["exitYawRadians"]=-2.3560028091165695,
    ["sourceEntry"]={
     ["x"]=-0.040769848972558975,
     ["y"]=0.0,
     ["z"]=0.7511298060417175
    },
    ["sourceEntryYawRadians"]=3.141592502593994,
    ["roleOpening"]={
     ["x"]=-0.040769848972558975,
     ["y"]=0.0,
     ["z"]=0.7511298060417175
    },
    ["roleOpeningYawRadians"]=3.141592502593994
   }
  },{
   ["name"]="watch",
   ["frames"]=203,
   ["initiator"]={
    ["path"]="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddwalk_watch_a.gani",
    ["bodySHA256"]="4cb4540b9958b3e0e4477805b67a62a1052ced2799dba38a03376b2aacbbbad8",
    ["frames"]=203,
    ["entry"]={
     ["x"]=0.0,
     ["y"]=0.0,
     ["z"]=0.0
    },
    ["finish"]={
     ["x"]=0.0,
     ["y"]=0.0,
     ["z"]=0.0
    },
    ["entryRotation"]={0.0,0.0,0.0,1.0},
    ["exitRotation"]={0.0,0.0,0.0,1.0},
    ["exitYawRadians"]=0.0,
    ["sourceEntry"]={
     ["x"]=0.44041213393211365,
     ["y"]=0.0,
     ["z"]=-0.4986359179019928
    },
    ["sourceEntryYawRadians"]=-0.7855900526046753,
    ["roleOpening"]={
     ["x"]=0.09731582552194595,
     ["y"]=0.0,
     ["z"]=-0.7851952314376831
    },
    ["roleOpeningYawRadians"]=0.0
   },
   ["receiver"]={
    ["path"]="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddwalk_recover_a.gani",
    ["bodySHA256"]="50ef01cd678dd9a1fbbaad83a58b47d47462875ed7c769ded92cecde827c92d8",
    ["frames"]=203,
    ["entry"]={
     ["x"]=0.0,
     ["y"]=0.0,
     ["z"]=0.0
    },
    ["finish"]={
     ["x"]=0.031571242958307266,
     ["y"]=0.0,
     ["z"]=-0.06553764641284943
    },
    ["entryRotation"]={0.0,0.0,0.0,1.0},
    ["exitRotation"]={0.0,0.0,0.0,1.0},
    ["exitYawRadians"]=0.0,
    ["sourceEntry"]={
     ["x"]=-0.11040886491537094,
     ["y"]=0.0,
     ["z"]=0.6598313450813293
    },
    ["sourceEntryYawRadians"]=0.7855900526046753,
    ["roleOpening"]={
     ["x"]=-0.040769848972558975,
     ["y"]=0.0,
     ["z"]=0.7511298060417175
    },
    ["roleOpeningYawRadians"]=3.141592502593994
   }
  },{
   ["name"]="recover",
   ["frames"]=230,
   ["initiator"]={
    ["path"]="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddwalk_watch_b.gani",
    ["bodySHA256"]="0d1afdd93cc6c9b73a313487c5d0e1e3ed1125e05bdcc8a5cfa4098adadaa78a",
    ["frames"]=230,
    ["entry"]={
     ["x"]=0.0,
     ["y"]=0.0,
     ["z"]=0.0
    },
    ["finish"]={
     ["x"]=0.0,
     ["y"]=0.0,
     ["z"]=0.0
    },
    ["entryRotation"]={0.0,0.0,0.0,1.0},
    ["exitRotation"]={0.0,0.0,0.0,1.0},
    ["exitYawRadians"]=0.0,
    ["sourceEntry"]={
     ["x"]=0.44041213393211365,
     ["y"]=0.0,
     ["z"]=-0.4986359179019928
    },
    ["sourceEntryYawRadians"]=-0.7855900526046753,
    ["roleOpening"]={
     ["x"]=0.09731582552194595,
     ["y"]=0.0,
     ["z"]=-0.7851952314376831
    },
    ["roleOpeningYawRadians"]=0.0
   },
   ["receiver"]={
    ["path"]="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddwalk_recover_b.gani",
    ["bodySHA256"]="cd6511710c6c6bbf4c8959fedcf96303551fdfeea7922ddb4dcceeac6a8d4375",
    ["frames"]=230,
    ["entry"]={
     ["x"]=0.0,
     ["y"]=0.0,
     ["z"]=0.0
    },
    ["finish"]={
     ["x"]=-0.2511746883392334,
     ["y"]=0.0,
     ["z"]=-0.2529805302619934
    },
    ["entryRotation"]={0.0,0.0,0.0,1.0},
    ["exitRotation"]={0.0,0.0,0.0,1.0},
    ["exitYawRadians"]=0.0,
    ["sourceEntry"]={
     ["x"]=-0.13443991541862488,
     ["y"]=0.0,
     ["z"]=0.5911695957183838
    },
    ["sourceEntryYawRadians"]=0.7855900526046753,
    ["roleOpening"]={
     ["x"]=-0.040769848972558975,
     ["y"]=0.0,
     ["z"]=0.7511298060417175
    },
    ["roleOpeningYawRadians"]=3.141592502593994
   }
  },{
   ["name"]="return",
   ["frames"]=96,
   ["initiator"]={
    ["path"]="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddwalk_step_lead.gani",
    ["bodySHA256"]="790a5d549e04ed5eec3dc06792389f153de760bf033d705c8be3d8428170fb2c",
    ["frames"]=96,
    ["entry"]={
     ["x"]=0.0,
     ["y"]=0.0,
     ["z"]=0.0
    },
    ["finish"]={
     ["x"]=-0.4452260732650757,
     ["y"]=0.0,
     ["z"]=0.04006314277648926
    },
    ["entryRotation"]={0.0,0.0,0.0,1.0},
    ["exitRotation"]={0.0,0.3827720582485199,0.0,0.9238427877426147},
    ["exitYawRadians"]=0.7855900070407642,
    ["sourceEntry"]={
     ["x"]=0.44041213393211365,
     ["y"]=0.0,
     ["z"]=-0.4986359179019928
    },
    ["sourceEntryYawRadians"]=-0.7855900526046753,
    ["roleOpening"]={
     ["x"]=0.09731582552194595,
     ["y"]=0.0,
     ["z"]=-0.7851952314376831
    },
    ["roleOpeningYawRadians"]=0.0
   },
   ["receiver"]={
    ["path"]="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddwalk_step_partner.gani",
    ["bodySHA256"]="77297a3ba7d4f7a8c0a214a4f0fa367f9ce62841d7e0b913aa9d886df5e155cf",
    ["frames"]=96,
    ["entry"]={
     ["x"]=0.0,
     ["y"]=0.0,
     ["z"]=0.0
    },
    ["finish"]={
     ["x"]=0.2042660415172577,
     ["y"]=0.0,
     ["z"]=0.43231523036956787
    },
    ["entryRotation"]={0.0,0.0,0.0,1.0},
    ["exitRotation"]={0.0,0.9238428473472595,0.0,0.38277196884155273},
    ["exitYawRadians"]=2.3560028091165695,
    ["sourceEntry"]={
     ["x"]=-0.4909317195415497,
     ["y"]=0.0,
     ["z"]=0.589961051940918
    },
    ["sourceEntryYawRadians"]=0.7855900526046753,
    ["roleOpening"]={
     ["x"]=-0.040769848972558975,
     ["y"]=0.0,
     ["z"]=0.7511298060417175
    },
    ["roleOpeningYawRadians"]=3.141592502593994
   }
  }},
 ["holds"]={
  ["initiator"]={
   ["path"]="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddwalk_ready_lead.gani",
   ["bodySHA256"]="84a23765dbfe671b8bf16e3ca3a53ab4ca88b5401b06458033f65fb835499d12",
   ["frames"]=6,
   ["entry"]={
    ["x"]=0.0,
    ["y"]=0.0,
    ["z"]=0.0
   },
   ["finish"]={
    ["x"]=0.0,
    ["y"]=0.0,
    ["z"]=0.0
   },
   ["entryRotation"]={0.0,0.0,0.0,1.0},
   ["exitRotation"]={0.0,0.0,0.0,1.0},
   ["exitYawRadians"]=0.0,
   ["sourceEntry"]={
    ["x"]=0.09731582552194595,
    ["y"]=0.0,
    ["z"]=-0.7851952314376831
   },
   ["sourceEntryYawRadians"]=0.0,
   ["roleOpening"]={
    ["x"]=0.09731582552194595,
    ["y"]=0.0,
    ["z"]=-0.7851952314376831
   },
   ["roleOpeningYawRadians"]=0.0
  },
  ["receiver"]={
   ["path"]="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddwalk_ready_partner.gani",
   ["bodySHA256"]="8ba3722b57300d8d2e175e4eb4d73251ff701100d4adf21526e8c8cdaf5ab8c7",
   ["frames"]=6,
   ["entry"]={
    ["x"]=0.0,
    ["y"]=0.0,
    ["z"]=0.0
   },
   ["finish"]={
    ["x"]=0.0,
    ["y"]=0.0,
    ["z"]=0.0
   },
   ["entryRotation"]={0.0,0.0,0.0,1.0},
   ["exitRotation"]={0.0,0.0,0.0,1.0},
   ["exitYawRadians"]=0.0,
   ["sourceEntry"]={
    ["x"]=-0.040769848972558975,
    ["y"]=0.0,
    ["z"]=0.7511298060417175
   },
   ["sourceEntryYawRadians"]=3.141592502593994,
   ["roleOpening"]={
    ["x"]=-0.040769848972558975,
    ["y"]=0.0,
    ["z"]=0.7511298060417175
   },
   ["roleOpeningYawRadians"]=3.141592502593994
  }
 },
 ["stations"]={{
   ["station"]=1,
   ["center"]={9.913187039386344,0.0,-19.60682616002523},
   ["openingWorldOrigin"]={9.883809330349065,0.0,-19.59177872029482},
   ["openingYawRadians"]=-0.0688453454536054,
   ["oppositeWorldOrigin"]={9.942564748423623,0.0,-19.621873599755638},
   ["oppositeYawRadians"]=3.072747308136188,
   ["widthMetres"]=1.542518152801087,
   ["oppositeRoleMarkErrorMm"]=0.0009151423130567257,
   ["marks"]={{
     ["role"]="lead",
     ["name"]="nlab_c1_counter_s1_lead_01602",
     ["hash"]=4294908224,
     ["xyz"]={10.03490924835205,0.0,-20.368419647216797},
     ["routeYawDegrees"]=356.0558480201419,
     ["sourceHeadingDegrees"]=356.0554522663882,
     ["headingQuantizationDegrees"]=0.0003957537536956489,
     ["distanceInsideWiderEndMetres"]=0.39903902131155655,
     ["firstPoseRootErrorMm"]=0.00034354477220832993
    },{
     ["role"]="partner",
     ["name"]="nlab_c1_counter_s1_partner_20508",
     ["hash"]=4294957805,
     ["xyz"]={9.791464805603027,0.0,-18.845232009887695},
     ["routeYawDegrees"]=176.0531013962005,
     ["sourceHeadingDegrees"]=176.05545727534457,
     ["headingQuantizationDegrees"]=0.002355879144078882,
     ["distanceInsideWiderEndMetres"]=0.39903836275717586,
     ["firstPoseRootErrorMm"]=0.0009151423164077275
    }}
  },{
   ["station"]=2,
   ["center"]={14.720560039386344,0.0,-19.66434816002523},
   ["openingWorldOrigin"]={14.691182330349065,0.0,-19.64930072029482},
   ["openingYawRadians"]=-0.0688453454536054,
   ["oppositeWorldOrigin"]={14.749937748423623,0.0,-19.67939559975564},
   ["oppositeYawRadians"]=3.072747308136188,
   ["widthMetres"]=1.542518152801087,
   ["oppositeRoleMarkErrorMm"]=0.0009016647276789635,
   ["marks"]={{
     ["role"]="lead",
     ["name"]="nlab_c1_counter_s2_lead_25136",
     ["hash"]=4294884831,
     ["xyz"]={14.84228229522705,0.0,-20.425941467285156},
     ["routeYawDegrees"]=356.0558480201419,
     ["sourceHeadingDegrees"]=356.0554522663882,
     ["headingQuantizationDegrees"]=0.0003957537536956489,
     ["distanceInsideWiderEndMetres"]=0.39903919159028645,
     ["firstPoseRootErrorMm"]=0.0003266625550329885
    },{
     ["role"]="partner",
     ["name"]="nlab_c1_counter_s2_partner_51387",
     ["hash"]=4294869462,
     ["xyz"]={14.598837852478027,0.0,-18.902755737304688},
     ["routeYawDegrees"]=176.0531013962005,
     ["sourceHeadingDegrees"]=176.05545727534457,
     ["headingQuantizationDegrees"]=0.002355879144078882,
     ["distanceInsideWiderEndMetres"]=0.39904007592326907,
     ["firstPoseRootErrorMm"]=0.0009016647242737349
    }}
  }}
}

 end)()
 local armProfile={
 ["version"]="0.1.0-arm-check-cycle",
 ["registered"]=true,
 ["sourceDelta"]={
  ["x"]=0.6498551964759827,
  ["y"]=0,
  ["z"]=0.9601704478263855,
 },
 ["rounds"]={
  [1]={
   ["a"]={
    ["path"]="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010060_arm_round1_a.gani",
    ["sha256"]="768cc8b432c21ed3b2fe90cb2635421c30bab831e7e714056ef70fdd5d4e3f42",
    ["holdPath"]="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010060_arm_hold_round1_a.gani",
    ["holdSha256"]="0d5ceaa69eecf54ed6368029a7e9fea52f820df3f41f6f4e2c7c713d30851c9f",
    ["frames"]=290,
    ["holdFrames"]=6,
    ["finish"]={
     ["x"]=0.0,
     ["y"]=-0.0006781816482543945,
     ["z"]=0.0,
    },
   },
   ["b"]={
    ["path"]="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010060_arm_round1_b.gani",
    ["sha256"]="11483c3a6110df2f1dc571ba4431e2627e71ee1cea3826736f17642a1991c300",
    ["holdPath"]="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010060_arm_hold_round1_b.gani",
    ["holdSha256"]="fa746c8491e814951f3f5097ee71ccb36a401ef20da6ec64170edeaa9406e59b",
    ["frames"]=290,
    ["holdFrames"]=6,
    ["finish"]={
     ["x"]=0.0,
     ["y"]=0.0,
     ["z"]=0.0,
    },
   },
  },
  [2]={
   ["a"]={
    ["path"]="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010060_arm_round2_a.gani",
    ["sha256"]="8e5545b97eabe05c99c6ceca20d9b1303f49a4fb5ef5fc9937a7d9683d677a3b",
    ["holdPath"]="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010060_arm_hold_round2_a.gani",
    ["holdSha256"]="b2db329a6c6cfb3060e3a7273aed2d32b14756c7708f9ce493a97a707a17cec3",
    ["frames"]=290,
    ["holdFrames"]=6,
    ["finish"]={
     ["x"]=0.0,
     ["y"]=0.0,
     ["z"]=0.0,
    },
   },
   ["b"]={
    ["path"]="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010060_arm_round2_b.gani",
    ["sha256"]="0bc69a7d5b4904390f69b03fd1177434bb8474bdbec1bb8b3cedb1f8da8d06c6",
    ["holdPath"]="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010060_arm_hold_round2_b.gani",
    ["holdSha256"]="3c5f11d5b91578f4b09a2bf8666569ddd6e0ad6263d80740938b3b8378f019d2",
    ["frames"]=290,
    ["holdFrames"]=6,
    ["finish"]={
     ["x"]=0.0,
     ["y"]=-0.0006781816482543945,
     ["z"]=0.0,
    },
   },
  },
 },
 ["stations"]={
  [1]={
   ["marks"]={
    [1]={
     ["name"]="nlab_arm_check_20383939",
     ["xyz"]={
      [1]=10.0046778,
      [2]=0,
      [3]=-20.1792679,
     },
     ["heading"]=-0.7534836854981972,
     ["routePoint"]=0,
     ["standingNode"]=1,
    },
    [2]={
     ["name"]="nlab_arm_check_22062825",
     ["xyz"]={
      [1]=9.821696,
      [2]=0,
      [3]=-19.0343838,
     },
     ["heading"]=2.720172938663298,
     ["routePoint"]=0,
     ["standingNode"]=1,
    },
   },
  },
  [2]={
   ["marks"]={
    [1]={
     ["name"]="nlab_arm_check_26843717",
     ["xyz"]={
      [1]=14.8120508,
      [2]=0,
      [3]=-20.23679,
     },
     ["heading"]=-0.7534836854981972,
     ["routePoint"]=0,
     ["standingNode"]=1,
    },
    [2]={
     ["name"]="nlab_arm_check_61455402",
     ["xyz"]={
      [1]=14.6290693,
      [2]=0,
      [3]=-19.0919075,
     },
     ["heading"]=2.720172938663298,
     ["routePoint"]=0,
     ["standingNode"]=1,
    },
   },
  },
 },
 ["allowedPaths"]={
  ["/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010060_arm_round1_a.gani"]=true,
  ["/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010060_arm_hold_round1_a.gani"]=true,
  ["/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010060_arm_round1_b.gani"]=true,
  ["/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010060_arm_hold_round1_b.gani"]=true,
  ["/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010060_arm_round2_a.gani"]=true,
  ["/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010060_arm_hold_round2_a.gani"]=true,
  ["/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010060_arm_round2_b.gani"]=true,
  ["/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010060_arm_hold_round2_b.gani"]=true,
 },
 ["provenance"]={
  ["r2SHA256"]="17eb172c92c52ad6241aa1163629a0feb1c9343bdba23371c503c42d9b4517d8",
  ["holdReviewSHA256"]="82ec3bd1f0848051ea5e9baa5e845c9a92aaa4914755c71a2b6dfdfbe506921a",
  ["bankBuildSHA256"]="b9bbf91b6dd244e6e700b9cd3dd34df5d6dd11ce6e661d952a4cc559ca694038",
  ["privateBankSHA256"]="e7bfd534818efda5476ec55e254069d7cb1e2c9cac0e2f66099878fae4534f8d",
  ["nativeContinuityVerified"]=false,
  ["actualBankSource"]="physically reopened private candidate; root owns installation",
  ["routeFPKSHA256"]="ba6be74e5aa70609441b708860910ab4ce8b0a94374c22adf708dc61fd28300f",
  ["routeReceiptSHA256"]="9b1ef41fc8f640d1ac5d78a89f5d7ce3c79b82b422a19592623a91dd97a9aad6",
 },
}
  local stationChild=stationOptions and stationOptions.key==stationChildKey
  local gunChild=stationChild and stationOptions.scene=="gun_counter"
  local armChild=stationChild and stationOptions.scene=="arm_check_cycle"
  local groundedChild=stationChild and stationOptions.scene=="grounded_counter"
  local stationNumber=stationChild and stationOptions.station
 -- The unchanged four-person policy admits the whole cohort before either child.
 -- The private key prevents a public two-person admission path.
 if stationChild then
  -- Only the cohort owns the real registry lease. Each pair closes its own handle.
  observer.Attach=function(registry,subscriptions)
   return assert(stationOptions.prepared).Listen(stationOptions.station,registry,subscriptions)
  end
  local captured=assert(stationOptions.cohort)
  policy.Select=function(roster,actors,observations,site,limit,defer,prepare,service)
   assert(limit==2 and #roster==2 and #captured==2,"private station pair changed")
   local out={}
   for i,a in ipairs(captured)do
    local actor,o=actors[a.id],observations[a.id]
    assert(roster[i].id==a.id and roster[i].name==a.identity and actor and actor.name==a.identity
     and not actor.activityOwner and o and o.real==true and o.available==true and o.alive~=false
     and not policy.UrgentNeed(actor,defer) and not(service and service(actor)),"captured station pair unavailable")
    out[i]={id=a.id,identity=a.identity,native=true,role="soldier",available=true,label=a.label}
   end
   return out
  end
  pairs.Build=function(actors)
   assert(#actors==2 and actors[1].id~=actors[2].id and actors[1].identity~=actors[2].identity,"station pair identity changed")
   local a,b=actors[1],actors[2]
   return {participants=2,pairs=1,fixedPartners=true,rounds={
    {{slot=1,initiator=a.id,receiver=b.id,initiatorIdentity=a.identity,receiverIdentity=b.identity,reverse=false}},
    {{slot=1,initiator=b.id,receiver=a.id,initiatorIdentity=b.identity,receiverIdentity=a.identity,reverse=true}}}}
  end
 end
 local paired=proof.pairedPlaybackVerified==true
 local mode=paired and "paired"or "technique"
 local aliasTrial=proof.neutralAliasTrial==true
 local roleCalibration=proof.neutralRolePlacementCalibration==true
 -- ROOT-SELECTED EXPERIMENT: Fox-local translation is hypothesized native at heading zero.
 -- These stored components are not source-verified native world transforms or floor proof.
 assert(not roleCalibration or(aliasTrial and paired and proof.calibrationContactHeading==0),"role calibration requires paired aliases and exactly zero contact heading")
 local armPaths={
  initiator="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010060_dd_check.gani",
  receiver="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010060_dd_feed.gani"}
 local scenePaths={arm_check_cycle={initiator=armProfile.rounds[1].a.path,receiver=armProfile.rounds[1].b.path},arm_check=armPaths,punch={
  initiator="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_punch.gani",
  receiver="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_recoil.gani"}}
 -- Original spacing between the two walked marks in the standing-punch formation.
 local punchStart={x=0.4806535840034485,y=0.0004494786262512207,z=0.8024905920028687}
 local punchEnd={initiator={x=-0.20328252017498016,y=-0.0012041329173371196,z=0.11174553632736206},
  receiver={x=1.0854811668395996,y=0.005964398384094238,z=1.3630176782608032}}
 -- The two body-only aliases contain 304 forward frame intervals at the authored 30 fps.
 local continuousFrames=304
 scenePaths.punch_counter={
  initiator="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_drill_lead.gani",
  receiver="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_drill_partner.gani"}
 local returnEnd={initiator={x=0,y=0.000449478626251221,z=0},
  receiver={x=0,y=0,z=0}}
 local holdPaths={
  -- Fox removes the first root rotation during PlayMotion. Restore the
  -- authored role orientation for both the ready pose and the exchange.
  rootYaw={initiator=0,receiver=-2.20870466443},
  initiator="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_hold_punch.gani",
  receiver="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_hold_recoil.gani"}
 -- Soldier2 roots are relative to that participant's own walked mark for every action.
 local kickReadyDelta={x=-1.1150248461840442,y=0,z=2.0579388732688373}
 local kickPrefix="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_"
 local kickHolds={initiator=kickPrefix.."kick_hold.gani",receiver=kickPrefix.."fall_hold.gani"}
 local kickActions={
  {name="strike",frames=318,initiator={path=kickPrefix.."kick_strike.gani",sourceRootYaw=-1.00576995298,entry={x=0,y=0,z=0},finish={x=0,y=0,z=0}},receiver={path=kickPrefix.."fall_strike.gani",sourceRootYaw=1.46300804807,entry={x=0,y=0,z=0},finish={x=0.10199815395498568,y=-0.0035456663463264704,z=0.6663548483098598}}},
  {name="watch",frames=256,initiator={path=kickPrefix.."kick_watch.gani",sourceRootYaw=-1.00576995298,entry={x=0,y=0,z=0},finish={x=0,y=0,z=0}},receiver={path=kickPrefix.."fall_watch.gani",sourceRootYaw=-1.10396880363,entry={x=0.10199815395498568,y=-0.0035456663463264704,z=0.6663548483098598},finish={x=0.099001530438902918,y=0.0010879874462261796,z=0.65878815786491352}}},
  {name="rise",frames=145,initiator={path=kickPrefix.."kick_rise.gani",sourceRootYaw=-1.00576995298,entry={x=0,y=0,z=0},finish={x=0,y=0,z=0}},receiver={path=kickPrefix.."fall_rise.gani",sourceRootYaw=-1.4246491385,entry={x=0.099001530438902918,y=0.0010879874462261796,z=0.65878815786491352},finish={x=-0.0012754761872262321,y=0.0080984737724065781,z=0.74252457754264789}}},
  {name="return",frames=247,initiator={path=kickPrefix.."kick_return.gani",sourceRootYaw=-1.00576995298,entry={x=0,y=0,z=0},finish={x=0,y=0,z=0}},receiver={path=kickPrefix.."fall_return.gani",sourceRootYaw=2.13121987751,entry={x=-0.0012754761872262321,y=0.0080984737724065781,z=0.74252457754264789},finish={x=0,y=0,z=0}}},
 }
 scenePaths.kick_cycle=kickActions[1]
 scenePaths.gun_counter={initiator=forwardCounter.profile.actions[1].A.path,receiver=forwardCounter.profile.actions[1].B.path,provider=forwardCounter}
  scenePaths.grounded_counter=counterProfile.actions[1]
 local function scoreActions(scene)return scene=="grounded_counter" and counterProfile.actions or kickActions end
 local function usesMatchedHold(scene)return scene=="punch_counter" or scene=="kick_cycle" or scene=="grounded_counter" or scene=="arm_check_cycle" end
 local function sceneOffset(scene)return scene=="arm_check_cycle" and armProfile.sourceDelta or scene=="grounded_counter" and counterProfile.readyDelta or scene=="kick_cycle" and kickReadyDelta or punchStart end
 local function heldPath(scene,role)
  if scene=="grounded_counter"then return counterProfile.holds[role].path,0 end
  if scene=="kick_cycle"then return kickHolds[role],kickActions[1][role].sourceRootYaw end
  return holdPaths[role],scene=="punch_counter" and holdPaths.rootYaw[role] or 0
 end
 local function actionPath(scene,role,index)
  if scene=="kick_cycle" or scene=="grounded_counter" then return scoreActions(scene)[index][role].path end
  return scenePaths[scene][role]
 end
 local trainingApproaches={
  punch_counter={{"nlab_c1_punch_s1_lead_00794","nlab_c1_punch_s1_partner_00039"},{"nlab_c1_punch_s2_lead_00761","nlab_c1_punch_s2_partner_00225"}},
  kick_cycle={{"nlab_c1_kick_s1_lead_00274","nlab_c1_kick_s1_partner_00387"},{"nlab_c1_kick_s2_lead_00001","nlab_c1_kick_s2_partner_00076"}},
 }
 if armChild or groundedChild then
  local marks=(armChild and armProfile or counterProfile).stations[stationNumber].marks
  trainingApproaches[stationOptions.scene]={{marks[1].name,marks[2].name}}
 elseif stationChild and not gunChild then
  local routes=assert(trainingApproaches[stationOptions.scene][stationNumber])
  trainingApproaches[stationOptions.scene]={routes}
 end
 local function nearMark(p,mark,horizontal,vertical)
  return (p.x-mark.x)^2+(p.z-mark.z)^2<=horizontal^2 and math.abs(p.y-mark.y)<=vertical
 end
 local function usesSceneMarks(scene)return scene=="punch" or usesMatchedHold(scene) end
 local receiverGetupDelta={x=-0.17362797260284424,y=0.0,z=1.0863455440849066}
 local receiverNeutralDelta={x=-0.17362592122731257,y=0.0,z=1.0863476799495402}
 local function copyPoint(p)return{x=p.x,y=p.y,z=p.z}end
 local function finite(v)return type(v)=="number"and v==v and math.abs(v)<math.huge end
 local function copyDispatch(d)
  if not d then return nil end
  local copied={};for key,value in next,d do copied[key]=value end;return copied
 end
 local function offsetPoint(p,d)return{x=p.x+d.x,y=p.y+d.y,z=p.z+d.z}end
 assert(not aliasTrial or(paired and type(proof.neutralPathA)=="string"and type(proof.neutralPathB)=="string"and proof.neutralPathA~=proof.neutralPathB),"alias trial requires paired roles and two distinct resource paths")
 local shiftPolicy=not stationChild and roleCalibration and shiftTrainingPolicy
 local sceneScheduleReady=shiftPolicy and shiftPolicy.Accepted(proof) or false
 local shift
 local scheduleReady=sceneScheduleReady or not aliasTrial and(paired and proof.fixedStationSessionVerified==true or not paired and proof.sessionVerified==true)and proof.rumbleVerifiedAbsent==true
 local api={scheduleReady=scheduleReady,automatic=proof.automatic==true and scheduleReady,ready=(paired or proof.techniquePlaybackVerified==true)and proof.reversibleOwnershipVerified==true,
  contactThrowsReady=paired,nextAutomatic=Time.GetRawElapsedTimeSinceStartUp()+1200,history={},serial=0}
 local run,last;local ending=false
 local function raw()return Time.GetRawElapsedTimeSinceStartUp()end
 local function safe()
  return vars.missionCode==30050 and gvars.usingNormalMissionSlot==true and MotherBaseStage.GetCurrentCluster()==0
   and MotherBaseStage.GetCurrentLayout()==3 and not MotherBaseStage.IsLoading()and not MotherBaseStage.IsActivating()
 end
 local function position(id)local v=GameObject.SendCommand(id,{id="GetPosition"});return{x=v:GetX(),y=v:GetY(),z=v:GetZ()}end
 local function same(a)
  return safe()and soldiers.GetNativeInfo()[a.id]==a.info and GameObject.SendCommand(a.id,{id="GetStaffId"})==a.staff
 end
-- Private opt-in movement observations; no native behavior command is issued here.
 local function newMovementTrace(r,control)
  local tr={rows={},round=nil,failed=false};local token=control.token
  local function n(v)return finite(v)and v or nil end
  local function s(v)return type(v)=="string"and v:sub(1,192)or nil end
  local function p(v)return type(v)=="table"and finite(v.x)and finite(v.y)and finite(v.z)and{x=v.x,y=v.y,z=v.z}or nil end
  local function scalar(v)local k=type(v);if k=="number"then return n(v)elseif k=="string"then return s(v)elseif k=="boolean"then return v end end
  local function copy(v,depth,seen)
   if type(v)~="table"then return scalar(v)end
   if depth>8 or getmetatable(v)~=nil or seen[v]then return nil end
   seen[v]=true;local out,count={},0
   for k,x in next,v do
    count=count+1;if count>128 then break end
    if type(k)=="string"or(type(k)=="number"and finite(k)and k>0 and k%1==0)then out[k]=copy(x,depth+1,seen)end
   end
   seen[v]=nil;return out
  end
  local function owned(a)
   local actor=world.actors[a.id]
   return run==r and NpcLife._CqcArrivalReview==control and control.token==token and control.EnableMovementTrace==r.arrivalReview.enableMovementTrace
    and r.byId[a.id]==a and actor==a.logicalActor and actor.name==a.identity and a.info==soldiers.GetNativeInfo()[a.id]
    and actor.activityOwner==r.epoch and a.info.activityOwner==r.epoch and a.info.lifeControlled==true
  end
  local function row(a)
   assert(owned(a),"movement observation lease changed")
   local t=tr.rows[a.id]
   if not t then t={schema="cqc-movement-trace-v1",epoch=r.epoch,id=a.id,identity=a.identity,positions={},routes={},ends={},sequence=0,targetGeneration=0,actualYaw="UNKNOWN_NOT_QUERIED",nativeRoutePoint="UNKNOWN_NOT_QUERIED"};tr.rows[a.id]=t end
   return t
  end
  local function query(a,id)
   local ok,v=pcall(GameObject.SendCommand,a.id,{id=id})
   local result={pcallOk=ok,resultType=type(v),finite=ok and(type(v)~="number"or finite(v)),error=not ok and s(v)or nil}
   if ok then result.value=scalar(v)end
   return result
  end
  local function pointQuery(a)
   local started=raw();local ok,v=pcall(function()local q=GameObject.SendCommand(a.id,{id="GetPosition"});return{x=q:GetX(),y=q:GetY(),z=q:GetZ()}end)
   return ok and p(v)or nil,ok,n(started),n(raw())
  end
  function tr.BeginRound(serial)if not tr.firstExchangeRound then tr.firstExchangeRound=serial elseif not tr.round and serial>tr.firstExchangeRound then tr.round=serial end end
  function tr.Route(a,dispatch)
   if r.session.roundSerial~=tr.round then return end
   local t=row(a);t.targetGeneration=t.targetGeneration+1
   if #t.routes>=8 then t.routesTruncated=true;return end
   local d={generation=t.targetGeneration,round=tr.round,scope="later-role-exchange",nativeAcceptanceVerified=false}
   for _,k in ipairs({"commandId","commandRoute","commandPoint","commandIsRelaxed","commandAt","nativePcallObserved","nativePcallOk","nativeResultType","nativeResult","nativeResultFinite","nativeResultLength","providerEntered","providerExit","providerAt","returnedNormally","startedRaw","returnedRaw","worldRealNow","cachedRouteAfter","cachedRoutePointAfter","cachedAssignedAtAfter","cachedTargetSameAfter"})do d[k]=scalar(dispatch[k])end
   t.routes[#t.routes+1]=d
  end
  local function sample(a,where,position,readOk,forced,readStarted,readEnded)
   if not tr.round or a.roleExchangeRound~=tr.round or r.session.roundSerial~=tr.round then return end
   local t=row(a);local now=raw()
   if not t.startedAt then return end
   if not finite(now)or now<t.startedAt or now>t.startedAt+8 then t.windowClosed=true;return end
   if not forced and(t.lastUpdate==r.neutralUpdateSerial or(t.nextPositionAt and now<t.nextPositionAt))then return end
   if #t.positions>=64 then t.positionsTruncated=true;return end
   t.sequence=t.sequence+1;t.lastUpdate=r.neutralUpdateSerial;t.nextPositionAt=now+.25
   local cached=a.info
   local x={sampleId=t.sequence,where=where,rawAt=now,worldAt=n(world.realNow),updateSerial=n(r.neutralUpdateSerial),round=tr.round,position=p(position),positionReadOk=readOk==true,positionFinite=p(position)~=nil,
    positionReadStartedRaw=n(readStarted),positionReadEndedRaw=n(readEnded),positionTiming=forced and"bounded-before-after-query"or"existing-Observe-position; rawAt after read",
    targetGeneration=t.targetGeneration,cachedRoute=s(cached.route),cachedPoint=n(cached.routePoint),cachedAssignedAt=n(cached.assignedAt),cachedLastMoved=n(cached.lastMoved),cachedTargetPresent=cached.target~=nil,cachedDetourUntil=n(cached.detourUntil),
    motionStage=s(a.motionStage),motionCommandId=a.lastMotion and n(a.lastMotion.commandId),currentEndCommandId=a.lastEnd and n(a.lastEnd.commandId),currentEndAt=a.lastEnd and n(a.lastEnd.receivedAt)}
   -- Reuse only already-used read-only soldier queries, at most once per .25 seconds.
   if not t.nextActionAt or now>=t.nextActionAt then
    t.nextActionAt=now+.25;x.action=query(a,"GetActionStatus");x.flags=query(a,"GetStateFlag")
   end
   t.positions[#t.positions+1]=x;t.lastPositionSampleId=x.sampleId
   return x.sampleId
  end
  function tr.Before(a,command)
   if not tr.round or a.roleExchangeRound~=tr.round or r.session.roundSerial~=tr.round or command.commandId~=a.alignCommand then return end
   local t=row(a);if t.prepare then return end
   t.startedAt=raw();assert(finite(t.startedAt),"movement observation clock unavailable")
   t.prepare={commandId=n(command.commandId),path=s(command.path),startFrame=n(command.startFrame),interpFrame=n(command.interpFrame),requestedHeading=n(command.startRot),autoFinish=command.autoFinish==true,enableGravity=command.enableGravity==true,enableCollision=command.enableCollision==true}
   local ok,v=pcall(function()local q=command.startPos;return q and{x=q:GetX(),y=q:GetY(),z=q:GetZ()}end)
   t.prepare.requestedPosition=ok and p(v)or nil
   local at,readOk,started,ended=pointQuery(a);t.prepare.beforeSampleId=sample(a,"prepare-before",at,readOk,true,started,ended);t.prepare.dispatchBoundaryRaw=n(raw())
  end
  function tr.After(a,command,...)
   local t=tr.rows[a.id];if not t or not t.prepare or t.prepare.commandId~=command.commandId or t.prepare.returnCount then return end
   t.prepare.returnedRaw=n(raw());t.prepare.returnCount=select("#",...);local v=select(1,...)
   t.prepare.returnType=type(v);t.prepare.returnValue=scalar(v);t.prepare.returnFinite=type(v)~="number"or finite(v)
   local at,readOk,started,ended=pointQuery(a);t.prepare.afterSampleId=sample(a,"prepare-after",at,readOk,true,started,ended)
  end
  function tr.Observe(a,at)sample(a,"update",at,true,false)end
  function tr.End(a,command)
   local t=tr.rows[a.id];if not t or not t.prepare or command~=t.prepare.commandId then return end
   row(a);if #t.ends>=8 then t.endsTruncated=true;return end
   t.ends[#t.ends+1]={commandId=n(command),receivedAt=n(raw()),latestPositionSampleId=n(t.lastPositionSampleId),updateSerial=n(r.neutralUpdateSerial),note="No callback position query; next Update supplies post-End sample"}
  end
  function tr.Try(method,...)
   local ok=pcall(tr[method],...);if not ok then tr.failed=true end
  end
  function tr.Snapshot(a)
   local t=tr.rows[a.id];if not t then return nil end
   local out=copy(t,0,{});out.observationFailure=tr.failed;return out
  end
  return tr
 end
 local function request(a,command,continuous)
  assert(same(a),"native identity changed")
  if groundedChild and command.id=="SpecialAction" and not command.isDisable then
   assert(command.startPos==nil and command.startRot==nil,"counter diagnostic must not override native transform");assert(command.path and command.path:match("^/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddwalk_[a-z_]+%.gani$"),"raw counter alias excluded")
  end
  if armChild and command.id=="SpecialAction"and not command.isDisable then assert(armProfile.allowedPaths[command.path],"unregistered arm resource")end
   if command.id=="SpecialAction"then
   a.motionRequests=(a.motionRequests or 0)+1
   a.lastMotion={commandId=command.commandId,path=command.path,startFrame=command.startFrame,interpFrame=command.interpFrame,autoFinish=command.autoFinish,disabled=command.isDisable==true,sentAt=raw(),startPos=command.startPos and{x=command.startPos:GetX(),y=command.startPos:GetY(),z=command.startPos:GetZ()},startRot=command.startRot}
   if continuous then
    continuous.sentAt=a.lastMotion.sentAt;continuous.motionRequests=a.motionRequests
    continuous.anchor=a.lastMotion.startPos and copyPoint(a.lastMotion.startPos)or nil;continuous.heading=a.lastMotion.startRot
    if groundedChild then continuous.transformOverridesOmitted=true;continuous.actualYaw="UNKNOWN_NOT_QUERIED" end
    continuous.startFrame=a.lastMotion.startFrame;continuous.interpFrame=a.lastMotion.interpFrame
   end
  end
  local tr=run and run.movementTrace
  if tr and command.id=="SpecialAction"and command.commandId==a.alignCommand and a.motionStage=="prepare"then
   tr.Try("Before",a,command)
   local function forward(...)tr.Try("After",a,command,...);return ... end
   return forward(GameObject.SendCommand(a.id,command))
  end
  return GameObject.SendCommand(a.id,command)
 end
 -- Fox can report the held action's common origin, role entry, section entry or animated endpoint.
 -- Only release the held action when the object is away from every registered position.
 -- An early native route stop can differ from the authored root by centimeters.
 -- This bounds route admission only. The motion starts at the observed planted feet.
 local punchRouteRadius=.08
 local punchFitRadius=.04
 trainingApproaches.entry={
  ["nlab_c1_kick_s1_lead_00274"]={x=10.0429019928,y=0,z=-20.164981842},
  ["nlab_c1_kick_s1_partner_00387"]={x=9.78347206116,y=0,z=-19.0486698151},
  ["nlab_c1_kick_s2_lead_00001"]={x=14.8502750397,y=0,z=-20.2225055695},
  ["nlab_c1_kick_s2_partner_00076"]={x=14.590845108,y=0,z=-19.1061916351},
  ["nlab_c1_punch_s1_lead_00794"]={x=10.0816936493,y=0,z=-20.661157608},
  ["nlab_c1_punch_s1_partner_00039"]={x=9.74465179443,y=0,z=-18.5524997711},
  ["nlab_c1_punch_s2_lead_00761"]={x=14.8890666962,y=0,z=-20.7186813354},
  ["nlab_c1_punch_s2_partner_00225"]={x=14.5520248413,y=0,z=-18.6100215912},
  ["nlab_c1_counter_s1_lead_01602"]={x=10.0761795044,y=0,z=-20.966999054},
  ["nlab_c1_counter_s1_partner_20508"]={x=9.75016593933,y=0,z=-18.2466545105},
  ["nlab_c1_counter_s2_lead_25136"]={x=14.8835525513,y=0,z=-21.024520874},
  ["nlab_c1_counter_s2_partner_51387"]={x=14.5575389862,y=0,z=-18.3041782379},
 }
 trainingApproaches.walkOut={
  ["nlab_c1_punch_s1_lead_00794"]={route="nlab_c1_kick_s1_lead_00274",x=10.0978860855,y=0,z=-20.7624568939,routePoint=0,standingNode=1,trainingCall=true},
  ["nlab_c1_punch_s1_partner_00039"]={route="nlab_c1_kick_s1_partner_00387",x=9.72848796844,y=0,z=-18.4511947632,routePoint=0,standingNode=1,trainingCall=true},
  ["nlab_c1_punch_s2_lead_00761"]={route="nlab_c1_kick_s2_lead_00001",x=14.9052591324,y=0,z=-20.8199806213,routePoint=0,standingNode=1,trainingCall=true},
  ["nlab_c1_punch_s2_partner_00225"]={route="nlab_c1_kick_s2_partner_00076",x=14.5358610153,y=0,z=-18.5087165833,routePoint=0,standingNode=1,trainingCall=true},
  ["nlab_c1_kick_s1_lead_00274"]={route="nlab_c1_punch_s1_lead_00794",x=9.98700237274,y=0,z=-20.0686759949,routePoint=0,standingNode=1,trainingCall=true},
  ["nlab_c1_kick_s1_partner_00387"]={route="nlab_c1_punch_s1_partner_00039",x=9.83937168121,y=0,z=-19.1449756622,routePoint=0,standingNode=1,trainingCall=true},
  ["nlab_c1_kick_s2_lead_00001"]={route="nlab_c1_punch_s2_lead_00761",x=14.7943754196,y=0,z=-20.1261997223,routePoint=0,standingNode=1,trainingCall=true},
  ["nlab_c1_kick_s2_partner_00076"]={route="nlab_c1_punch_s2_partner_00225",x=14.6467447281,y=0,z=-19.2024974823,routePoint=0,standingNode=1,trainingCall=true},
 }
 trainingApproaches.hasWalkIn={punch_counter=true,kick_cycle=true,grounded_counter=true}
 -- The route stays with Fox from entry to the standing event.
 local function observeWalkIn(a,p)
  local trip=a.walkIn
  if trip and not trip.via and nearMark(p,trip.entry,.18,.10) then
   trip.via=copyPoint(p);trip.enteredAt=raw()
  end
 end
 local function readyAtNextRole(a, live, punch)
  local walk = a.exchangeWalk
  if not walk then
   -- End the owned fight pose before giving Fox its normal navigation task.
   -- A stationary navigation root can coexist with a displaced animation root.
   walk = {from=copyPoint(live), goal=copyPoint(a.target), route=a.target.route, point=a.target.routePoint, issued=raw()}
   a.exchangeWalk = walk
   request(a, {id="SpecialAction", action="PlayMotion", isDisable=true})
   a.motionOwned = false
   a.motionStage = "return_walk"
   -- Standing and kick partners keep their physical sides. A distinct nearby route
   -- gets them walking before asking Fox to enter the standing event again.
   walk.outbound=trainingApproaches.walkOut[a.target.route]
   local result = soldiers.ApplyLifeAction({actor=a.id, kind="move", target=walk.outbound or a.target}, world.realNow)
   assert(result ~= false, "station return route refused")
   return false
  end
  if walk.outbound and not walk.turn then
   if nearMark(live,a.walkIn.entry,.18,.10) and not nearMark(live,walk.from,.35,.10) then
    walk.turn=copyPoint(live)
    -- At the route's surveyed entrance, switch from the guide to the home route.
    a.walkIn.via=copyPoint(live)
    local result=soldiers.ApplyLifeAction({actor=a.id,kind="move",target=a.target},world.realNow)
    assert(result~=false,"standing partner's inward route was refused")
   end
   return false
  end
  if not walk.middle and not nearMark(live,walk.from,.10,.08)
   and not nearMark(live,walk.goal,.10,.08) then walk.middle=copyPoint(live) end
  if (a.walkIn and not a.walkIn.via) or not walk.middle
   or not nearMark(live,a.target,punch and punchRouteRadius or .02,.025) then
   walk.arrival = nil
   return false
  end
  local previous = walk.arrival
  walk.arrival = copyPoint(live)
  return previous ~= nil and nearMark(live, previous, .002, .002)
 end
 -- The opposite local role pose matches the completed world pose.
 -- A direct admission belongs to the real full end, never a synthetic hold ACK.
 local function matchingPunchContinuation(r,a)
  local previous=a.punchContinuation
  local ended=previous and previous.ended
  local motion=a.lastMotion
  return r.scene=="punch_counter" and ended and motion==previous.motion
   and same(a) and world.actors[a.id]==a.logicalActor
   and a.logicalActor.activityOwner==r.epoch and a.info.activityOwner==r.epoch and a.info.lifeControlled==true
   and ended.id==a.id and ended.staff==a.staff and ended.identity==a.identity
   and ended.epoch==r.epoch and ended.round==r.session.roundSerial-1
   and ended.path==scenePaths.punch_counter[ended.role]
   and not motion.disabled and motion.commandId==ended.commandId and motion.path==ended.path
   and ended.motionRequests==a.motionRequests and a.motionOwned==true
 end
 local function rememberFailure(r,a,kind,extra)
  r.motionFailure={kind=kind,time=raw(),epoch=r.epoch,round=r.session and r.session.roundSerial,id=a.id,identity=a.identity,label=a.label,
   role=a.pair and(a.pair.initiator==a.id and"initiator"or"receiver"),stage=a.motionStage,neutralSeq=a.neutralSeq,neutralAlias=a.neutralAlias,
   position=a.observedPosition,origin=a.neutralOrigin,anchor=a.neutralStationAnchor,expectedNeutralAnchor=a.expectedNeutralAnchor,requestedExpectedAnchor=a.requestedExpectedAnchor,positionDelta=a.neutralPositionDelta,lastMotion=a.lastMotion,lastEnd=a.lastEnd,
   roleEndProof=a.roleEndProof,neutralEndProof=a.neutralEndProof,activityOwner=a.info.activityOwner,details=extra}
 end
 -- Diagnostic data only. No extra GameObject/port readiness calls; never gates gameplay.
 local function diagnosticCopy(v,depth)
  local kind=type(v)
  if kind=="boolean"or(kind=="number"and finite(v))then return v end
  if kind=="string"then return #v<=1024 and v or "UNKNOWN_OVERSIZE_STRING"end
  if kind~="table"or depth>=6 then return "UNKNOWN"end
  local out,count={},0
  for key,value in next,v do
   count=count+1;if count>64 then return "UNKNOWN_OVERSIZE_TABLE"end
   if type(key)=="string"or(type(key)=="number"and finite(key))then out[key]=diagnosticCopy(value,depth+1)end
  end
  return out
 end
 local function diagnosticTry(r,fn,...)
  local ok=pcall(fn,...);if not ok then r.terminalDiagnosticError=true end
 end
 local function readinessTag(r,id,identity,phase)
  return {epoch=r.epoch,round=r.session and r.session.roundSerial or "UNKNOWN",tick=r.neutralUpdateSerial or "UNKNOWN",
   actorId=id,identity=identity,phase=phase,worldAt=world.realNow,observedAt=raw()}
 end
 local function attemptReadinessObservation(r,id,identity,phase)
  r.readinessObservations=r.readinessObservations or{}
  local slot=r.readinessObservations[id]or{};r.readinessObservations[id]=slot
  slot.attempt=readinessTag(r,id,identity,phase)
 end
 -- Current preparation proof is independent of the broad lastEnd telemetry.
 local function matchingPrepareEnd(r,a)
  local ended=a.prepareEndProof
  return ended~=nil and ended.epoch==r.epoch and ended.round==r.session.roundSerial
   and ended.commandId==a.alignCommand and ended.stage=="prepare"
 end
 local function completeReadinessObservation(r,a,phase,p,target,result,supported)
  local slot=assert(r.readinessObservations[a.id]);local observation=readinessTag(r,a.id,a.identity,phase)
  observation.position=copyPoint(p);observation.target=target and copyPoint(target)or "UNKNOWN"
  observation.prepared=a.prepared==true;observation.motionStage=a.motionStage or "UNKNOWN"
  observation.alignCommandId=a.alignCommand or "UNKNOWN";observation.lastEnd=a.lastEnd and diagnosticCopy(a.lastEnd,0)or "UNKNOWN"
  observation.prepareEndProof=a.prepareEndProof and diagnosticCopy(a.prepareEndProof,0)or "UNKNOWN"
  observation.matchingPrepareEnd=matchingPrepareEnd(r,a)
  observation.arrivalWithinBounds=target~=nil and(p.x-target.x)^2+(p.z-target.z)^2<.25 and math.abs(p.y-target.y)<.25
  observation.coarseSupported=supported==true;observation.result=diagnosticCopy(result,0)
  observation.logicalActorMatches=world.actors[a.id]==a.logicalActor
  observation.logicalOwner=world.actors[a.id]and world.actors[a.id].activityOwner or "UNKNOWN"
  observation.nativeOwner=a.info.activityOwner or "UNKNOWN";observation.lifeControlled=a.info.lifeControlled==true
  observation.contextSeparatelyObserved="UNKNOWN_NOT_SEPARATELY_QUERIED"
  slot.completed=observation
 end
 local function captureTerminalReadiness(r,reason)
  local session=r.session;local phase=session.state=="ALIGNING"and "align"or session.state=="PLAYING"and "recover"or "capture"
  local out={contract="CQC_TERMINAL_READINESS_DIAGNOSTIC_V1",capturedBeforeOriginalStop=true,capturedAt=raw(),
   stateBeforeStop=session.state,reason=reason or "UNKNOWN",epoch=r.epoch,round=session.roundSerial,tick=r.neutralUpdateSerial or "UNKNOWN",
   phaseDeadline=session.phaseDeadline,reviewToken=r.arrivalReview and r.arrivalReview.token or "UNKNOWN",participants={},
   observationDiagnosticError=r.terminalDiagnosticError==true,noAdditionalNativeReads=true,
   qualification="Cached ORIGINAL Observe result only; same-tick does not mean simultaneous. Older/missing/incomplete values are UNKNOWN, never a new ready/failure verdict or posture proof."}
  local function current(v,a)
   return v and type(out.tick)=="number"and v.tick==out.tick and v.epoch==out.epoch and v.round==out.round and v.actorId==a.id and v.identity==a.identity and v.phase==phase
  end
  for index,a in ipairs(r.actors)do
   if index>6 then out.participantOverflow=true;break end
   local slot=r.readinessObservations and r.readinessObservations[a.id];local observed=slot and slot.completed;local attempt=slot and slot.attempt
   local sameTick=current(observed,a);local currentAttempt=current(attempt,a)
   local row={id=a.id,identity=a.identity,role=a.pair and(a.pair.initiator==a.id and "initiator"or "receiver")or "UNKNOWN",
    epoch=r.epoch,round=session.roundSerial,motionStage=a.motionStage or "UNKNOWN",prepared=a.prepared==true,
    currentAlignCommandId=a.alignCommand or "UNKNOWN",currentRoleCommandId=a.command or "UNKNOWN",currentPrepareEndProof=a.prepareEndProof and diagnosticCopy(a.prepareEndProof,0)or "UNKNOWN",
    lastCorrelatedEnd=a.lastEnd and diagnosticCopy(a.lastEnd,0)or "UNKNOWN",
    currentTarget=a.target and copyPoint(a.target)or "UNKNOWN",cachedPosition=a.observedPosition and copyPoint(a.observedPosition)or "UNKNOWN",
    observationStatus=sameTick and "SAME_TICK_PHASE_RESULT"or observed and "OLDER_OR_OTHER_PHASE_RESULT"or "MISSING",
    attemptStatus=currentAttempt and(not sameTick and "CURRENT_ATTEMPT_WITHOUT_COMPLETED_RESULT"or "CURRENT_COMPLETED_RESULT")or "NO_CURRENT_ATTEMPT",
    observation=observed and diagnosticCopy(observed,0)or "UNKNOWN",attempt=attempt and diagnosticCopy(attempt,0)or "UNKNOWN"}
   out.participants[#out.participants+1]=row
  end
  return out
 end
 local function setPhase(r,phase)
  for _,a in ipairs(r.actors)do core.SetActivityPhase(world,a.id,r.epoch,phase)end
 end
 function api.Stop(reason,returnOrders)
  if not run or ending then return false end;ending=true;local r=run
  r.musterReturnOrders=returnOrders
  r.session.Stop(reason or"manual cancellation")
  if r.listener then local ok=r.listener.Detach();if not ok then r.session.cleanupErrors[#r.session.cleanupErrors+1]={error="message registry changed"}end end
  run=nil
  last={state=r.session.state,reason=r.session.reason,epoch=r.epoch,station=stationNumber,participants={},completedRounds=r.session.completedRounds,
   completedCycles=r.session.completedCycles,trainingStarted=r.session.trainingStarted,trainingEnded=r.session.trainingEnded,
   ended=raw(),cleanupComplete=#r.session.cleanupErrors==0,cleanupErrors=r.session.cleanupErrors,mode=mode,assemblyMoves=r.assemblyMoves,roleExchangeRequests=r.roleExchangeRequests,fixedPartners=true,
   validationOnly=r.validation,contactThrows=paired and r.scene==nil,nativeAttacks=false,motionFailure=r.motionFailure,terminalReadiness=r.terminalReadiness}
  if r.scene then
   last.rehearsal={technique=r.scene,ends=r.sceneEnds,continuousStarts=r.continuousStarts,actionStarts=r.actionStarts,returns=r.sceneReturns,finished=last.state=="FINISHED" and last.cleanupComplete}
  end
  if r.forwardGun then last.forwardGun=diagnosticCopy(r.forwardGun.evidence,0);last.actionStarts=r.actionStarts;last.sceneEnds=r.sceneEnds end
  if r.armCycle then r.armCycle.state=last.state;r.armCycle.reason=last.reason;r.armCycle.completedRounds=last.completedRounds;r.armCycle.completedCycles=last.completedCycles;r.armCycle.cleanupComplete=last.cleanupComplete;last.armCycle=diagnosticCopy(r.armCycle,0);last.actionStarts=last.armCycle.starts end
  for _,a in ipairs(r.actors)do
   last.participants[#last.participants+1]={id=a.id,identity=a.identity,label=a.label,assemblyDispatch=copyDispatch(a.assemblyDispatch)}
   if r.movementTrace then last.participants[#last.participants].movementTrace=r.movementTrace.Snapshot(a)end
   a.neutralEntry=nil;a.neutralEntryMotion=nil
  end
  r.movementTrace=nil
  if not last.cleanupComplete then last.state="INTERRUPTED"end
  api.history[#api.history+1]={state=last.state,reason=last.reason,ended=last.ended,cleanupComplete=last.cleanupComplete}
  if #api.history>12 then table.remove(api.history,1)end
  api.nextAutomatic=raw()+1200
  ending=false
  if shift then shift.Closed(last) end
  return last.cleanupComplete
 end
 -- A pending muster lets the current contact and return play forward.
 -- A pair already between rounds waits at its own marks for the other pair.
 function api.HoldForMuster()
  if not run then return true end
  run.session.yieldToMuster=true
  return run.session.state~="PLAYING"
 end
 function api.YieldForMuster(returnOrders)
  if not run then return true end
  return api.HoldForMuster() and api.Stop("scheduled muster",returnOrders)
 end
 function api.CancelForAction(action)
  if not run or ending then return end
  for _,a in ipairs(run.actors)do if action.actor==a.id then api.Stop("priority routine: "..tostring(action.kind));return end end
 end
 local trainingSite={cluster=1,platform=0,x=14.5,y=0,z=-21}
 local function serviceDue(actor)
  return core.DueService(world,actor)~=nil
 end
 local function selectCohort(roster,observations,limit,prepare,validation,nearestFirst)
  return policy.Select(roster,world.actors,observations,trainingSite,limit or 6,
   world.config.deferUnboundNeeds,prepare,validation~=true and serviceDue or nil,nearestFirst)
 end
 local readiness
 local nextReadiness=0
 function api.Start(roster,observations,limit,validation,manual,scene,origin)
  local gunChild=stationChild and scene=="gun_counter"
  local forwardCounter=gunChild and scenePaths.gun_counter.provider
  local scheduled=origin and origin.key==shiftStartKey
  assert(scene==nil or (scenePaths[scene]~=nil and limit==(stationChild and 2 or 4) and (manual==true or scheduled) and validation~=true
   and roleCalibration and aliasTrial and paired),"scene rehearsal requires a calibrated four-person class")
  assert(not world.assemblyReservation,"IH inspection reserves the assembly pad")
  local prepare=manual==true and validation~=true
  local reviewControl=manual==true and type(NpcLife)=="table"and NpcLife._CqcArrivalReview or nil
  if reviewControl then
   assert(roleCalibration and validation~=true and limit==4 and api.automatic==false,"arrival review requires manual calibrated four, automaticOFF")
   assert(type(reviewControl)=="table"and reviewControl.requested==true and type(reviewControl.token)=="string"and #reviewControl.token==32 and reviewControl.token:match("^[a-f0-9]+$"),"fresh external review token required")
   for key in next,reviewControl do assert(key=="token"or key=="requested","arrival review request already consumed or foreign")end
  end
  assert(not run,"training session already active")
  assert(safe()and(not world.group or(prepare and world.group.kind=="GATHERING")),"training requires normal Command; finish muster or the active assembly first")
  assert(api.ready or validation==true,"training still requires native verification")
  local selected,reason
  if scheduled and not stationChild then selected=origin.cohort
  else selected,reason=selectCohort(roster,observations,limit,prepare,validation) end
  local site=trainingSite
  assert(selected,reason)
  local calibrationSites={}
  if roleCalibration then
   -- Only the original coarse finite/support predicate can be checked here.
   -- EXTERNAL PRECONDITION: root must first verify ordinary arrival at each new target.
   -- A circle/height check is not an independently surveyed native floor polygon.
   local function supportedPoint(p)
    return type(p.x)=="number"and type(p.y)=="number"and type(p.z)=="number"and p.x==p.x and p.y==p.y and p.z==p.z
     and math.abs(p.x)<math.huge and math.abs(p.y)<math.huge and math.abs(p.z)<math.huge
     and math.abs(p.y-site.y)<.4 and(p.x-site.x)^2+(p.z-site.z)^2<1600
   end
   for slot=1,#selected/2 do
    local origin=assert(assert(layout.gather.sites[stationNumber or slot]).formations["2"][1])
    local planned={common=copyPoint(origin),getup=offsetPoint(origin,receiverGetupDelta),neutral=offsetPoint(origin,receiverNeutralDelta)}
    if armChild or groundedChild then
     local marks=(armChild and armProfile or counterProfile).stations[stationOptions.station].marks
     planned.common={x=marks[1].xyz[1],y=marks[1].xyz[2],z=marks[1].xyz[3]}
     planned.neutral={x=marks[2].xyz[1],y=marks[2].xyz[2],z=marks[2].xyz[3]}
    end
    if gunChild then
     local s=forwardCounter.profile.stations[stationNumber]
     planned.common,planned.getup,planned.neutral=copyPoint(s.A.mark),copyPoint(s.A.mark),copyPoint(s.B.mark)
    elseif usesMatchedHold(scene) then
     local wide=formation.SceneMarks(planned.common,planned.neutral,sceneOffset(scene))
     planned.common,planned.neutral=wide.common,wide.neutral
    end
    assert(supportedPoint(planned.common)and supportedPoint(planned.getup)and supportedPoint(planned.neutral),"calibration target outside original coarse support predicate; native floor remains unverified")
    planned.initiatorHeading = formation.StanceHeading(planned.common, planned.neutral)
    planned.receiverHeading = formation.StanceHeading(planned.neutral, planned.common)
    calibrationSites[slot]=planned
   end
  end
  api.serial=api.serial+1
  local epoch="cqc_"..tostring(math.floor(raw()*1000)).."_"..api.serial..(stationChild and "_s"..stationOptions.station.."_c"..stationOptions.campaign or "")
  local r={actors=selected,byId={},epoch=epoch,events=0,validation=validation==true,pairs={},scene=scene,sceneEnds=scene and {} or nil,sceneReturns=usesSceneMarks(scene) and {} or nil,continuousStarts=scene=="punch_counter" and {} or nil,actionStarts=(scene=="kick_cycle" or groundedChild or gunChild) and {} or nil}
  for _,a in ipairs(selected)do
   a.logicalActor=world.actors[a.id];a.staff=a.logicalActor.nativeStaffId;a.info=soldiers.GetNativeInfo()[a.id]
   assert(a.info and not a.info.activityOwner,"native actor already reserved");r.byId[a.id]=a
  end
  local port={}

  local gun
  if gunChild then
   local env = {
    owns=function(a)
     return same(a) and world.actors[a.id]==a.logicalActor and a.logicalActor.name==a.identity
      and a.logicalActor.activityOwner==r.epoch and a.info.activityOwner==r.epoch and a.info.lifeControlled==true
    end,
    position=function(a) return position(a.id) end,
    phase=function(phase) setPhase(r,phase) end,
    now=raw,
    update=function() return r.neutralUpdateSerial end,
    target=function(index,location)
     local target={}
     for k,v in next,layout.gather.sites[stationNumber].formations["2"][index] do target[k]=v end
     target.x,target.y,target.z=location.mark.x,location.mark.y,location.mark.z
     target.route,target.routePoint,target.standingNode=location.route,location.routePoint,location.terminalPoint
     target.point=nil
     return target
    end,
    walk=function(a,target)
     request(a,{id="SpecialAction",action="PlayMotion",isDisable=true})
     a.motionOwned=false
     assert(soldiers.ApplyLifeAction({actor=a.id,kind="move",target=target},world.realNow)~=false,
            "gun approach route refused")
    end,
    play=function(a,start,blend)
     local p=start.anchor
     request(a,{id="SpecialAction",action="PlayMotion",path=start.path,startPos=Vector3(p.x,p.y,p.z),
       startRot=start.heading,enableMessage=true,enableFinishInterrupted=false,autoFinish=false,override=true,
       enableGravity=false,enableCollision=false,interpFrame=blend,startFrame=0,commandId=start.commandId},start)
    end,
    pending=function()
     api.kickHandoffPending=true
     if stationOptions.Pending then stationOptions.Pending() end
    end
   }
   gun=forwardCounter.New(forwardCounter.profile,stationNumber,r,env)
   r.forwardGun=gun
  end

-- Inlined inside Start: ordinary identity/lease, provider and message registry are retained.
local arm
if r.scene == "arm_check_cycle" then
 assert(armChild and armProfile.registered, "arm cycle needs checked registered resources")
 arm = {issued={}};r.armAdapter=arm
 local stationNumber = stationOptions.station
 local marks = armProfile.stations[stationNumber].marks
 r.armCycle = {schema="arm-cycle-native-v1", version=armProfile.version, station=stationNumber, epoch=r.epoch,
  profile=armProfile.provenance, physicalActors={}, starts={}, ends={}, setupHolds={},
  continuations={}, walkedRecoveries={}, callbacks={}, cleanup={}, nativeContinuityVerified=false,
  actualYaw="UNKNOWN_NOT_QUERIED"}
 local evidence = r.armCycle
 local function own(a)
  local actor=world.actors[a.id]
  assert(same(a) and actor==a.logicalActor and actor.name==a.identity
   and actor.activityOwner==r.epoch and a.info.activityOwner==r.epoch
   and a.info.lifeControlled==true, "arm participant identity or lease changed")
  return actor
 end
 local function item(a,round)
  return armProfile.rounds[((round-1)%2)+1][a.armSide]
 end
 local function mark(a)return assert(a.armDestination,"arm participant has no assigned mark")end
 local function point(m)return {x=m.xyz[1],y=m.xyz[2],z=m.xyz[3]}end
 local function shapeReady()
  local aa=evidence.physicalActors.a;local bb=evidence.physicalActors.b
  if not aa or not bb then return false end
  local a,b=r.byId[aa.id],r.byId[bb.id]
  local p,q=a.observedPosition,b.observedPosition
  if not p or not q then return false end
  local dx,dz=q.x-p.x,q.z-p.z
  local ma,mb=mark(a).xyz,mark(b).xyz
   local mx,mz=mb[1]-ma[1],mb[3]-ma[3]
   return (dx-mx)^2+(dz-mz)^2<=.02^2 and math.abs((q.y-p.y)-(mb[2]-ma[2]))<=.01
 end
 local function currentEnd(a,e)
  local motion=a.lastMotion
  return e and e.id==a.id and e.staff==a.staff and e.identity==a.identity and e.epoch==r.epoch
   and e.round==r.session.roundSerial-1 and e.path==item(a,e.round).path
   and motion and not motion.disabled and motion.commandId==e.commandId and motion.path==e.path
   and e.motionRequests==a.motionRequests and a.motionOwned==true
 end
 function arm.Arrange(round,leases,places,mode)
  assert(mode=="parallel" and #round==1, "arm cycle requires one fixed pair per child")
  local firstAssembly=not r.stations;local previous={}
  if not firstAssembly then
   assert(port.ContextSafe(),"arm exchange context changed")
   for _,a in ipairs(r.actors)do
    local actor=own(a);local ended=a.roleEndProof
    assert(not policy.UrgentNeed(actor,world.config.deferUnboundNeeds),"arm urgent need")
    assert(a.ended==true and currentEnd(a,ended),"arm missing previous real round end")
    local live=position(a.id);local expected=point(mark(a))
    assert(nearMark(live,expected,1.25,.25),"arm participant left the station")
    previous[a.id]={ended=diagnosticCopy(ended,0),anchor=copyPoint(a.armAnchor),live=live}
   end
  end
  local pair=round[1];local first=pair.reverse and pair.receiver or pair.initiator
  local second=pair.reverse and pair.initiator or pair.receiver
  r.stations=r.stations or {};local station=r.stations[1]
  if not station then station={first=first,second=second};r.stations[1]=station end
  assert(station.first==first and station.second==second,"arm physical partners changed")
  -- The authored second exchange reverses the roles. Rotate the whole paired scene
  -- around its midpoint so both soldiers can reach the new marks on normal routes.
  local swapped=pair.reverse==true
  local function destination(index)return marks[swapped and 3-index or index]end
  local function facing(source)
   if not swapped then return source.heading end
   return source.heading>=0 and source.heading-math.pi or source.heading+math.pi
  end
  local active={initiator=pair.initiator,receiver=pair.receiver,slot=1,sourceSlot=stationNumber,
   reverse=pair.reverse,anchor=point(destination(1)),heading=facing(marks[1])}
  r.pairs={active};setPhase(r,firstAssembly and "assembling" or "practising")
  for index,id in ipairs({station.first,station.second})do
   local a=r.byId[id];own(a);local side=index==1 and "a" or "b";local m=destination(index)
   if a.armSide then assert(a.armSide==side,"arm physical side changed")end
   a.armDestination=m;a.armSide=side;a.armHeading=facing(marks[index]);a.pair=active;a.armRound=r.session.roundSerial
   evidence.physicalActors[side]={id=a.id,staff=a.staff,identity=a.identity,side=side,station=stationNumber,epoch=r.epoch,model="UNKNOWN_NOT_OBSERVED",
    route=m.name,routePoint=0,standingNode=1,registeredMark=point(m),requestedHeading=a.armHeading}
   local target={};for k,v in next,layout.gather.sites[stationNumber].formations["2"][swapped and 3-index or index]do target[k]=v end
   target.x,target.y,target.z=m.xyz[1],m.xyz[2],m.xyz[3]
   target.route=m.name;target.standingNode=1;target.routePoint=0
   target.trainingCall=firstAssembly;target.point=nil;a.target=target
   local old=previous[id]
   a.armPriorEnd=old and old.ended or nil;a.armContinueEnd=nil;a.armPreviousAnchor=old and old.anchor or nil
   a.armWalk=nil;a.armArrival=nil;a.armAdmission=nil;a.armSetup=nil
   a.prepared=false;a.prepareEndProof=nil;a.ended=false;a.played=false;a.sceneExit=nil
   a.roleEndProof=nil;a.roleExchangeRound=nil
   a.expectedNeutralAnchor=copyPoint(old and old.anchor or target)
   a.alignCommand=InfCore.StrCode32(epoch..":align:"..r.session.roundSerial..":"..id)
   if firstAssembly then
    request(a,{id="SpecialAction",action="PlayMotion",isDisable=true});a.motionOwned=false
    assert(soldiers.ApplyLifeAction({actor=id,kind="move",target=target},world.realNow)~=false,
     "arm approach route refused")
    a.armState="walking";r.assemblyMoves=(r.assemblyMoves or 0)+1
   else
    a.motionStage="arm_return_needed";a.armState="needs_walk"
   end
  end
  return true
 end
 function arm.Observe(a,actor,p,phase,life,status,supported)
  local allowed=status~=TppGameObject.NPC_STATE_DISABLE and life==TppGameObject.NPC_LIFE_STATE_NORMAL
  local aligned=false
  if phase=="align" and allowed and supported and a.target and nearMark(p,a.target,.02,.025)then
   if a.armContinueEnd and currentEnd(a,a.armContinueEnd) and nearMark(p,a.armPreviousAnchor,.005,.01)then
    aligned=shapeReady()
    if aligned then a.armAdmission={kind="completed_round_at_own_mark",previousEnd=diagnosticCopy(a.armContinueEnd,0)}end
   elseif a.prepared==true and a.prepareEndProof and a.prepareEndProof.epoch==r.epoch
    and a.prepareEndProof.round==r.session.roundSerial and a.prepareEndProof.commandId==a.alignCommand
    and a.motionStage=="prepare" and a.lastMotion and not a.lastMotion.disabled
    and a.lastMotion.commandId==a.alignCommand and a.lastMotion.path==item(a,r.session.roundSerial).holdPath then
    aligned=shapeReady()
    if aligned then a.armAdmission={kind="real_setup_hold_end",setupCommandId=a.alignCommand,
     setupReceivedAt=a.prepareEndProof.receivedAt,previousEnd=a.armPriorEnd and diagnosticCopy(a.armPriorEnd,0)or nil,walkedRecovery=a.armWalk and diagnosticCopy(a.armWalk,0)or nil}end
   end
   if aligned then a.armAdmission.observedAt=raw();a.armAdmission.update=r.neutralUpdateSerial
    a.armAdmission.position=copyPoint(p)else a.armAdmission=nil end
  elseif phase=="align"then a.armAdmission=nil end
  if phase=="recover" and a.ended then
   assert(nearMark(p,a.target,1.25,.25),"arm ended outside its own station")
   a.sceneExit=copyPoint(p)
   if a.roleEndProof then a.roleEndProof.reportedPosition=copyPoint(p)
    a.roleEndProof.sourceTerminal=formation.ScenePoint(a.armAnchor,a.armHeading,item(a,r.session.roundSerial).finish)
    a.roleEndProof.positionBasis=nearMark(p,a.armAnchor,.02,.025)and"own_mark"or"displaced_within_station"end
  end
  local result={identity=a.identity,available=allowed,supported=supported or(phase=="align"and not a.played),
   aligned=aligned==true,recovered=a.ended==true and supported,armAdmission=aligned and a.armAdmission.kind or nil}
  diagnosticTry(r,completeReadinessObservation,r,a,phase,p,a.target,result,supported)
  return result
 end
 function arm.AlignUpdate()
  if r.session.state~="ALIGNING"then return end
  for _,a in ipairs(r.actors)do
   own(a)
   if not a.armContinueEnd and not a.prepared and not a.armSetup then
    local p=position(a.id)
    if a.armState=="needs_walk"then
     local walk={id=a.id,staff=a.staff,identity=a.identity,side=a.armSide,round=r.session.roundSerial,
      route=a.target.route,routePoint=a.target.routePoint,standingNode=a.target.standingNode,from=copyPoint(p),issuedAt=raw(),priorEndCommandId=a.armPriorEnd and a.armPriorEnd.commandId or nil,priorEndReceivedAt=a.armPriorEnd and a.armPriorEnd.receivedAt or nil}
     a.armWalk=walk;evidence.walkedRecoveries[#evidence.walkedRecoveries+1]=walk
     request(a,{id="SpecialAction",action="PlayMotion",isDisable=true});a.motionOwned=false
     assert(soldiers.ApplyLifeAction({actor=a.id,kind="move",target=a.target},world.realNow)~=false,
      "arm recovery route refused");a.armState="walking";a.motionStage="arm_return_walk"
    end
    if a.armWalk and not a.armWalk.middle and math.abs(p.y-a.target.y)<.08
      and not nearMark(p,a.armWalk.from,.12,.08) and not nearMark(p,a.target,.12,.08) then
      a.armWalk.middle=copyPoint(p);a.armWalk.middleAt=raw()
     end
     if (not a.armWalk or a.armWalk.middle) and nearMark(p,a.target,.02,.025) and shapeReady() then
     local last=a.armArrival;a.armArrival=copyPoint(p)
     if last and nearMark(p,last,.002,.002)then
      local resource=item(a,r.session.roundSerial);a.armAnchor=copyPoint(p);a.expectedNeutralAnchor=copyPoint(p)
      a.motionOwned=true;a.motionStage="prepare";a.info.target=nil
      local record={id=a.id,staff=a.staff,identity=a.identity,side=a.armSide,station=stationNumber,
       round=r.session.roundSerial,path=resource.holdPath,bodySha256=resource.holdSha256,
       commandId=a.alignCommand,kind="setup",frames=6,walkedRecovery=a.armWalk and diagnosticCopy(a.armWalk,0)or nil}
      assert(not arm.issued[a.alignCommand],"arm setup command reused")
      a.armSetup=record;arm.issued[a.alignCommand]=record;evidence.setupHolds[#evidence.setupHolds+1]=record
      if a.armWalk then a.armWalk.arrived=copyPoint(p);a.armWalk.settledAt=raw()end
      request(a,{id="SpecialAction",action="PlayMotion",path=resource.holdPath,autoFinish=false,override=true,
       enableMessage=true,enableFinishInterrupted=false,enableGravity=false,enableCollision=false,
       interpFrame=6,startFrame=0,startPos=Vector3(p.x,p.y,p.z),startRot=a.armHeading,commandId=a.alignCommand},record)
     end
    else a.armArrival=nil end
   end
  end
 end
 function arm.Play(id,identity,role,partner,command)
  local a=r.byId[id];own(a);local admission=assert(a.armAdmission,"arm play lacks observed admission")
  assert(admission.update==r.neutralUpdateSerial and shapeReady(),"arm alignment changed before playback")
  local resource=item(a,r.session.roundSerial);local previous=a.lastMotion
  if admission.kind=="completed_round_at_own_mark"then
   assert(currentEnd(a,admission.previousEnd) and previous.startRot==a.armHeading,
    "arm continuation lost previous physical frame")
  else assert(a.prepared and a.prepareEndProof.commandId==a.alignCommand and previous.commandId==a.alignCommand
    and previous.path==resource.holdPath,"arm setup did not really end")end
  local p=copyPoint(a.observedPosition)
  assert(nearMark(p,a.target,.02,.025) and nearMark(p,admission.position,.002,.002),"arm actor moved before play")
  local record={id=id,staff=a.staff,identity=identity,side=a.armSide,station=stationNumber,epoch=r.epoch,
   round=r.session.roundSerial,role=role,path=resource.path,bodySha256=resource.sha256,frames=290,holdPath=resource.holdPath,holdSha256=resource.holdSha256,
   commandId=command,kind="full",admission=diagnosticCopy(admission,0),phaseDeadline=r.session.phaseDeadline,
   priorEndCommandId=admission.previousEnd and admission.previousEnd.commandId or nil,
   priorEndReceivedAt=admission.previousEnd and admission.previousEnd.receivedAt or nil,
   requestedHeading=a.armHeading,registeredMark=point(mark(a))}
  assert(not arm.issued[command],"arm round command reused")
  local continuation
  if admission.kind=="completed_round_at_own_mark"then
   continuation={id=id,staff=a.staff,identity=identity,side=a.armSide,station=stationNumber,
    round=r.session.roundSerial,priorEndCommandId=record.priorEndCommandId,
    priorEndReceivedAt=record.priorEndReceivedAt,nextCommandId=command,path=resource.path}
   evidence.continuations[#evidence.continuations+1]=continuation
  end
  arm.issued[command]=record;evidence.starts[#evidence.starts+1]=record
  a.armStart=record;a.armAnchor=copyPoint(p);a.expectedNeutralAnchor=copyPoint(p)
  a.command=command;a.ended=false;a.played=true;a.prepared=false;a.motionOwned=true;a.info.target=nil
  a.motionStage="arm_round";a.armContinueEnd=nil
  setPhase(r,"practising")
  request(a,{id="SpecialAction",action="PlayMotion",path=resource.path,startPos=Vector3(p.x,p.y,p.z),
   startRot=a.armHeading,autoFinish=false,override=true,enableMessage=true,enableFinishInterrupted=false,
   enableGravity=false,enableCollision=false,interpFrame=0,startFrame=0,commandId=command},record)
  record.nextSentAt=record.sentAt
  if continuation then continuation.nextSentAt=record.sentAt end
  return true
 end
 function arm.Receive(a,id,command)
  local now=raw();local issued=arm.issued[command]
  local event={id=id,staff=a.staff,identity=a.identity,commandId=command,receivedAt=now,
   round=r.session.roundSerial,accepted=false,issuedRound=issued and issued.round or nil,
   path=issued and issued.path or nil,kind=issued and issued.kind or"unrelated"}
  if #evidence.callbacks<128 then evidence.callbacks[#evidence.callbacks+1]=event
   else evidence.droppedCallbacks=(evidence.droppedCallbacks or 0)+1 end
  if not issued or issued.id~=id or issued.identity~=a.identity or issued.staff~=a.staff then event.reason="unrelated_actor_or_command";return end
  if issued.acceptedAt then event.reason="duplicate";return end
  if issued.round~=r.session.roundSerial then event.reason="stale_round";return end
  own(a);local motion=a.lastMotion
  if not motion or motion.disabled or motion.commandId~=command or motion.path~=issued.path
   or a.motionRequests~=issued.motionRequests or now<motion.sentAt
   or now>=r.session.phaseDeadline then event.reason="request_or_deadline_changed";return end
  a.lastEnd={commandId=command,receivedAt=now,stage=a.motionStage}
  if issued.kind=="setup" and command==a.alignCommand and a.motionStage=="prepare" and not a.prepared then
   a.prepareEndProof={epoch=r.epoch,round=r.session.roundSerial,commandId=command,stage="prepare",receivedAt=now}
   a.prepared=true;issued.ackedAt=now
  elseif issued.kind=="full" and a.armStart==issued and a.motionStage=="arm_round" and not a.ended
   and r.session.state=="PLAYING" and r.session.OnEnd(id,command)then
   a.ended=true;a.motionStage="scene_ended"
   local ended={id=id,staff=a.staff,identity=a.identity,slot=1,side=a.armSide,role=issued.role,
    epoch=r.epoch,round=r.session.roundSerial,path=issued.path,bodySha256=issued.bodySha256,
    commandId=command,sentAt=motion.sentAt,receivedAt=now,motionRequests=a.motionRequests}
   a.roleEndProof=ended;r.sceneEnds[#r.sceneEnds+1]=ended;evidence.ends[#evidence.ends+1]=ended
   if r.session.pendingActionHandoff then api.kickHandoffPending=true
    if stationOptions.Pending then stationOptions.Pending()end end
  else event.reason="stage_changed";return end
  event.accepted=true;issued.acceptedAt=now;r.events=r.events+1
 end
end

  port.ContextSafe=function()return safe()and not world.group and not(r.listener and r.listener.handlerErrors>0)end
  port.Observe=function(id,identity,phase)
   local a=r.byId[id];local actor=world.actors[id]
   diagnosticTry(r,attemptReadinessObservation,r,id,identity,phase)
   if not a or not actor or actor.name~=identity or not same(a)then return nil end
   local p=position(id);a.observedPosition=p
   if r.movementTrace then r.movementTrace.Try("Observe",a,p)end
   local entry,submissionOnly
   if aliasTrial and(a.motionStage=="neutral"or a.motionStage=="neutral_pending")then
    assert(finite(p.x)and finite(p.y)and finite(p.z),"neutral direct position unavailable")
    assert(port.ContextSafe()and actor==a.logicalActor and actor.name==a.identity and a.info.activityOwner==r.epoch and actor.activityOwner==r.epoch and a.info.lifeControlled==true,"neutral observation identity/lease/context changed")
    entry=a.neutralEntry
    if entry then
     local stamp=r.neutralUpdateWorldNow
     assert(finite(stamp)and stamp==world.realNow and stamp<=raw(),"neutral live observation clock unavailable or incoherent")
     assert(entry.epoch==r.epoch and entry.round==r.session.roundSerial and entry.id==a.id and entry.identity==a.identity and entry.staff==a.staff
      and entry.seq==a.neutralSeq and entry.commandId==a.neutralCommand and entry.alias==a.neutralAlias and entry.path==a.neutralPath
      and a.lastMotion==a.neutralEntryMotion and a.lastMotion.commandId==entry.commandId and a.lastMotion.path==entry.path and not a.lastMotion.disabled,"neutral observation request changed")
     local previousUpdate=entry.observedUpdate or entry.submittedUpdate
     local previousStamp=entry.observedWorldNow or entry.submittedWorldNow
     assert(finite(previousStamp)and((r.neutralUpdateSerial==previousUpdate and stamp==previousStamp)
      or(r.neutralUpdateSerial>previousUpdate and stamp>previousStamp)),"neutral later observation clock did not advance")
     submissionOnly=r.neutralUpdateSerial==entry.submittedUpdate
    else assert(not a.neutralOrigin,"neutral observation request missing")end
   end
   -- Submission is not position confirmation. The first later live Update still uses the fixed bounds.
   if aliasTrial and(a.motionStage=="neutral"or a.motionStage=="neutral_pending")and a.neutralOrigin and not submissionOnly then
    local origin=a.neutralOrigin;local dx,dy,dz=p.x-origin.x,p.y-origin.y,p.z-origin.z
    a.neutralDisplacement=math.sqrt(dx*dx+dz*dz);a.neutralVertical=dy;a.neutralPositionDelta={x=dx,y=dy,z=dz}
    if a.neutralDisplacement>.35 or math.abs(dy)>.25 then
     rememberFailure(r,a,"neutral_drift",{horizontal=a.neutralDisplacement,vertical=dy,horizontalLimit=.35,verticalLimit=.25})
     error("neutral drift actor "..a.id.." horizontal "..a.neutralDisplacement.." vertical "..dy)
    end
   end
   local life=GameObject.SendCommand(id,{id="GetLifeStatus"})
   local status=GameObject.SendCommand(id,{id="GetStatus"})
   local supported=math.abs(p.y-site.y)<.4 and(p.x-site.x)^2+(p.z-site.z)^2<1600
   -- Capture may begin upstairs; alignment still requires the surveyed ground deck.
   if phase=="capture"and not a.info.activityOwner then supported=true end
   if r.scene and phase~="capture" and (actor~=a.logicalActor or a.info.activityOwner~=epoch
    or actor.activityOwner~=epoch or not a.info.lifeControlled) then return nil end
   if a.info.activityOwner and actor.activityOwner~=epoch then return nil end
   if gun then
    local allowed=status~=TppGameObject.NPC_STATE_DISABLE and life==TppGameObject.NPC_LIFE_STATE_NORMAL
    local observed=gun.Observe(a,p,phase,allowed,supported)
    diagnosticTry(r,completeReadinessObservation,r,a,phase,p,a.target,observed,supported)
    return observed
   end
   if arm then return arm.Observe(a,actor,p,phase,life,status,supported)end
    -- Read Fox's reported object position independently of the animated root.
   -- Different actions may report the common anchor, the entry, or the animated endpoint.
   if usesSceneMarks(r.scene) and phase=="recover" and a.ended and (not a.sceneExit or r.actionStarts) then
    local ended=assert(a.roleEndProof)
    local entry=assert(a.expectedNeutralAnchor)
    local action=r.actionStarts and scoreActions(r.scene)[ended.actionIndex][ended.role]
    local terminal=action and formation.ScenePoint(entry,a.pair.heading,action.finish)
     or formation.ScenePoint(a.roundPlaybackAnchor or a.pair.anchor,a.pair.heading,(r.scene=="punch_counter" and returnEnd or punchEnd)[ended.role])
    if groundedChild then
     local opening=counterProfile.actions[1][ended.role].sourceEntry
     local inSource=formation.ScenePoint(action.sourceEntry,action.sourceEntryYawRadians,action.finish)
     local relative={x=inSource.x-opening.x,y=inSource.y-opening.y,z=inSource.z-opening.z}
     terminal=formation.ScenePoint(entry,a.pair.heading,relative)
     ended.transformOverridesOmitted=true;ended.actualYaw="UNKNOWN_NOT_QUERIED"
     ended.nativeContinuityVerified=false
    end
    local nearest,best
    local returnReferences = usesMatchedHold(r.scene) and (not action or ended.actionIndex == 4) and {} or nil
    local function compare(label,point)
     if returnReferences then returnReferences[#returnReferences + 1] = copyPoint(point) end
     local d=(p.x-point.x)^2+(p.z-point.z)^2
     if math.abs(p.y-point.y)<(action and .025 or .2) and (not best or d<best) then nearest,best=label,d end
    end
    compare("source_terminal",terminal);compare("role_entry",entry)
    if action then
     local sectionEntry=action.entry
     if groundedChild then
      local opening=counterProfile.actions[1][ended.role].sourceEntry
      sectionEntry={x=action.sourceEntry.x-opening.x,y=action.sourceEntry.y-opening.y,z=action.sourceEntry.z-opening.z}
     end
     compare("section_entry",formation.ScenePoint(entry,a.pair.heading,sectionEntry))
    else compare("common_origin",a.roundPlaybackAnchor or a.pair.anchor) end
    ended.reportedPosition=copyPoint(p);ended.sourceTerminal=terminal
    ended.positionBasis=nearest;ended.horizontalError=best and math.sqrt(best) or nil
    assert(supported and best and best<=(action and .02^2 or .04),"action ended outside its registered station positions")
    a.sceneExit=copyPoint(p)
    if returnReferences then a.returnReferences = returnReferences end
   end
   local target=a.target
   local aligned=paired and a.prepared==true or not paired and target and(p.x-target.x)^2+(p.z-target.z)^2<.25 and math.abs(p.y-target.y)<.25
   if r.scene and phase=="align" then
    aligned=aligned and supported and matchingPrepareEnd(r,a) and target~=nil
     and (p.x-target.x)^2+(p.z-target.z)^2<.25 and math.abs(p.y-target.y)<.25
   end
   if usesMatchedHold(r.scene) and phase=="align" and aligned then aligned=nearMark(p,target,.02,.025) end
   if paired and a.roleExchangeRound==r.session.roundSerial then
    -- An earlier prepare/end cannot substitute for the current owned role arrival.
    local matchingEnd=matchingPrepareEnd(r,a)
    aligned=aligned and port.ContextSafe()and actor==a.logicalActor and a.info.activityOwner==r.epoch and actor.activityOwner==r.epoch and a.info.lifeControlled==true
     and a.motionStage=="prepare"and matchingEnd
     and target and(p.x-target.x)^2+(p.z-target.z)^2<.25 and math.abs(p.y-target.y)<.25
   end
   local allowed=status~=TppGameObject.NPC_STATE_DISABLE and life==TppGameObject.NPC_LIFE_STATE_NORMAL
   if r.scene=="punch_counter" and phase=="align" and a.punchContinuation then
    -- The session requires fresh ordinary readiness for both current actors.
    local direct=matchingPunchContinuation(r,a) and port.ContextSafe() and allowed and supported
     and actor==a.logicalActor and a.info.activityOwner==r.epoch and actor.activityOwner==r.epoch
     and a.info.lifeControlled==true and target and nearMark(p,target,.005,.01)
     and nearMark(assert(a.previousReturnMark),target,.002,.002)
    aligned=direct==true
    a.punchAdmission=direct and {kind="completed_round_at_own_mark",updateSerial=r.punchUpdateSerial,
     observedAt=raw(),reportedPosition=copyPoint(p),physicalMark=copyPoint(target),
     horizontalError=math.sqrt((p.x-target.x)^2+(p.z-target.z)^2),verticalError=p.y-target.y} or nil
   end
   if entry and not submissionOnly then
    assert(allowed and supported,"neutral participant unavailable or unsupported")
    entry.confirmed=true;entry.observedUpdate=r.neutralUpdateSerial;entry.observedWorldNow=r.neutralUpdateWorldNow
    entry.observedPosition=copyPoint(p)
   end
   if a.sceneReturn and phase=="align" and aligned and allowed and supported and not a.sceneReturn.arrivedAt then
    a.sceneReturn.arrivedAt=raw();a.sceneReturn.arrived=copyPoint(p)
   end
   local result={identity=identity,available=allowed,supported=supported or(phase=="align"and not a.played),
    aligned=aligned==true,recovered=a.ended==true and supported and(r.scene~=nil or not aliasTrial or(entry and entry.confirmed==true))}
   diagnosticTry(r,completeReadinessObservation,r,a,phase,p,target,result,supported)
   return result
  end
  r.observe=port.Observe
  if reviewControl then
   local review={token=reviewControl.token,control=reviewControl,deadline=raw()+180,phase="ROUTING",released=false}
   r.arrivalReview=review
   local function inspectArrival()
    assert(run==r and safe()and port.ContextSafe()and r.session.state=="ALIGNING"and raw()<review.deadline,"arrival review context/epoch expired")
    assert(NpcLife._CqcArrivalReview==review.control and review.control.token==review.token and review.control.Release==review.release,"arrival review owner changed")
    local rows,ready={},true
    for _,a in ipairs(r.actors)do
     local actor=world.actors[a.id]
     assert(actor and actor.name==a.identity and same(a)and a.info.activityOwner==r.epoch and actor.activityOwner==r.epoch and a.info.lifeControlled==true,"arrival review actor identity/lease changed")
     assert(not policy.UrgentNeed(actor,world.config.deferUnboundNeeds),"arrival review urgent need")
     local p=position(a.id);local t=assert(a.target)
     for _,key in ipairs({"x","y","z"})do assert(type(p[key])=="number"and p[key]==p[key]and math.abs(p[key])<math.huge,"fresh arrival position unavailable")end
     local arrived=(p.x-t.x)^2+(p.z-t.z)^2<.25 and math.abs(p.y-t.y)<.25
     ready=ready and arrived
     rows[#rows+1]={id=a.id,identity=a.identity,observedPosition=p,target={x=t.x,y=t.y,z=t.z,route=t.route,point=t.point},arrived=arrived}
    end
    review.rows=rows;review.observedAt=raw();review.phase=ready and"ARRIVED_HELD"or"ROUTING"
    return ready
   end
   review.inspect=inspectArrival
   review.release=function(token,epoch,selected)
    assert(run==r and not review.released and token==review.token and epoch==r.epoch,"stale/foreign arrival review release")
    assert(review.phase=="ARRIVED_HELD"and type(selected)=="table"and #selected==#r.actors,"fresh held cohort required")
    local seen,count={},0
    for _,person in ipairs(selected)do
     local a=r.byId[person.id];assert(a and a.identity==person.identity and not seen[person.id],"arrival release cohort differs");seen[person.id]=true;count=count+1
    end
    assert(count==#r.actors,"dense exact arrival release cohort required")
    assert(inspectArrival(),"actors departed before root visual release")
    review.released=true;review.phase="RELEASED";review.releasedAt=raw();r.session.phaseDeadline=review.releasedAt+12;return true
   end
   review.control.Release=review.release
   review.enableMovementTrace=function(token,wantedEpoch,selected)
    assert(run==r and not r.movementTrace and safe()and port.ContextSafe()and not review.released and review.phase=="ARRIVED_HELD","movement telemetry requires current held review")
    assert(NpcLife._CqcArrivalReview==review.control and review.control.token==token and token==review.token and wantedEpoch==r.epoch and review.control.EnableMovementTrace==review.enableMovementTrace,"movement telemetry owner/token changed")
    assert(type(selected)=="table"and getmetatable(selected)==nil and #selected==#r.actors,"movement telemetry exact cohort required")
    local seen,count={},0
    for _,person in ipairs(selected)do
     local a=r.byId[person.id];local actor=a and world.actors[a.id]
     assert(a and a.identity==person.identity and not seen[a.id]and actor==a.logicalActor and actor.name==a.identity and same(a)and a.info.activityOwner==r.epoch and actor.activityOwner==r.epoch and a.info.lifeControlled==true,"movement telemetry actor lease changed")
     seen[a.id]=true;count=count+1
    end
    assert(count==#r.actors,"movement telemetry dense cohort required")
    r.movementTrace=newMovementTrace(r,review.control)
    return{enabled=true,epoch=r.epoch,windowPerActorSeconds=8,maximumPositions=64,maximumRoutes=8,positionHz=4,actionHz=4,nativeCauseVerified=false}
   end
   review.control.EnableMovementTrace=review.enableMovementTrace
  end
  port.Capture=function(id,identity)
   local a=r.byId[id];assert(same(a),"stale native actor")
   assert(GameObject.SendCommand(id,{id="GetStateFlag"})==0,"non-default native flags")
   if stationChild then
     local group=assert(stationOptions.prepared);assert(group.key==stationChildKey and group.logical[id]==world.actors[id],"station cohort changed")
     return assert(group.saved[id])
    end
    return{controlled=a.info.lifeControlled,target=a.info.target,detour=a.info.detourUntil,
    route=a.info.route,point=a.info.routePoint,identity=identity,equip=GameObject.SendCommand(id,{id="GetCurrentEquipId"})}
  end
  port.Acquire=function(id,identity,saved)
   local a=r.byId[id];assert(same(a),"identity changed before acquisition")
   core.BeginActivity(world,id,identity,epoch,world.realNow);if stationChild then stationOptions.prepared.ownedEpochs[id]=epoch end
   a.info.activityOwner=epoch;a.info.lifeControlled=true;a.info.target=nil;a.info.detourUntil=nil
    -- Vanilla Mother Base soldiers salute the player until explicitly released.
    -- Suppress that response only for this lease; restore it on every exit.
    a.saluteTouched=true;request(a,{id="SetSaluteDisable",enabled=true})
     a.moraleTouched=true;request(a,{id="SetSaluteMoraleDisable",enabled=true})
     a.cqcSaluteTouched=true;request(a,{id="SetSaluteToCqc",enabled=false})
     a.chatTouched=true;request(a,{id="SetDisableOccasionalChat",disable=true})
    if paired and type(saved.equip)=="number"and saved.equip>0 then a.unarmedTouched=true;request(a,{id="SetUnarmed",enabled=true})end
    return true
  end
  port.Arrange=function(round,leases,places,mode)
    if gun then return gun.Arrange(round,leases,places,mode)end
    if arm then return arm.Arrange(round,leases,places,mode)end
   assert(mode=="parallel","circle layout is not yet surveyed")
   local firstAssembly=not r.stations;r.stations=r.stations or{}
   local previousPunch = {}
   local exchange=roleCalibration and not firstAssembly
   if exchange then
    -- Every captured lease/current idle is checked before any actor is changed.
    assert(port.ContextSafe(),"role exchange context changed")
    for _,a in ipairs(r.actors)do
     local actor=world.actors[a.id];local ended=a.roleEndProof;local motion=a.lastMotion
     assert(actor and actor.name==a.identity and same(a)and a.info.activityOwner==r.epoch and actor.activityOwner==r.epoch and a.info.lifeControlled==true,"role exchange identity/lease changed")
     assert(not policy.UrgentNeed(actor,world.config.deferUnboundNeeds),"role exchange urgent need")
     assert(a.ended==true and ended and ended.epoch==r.epoch and ended.round==r.session.roundSerial-1,"role exchange missing previous role end")
     if usesSceneMarks(r.scene) then
      assert(a.motionOwned and a.motionStage=="scene_ended" and same(a) and ended.id==a.id and ended.staff==a.staff
       and ended.identity==a.identity and motion and not motion.disabled and motion.commandId==ended.commandId
       and motion.path==ended.path and ended.path==actionPath(r.scene,ended.role,ended.actionIndex) and a.sceneExit,"previous punch role changed")
      local live=position(a.id)
      assert((live.x-a.sceneExit.x)^2+(live.z-a.sceneExit.z)^2<=.04 and math.abs(live.y-a.sceneExit.y)<.2,
       "participant left the punch station before the role swap")
      if usesMatchedHold(r.scene) then
       assert(not r.actionStarts or ended.actionIndex==4,"incomplete kick cycle at role exchange")
       a.previousReturnMark=copyPoint(assert(ended.sourceTerminal))
       a.exchangeWalk = nil
      end
      if r.scene=="punch_counter" then previousPunch[a.id]={ended=ended,motion=motion} end
      a.exchangeOrigin=copyPoint(live)
      a.exchangePreparePath=r.session.roundSerial%2==0 and proof.neutralPathB or proof.neutralPathA
     else
      assert(a.motionOwned==true and(a.motionStage=="neutral"or a.motionStage=="neutral_pending")and a.neutralCommand and motion and not motion.disabled and motion.commandId==a.neutralCommand and motion.path==a.neutralPath,"role exchange does not own current idle")
      a.exchangeOrigin=copyPoint(assert(a.expectedNeutralAnchor))
      a.exchangePreparePath=a.neutralPath==proof.neutralPathA and proof.neutralPathB or proof.neutralPathA
     end
    end
   end
   setPhase(r,firstAssembly and "assembling"or "practising");r.pairs={}
   if exchange and r.movementTrace then r.movementTrace.BeginRound(r.session.roundSerial)end
   for slot,pair in ipairs(round)do
    local siteConfig=assert(layout.gather.sites[stationNumber or slot])
    local origin=assert(siteConfig.formations["2"][1])
    local first=pair.reverse and pair.receiver or pair.initiator
    local second=pair.reverse and pair.initiator or pair.receiver
    local station=r.stations[slot]
    if not station then
     station={first=first,second=second,anchor=origin};r.stations[slot]=station;if stationChild then station.anchor=copyPoint(calibrationSites[slot].common);station.sourceSlot=stationOptions.station end
    end
    assert(station.first==first and station.second==second,"training partners or station changed")
    local active={initiator=pair.initiator,receiver=pair.receiver,anchor=station.anchor,
     heading=roleCalibration and proof.calibrationContactHeading or origin.yaw*math.pi/180+(pair.reverse and math.pi or 0),slot=slot,reverse=pair.reverse}
    local planned=calibrationSites[slot]
    if r.scene then
     local firstMark,secondMark=planned.common,planned.neutral
     -- Standing-strike and kick partners keep their physical sides. Fit the new opening
     -- facing to the two planted feet after their ordinary walk back to their marks.
     if (r.scene=="punch_counter" or r.scene=="kick_cycle") and pair.reverse then firstMark,secondMark=secondMark,firstMark end
     if not trainingApproaches.hasWalkIn[r.scene] then
      if station.walkedMarks then firstMark,secondMark=station.walkedMarks[1],station.walkedMarks[2] end
      if pair.reverse then firstMark,secondMark=secondMark,firstMark end
     end
     planned=usesSceneMarks(r.scene) and formation.SceneMarks(firstMark,secondMark,sceneOffset(r.scene))
      or formation.ArmCheckMarks(firstMark,secondMark)
     if usesMatchedHold(r.scene) and not trainingApproaches.hasWalkIn[r.scene] and station.walkedMarks then
      planned.common,planned.neutral=copyPoint(firstMark),copyPoint(secondMark)
     end
     active.anchor,active.heading=planned.common,planned.heading
    else
     assert(not roleCalibration or active.heading==0,"nonzero heading is outside this calibration")
    end
    r.pairs[slot]=active
    for index,id in ipairs({station.first,station.second})do
     local a=r.byId[id]
     local targetIndex=exchange and not r.scene and(id==pair.initiator and 1 or 2)or index
     a.target=assert(siteConfig.formations["2"][targetIndex])
     if roleCalibration then
      local target={};for key,value in next,a.target do target[key]=value end
      local point
      if r.scene then point=id==pair.initiator and planned.common or planned.neutral
      else point=targetIndex==1 and planned.common or planned.getup end
      target.x,target.y,target.z=point.x,point.y,point.z
      if usesMatchedHold(r.scene) then
       local entrance=index
       if r.scene=="grounded_counter" then entrance=id==pair.initiator and 1 or 2 end
       target.route=trainingApproaches[r.scene][slot][entrance]
       target.routePoint=0
       target.trainingCall=firstAssembly or r.scene=="punch_counter" or r.scene=="kick_cycle"
       target.standingNode=1
      end
      a.target=target
      a.walkIn=nil
      if trainingApproaches.hasWalkIn[r.scene] then
       local dx,dz=planned.neutral.x-planned.common.x,planned.neutral.z-planned.common.z
       a.walkIn={entry=assert(trainingApproaches.entry[target.route],"unregistered walking approach"),stationSpan=math.sqrt(dx*dx+dz*dz)}
      end
     end
     a.sceneReturn=nil;a.sceneExit=nil;a.continuousStart=nil;a.actionStart=nil;a.roundPlaybackAnchor=nil;a.counterReadySent=nil;a.counterArrivalSample=nil
     a.ended=false;a.played=false;a.prepared=not firstAssembly and not exchange;a.prepareEndProof=nil;a.roleExchangeRound=exchange and r.session.roundSerial or nil;a.motionStage=nil;a.pair=active;a.roleEndProof=nil;a.neutralSeq=0;a.neutralCommand=nil;a.neutralPath=nil;a.neutralEndProof=nil;a.neutralOrigin=nil;a.neutralStationAnchor=nil;a.neutralDisplacement=nil;a.neutralVertical=nil;a.neutralPositionDelta=nil;a.calibrationGetupStart=nil;a.expectedNeutralAnchor=nil;a.requestedExpectedAnchor=nil;a.neutralEntry=nil;a.neutralEntryMotion=nil
     if roleCalibration then
      local receiver=a.id==pair.receiver
      -- Facing belongs to this role's mark. Paired contact and get-up keep their authored frame.
      a.stanceHeading = receiver and planned.receiverHeading or planned.initiatorHeading
      if not r.scene then a.calibrationGetupStart=copyPoint(receiver and planned.getup or planned.common) end
      a.expectedNeutralAnchor=copyPoint(receiver and planned.neutral or planned.common)
     end
     a.punchContinuation=nil -- Each role exchange now returns through normal locomotion.
     a.punchPriorEnd=previousPunch[a.id] and previousPunch[a.id].ended or nil
     a.punchAdmission=nil
     a.alignCommand=InfCore.StrCode32(epoch..":align:"..r.session.roundSerial..":"..a.id)
     if firstAssembly then
      request(a,{id="SpecialAction",action="PlayMotion",isDisable=true})
      local dispatchTarget=a.target
      local dispatch
      if r.arrivalReview then
       -- Callback/cache telemetry only: source-effective point is not an engine readback/ack.
       dispatch={schema="cqc-assembly-dispatch-v1",token=r.arrivalReview.token,epoch=r.epoch,round=r.session.roundSerial,id=a.id,identity=a.identity,kind="move",
        intendedRoute=dispatchTarget.route,intendedPoint=dispatchTarget.point,intendedPointSpecified=dispatchTarget.point~=nil,
        intendedRoutePoint=dispatchTarget.routePoint,intendedRoutePointSpecified=dispatchTarget.routePoint~=nil,
        effectiveRoute=dispatchTarget.route,effectivePoint=dispatchTarget.routePoint or 0,effectivePointBasis="pinned-provider-routePoint-default",
        startedRaw=raw(),worldRealNow=world.realNow,returnedNormally=false,nativePcallObserved=false,nativeAcceptanceVerified=false}
       local needs=world.actors[a.id].needs
       for _,key in ipairs({"hunger","thirst","fatigue","hygiene","social","bladder"})do
        local value=needs and needs[key]
        if type(value)=="number"and value==value and math.abs(value)<math.huge then dispatch["cachedNeed_"..key]=value end
       end
       a.assemblyDispatch=dispatch
      end
      local diagnostics=dispatch and{record=dispatch,ownerInfo=a.info,control=r.arrivalReview.control}or nil
      local result=soldiers.ApplyLifeAction({actor=a.id,kind="move",target=dispatchTarget},world.realNow,diagnostics)
      if dispatch then
       dispatch.returnedRaw=raw();dispatch.returnedNormally=true;dispatch.firstResultType=type(result)
       dispatch.cachedRouteAfter=a.info.route;dispatch.cachedRoutePointAfter=a.info.routePoint
       dispatch.cachedAssignedAtAfter=a.info.assignedAt;dispatch.cachedTargetSameAfter=a.info.target==dispatchTarget
       if type(result)=="boolean"then dispatch.firstResult=result
       elseif type(result)=="number"then
        dispatch.firstResultFinite=result==result and math.abs(result)<math.huge
        if dispatch.firstResultFinite then dispatch.firstResult=result end
       elseif type(result)=="string"then dispatch.firstResult=result:sub(1,160);dispatch.firstResultLength=#result end
      end
      r.assemblyMoves=(r.assemblyMoves or 0)+1
     end
    end
    active.preparing=not firstAssembly and not exchange
   end
   return true
  end
  port.CommandId=function(epoch,round,id,actionIndex)
    local key=epoch..":"..round..":"..id
    if actionIndex then key=key..":kick:"..actionIndex end
    return InfCore.StrCode32(key)
   end
  port.Play=function(id,identity,role,partner,command,saved,actionIndex)
    if gun then return gun.Play(id,identity,role,partner,command,saved,actionIndex)end
    if arm then return arm.Play(id,identity,role,partner,command)end
    local a=r.byId[id]
    local actionStart
    if r.actionStarts then
     local action=assert(scoreActions(r.scene)[actionIndex])
     local prev=assert(a.lastMotion)
     assert(a.identity==identity and same(a) and a.logicalActor==world.actors[id] and a.logicalActor.activityOwner==r.epoch
      and a.info.activityOwner==r.epoch and a.info.lifeControlled and a.motionOwned and not prev.disabled
      and (groundedChild or prev.startRot==a.pair.heading+scoreActions(r.scene)[math.max(1,actionIndex-1)][role].sourceRootYaw) and command~=prev.commandId,"kick action lost participant, heading or motion")
     if actionIndex==1 then
      assert(matchingPrepareEnd(r,a) and prev.commandId==a.alignCommand and prev.path==heldPath(r.scene,role),
       "kick entry does not own the ready pose")
     else
      local ended=assert(a.roleEndProof)
      assert(a.ended and a.sceneExit and ended.epoch==r.epoch and ended.round==r.session.roundSerial
       and ended.id==id and ended.role==role and ended.actionIndex==actionIndex-1 and ended.slot==a.pair.slot
       and prev.commandId==ended.commandId and prev.path==scoreActions(r.scene)[actionIndex-1][role].path
       and a.motionRequests==ended.motionRequests and ended.positionBasis,"kick handoff lost previous action")
     end
     actionStart={id=id,identity=identity,staff=a.staff,slot=a.pair.slot,role=role,round=r.session.roundSerial,
      epoch=r.epoch,actionIndex=actionIndex,action=action.name,path=action[role].path,frames=action.frames,
      fromCommand=prev.commandId,commandId=command,phaseDeadline=r.session.phaseDeadline}
     if r.scene=="kick_cycle" then
      local clip=action[role]
      -- Fox subtracts the clip's first root orientation from the requested yaw.
      -- Put each role in the same scene frame, including the prone and rising entries.
      actionStart.requestedYaw=a.pair.heading+clip.sourceRootYaw
      actionStart.clipEntry=formation.ScenePoint(a.expectedNeutralAnchor,a.pair.heading,clip.entry)
      local foot=position(id)
      assert(nearMark(foot,actionStart.clipEntry,.02,.025),"kick phase does not start at the prior planted position")
      actionStart.plantedEntry=copyPoint(foot)
     end
     r.actionStarts[#r.actionStarts+1]=actionStart
     a.sceneExit=nil;a.roleEndProof=nil;a.actionStart=actionStart
    end
    a.command=command;a.ended=false;a.played=true;a.motionOwned=true;a.info.target=nil
    a.motionStage=role=="receiver"and paired and "receive"or "throw"
    a.recoveryCommand=InfCore.StrCode32(epoch..":recover:"..r.session.roundSerial..":"..a.id)
     a.settleCommand=InfCore.StrCode32(epoch..":settle:"..r.session.roundSerial..":"..a.id)
   local continuous
   if r.continuousStarts then
    local held=a.lastMotion
    local admission=a.punchAdmission
    local direct=admission and admission.kind=="completed_round_at_own_mark"
    local previous=a.punchContinuation
    if direct then
     assert(matchingPunchContinuation(r,a) and admission.updateSerial==r.punchUpdateSerial
      and nearMark(a.observedPosition,admission.reportedPosition,.002,.002)
      and nearMark(a.observedPosition,a.expectedNeutralAnchor,.005,.01)
      and previous.ended.role~=role and command~=previous.ended.commandId
      and math.abs(math.cos(a.pair.heading-(held.startRot-holdPaths.rootYaw[previous.ended.role]))+1)<1e-9,
      "continuous punch lost its observed prior full-end admission")
    else
     assert(matchingPrepareEnd(r,a) and held and not held.disabled and held.commandId==a.alignCommand
      and held.path==holdPaths[role] and held.startRot==a.pair.heading+holdPaths.rootYaw[role] and command~=held.commandId,
      "continuous rehearsal does not own its matched role hold")
    end
    a.motionStage="punch_continuous"
    continuous={id=id,staff=a.staff,identity=identity,epoch=r.epoch,round=r.session.roundSerial,
     slot=a.pair.slot,role=role,path=scenePaths[r.scene][role],commandId=command,
     frames=continuousFrames,phaseDeadline=r.session.phaseDeadline,
     sceneHeading=a.pair.heading,sourceRootYaw=holdPaths.rootYaw[role],requestedYaw=a.pair.heading+holdPaths.rootYaw[role]}
    if direct then
     local ended=previous.ended
     continuous.admissionKind="completed_round_at_own_mark"
     continuous.priorEndCommandId=ended.commandId;continuous.priorEndReceivedAt=ended.receivedAt
     continuous.priorEndPath=ended.path;continuous.priorEndPosition=copyPoint(assert(ended.sourceTerminal))
     continuous.markAdmission=diagnosticCopy(admission,0)
     -- No hold was played or acknowledged on this undisturbed continuation.
     a.sceneReturn={kind="direct_completed_round",id=id,staff=a.staff,identity=identity,epoch=r.epoch,
      round=r.session.roundSerial,slot=a.pair.slot,requested=copyPoint(a.expectedNeutralAnchor),
      reportedStart=copyPoint(a.exchangeOrigin),arrived=copyPoint(a.observedPosition),arrivedAt=raw(),
      previousAnimatedEnd=copyPoint(ended.sourceTerminal),priorEndCommandId=ended.commandId,
      priorEndReceivedAt=ended.receivedAt,markAdmission=diagnosticCopy(admission,0)}
     r.sceneReturns[#r.sceneReturns+1]=a.sceneReturn
    else
     continuous.admissionKind="real_matched_hold_end"
     continuous.holdCommandId=held.commandId;continuous.holdPath=held.path
     continuous.holdEndReceivedAt=a.prepareEndProof.receivedAt
     if a.sceneReturn and a.sceneReturn.walkedReturn then
      continuous.walkedReturn=diagnosticCopy(a.sceneReturn.walkedReturn,0)
     end
    end
    a.punchContinuation=nil;a.punchAdmission=nil
    a.continuousStart=continuous;r.continuousStarts[#r.continuousStarts+1]=continuous
   end
    if actionStart then a.motionStage="kick_action" end
    local startPoint=actionStart and (actionStart.plantedEntry or a.expectedNeutralAnchor) or a.pair.anchor
    if r.scene=="punch_counter" then
     startPoint=copyPoint(a.expectedNeutralAnchor)
     -- Both continuous role clips now start at the soldier's own walked mark.
     a.roundPlaybackAnchor=copyPoint(startPoint)
    end
    setPhase(r,"practising")
    -- Paired body playback has no damage, native attacks, player camera or pad commands.
   request(a,{id="SpecialAction",action="PlayMotion",path=r.scene and actionPath(r.scene,role,actionIndex) or paired and role=="receiver"and proof.receiverPath or proof.techniquePath,
     startPos=not groundedChild and paired and Vector3(startPoint.x,startPoint.y,startPoint.z)or nil,
     startRot=not groundedChild and paired and (actionStart and actionStart.requestedYaw or continuous and continuous.requestedYaw or a.pair.heading) or nil,autoFinish=not paired,override=true,enableMessage=true,enableFinishInterrupted=false,
    enableGravity=false,enableCollision=false,interpFrame=0,startFrame=0,commandId=command},continuous or actionStart)
   return true
  end
  port.Release=function(id,identity,saved,reason)
   local a=r.byId[id];local actor=world.actors[id];local identityOk,current=pcall(same,a);local errors={};local leaseOwned=a.info.activityOwner==epoch
   -- Refuse recycled rows and split ownership before restoring fields or commanding the physical actor.
   assert(identityOk and current and actor==a.logicalActor and actor.name==identity and saved.identity==identity,"cleanup identity/table changed; no restoration attempted")
   assert(actor.activityOwner==epoch,"cleanup logical lease changed; no restoration attempted")
   if not leaseOwned then
    -- This exact logical lease is ours; the physical actor belongs to somebody else.
    -- EndActivity's emitted orders are deliberately not dispatched against that physical ownership.
    core.EndActivity(world,id,identity,epoch,reason,world.realNow)
    error("cleanup physical lease changed; logical lease released without physical restoration")
   end
   local function attempt(fn)local ok,e=pcall(fn);if not ok then errors[#errors+1]=tostring(e)end end
   if a.info.activityOwner==epoch then
    a.info.activityOwner=nil;a.info.lifeControlled=saved.controlled;a.info.target=saved.target;a.info.detourUntil=saved.detour
   end
   if identityOk and current and(not aliasTrial or leaseOwned)then
    if a.motionOwned or a.played then attempt(function()request(a,{id="SpecialAction",action="PlayMotion",isDisable=true})end)end
     if a.unarmedTouched then attempt(function()request(a,{id="SetUnarmed",enabled=false})end)end
     if a.saluteTouched then attempt(function()request(a,{id="SetSaluteDisable",enabled=false})end)end
      if a.moraleTouched then attempt(function()request(a,{id="SetSaluteMoraleDisable",enabled=false})end)end
      if a.cqcSaluteTouched then attempt(function()request(a,{id="SetSaluteToCqc",enabled=true})end)end
      if a.chatTouched then attempt(function()request(a,{id="SetDisableOccasionalChat",disable=false})end)end
    local orders=core.EndActivity(world,id,identity,epoch,reason,world.realNow)
    -- EndActivity emits nothing when a newer priority order has already taken ownership.
    if #orders==0 then
     local actor=world.actors[id]
     if actor and actor.name==identity and actor.activityOwner==nil then
      if actor.target then orders={{actor=id,kind="move",target=actor.target}}
      elseif actor.state=="ROAMING"then orders={{actor=id,kind="roam"}}
      elseif actor.duty=="patrol"then orders={{actor=id,kind="nativeDuty",target={duty="patrol"}}}end
     end
    end
    for _,order in ipairs(orders)do
     if r.musterReturnOrders then r.musterReturnOrders[#r.musterReturnOrders+1]=order
     else attempt(function()soldiers.ApplyLifeAction(order,world.realNow)end)end
    end
   else
    -- Do not command a recycled, unloaded or newly owned physical slot. Clear only the captured logical lease.
    attempt(function()core.EndActivity(world,id,identity,epoch,"native actor departed",world.realNow)end)
   end
   if #errors>0 then error(table.concat(errors,"; "))end
   return true
  end
  if prepare then
   -- Read-only native checks for every participant precede all logical/engine mutations.
   for _,a in ipairs(selected)do
    assert(same(a),"native identity changed before preparation")
    assert(GameObject.SendCommand(a.id,{id="GetStateFlag"})==0,"non-default native flags")
    assert(GameObject.SendCommand(a.id,{id="GetLifeStatus"})==TppGameObject.NPC_LIFE_STATE_NORMAL and
     GameObject.SendCommand(a.id,{id="GetStatus"})~=TppGameObject.NPC_STATE_DISABLE,"native actor unavailable before preparation")
   end
   if stationChild then
     local group=assert(stationOptions.prepared)
     assert(group.key==stationChildKey and group.prepared==true,"four-person preparation missing")
     local owned=0
     for _,member in ipairs(group.cohort)do
      local actor=world.actors[member.id]
      assert(actor==group.logical[member.id] and actor.name==member.identity,"prepared cohort identity changed")
      if actor.activityOwner then
       assert(actor.activityOwner==group.ownedEpochs[member.id],"foreign activity owns the shared area");owned=owned+1
      end
     end
     assert((world.externalActivities or 0)==owned,"foreign activity owns the shared area")
    else
     local orders=core.PrepareActivity(world,selected,world.realNow)
     for _,order in ipairs(orders)do soldiers.ApplyLifeAction(order,world.realNow)end
    end
  end
  if validation==true then
   local saved,touched,failures={},{},{}
   local ok,e=pcall(function()
    for _,a in ipairs(selected)do saved[a.id]=port.Capture(a.id,a.identity)end
    for _,a in ipairs(selected)do touched[a.id]=true;assert(port.Acquire(a.id,a.identity,saved[a.id]))end
   end)
   if not ok then failures[#failures+1]=tostring(e)end
   for _,a in ipairs(selected)do if touched[a.id]then
    local released,err=pcall(port.Release,a.id,a.identity,saved[a.id],"ownership validation")
    if not released then failures[#failures+1]=tostring(err)end
   end end
   api.lastOwnershipTest={passed=#failures==0,participants=#selected,errors=failures,time=raw(),
    forcedRealizationUsed=false,playerCommandsUsed=false}
   assert(api.lastOwnershipTest.passed,"ownership validation failed")
   return api.lastOwnershipTest
  end
  if arm then
    local release=port.Release
    port.Release=function(id,identity,saved,reason)
     local a=r.byId[id];local actor=world.actors[id]
     local record={id=id,staff=a.staff,identity=identity,side=a.armSide,epoch=r.epoch,reason=reason,
      startedAt=raw(),beforeNativeOwner=a.info.activityOwner or "NONE",beforeLogicalOwner=actor and actor.activityOwner or "NONE"}
     r.armCycle.cleanup[#r.armCycle.cleanup+1]=record
     record.lifeControlledAtRelease=a.info.lifeControlled==true
     if a.info.lifeControlled~=true then
      record.skippedPhysicalRestoration=true
      record.physicalRestoration="SKIPPED_LOST_OR_UNKNOWN_LIFE_CONTROL"
      if actor==a.logicalActor and actor.name==identity and actor.activityOwner==r.epoch then
       local ok,orders=pcall(core.EndActivity,world,id,identity,r.epoch,reason,world.realNow)
       record.logicalReleaseWithoutError=ok
       record.logicalOrdersNotDispatched=ok and type(orders)=="table"and #orders or nil
       if not ok then record.logicalError=tostring(orders)end
      end
      record.returnedWithoutError=false;record.endedAt=raw()
      record.afterNativeOwner=a.info.activityOwner or "NONE";record.afterLogicalOwner=actor and actor.activityOwner or "NONE"
      record.error="arm cleanup life control lost; physical restoration skipped"
      error(record.error,0)
     end
     local ok,value,detail=pcall(release,id,identity,saved,reason)
     record.endedAt=raw();record.returnedWithoutError=ok;record.returnValue=value;record.detail=detail
     record.afterNativeOwner=a.info.activityOwner or "NONE";record.afterLogicalOwner=actor and actor.activityOwner or "NONE"
     if not ok then record.error=tostring(value);error(value,0)end
     return value,detail
    end
   end
   local planner={Build=function(actors,mode)return formation.Build(pairs,actors,mode)end}
  r.session=drill.New(planner,selected,port,{drillId=epoch,motionMode=mode,pairedPlaybackVerified=paired,
   techniquePlaybackVerified=proof.techniquePlaybackVerified==true,reversibleOwnershipVerified=proof.reversibleOwnershipVerified==true,
   continuousRoleRounds=r.scene=="arm_check_cycle" or r.scene=="punch_counter",actionScore=gunChild and "gun_counter_walk" or r.actionStarts and "kick_cycle" or nil,singleRehearsal=r.scene=="arm_check",rehearsalRounds=(gunChild or usesSceneMarks(r.scene)) and 4 or nil,clockKind="monotonic-real-seconds",layoutMode="parallel",initialAlignSeconds=r.arrivalReview and 12 or 180,alignSeconds=12,playSeconds=12,restSeconds=0,
   trainingSeconds=300,totalSeconds=1200})
  local originalStop=r.session.Stop
  r.session.Stop=function(reason)
   if not r.terminalReadiness then
    local ok,captured=pcall(captureTerminalReadiness,r,reason)
    r.terminalReadiness=ok and captured or{status="UNKNOWN_DIAGNOSTIC_CAPTURE_FAILED",noAdditionalNativeReads=true}
   end
   return originalStop(reason)
  end
  run=r
  local subscriptions={}
  for _,actor in ipairs(selected)do local a=actor
   subscriptions[#subscriptions+1]={class=InfCore.StrCode32("GameObject"),message=InfCore.StrCode32("SpecialActionEnd"),sender=a.id,
    handler=function(id,action,command)
     if run~=r or id~=a.id then return end
      if gun then gun.Receive(a,id,command);return end
     if arm then arm.Receive(a,id,command);return end
     if command==a.command or command==a.alignCommand or command==a.recoveryCommand or command==a.settleCommand or command==a.neutralCommand then a.lastEnd={commandId=command,receivedAt=raw(),stage=a.motionStage}end
     if r.movementTrace then r.movementTrace.Try("End",a,command)end
     if command==a.alignCommand and a.motionStage=="prepare"and (not r.scene or (not a.prepared and raw()<r.session.phaseDeadline))then
      a.prepareEndProof={epoch=r.epoch,round=r.session.roundSerial,commandId=command,stage="prepare",receivedAt=a.lastEnd.receivedAt}
      a.prepared=true;r.events=r.events+1
      if r.scene=="punch_counter"then r.session.nextPoll=0 end
     elseif r.scene and a.played and command==a.command then
      local role=a.pair.initiator==id and "initiator" or "receiver"
      local motion=a.lastMotion
      local continuous=a.continuousStart
      local current=not r.continuousStarts or a.motionStage=="punch_continuous" and continuous
       and continuous.commandId==command and continuous.motionRequests==a.motionRequests
      local actionStart=a.actionStart
      if r.actionStarts then
       current=r.session.state=="PLAYING" and a.motionStage=="kick_action" and actionStart
        and actionStart.actionIndex==r.session.actionIndex and actionStart.commandId==command
        and actionStart.motionRequests==a.motionRequests
      end
      if not a.ended and current and same(a) and world.actors[id]==a.logicalActor and a.logicalActor.activityOwner==r.epoch
        and a.info.activityOwner==r.epoch and a.info.lifeControlled and motion and not motion.disabled and motion.commandId==command
       and motion.path==actionPath(r.scene,role,r.session.actionIndex) and a.lastEnd.receivedAt>=motion.sentAt
       and a.lastEnd.receivedAt<r.session.phaseDeadline and r.session.OnEnd(id,command) then
       a.ended=true;a.motionStage="scene_ended";r.events=r.events+1
       local ended={id=id,staff=a.staff,identity=a.identity,slot=a.pair.slot,role=role,
        epoch=r.epoch,round=r.session.roundSerial,path=motion.path,commandId=command,
        sentAt=motion.sentAt,receivedAt=a.lastEnd.receivedAt}
       if continuous or actionStart then ended.motionRequests=a.motionRequests end
       if actionStart then ended.actionIndex=actionStart.actionIndex;ended.action=actionStart.action end
       a.roleEndProof=ended
       r.sceneEnds[#r.sceneEnds+1]=ended
       if r.scene=="punch_counter"then r.session.nextPoll=0 end
       if r.actionStarts and r.session.pendingActionHandoff then api.kickHandoffPending=true;if stationChild and stationOptions.Pending then stationOptions.Pending()end end
      end
     elseif command==a.command and a.motionStage=="receive"then
      a.motionStage="recovery_pending";a.recoveryAfter=raw()+.15;r.events=r.events+1
     elseif aliasTrial and command==a.neutralCommand and a.motionStage=="neutral"then
      local entry=a.neutralEntry
      if entry and entry.epoch==r.epoch and entry.round==r.session.roundSerial and entry.id==a.id and entry.identity==a.identity
       and entry.commandId==command and entry.seq==a.neutralSeq and entry.alias==a.neutralAlias and entry.path==a.neutralPath and not entry.pendingEnd then
       -- An exact End is retained, but cannot confirm position or complete the role from a callback.
       entry.pendingEnd={commandId=command,epoch=r.epoch,round=r.session.roundSerial,seq=a.neutralSeq,alias=a.neutralAlias,path=a.neutralPath,receivedAt=raw()}
      end
     elseif aliasTrial and((command==a.command and a.motionStage=="throw")or(command==a.recoveryCommand and a.motionStage=="recovery"))then
      a.roleEndProof={commandId=command,kind=a.motionStage,epoch=r.epoch,round=r.session.roundSerial,receivedAt=raw()}
      a.motionStage="neutral_pending";a.neutralAfter=raw()+.1;r.events=r.events+1
     elseif paired and command==a.command and a.motionStage=="throw"then
      a.motionStage="settle_pending";a.settleAfter=raw()+.1;r.events=r.events+1
     elseif(command==a.settleCommand and a.motionStage=="settle")or(command==a.recoveryCommand and a.motionStage=="recovery")or(not paired and command==a.command and a.motionStage=="throw")then
      a.ended=true;a.motionStage="complete";r.events=r.events+1;r.session.OnEnd(id,a.command)
     end
    end}
  end
  for _,a in ipairs(selected)do
    for _,message in ipairs({"Damage","Unconscious"})do
     local actor=a
     subscriptions[#subscriptions+1]={class=InfCore.StrCode32("GameObject"),message=InfCore.StrCode32(message),sender=a.id,
      handler=function(id)if run==r and id==actor.id then r.cancelReason="participant injured or interrupted"end end}
    end
   end
   local ok,e=pcall(function()r.listener=observer.Attach(assert(InfMain.messageExecTable),subscriptions);assert(r.session.Start(raw()),r.session.reason or "training arrangement failed")end)
  if not ok then api.Stop("start failed");error(e)end
  return true
 end
 -- A completed coordinated action may hand off on the next engine update between 4 Hz simulation steps.
 function api.AdvanceCompletedKickAction()
  api.kickHandoffPending=false
  if run and(run.actionStarts or run.scene=="arm_check_cycle")and run.session.state=="PLAYING" and run.session.pendingActionHandoff then
   run.session.pendingActionHandoff=false
   api.Update()
  end
 end
 function api.Update(roster,observations)
  api.kickHandoffPending=false
  if raw()>=nextReadiness then
   nextReadiness=raw()+2
   local reason
   if run then reason="drill active"
   elseif not api.ready or not safe() then reason="normal Command context unavailable"
   elseif world.assemblyReservation or (world.group and world.group.kind~="GATHERING") then reason="assembly reserved"
   else
    local cohort
    cohort,reason=selectCohort(roster,observations,4,true,false)
   end
   readiness={ready=reason==nil,reason=reason,observedAt=raw()}
  end
  if run then
   local r=run;local now=raw()
   if r.scene=="punch_counter" then r.punchUpdateSerial=(r.punchUpdateSerial or 0)+1 end
    if r.cancelReason then api.Stop(r.cancelReason);return end
    -- All engine mutations are deferred to this update, never issued from message callbacks.
    local ok,e=pcall(function()
     if aliasTrial then r.neutralUpdateSerial=(r.neutralUpdateSerial or 0)+1;r.neutralUpdateWorldNow=world.realNow end
     if r.arrivalReview and not r.arrivalReview.released then r.arrivalReview.inspect()end
     for _,a in ipairs(r.actors)do
      local actor=world.actors[a.id]
      assert(actor and same(a),"participant identity changed")
      local urgent=policy.UrgentNeed(actor,world.config.deferUnboundNeeds)
      if urgent then
       rememberFailure(r,a,"urgent_personal_need",{need=urgent,value=actor.needs[urgent]})
       error("urgent personal need: "..urgent)
      end
      if a.roleExchangeRound==r.session.roundSerial or (r.continuousStarts or r.actionStarts) and r.session.state=="PLAYING" then
       assert(a.info.activityOwner==r.epoch and actor.activityOwner==r.epoch and a.info.lifeControlled==true,"role exchange lease changed before preparation/play")
      end
      if aliasTrial and(a.motionStage=="neutral"or a.motionStage=="neutral_pending")then
       if a.info.activityOwner~=r.epoch or actor.activityOwner~=r.epoch or a.info.lifeControlled~=true then
        rememberFailure(r,a,"activity_ownership_changed",{logicalOwner=actor.activityOwner,lifeControlled=a.info.lifeControlled});error("neutral activity ownership changed")
       end
       local observed=r.observe(a.id,a.identity,"play")
       assert(observed and observed.available and observed.supported,"neutral participant unavailable or unsupported")
      end
      local entry=a.neutralEntry
      local ended=entry and entry.pendingEnd
      -- The existing three seconds bounds exact End receipt, not the later processing Update.
      local timelyEnd=ended and ended.epoch==r.epoch and ended.round==r.session.roundSerial and ended.commandId==a.neutralCommand
       and ended.seq==a.neutralSeq and ended.alias==a.neutralAlias and ended.path==a.neutralPath
       and a.lastMotion==a.neutralEntryMotion and finite(a.lastMotion.sentAt)and finite(ended.receivedAt)
       and ended.receivedAt>=a.lastMotion.sentAt and ended.receivedAt<=a.neutralDeadline and ended.receivedAt<=now
      if aliasTrial and a.motionStage=="neutral"and now>=a.neutralDeadline and not timelyEnd then
       rememberFailure(r,a,"neutral_completion_deadline",{deadline=a.neutralDeadline,timeoutSeconds=3});error("neutral completion deadline actor "..a.id.." alias "..a.neutralAlias)
      end
      if aliasTrial and entry and entry.confirmed and entry.pendingEnd and not entry.endPromoted then
       assert(timelyEnd,"invalid or late exact neutral End receipt")
       a.neutralEndProof=ended;entry.endPromoted=true
       a.neutralEndCount=(a.neutralEndCount or 0)+1
       local h=a.neutralHistory and a.neutralHistory[#a.neutralHistory];if h and h.commandId==ended.commandId then h.endedAt=ended.receivedAt end
       a.motionStage="neutral_pending";a.neutralAfter=ended.receivedAt+.1;r.events=r.events+1
      end
      if aliasTrial and a.motionStage=="neutral_pending"and now>=a.neutralAfter then
       local role=a.roleEndProof
       assert(role and role.epoch==r.epoch and role.round==r.session.roundSerial and((role.kind=="throw"and role.commandId==a.command)or(role.kind=="recovery"and role.commandId==a.recoveryCommand)),"missing current role end before neutral")
       if(a.neutralSeq or 0)>0 then
        local ended=a.neutralEndProof
        assert(entry and entry.confirmed==true and entry.endPromoted==true and ended and ended.epoch==r.epoch and ended.round==r.session.roundSerial and ended.commandId==a.neutralCommand and ended.seq==a.neutralSeq and ended.alias==a.neutralAlias,"missing observed exact neutral end before alias switch")
        if not a.ended then a.ended=true;r.session.OnEnd(a.id,a.command)end
       else
        -- Declare the source-hypothesis origin BEFORE the first request. Never learn it
        -- from a possibly wrong post-action position, or reset it on an A/B restart.
        a.neutralOrigin=roleCalibration and copyPoint(assert(a.expectedNeutralAnchor))or position(a.id)
        a.neutralStationAnchor={x=a.pair.anchor.x,y=a.pair.anchor.y,z=a.pair.anchor.z}
       end
       if roleCalibration then a.requestedExpectedAnchor=copyPoint(assert(a.expectedNeutralAnchor))end
       local seq=(a.neutralSeq or 0)+1;local alias=seq%2==1 and"A"or"B"
       local path=alias=="A"and proof.neutralPathA or proof.neutralPathB
       assert(path~=a.neutralPath,"neutral alias path repeated")
       a.neutralSeq=seq;a.neutralAlias=alias;a.neutralPath=path
       a.neutralCommand=InfCore.StrCode32(r.epoch..":neutral:"..r.session.roundSerial..":"..a.id..":"..seq)
       local stamp=r.neutralUpdateWorldNow
       assert(finite(stamp)and stamp==world.realNow and stamp<=now,"neutral submission live clock unavailable or incoherent")
       a.motionStage="neutral";a.motionOwned=true;a.neutralDeadline=now+3
       a.neutralEntry={epoch=r.epoch,round=r.session.roundSerial,id=a.id,identity=a.identity,staff=a.staff,seq=seq,alias=alias,path=path,commandId=a.neutralCommand,
        submittedUpdate=r.neutralUpdateSerial,submittedWorldNow=stamp,submissionPosition=copyPoint(assert(a.observedPosition)),confirmed=false}
       a.neutralEntryMotion=nil
       a.neutralHistory=a.neutralHistory or{};a.neutralHistory[#a.neutralHistory+1]={epoch=r.epoch,round=r.session.roundSerial,seq=seq,alias=alias,commandId=a.neutralCommand,path=path,sentAt=now}
       if #a.neutralHistory>4 then table.remove(a.neutralHistory,1)end
       -- Hold owned animation throughout recovery/rest; only an exact real end switches A/B.
       request(a,{id="SpecialAction",action="PlayMotion",path=path,
        startPos=roleCalibration and Vector3(a.expectedNeutralAnchor.x,a.expectedNeutralAnchor.y,a.expectedNeutralAnchor.z)or nil,
        startRot=roleCalibration and a.stanceHeading or nil,
        autoFinish=false,override=true,enableMessage=true,enableFinishInterrupted=false,enableGravity=false,enableCollision=false,interpFrame=(roleCalibration and seq==1)and 0 or 8,startFrame=0,commandId=a.neutralCommand})
       a.neutralEntryMotion=a.lastMotion
      elseif a.motionStage=="recovery_pending"and now>=a.recoveryAfter then
       a.motionStage="recovery";a.motionOwned=true
       request(a,{id="SpecialAction",action="PlayMotion",path=proof.recoveryPath,
        startPos=roleCalibration and Vector3(a.calibrationGetupStart.x,a.calibrationGetupStart.y,a.calibrationGetupStart.z)or nil,
        startRot=roleCalibration and a.pair.heading or nil,autoFinish=false,override=true,
        enableMessage=true,enableFinishInterrupted=false,enableGravity=false,enableCollision=false,interpFrame=0,startFrame=0,
        commandId=a.recoveryCommand})
      elseif a.motionStage=="settle_pending"and now>=a.settleAfter then
       -- Leave the throw's final body pose through a standing tail, rather than
       -- resuming native patrol/salute AI between alternating turns.
       a.motionStage="settle";a.motionOwned=true
       request(a,{id="SpecialAction",action="PlayMotion",path=proof.recoveryPath,autoFinish=false,override=true,
        enableMessage=true,enableFinishInterrupted=false,enableGravity=false,enableCollision=false,interpFrame=8,startFrame=179,
        commandId=a.settleCommand})
      end
     end
     if r.forwardGun then r.forwardGun.AlignUpdate()
     elseif r.armAdapter then r.armAdapter.AlignUpdate()
      elseif paired and r.session.state=="ALIGNING"and not(r.arrivalReview and not r.arrivalReview.released)then
     -- Both participants have already walked into the surveyed station area.
     -- Fit the scene to where they came to rest, then retain those two marks for every swap.
     local function fitWalkedMarks(pair,first,second)
      if not usesMatchedHold(r.scene) then return true end
      local firstPos,secondPos=position(first.id),position(second.id)
      local measured=formation.SceneMarks(firstPos,secondPos,sceneOffset(r.scene))
      if first.walkIn and not (first.walkIn.via and second.walkIn.via) then return false end
      local fitRadius=r.scene=="punch_counter" and punchFitRadius or r.scene=="kick_cycle" and .02 or .005
      local radius=r.scene=="punch_counter" and punchRouteRadius or .025
      local offRoute=first.walkIn and
       (not nearMark(firstPos,first.target,radius,.025) or not nearMark(secondPos,second.target,radius,.025))
      if offRoute or not nearMark(firstPos,measured.common,fitRadius,.01) or not nearMark(secondPos,measured.neutral,fitRadius,.01) then
       pair.lastWalkedSample=nil
       return false
      end
      local last=pair.lastWalkedSample
      pair.lastWalkedSample={firstPos,secondPos}
      if not last or not nearMark(firstPos,last[1],.002,.002) or not nearMark(secondPos,last[2],.002,.002) then return false end
      -- Keep each observed X/Z exactly. The fit checks spacing and supplies only the common heading.
      local walked={copyPoint(firstPos),copyPoint(secondPos)}
      r.stations[pair.slot].walkedMarks=walked
      pair.anchor,pair.heading=copyPoint(firstPos),measured.heading
      for i,a in ipairs({first,second})do
       local mark=walked[i]
       a.expectedNeutralAnchor=copyPoint(mark)
       a.target.x,a.target.y,a.target.z=mark.x,mark.y,mark.z
       a.stanceHeading=i==1 and measured.initiatorHeading or measured.receiverHeading
      end
      return true
     end
     local function holdNextRole(a,pair,target,entering)
      if r.scene=="punch_counter" then
       a.punchContinuation=nil;a.punchAdmission=nil
       if a.sceneReturn then a.sceneReturn.kind=entering and "walked_matched_hold" or "paired_matched_hold" end
      end
      local role=a.id==pair.initiator and "initiator" or "receiver"
      local path,rootYaw=heldPath(r.scene,role)
      local cmd={id="SpecialAction",action="PlayMotion",path=path,autoFinish=false,override=true,
       enableMessage=true,enableFinishInterrupted=false,enableGravity=false,enableCollision=false,
       interpFrame=entering and 6 or 0,startFrame=0,startPos=not groundedChild and Vector3(target.x,target.y,target.z)or nil,
        startRot=not groundedChild and (pair.heading+rootYaw) or nil,commandId=a.alignCommand}
      if a.sceneReturn then
       a.sceneReturn.holdPath=cmd.path;a.sceneReturn.holdHeading=cmd.startRot
        a.sceneReturn.holdAnchor=cmd.startPos and copyPoint(target)or nil
        if groundedChild then a.sceneReturn.transformOverridesOmitted=true;a.sceneReturn.predictedRoleMark=copyPoint(target) end
       a.sceneReturn.previousAnimatedEnd=copyPoint(assert(a.previousReturnMark))
      end
      request(a,cmd)
     end
      for _,pair in ipairs(r.pairs)do
       local first,second=r.byId[pair.initiator],r.byId[pair.receiver]
       if first.walkIn then
        observeWalkIn(first,position(first.id));observeWalkIn(second,position(second.id))
       end
       local function arrived(a,target)
        local p=position(a.id);local t=target or a.target
        return t and(p.x-t.x)^2+(p.z-t.z)^2<.25 and math.abs(p.y-t.y)<.25
       end
       if roleCalibration and first.roleExchangeRound==r.session.roundSerial then
        assert(second.roleExchangeRound==r.session.roundSerial,"role exchange pair round changed")
        if not pair.preparing then
         -- Validate both partners before issuing a walking or held-pose command.
         local reported = {}
         for _,a in ipairs({first,second})do
          local actor=world.actors[a.id]
          assert(safe()and not world.group and not(r.listener and r.listener.handlerErrors>0)and actor==a.logicalActor and actor.name==a.identity and a.info.activityOwner==r.epoch and actor.activityOwner==r.epoch and a.info.lifeControlled==true,"role exchange identity/lease/context changed")
          local origin=assert(a.exchangeOrigin)
          local target=assert(a.expectedNeutralAnchor)
          assert(same(a), "role exchange staff changed")
          local live = position(a.id)
          reported[a.id] = live
          local stationRadius=a.walkIn and math.max(1.25,a.walkIn.stationSpan+.10) or 1.25
          if a.exchangeWalk then
           assert(a.motionStage == "return_walk" and nearMark(live, target, stationRadius, .25), "return walk left the station")
          else
           assert(a.motionOwned and nearMark(live, origin, .5, .25), "role exchange lost the previous station mark")
          end
          assert((origin.x-target.x)^2+(origin.z-target.z)^2<stationRadius^2 and math.abs(origin.y-target.y)<.25,"role exchange outside calibrated station")
         end
         local ready = true
         if usesMatchedHold(r.scene) then
          for _, a in ipairs({first, second}) do
           if not readyAtNextRole(a,reported[a.id],r.scene=="punch_counter") then ready=false end
          end
         end
         if ready and usesMatchedHold(r.scene) then
          -- Refit the facing from both actual feet. A stationary but misplaced
          -- partner cannot cause the other soldier to be moved into contact.
          local front,back=reported[first.id],reported[second.id]
          local fit=formation.SceneMarks(front,back,sceneOffset(r.scene))
          local fitRadius=r.scene=="punch_counter" and punchFitRadius or .02
          ready=nearMark(front,fit.common,fitRadius,.025) and nearMark(back,fit.neutral,fitRadius,.025)
          if ready then
           pair.anchor,pair.heading=copyPoint(front),fit.heading
           first.expectedNeutralAnchor,second.expectedNeutralAnchor=copyPoint(front),copyPoint(back)
           if r.scene=="punch_counter" then
            for _,a in ipairs({first,second})do
             local p=reported[a.id];a.target.x,a.target.y,a.target.z=p.x,p.y,p.z
            end
           end
           first.stanceHeading,second.stanceHeading=fit.initiatorHeading,fit.receiverHeading
          end
         end
         if ready then
          for _,a in ipairs({first,second})do
           a.motionOwned = true
           a.motionStage="prepare";a.info.target=nil
           local target=a.expectedNeutralAnchor
           if usesSceneMarks(r.scene) then
            a.sceneReturn={id=a.id,staff=a.staff,identity=a.identity,round=r.session.roundSerial,slot=pair.slot,
             requested=copyPoint(target),reportedStart=copyPoint(a.exchangeOrigin),commandId=a.alignCommand}
            if a.exchangeWalk then
             a.sceneReturn.walkedReturn = {route=a.exchangeWalk.route, from=a.exchangeWalk.from,
              arrived=copyPoint(a.exchangeWalk.arrival), issued=a.exchangeWalk.issued, held=raw(),
              approach=a.walkIn and a.walkIn.via and copyPoint(a.walkIn.via) or nil,
             outwardRoute=a.exchangeWalk.outbound and a.exchangeWalk.outbound.route or nil,
             outwardTurn=a.exchangeWalk.turn and copyPoint(a.exchangeWalk.turn) or nil,
             goal=copyPoint(a.exchangeWalk.goal),middle=a.exchangeWalk.middle and copyPoint(a.exchangeWalk.middle) or nil}
            end
            r.sceneReturns[#r.sceneReturns+1]=a.sceneReturn
           end
           if usesMatchedHold(r.scene) then holdNextRole(a,pair,target,a.exchangeWalk ~= nil)
           else
           request(a,{id="SpecialAction",action="PlayMotion",path=assert(a.exchangePreparePath),autoFinish=false,override=true,
            enableMessage=true,enableFinishInterrupted=false,enableGravity=false,enableCollision=false,interpFrame=8,startFrame=0,
            startPos=Vector3(target.x,target.y,target.z),startRot=a.stanceHeading,commandId=a.alignCommand})
           end
           r.roleExchangePreparations=(r.roleExchangePreparations or 0)+1
          end
          pair.preparing=true
         end
        end
       elseif groundedChild and not pair.preparing then
         for _,a in ipairs({first,second})do
          if not a.counterReadySent then
           local p=position(a.id)
           if a.walkIn and a.walkIn.via and nearMark(p,a.target,.02,.025) then
            local previous=a.counterArrivalSample;a.counterArrivalSample=copyPoint(p)
            if previous and nearMark(p,previous,.002,.002)then
             a.motionOwned=true;a.motionStage="prepare";a.info.target=nil;a.expectedNeutralAnchor=copyPoint(p)
             holdNextRole(a,pair,p,true);a.counterReadySent=true
            end
           else a.counterArrivalSample=nil end
          end
         end
         if first.counterReadySent and second.counterReadySent then
          local a,b=first.expectedNeutralAnchor,second.expectedNeutralAnchor
          local measured=formation.SceneMarks(a,b,sceneOffset(r.scene))
          -- Both feet have already settled within the two-centimetre mark radius.
          -- Check the pair with the same physical accuracy before advancing.
          assert(nearMark(a,measured.common,.02,.01) and nearMark(b,measured.neutral,.02,.01),"counter walked spacing changed")
          r.stations[pair.slot].walkedMarks={copyPoint(a),copyPoint(b)}
          pair.anchor,pair.heading=copyPoint(a),measured.heading;pair.preparing=true
         end
        elseif not pair.preparing and arrived(first)and arrived(second)and fitWalkedMarks(pair,first,second)then
        pair.preparing=true
        for _,a in ipairs({first,second})do
         a.motionOwned=true;a.motionStage="prepare";a.info.target=nil
         local prepareAnchor=roleCalibration and assert(a.expectedNeutralAnchor)or pair.anchor
         if usesMatchedHold(r.scene) then holdNextRole(a,pair,prepareAnchor,true)
         else
         request(a,{id="SpecialAction",action="PlayMotion",path=aliasTrial and proof.neutralPathA or proof.recoveryPath,autoFinish=false,override=true,
          enableMessage=true,enableFinishInterrupted=false,enableGravity=false,enableCollision=false,interpFrame=0,startFrame=aliasTrial and 0 or 179,
          startPos=Vector3(prepareAnchor.x,prepareAnchor.y,prepareAnchor.z),startRot=a.stanceHeading or pair.heading,commandId=a.alignCommand})
         end
        end
       end
      end
     end
    end)
    if not ok then api.Stop("training update failed: "..tostring(e));return end
    if r.arrivalReview and not r.arrivalReview.released then return end
    r.session.Tick(now)
    -- Drain zero rest on the regular update to retain household/muster ordering.
    if r.scene=="punch_counter"and r.session.state=="RESTING"and not r.session.yieldToMuster
      and r.session.restUntil<=now then
     r.session.nextPoll=0;r.session.Tick(now)
    end
   if r.session.state=="FINISHED"or r.session.state=="INTERRUPTED"then api.Stop(r.session.reason)
   elseif r.session.state=="RESTING"then setPhase(r,"training_rest")end
  elseif shift and shift.Enabled() then
   shift.Update(roster,observations)
  elseif api.automatic and api.ready and world.config.autonomousDuties and not world.group and not world.assemblyReservation and raw()>=api.nextAutomatic then
   api.nextAutomatic=raw()+60
   local ok,e=pcall(api.Start,roster,observations,6,false)
   if not ok then api.lastAutomaticReason=tostring(e)end
  end
 end
 function api.ToggleAutomatic()assert(api.scheduleReady,"scheduled training requires session and rumble verification");api.automatic=not api.automatic;api.nextAutomatic=raw()+1200;return api.automatic end
 -- A crowd follows completed rounds; a missing spectator never enters either fighter lease.
 function api.CompletedAudienceRounds()
  return run and run.session.completedRounds or last and last.completedRounds or 0
 end
 function api.AudienceCue()
  if not run or run.validation or not paired or #run.actors ~= 4 or not safe() then return nil end
  local rounds = run.session.completedRounds
  return {epoch=run.epoch, scene=run.scene or "paired_training", fighters=run.byId, rounds={rounds, rounds}}
 end
 function api.Snapshot()
  local s={version=M.version,station=stationNumber,motionProfile=roleCalibration and"partner-facing-stance-calibrated-contact"or aliasTrial and"unarmed-neutral-alias-trial"or"legacy-fixed-pair",
   rolePlacementCalibration=roleCalibration,calibrationContactHeading=roleCalibration and proof.calibrationContactHeading or nil,
   nativeTransformConventionVerified=false,receiverTargetNativeSupportVerified=false,calibrationRequiresExternalNativeSupport=roleCalibration,
   calibrationTranslationHypothesis=roleCalibration and{getup=receiverGetupDelta,neutral=receiverNeutralDelta,sourceEndpointReportSha256="692b83da71f7eac2db72011e16dabb5b721ffbf950dac0b85af1f1b729cde35d"}or nil,neutralProfileNativeAccepted=false,neutralMountVerified=proof.neutralAliasMountVerified==true,ready=api.ready,scheduleReady=api.scheduleReady,rumbleVerifiedAbsent=proof.rumbleVerifiedAbsent==true,automatic=api.automatic,contactThrowsReady=paired,mode=mode,
   label=roleCalibration and "Paired CQC with partner-facing stance"or aliasTrial and "CQC unarmed idle alias trial (native acceptance pending)"or paired and "Paired CQC practice (animation only)"or "CQC technique practice (no contact throws)",minimumSeconds=300,debugProfile="cqc-fast-feedback-r2-20261103",debugAlignSeconds=12,debugRestSeconds=0,debugRequiresExternalFiniteStop=true,clock="real seconds",fixedPartners=true,fixedStations=true,manualPreparesRoutine=true,lastOwnershipTest=api.lastOwnershipTest,nextAutomatic=api.nextAutomatic,
   scope="Current streamed Command platform soldiers; new eligible staff join the next cohort",last=last,history=api.history,manualFourReadiness=readiness}
  if run then local r=run;local d=r.session
   s.active={state=d.state,station=stationNumber,rehearsal=r.scene,sceneEnds=r.sceneEnds,continuousStarts=r.continuousStarts,actionStarts=r.actionStarts,actionIndex=d.actionIndex,sceneReturns=r.sceneReturns,participants={},round=d.round,completedRounds=d.completedRounds,completedCycles=d.completedCycles,
    trainingStarted=d.trainingStarted,deadline=d.trainingDeadline,remaining=d.trainingDeadline and math.max(0,d.trainingDeadline-raw())or nil,
    phaseDeadline=d.phaseDeadline,assemblyMoves=r.assemblyMoves,roleExchangePreparations=r.roleExchangePreparations,stations={},events=r.events,validationOnly=r.validation,epoch=r.epoch}
   for slot,station in ipairs(r.stations or{})do s.active.stations[#s.active.stations+1]={slot=slot,sourceSlot=station.sourceSlot or slot,first=station.first,second=station.second,anchor=station.anchor}end
   if r.arrivalReview then local h=r.arrivalReview
    s.active.arrivalReview={token=h.token,epoch=r.epoch,phase=h.phase,deadline=h.deadline,observedAt=h.observedAt,releasedAt=h.releasedAt,selectedIdentities={},arrivals={}}
    for _,a in ipairs(r.actors)do s.active.arrivalReview.selectedIdentities[#s.active.arrivalReview.selectedIdentities+1]={id=a.id,identity=a.identity}end
    for _,row in ipairs(h.rows or{})do s.active.arrivalReview.arrivals[#s.active.arrivalReview.arrivals+1]={id=row.id,identity=row.identity,arrived=row.arrived,observedPosition=copyPoint(row.observedPosition),target={x=row.target.x,y=row.target.y,z=row.target.z,route=row.target.route,point=row.target.point},assemblyDispatch=copyDispatch(r.byId[row.id].assemblyDispatch)}end
   end
   for _,a in ipairs(r.actors)do s.active.participants[#s.active.participants+1]={id=a.id,identity=a.identity,label=a.label,requestedStanceHeading=armChild and a.armHeading or not groundedChild and a.stanceHeading or nil,requestedContactHeading=armChild and a.armHeading or not groundedChild and a.pair and a.pair.heading or nil,predictedCounterStanceHeading=groundedChild and a.stanceHeading or nil,predictedCounterSourceHeading=groundedChild and a.pair and a.pair.heading or nil,actualCounterYaw=groundedChild and "UNKNOWN_NOT_QUERIED"or nil,motionStage=a.motionStage,motionRequests=a.motionRequests,lastMotion=a.lastMotion,lastEnd=a.lastEnd,roleEndProof=a.roleEndProof,neutralEndProof=a.neutralEndProof,neutralEntry=a.neutralEntry,neutralSeq=a.neutralSeq,neutralAlias=a.neutralAlias,neutralDeadline=a.neutralDeadline,neutralEndCount=a.neutralEndCount,neutralHistory=a.neutralHistory,observedPosition=a.observedPosition,neutralOrigin=a.neutralOrigin,neutralStationAnchor=a.neutralStationAnchor,neutralDisplacement=a.neutralDisplacement,neutralVertical=a.neutralVertical,neutralPositionDelta=a.neutralPositionDelta,expectedNeutralAnchor=a.expectedNeutralAnchor,requestedExpectedAnchor=a.requestedExpectedAnchor,calibrationGetupStart=a.calibrationGetupStart,movementTrace=r.movementTrace and r.movementTrace.Snapshot(a)or nil,role=a.pair and(a.pair.initiator==a.id and "initiator"or "receiver")or nil}end
  end
     if run and run.forwardGun then s.active.forwardGun=diagnosticCopy(run.forwardGun.evidence,0);s.active.motionProfile="forward-gun-fixed-walked-anchors" end
    if run and run.armCycle then s.active.armCycle=diagnosticCopy(run.armCycle,0);s.active.armCycle.state=run.session.state;s.active.armCycle.completedRounds=run.session.completedRounds;s.active.armCycle.completedCycles=run.session.completedCycles;s.active.actionStarts=s.active.armCycle.starts;s.active.motionProfile="arm-cycle-fixed-physical-frames"end
return s
 end
 if stationChild then
  function api.StationState()
   if run then return true,run.session.state,run.session.reason end
   return false,last and last.state,last and last.reason
  end
 else
   local normalStart,normalStop,normalUpdate,normalAdvance,normalSnapshot=api.Start,api.Stop,api.Update,api.AdvanceCompletedKickAction,api.Snapshot
   local group,stationLast
   local normalAudienceCue = api.AudienceCue
   api.AudienceCue = function()
if not group then return normalAudienceCue() end
if not safe() or #group.children ~= 2 then return nil end
local first, second = group.children[1], group.children[2]
local firstActive, secondActive = first.StationState(), second.StationState()
if not firstActive and not secondActive then return nil end
local remainingStation
if firstActive ~= secondActive then remainingStation = firstActive and 1 or 2 end
return {epoch=group.epoch, scene=group.scene or"grounded_counter", fighters=group.logical,
  remainingStation=remainingStation, rounds={first.CompletedAudienceRounds(), second.CompletedAudienceRounds()}}
   end
   local stationProfiles={
    punch_counter="walked-standing-punch",kick_cycle="walked-kick",
    gun_counter="forward-gun-fixed-walked-anchors",grounded_counter="counter-phase-local-no-overrides",arm_check_cycle="arm-cycle-fixed-physical-frames"
   }
   local function appendStationRows(output,rows,slot,physicalSlots)
    for _,row in ipairs(rows or {}) do
     if physicalSlots then
      local copy={}
      for key,value in next,row do copy[key]=value end
      copy.station=slot
      if row.slot then copy.localSlot=row.slot;copy.slot=slot end
      output[#output+1]=copy
     else output[#output+1]=row end
    end
   end
   local function combine(g,terminal)
    local physicalSlots=g.scene=="punch_counter" or g.scene=="kick_cycle"
    local result={version=M.version,motionProfile=stationProfiles[g.scene],stationClock="independent-pairs-v1",automatic=false,ready=api.ready,
     counterDiagnostic=g.scene=="grounded_counter",armCycleDiagnostic=g.scene=="arm_check_cycle"or nil,transformOverridesOmitted=g.scene=="grounded_counter",nativeContinuityVerified=false,actualYaw="UNKNOWN_NOT_QUERIED",
     privateBankSHA256=g.scene=="gun_counter" and forwardCounter.profile.bankSHA256 or g.scene=="arm_check_cycle"and armProfile.provenance.privateBankSHA256 or g.scene=="grounded_counter"and counterProfile.privateBankSha256 or nil,pairSessions={},participants={},continuousStarts={},actionStarts={},sceneEnds={},sceneReturns={},
     rehearsal=g.scene or"grounded_counter",state="ALIGNING",completedRounds=4,completedCycles=2,epoch=g.epoch}
    local allDone,allCleanup,anyPlaying,interrupted=true,true,false,false
    for slot,child in ipairs(g.children)do
     local snap=child.Snapshot();result.pairSessions[slot]=snap
     local x=snap.active or snap.last
     if x then
      result.completedRounds=math.min(result.completedRounds,x.completedRounds or 0)
      result.completedCycles=math.min(result.completedCycles,x.completedCycles or 0)
      if x.state=="PLAYING"then anyPlaying=true end
      if x.state=="INTERRUPTED"then interrupted=true;result.reason=x.reason end
      appendStationRows(result.participants,x.participants,slot,physicalSlots)
      local score=x.rehearsal
      local starts=x.actionStarts or type(score)=="table"and score.actionStarts or{}
      local ends=x.sceneEnds or type(score)=="table"and score.ends or{}
      local returns=x.sceneReturns or type(score)=="table"and score.returns or{}
      local continuous=x.continuousStarts or type(score)=="table" and score.continuousStarts
      appendStationRows(result.continuousStarts,continuous,slot,physicalSlots)
      appendStationRows(result.actionStarts,starts,slot,physicalSlots)
      appendStationRows(result.sceneEnds,ends,slot,physicalSlots)
      appendStationRows(result.sceneReturns,returns,slot,physicalSlots)
     end
     if snap.active then allDone=false;allCleanup=false
     elseif not snap.last or snap.last.cleanupComplete~=true then allCleanup=false end
    end
    result.state=interrupted and "INTERRUPTED"or allDone and "FINISHED"or anyPlaying and "PLAYING"or"ALIGNING"
    result.cleanupComplete=allDone and allCleanup and g.sharedDetached==true and not(g.stopErrors and #g.stopErrors>0)
    result.cleanupErrors=g.stopErrors
    if terminal then result.reason=terminal end
    return result
   end
   api.Start=function(roster,observations,limit,validation,manual,scene,origin)
    local scheduled=origin and origin.key==shiftStartKey
    local legacyReview=manual and (scene=="punch_counter" or scene=="kick_cycle")
     and type(NpcLife)=="table" and NpcLife._CqcArrivalReview
    if not stationProfiles[scene] or legacyReview then
     assert(not group,"paired class already active");stationLast=nil
     return normalStart(roster,observations,limit,validation,manual,scene,origin)
    end
    assert(not run and not group and limit==4 and validation~=true and (scheduled or (manual==true and not api.automatic)),"calibrated four-soldier class required")
         if scene=="gun_counter" then assert(manual==true and not scheduled,"gun rehearsal is manual")
     elseif scene=="arm_check_cycle"then assert(armProfile.registered,"arm aliases not registered")
     elseif scene=="grounded_counter" then
assert(counterProfile.basis=="section-local-rigid"and counterProfile.optionalTransformOverrides=="omitted","counter basis not qualified")
    for index,action in ipairs(counterProfile.actions)do
     assert(action.frames==({185,203,230,96})[index],"counter phase duration changed")
     for _,role in ipairs({"initiator","receiver"})do
      local item=action[role]
      assert(item.entry.x==0 and item.entry.y==0 and item.entry.z==0
       and item.entryRotation[1]==0 and item.entryRotation[2]==0 and item.entryRotation[3]==0 and item.entryRotation[4]==1
       and item.path:match("^/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddwalk_[a-z_]+%.gani$"),"counter raw origin/alias not admitted")
     end
    end
         end
    -- PrepareActivity yields a conversation to the requested class and preserves formal assemblies.
    local manualGathering=manual and world.group and world.group.kind=="GATHERING"
    assert(safe() and not world.assemblyReservation and (not world.group or manualGathering),"normal unreserved Command required")
    local cohort,reason
    if scheduled then cohort=origin.cohort
    else cohort,reason=selectCohort(roster,observations,4,true,false,manual==true) end
    assert(cohort,reason)
    table.sort(cohort,function(a,b)return a.identity<b.identity end)
    local byId={};for _,a in ipairs(roster)do byId[a.id]=a end
    api.serial=api.serial+1
    local g={key=stationChildKey,children={},cohort=cohort,saved={},logical={},ownedEpochs={},campaign=api.serial,
     epoch=({gun_counter="gun_",arm_check_cycle="arm_",grounded_counter="counter_",punch_counter="punch_",kick_cycle="kick_"})[scene]..math.floor(raw()*1000).."_"..api.serial,scene=scene};group=g;stationLast=nil
    g.subscriptions={};g.handles={};g.closed={};g.sharedDetached=false
    function g.Listen(slot,registry,subscriptions)
     assert(not g.listener and not g.handles[slot] and registry==InfMain.messageExecTable,"counter registry/handle changed")
     if g.registry then assert(g.registry==registry,"counter registry changed")else g.registry=registry end
     for _,subscription in ipairs(subscriptions)do g.subscriptions[#g.subscriptions+1]=subscription end
     local handle={}
     setmetatable(handle,{__index=function(_,key)
      if key=="handlerErrors"then return g.listener and g.listener.handlerErrors or 0 end
     end})
     function handle.Detach()
      if g.closed[slot]then return true end
      if g.listener then
       if InfMain.messageExecTable~=g.registry then return false,"message registry changed"end
       for _,entry in ipairs(g.listener.entries)do
        if entry.class[entry.message]~=entry.installed then return false,"message registry changed"end
       end
      end
      g.closed[slot]=true
      local allClosed=true
      for childSlot=1,#g.children do if not g.closed[childSlot]then allClosed=false end end
      if allClosed then
       if g.listener then
        local ok,conflicts=g.listener.Detach();g.sharedDetached=ok
        return ok,conflicts
       else g.sharedDetached=true end
      end
      return true
     end
     g.handles[slot]=handle;return handle
    end
    local ok,e=pcall(function()
     -- Validate all four native identities before either pair acquires a soldier.
     for _,a in ipairs(cohort)do
      local actor=assert(world.actors[a.id]);local info=assert(soldiers.GetNativeInfo()[a.id])
      assert(actor.name==a.identity and not actor.activityOwner and not info.activityOwner
       and GameObject.SendCommand(a.id,{id="GetStaffId"})==actor.nativeStaffId
       and GameObject.SendCommand(a.id,{id="GetStateFlag"})==0
       and GameObject.SendCommand(a.id,{id="GetLifeStatus"})==TppGameObject.NPC_LIFE_STATE_NORMAL
       and GameObject.SendCommand(a.id,{id="GetStatus"})~=TppGameObject.NPC_STATE_DISABLE,"class roster changed before preparation")
      g.logical[a.id]=actor
     end
     if manual then
      local orders=core.PrepareActivity(world,cohort,world.realNow)
      for _,order in ipairs(orders)do soldiers.ApplyLifeAction(order,world.realNow)end
     end
     g.prepared=true
     -- Capture every native duty/route before either pair acquires a lease.
     for _,a in ipairs(cohort)do
      local info=assert(soldiers.GetNativeInfo()[a.id])
      g.saved[a.id]={controlled=info.lifeControlled,target=info.target,detour=info.detourUntil,
       route=info.route,point=info.routePoint,identity=a.identity,equip=GameObject.SendCommand(a.id,{id="GetCurrentEquipId"})}
     end
     for slot=1,2 do
      local pair={cohort[2*slot-1],cohort[2*slot]}
      local opts={key=stationChildKey,station=slot,cohort=pair,prepared=g,campaign=g.campaign,scene=scene,Pending=function()api.kickHandoffPending=true end}
      local child=M.Create(core,world,layout,soldiers,proof,opts);g.children[slot]=child
      child.Start({assert(byId[pair[1].id]),assert(byId[pair[2].id])},observations,2,false,manual,scene,origin)
     end
     assert(#g.children==2 and #g.subscriptions>0,"class listener incomplete")
     g.listener=observer.Attach(assert(g.registry),g.subscriptions)
    end)
    if not ok then api.Stop("class start failed: "..tostring(e));error(e)end
    return true
   end
   local normalCancelForAction=api.CancelForAction
   api.CancelForAction=function(action)
    if not group then return normalCancelForAction(action) end
    local actor=group.logical[action.actor]
    local lease=group.ownedEpochs[action.actor]
    if actor and lease and world.actors[action.actor]==actor and actor.activityOwner==lease then
     api.Stop("priority routine: "..tostring(action.kind))
    end
   end
   local normalHoldForMuster=api.HoldForMuster
   api.HoldForMuster=function()
    if not group then return normalHoldForMuster() end
    local ready=true
    for _,child in ipairs(group.children) do
     if not child.HoldForMuster() then ready=false end
    end
    return ready
   end
   local normalYieldForMuster=api.YieldForMuster
   api.YieldForMuster=function(returnOrders)
    if not group then return normalYieldForMuster(returnOrders) end
    return api.HoldForMuster() and api.Stop("scheduled muster",returnOrders)
   end
   api.Stop=function(reason,returnOrders)
    if not group then return normalStop(reason,returnOrders)end
    local g=group;g.stopErrors={}
    for slot,child in ipairs(g.children)do
     local ok,e=pcall(child.Stop,reason,returnOrders)
     if not ok then g.stopErrors[#g.stopErrors+1]={slot=slot,error=tostring(e)}end
    end
    stationLast=combine(g,reason);stationLast.state="INTERRUPTED";group=nil;api.kickHandoffPending=false
    if shift then shift.Closed(stationLast) end
    return stationLast.cleanupComplete
   end
   -- A late end belongs to one station. Only interruptions and final release concern both.
   local function updateStations(g,fast,roster,observations)
    local allFinished=true
    for _,child in ipairs(g.children) do
     local active=child.StationState()
     if active then
      if fast then
       if child.kickHandoffPending then child.AdvanceCompletedKickAction() end
      else child.Update(roster,observations) end
     end
     local running,state,reason=child.StationState()
     if state=="INTERRUPTED" then api.Stop(reason);return end
     if running or state~="FINISHED" then allFinished=false end
    end
    if allFinished then
     stationLast=combine(g);group=nil;api.kickHandoffPending=false
     if shift then shift.Closed(stationLast) end
    end
   end
   api.Update=function(roster,observations)
    if not group then return normalUpdate(roster,observations) end
    updateStations(group,false,roster,observations)
   end
   api.AdvanceCompletedKickAction=function()
    if not group then return normalAdvance() end
    api.kickHandoffPending=false
    updateStations(group,true)
   end
   api.Snapshot=function()
    local snapshot=normalSnapshot()
    if group or stationLast then
     local scene=group and group.scene or stationLast.rehearsal
     snapshot.counterDiagnostic=scene=="grounded_counter"
     snapshot.armCycleDiagnostic=scene=="arm_check_cycle" or nil
     snapshot.transformOverridesOmitted=scene=="grounded_counter"
     snapshot.actualYaw="UNKNOWN_NOT_QUERIED";snapshot.nativeContinuityVerified=false
     snapshot.motionProfile=stationProfiles[scene];snapshot.stationClock="independent-pairs-v1"
     snapshot.active=group and combine(group)or nil;snapshot.last=stationLast
    end
    if shift then snapshot.shiftTraining=shift.Snapshot() end
    return snapshot
   end
   if shiftPolicy then
    shift=shiftPolicy.Create(api,world,sceneScheduleReady,{
     now=raw, safe=safe, busy=function() return run~=nil or group~=nil end,
     onShift=function()
      local clock=world.clock
      return type(clock)=="number" and clock>=6*3600 and clock<18*3600
     end,
     select=function(roster,observations)
      return selectCohort(roster,observations,4,false,false)
     end,
     start=function(roster,observations,scene,cohort)
      return api.Start(roster,observations,4,false,false,scene,{key=shiftStartKey,cohort=cohort})
     end
    })
    api.ArmShiftTrial=shift.Arm
    local stopClass=api.Stop
    api.Stop=function(reason,returnOrders)
     if reason=="manual cancellation" or reason=="game context left" or reason=="allocation"
       or type(reason)=="string" and reason:sub(1,15)=="manual routine:" then
      shift.Disarm(reason)
     end
     return stopClass(reason,returnOrders)
    end
   end
  end
  return api
end
return M
