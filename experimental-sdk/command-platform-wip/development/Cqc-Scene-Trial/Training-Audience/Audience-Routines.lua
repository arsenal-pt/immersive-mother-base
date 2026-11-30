-- Ordinary staff watch a drill from named walking routes on the same deck.
-- The seats are independent of fighter leases and of the assembly reservation.
local function leaveAudience(w, audience, slot, staff, reason)
 local member = audience.seats[slot]
 local actor = w.actors[member.id]
 audience.seats[slot] = nil
 if not actor or actor.name ~= member.name or actor.nativeStaffId ~= member.staff
    or actor.watchEpoch ~= audience.epoch or actor.state ~= "WATCHING" then
  audience.yielded = audience.yielded + 1
  return
 end
 if not actor.available or not staff or staff[actor.id] ~= member.name then
  -- A replacement, injured soldier or foreign provider must never receive our return route.
  transition(w, actor, "ROAMING", reason)
  actor.phase = actor.available and "walking" or "unavailable"
  actor.cooldownUntil = w.absolute + 300
  audience.yielded = audience.yielded + 1
  return
 end
 local service = Life.DueService(w, actor)
 if service and queue(w, actor, service, "need: " .. service) then
  audience.yielded = audience.yielded + 1
  return
 end
 if not member.patrolSeconds or not assignDuty(w, actor, "patrol", member.patrolSeconds, reason) then
  roam(w, actor, reason)
 end
 audience.returned = audience.returned + 1
end

local function availableToWatch(w, actor, mark, cue, staff, audience)
 if staff[actor.id] ~= actor.name or audience.seen[actor.name] or cue.fighters[actor.id]
    or actor.role ~= "soldier" or actor.cluster ~= 1 or actor.platform ~= 0 or not actor.pilotEligible
    or not actor.nativeStaffId or actor.nativeStaffId <= 0 or not actor.available or actor.activityOwner
    or not supports(actor, "group") or Life.DueService(w, actor) then return end
 if actor.state ~= "ROAMING" and not (actor.state == "DUTY" and actor.duty == "patrol") then return end
 local o = actor.observation
 if not o or o.real ~= true or o.available ~= true or o.alive == false
    or not finite(o.x) or not finite(o.y) or not finite(o.z) or math.abs(o.y - mark.y) > 1 then return end
 local rangeSquared = (o.x - mark.x)^2 + (o.z - mark.z)^2
 if rangeSquared <= 24^2 then return rangeSquared end
end

local function inviteAudience(w, audience, cue, staff, places)
 for slot, place in ipairs(places) do
  if not audience.seats[slot] then
   local mark = place.directions[place.home]
   local nearest, distance
   for _, id in ipairs(w.order) do
    local actor = w.actors[id]
    local d = availableToWatch(w, actor, mark, cue, staff, audience)
    if d and (not nearest or d < distance or d == distance and actor.name < nearest.name) then
     nearest, distance = actor, d
    end
   end
   if nearest then
    local member = {id=nearest.id, name=nearest.name, staff=nearest.nativeStaffId, focus=place.home,
      invitedAt=w.realNow, rounds={cue.rounds[1], cue.rounds[2]}}
    if nearest.duty == "patrol" then
     member.patrolSeconds = math.max(5, math.min(3600, (nearest.dutyUntilReal or w.realNow + 120) - w.realNow))
    end
    transition(w, nearest, "WATCHING", "watching CQC training")
    nearest.watchEpoch = cue.epoch
    audience.seats[slot] = member
    audience.seen[nearest.name] = true
    audience.invited = audience.invited + 1
    move(w, nearest, mark)
   end
  end
 end
end

local function audienceSummary(audience, places)
 if not audience then return nil end
 local members = {}
 for slot = 1, #places do
  local member = audience.seats[slot]
  if member then
   members[#members+1] = {id=member.id, name=member.name, staff=member.staff, slot=slot,
     station=member.focus, arrived=member.arrived == true, turns=member.turns or 0}
  end
 end
 return {epoch=audience.epoch, scene=audience.scene, invited=audience.invited,
   arrived=audience.arrived, turns=audience.turns, returned=audience.returned,
   yielded=audience.yielded, members=members}
end

local function updateAudience(w, cue, staff)
 local places = w.config.trainingAudience
 if not places then return end
 local audience = w.trainingAudience
 if not w.autonomousSocial or w.group or w.assemblyReservation then cue = nil end
 if audience and (not cue or cue.epoch ~= audience.epoch) then
  for slot = 1, #places do
   if audience.seats[slot] then leaveAudience(w, audience, slot, staff, "training audience dispersed") end
  end
  w.lastTrainingAudience = audienceSummary(audience, places)
  w.trainingAudience = nil
  audience = nil
 end
 if not cue or not staff then return end
 if not audience then
  if w.pendingMuster then return end
  audience = {epoch=cue.epoch, scene=cue.scene, seats={}, seen={}, invited=0, arrived=0, turns=0,
    returned=0, yielded=0, nextInvite=w.realNow}
  w.trainingAudience = audience
 end
 for slot, place in ipairs(places) do
  local member = audience.seats[slot]
  if member then
   local actor = w.actors[member.id]
   if not actor or actor.name ~= member.name or actor.nativeStaffId ~= member.staff
      or actor.watchEpoch ~= cue.epoch or actor.state ~= "WATCHING" or staff[member.id] ~= member.name
      or not actor.available or actor.cluster ~= 1 or actor.platform ~= 0 or not actor.pilotEligible
      or Life.DueService(w, actor) then
    leaveAudience(w, audience, slot, staff, "spectator returned to a higher-priority duty")
   elseif not atTarget(actor, actor.observation) then
    -- Walking spectators never hold up either pair. Withdraw if the route cannot be reached.
    member.awaySince = member.awaySince or w.realNow
    if w.realNow - member.awaySince >= 45 then
     leaveAudience(w, audience, slot, staff, "spectator could not reach the viewing mark")
    else
     member.rounds[1], member.rounds[2] = cue.rounds[1], cue.rounds[2]
    end
   else
    member.awaySince = nil
    if not member.arrived then
     member.arrived = true
     audience.arrived = audience.arrived + 1
     log(w, actor.id, "CQC_SPECTATOR_ARRIVED", "station " .. member.focus)
    elseif not w.pendingMuster then
     -- A matched round at the other station prompts a native standing turn at this same XYZ.
     local other = 3 - member.focus
     if cue.rounds[other] > member.rounds[other] then
      member.focus = other
      member.turns = (member.turns or 0) + 1
      audience.turns = audience.turns + 1
      move(w, actor, place.directions[other])
      log(w, actor.id, "CQC_SPECTATOR_TURN", "station " .. other .. " completed round " .. cue.rounds[other])
     end
    end
    member.rounds[1], member.rounds[2] = cue.rounds[1], cue.rounds[2]
   end
  end
 end
 if not w.pendingMuster and w.realNow >= audience.nextInvite then
  inviteAudience(w, audience, cue, staff, places)
  audience.nextInvite = w.realNow + 2
 end
end

