-- Exercise the production session with instrumented game-facing ports.
return function(module, continuous, case, station)
    local clock = 0
    local actorA, actorB = station * 100 + 1, station * 100 + 2
    local roster = {{id=actorA, identity="a"}, {id=actorB, identity="b"}}
    local current = {[actorA]="a", [actorB]="b"}
    local planner = {}
    function planner.Build()
        local lead = {initiator=actorA, receiver=actorB, initiatorIdentity="a", receiverIdentity="b"}
        local swapped = {initiator=actorB, receiver=actorA, initiatorIdentity="b", receiverIdentity="a"}
        return {mode="parallel", placements={{}, {}}, rounds={{lead}, {swapped}}}
    end
    local round = 0
    local releaseCount = 0
    local settled = 0
    local readyAt, starts, ends, commands = {}, {}, {}, {}
    local cleared = {}
    local port = {
        ContextSafe = function() return true end,
        Capture = function(id, identity) return {id=id, identity=identity} end,
        Acquire = function() return true end,
        Release = function() releaseCount=releaseCount+1; return true end,
        CommandId = function(_, serial, id) return serial*1000 + id end,
    }
    function port.Arrange()
        round = round + 1
        commands = {}
        if round == 2 and case == "walking" then
            settled = clock + .55
        else
            settled = clock
        end
        if round == 2 and case == "replacement" then current[actorA]="replacement" end
        readyAt[round] = settled
        return true
    end
    function port.Observe(id)
        return {identity=current[id], supported=true, available=true,
                aligned=id~=actorA or clock>=settled, recovered=true}
    end
    function port.Play(id, identity, role, partner, command)
        assert(current[id]==identity and id~=partner, "changed actor received a play request")
        assert(clock >= settled, "play before both marks settled")
        local aLeads = round%2==1
        assert((role=="initiator") == ((id==actorA) == aLeads), "role order changed")
        starts[round] = starts[round] or clock
        assert(starts[round]==clock and commands[id]==nil, "pair dispatch split or duplicated")
        commands[id]=command
        return true
    end
    local s=module.New(planner,roster,port,{
        drillId="arm-cycle",clockKind="monotonic-real-seconds",pairedPlaybackVerified=true,
        reversibleOwnershipVerified=true,rehearsalRounds=4,playSeconds=12,restSeconds=1,
        continuousRoleRounds=continuous,
    })
    assert(s.Start(0))
    for tick=0,4000 do
        clock = tick / 60
        if s.state=="PLAYING" and starts[round] then
            local elapsed=clock-starts[round]
            -- The second partner's real callback intentionally lands two ticks later.
            if elapsed >= 290/30 then
                if not cleared[commands[actorA]] then
                    assert(not s.OnEnd(actorA,commands[actorA]+8192), "accepted a stale command")
                    assert(s.OnEnd(actorA,commands[actorA]))
                    cleared[commands[actorA]]=true
                end
                if elapsed >= 290/30 + 2/60 and not cleared[commands[actorB]] then
                    if case~="missing" or round~=1 then
                        assert(s.OnEnd(actorB,commands[actorB]))
                        cleared[commands[actorB]]=true
                        ends[round] = clock
                    end
                end
            end
        end
        s.Tick(clock)
        if s.state=="FINISHED" or s.state=="INTERRUPTED" then break end
    end
    local result={state=s.state, reason=s.reason, fullRounds=s.completedRounds, cycles=s.completedCycles,
                  releases=releaseCount, joins={}, elapsed=clock, playRounds=#starts}
    for q=2,#starts do
        assert(ends[q-1] and starts[q]>=ends[q-1], "advanced before both original end callbacks")
        table.insert(result.joins,{gap=starts[q]-ends[q-1], afterSettle=starts[q]-readyAt[q]})
    end
    return result
end
