-- Native Lua 5.1 Command 1 adapter, with the game's messages and movement mocked.
local fileOpen=io.open
io.open=function() return nil end
local life=assert(loadstring(read_adapter(),"@NpcLife.lua"))()
io.open=fileOpen
local function bind(name,value)
 for i=1,64 do
  local key=debug.getupvalue(life.Command,i)
  if key==name then debug.setupvalue(life.Command,i,value);return end
  if not key then break end
 end
 error("missing command dependency "..name)
end
bind("initialize",function()return true end)
bind("world",world)
bind("registryApi",{Collect=function()return roster,observations()end})
bind("cqcTraining",api)

local function near(a,b) return math.abs(a-b)<1e-7 end
local function yaw(a,b) return math.abs(math.atan2(math.sin(a-b),math.cos(a-b)))<1e-7 end
local function sameFootprint(a,b) return near(a.x,b.x) and near(a.z,b.z) end
local function at(a,b) return sameFootprint(a,b) and math.abs(a.y-b.y)<.002 end
local function active() return api.Snapshot().active end
local function listener(id)
 local channel=InfMain.messageExecTable[hash("GameObject")][hash("SpecialActionEnd")]
 return channel and channel.sender[id]
end
local function position(cmd)
 return {x=cmd.startPos:GetX(),y=cmd.startPos:GetY(),z=cmd.startPos:GetZ()}
end
local root="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_"
local motions={
 punch={1,"initiator"},recoil={1,"receiver"},
 stagger={2,"initiator"},counter={2,"receiver"},
 return_stagger={3,"initiator"},return_counter={3,"receiver"},
}
local duration={61/30,147/30,96/30}
local stageNames={"punch_open","punch_reply","punch_return"}
local trace,received,stationGrid,actorSlots,preps,changes,swaps,disables,moves,previous={},{},{},{},{},{},{},{},{},{}
local fault,late,afterStop
local duplicateAfter={}
local timingUpdates={}
local fullDelay=scenario=="full_duration_delayed" or scenario=="full_duration_stress"
local function eventBucket(snapshot,stage)
 return stage==1 and snapshot.openingEnds or stage==2 and snapshot.replyEnds or snapshot.sceneEnds
end
local function pair(round,slot)
 local key=round.."/"..slot
 if not stationGrid[key] then stationGrid[key]={{sent={},ack={}},{sent={},ack={}},{sent={},ack={}}} end
 return stationGrid[key]
end
local function seenCount(snapshot)
 return #snapshot.openingEnds,#snapshot.replyEnds,#snapshot.sceneEnds
end
local function noChange(snapshot,a,b,c)
 assert(#snapshot.openingEnds==a and #snapshot.replyEnds==b and #snapshot.sceneEnds==c,
  string.format("expected acknowledgement counts %d/%d/%d; observed %d/%d/%d",
   a,b,c,#snapshot.openingEnds,#snapshot.replyEnds,#snapshot.sceneEnds))
end
local originalSend=GameObject.SendCommand
GameObject.SendCommand=function(id,cmd)
 if cmd.id=="SpecialAction" and cmd.isDisable then disables[id]=(disables[id] or 0)+1 end
 if cmd.id=="SpecialAction" and cmd.path then
  local motion=cmd.path:sub(1,#root)==root and cmd.path:match("_dd_([%l_]+)%.gani$")
  local round=active().completedRounds+1
  local p=position(cmd)
  if motion and motions[motion] then
   local roleInfo=assert(motions[motion],"unknown scene motion "..motion)
   local stage,role=roleInfo[1],roleInfo[2]
   assert(cmd.startFrame==0 and cmd.interpFrame==0 and cmd.autoFinish==false
    and cmd.override and cmd.enableMessage and cmd.enableFinishInterrupted==false)
   assert(disables[id]==1,"released to native duty mid-exchange")
   local slot
   for candidate=1,2 do
    if at(p,points[round][candidate].origin) then slot=candidate;break end
   end
   assert(slot,"motion placed outside the original common station anchor")
   if actorSlots[id] then assert(slot==actorSlots[id]) else actorSlots[id]=slot end
   local site=points[round][slot]
   assert(yaw(cmd.startRot,site.yaw),"motion changed common heading")
   local stages=pair(round,slot)
   assert(not stages[stage].sent[role],"same role sent twice")
   if stage==1 then
    local prep=assert(preps[id],"missing preparation")
    assert(at(prep,site[role]) and yaw(prep.angle,site.yaw),"wrong held role anchor or heading")
    assert(prep.motion==(role=="initiator" and "hold_punch" or "hold_recoil"),"wrong held role")
    assert(prep.blend==(round==1 and 6 or 0),"unexpected preparation blend")
    if changes[id] then
     local old=changes[id]
     assert(old.role~=role and sameFootprint(old,prep),
      string.format("round %d actor %d role %s -> %s station moved by (%.9g, %.9g, %.9g)",
       round,id,old.role,role,prep.x-old.x,prep.y-old.y,prep.z-old.z))
     swaps[id]=(swaps[id] or 0)+1
    end
    changes[id]={role=role,x=prep.x,y=prep.y,z=prep.z}
   else
    local prior=stages[stage-1]
    assert(prior.ack.initiator and prior.ack.receiver,"next beat sent before both own prior completions")
    assert(prior.sent[role].id==id,"role ownership changed")
   end
   assert(not trace[cmd.commandId],"command ID reused")
   local t={stage=stage,motion=motion,round=round,slot=slot,role=role,id=id,sentAt=now}
   trace[cmd.commandId]=t
   stages[stage].sent[role]=t
  else
   assert(byCommand[cmd.commandId]:find(":align:",1,true))
   assert(motion=="hold_punch" or motion=="hold_recoil","generic idle entered the counter rehearsal")
   assert(cmd.startFrame==0 and cmd.autoFinish==false and cmd.override and cmd.enableMessage)
   p.motion,p.angle,p.blend=motion,cmd.startRot,cmd.interpFrame
   preps[id]=p
  end
 end
 local result=originalSend(id,cmd)
 local t=cmd.commandId and trace[cmd.commandId]
 if t and pending[#pending] and pending[#pending].command==cmd.commandId then
  -- Keep full-duration message delivery except for the separate dependency-only case.
  local shortened=scenario=="delayed_station"
  local slowDelay=shortened and .5 or scenario=="full_duration_stress" and 2 or fullDelay and .25 or 0
  local delay=t.slot==2 and t.stage<3 and slowDelay or 0
  pending[#pending].due=now+duration[t.stage]*(shortened and .75 or 1)+(id%2)*.125+delay
  t.due=pending[#pending].due
  t.deadline=active().phaseDeadline
 end
 return result
end
local oldMove=soldiers.ApplyLifeAction
soldiers.ApplyLifeAction=function(action,...)
 if action.kind=="move" then moves[action.actor]=(moves[action.actor] or 0)+1 end
 local result=oldMove(action,...)
 if action.kind=="move" then
  local a=actors[action.actor]
  if scenario=="translated_arrival" then a.x=a.x+.18;a.z=a.z-.12 end
  if scenario=="incompatible_spacing" then
   for i=1,2 do
    local site=points[1][i]
    if at(a,site.initiator) or at(a,site.receiver) then
     a.x=a.x+.50*(a.x-(site.initiator.x+site.receiver.x)/2)
     a.z=a.z+.50*(a.z-(site.initiator.z+site.receiver.z)/2)
     break
    end
   end
  end
 end
 return result
end

local omissions={missing_open=1,late_open=1,missing_reply=2,late_reply=2,missing_return=3,late_return=3}
local good={translated_arrival=true,animated_root=true,common_origin=true,role_entry=true,delayed_station=true}
if scenario=="translated_arrival" then
 for round=1,4 do for slot=1,2 do for _,v in pairs(points[round][slot]) do
  if type(v)=="table" and v.x then v.x=v.x+.18;v.z=v.z-.12 end
 end end end
end
life.Command("cqc_punch_counter",now)
assert(active().rehearsal=="punch_counter")
for step=1,1700 do
 now=step/8
 for i=#duplicateAfter,1,-1 do
  local replay=duplicateAfter[i]
  if now>=replay.due then
   table.remove(duplicateAfter,i)
   local current,cb=active(),listener(replay.id)
   if current and cb then
    local a,b,c=seenCount(current)
    cb(replay.id,0,replay.command)
    noChange(active(),a,b,c)
    assert(replay.event.receivedAt==replay.originalTime,"late duplicate rewrote an accepted timestamp")
   end
  end
 end
 for i=#pending,1,-1 do
  local msg=pending[i]
  if msg.due<=now then
   table.remove(pending,i)
   local cb=listener(msg.id)
   local snap=active()
   if cb and snap then
    local t=trace[msg.command]
    if t then t.deliveredAt=now end
    if not t then cb(msg.id,0,msg.command)
    else
     local site=points[t.round][t.slot]
     local p=scenario=="common_origin" and site.origin
      or scenario=="role_entry" and site[t.role] or site[t.motion]
     local a=actors[msg.id]
     a.x,a.y,a.z=p.x,p.y,p.z
     local inject=t.round==2 and msg.id==4
     if inject and ((scenario=="departure_at_join" or scenario=="change_staff") and t.stage==1
      or scenario=="departure_at_return" and t.stage==2
      or scenario=="bad_return_position" and t.stage==3) then
      fault=t
      if scenario=="change_staff" then a.staff=4004 else a.x=a.x+3 end
     end
     local a0,b0,c0=seenCount(snap)
     cb(msg.id+10000,0,msg.command)
     cb(msg.id,0,-191919)
     -- The clean case must not supply an unrelated callback timestamp before a real reply.
     if scenario~="animated_root" and previous[msg.id] then cb(msg.id,0,previous[msg.id]) end
     noChange(active(),a0,b0,c0)
     if inject and omissions[scenario]==t.stage then
      fault=t
      if scenario:sub(1,5)=="late_" then late=msg end
     else
      cb(msg.id,0,msg.command)
      local result=active()
      if a.staff==100+msg.id and result then
       noChange(result,a0+(t.stage==1 and 1 or 0),b0+(t.stage==2 and 1 or 0),c0+(t.stage==3 and 1 or 0))
       local bucket=eventBucket(result,t.stage)
       local event=bucket[#bucket]
       assert(event.commandId==msg.command and event.receivedAt==now,
        string.format("stage %d command %d recorded %.6f instead of actual delivery %.6f",
         t.stage,msg.command,event.receivedAt,now))
       local a1,b1,c1=seenCount(result)
       cb(msg.id,0,msg.command)
       noChange(active(),a1,b1,c1)
       assert(event.receivedAt==now,"duplicate rewrote accepted receipt")
       if scenario=="role_entry" then
        duplicateAfter[#duplicateAfter+1]={due=now+.125,id=msg.id,command=msg.command,event=event,originalTime=now}
       end
       t.ackAt=now
       pair(t.round,t.slot)[t.stage].ack[t.role]=now
       received[msg.command]=t
      end
     end
     previous[msg.id]=msg.command
    end
   end
  end
 end
 local current=active()
 if not current then break end
 if late and now>=current.phaseDeadline then
  local a,b,c=seenCount(current)
  assert(now-current.phaseDeadline<.12500001,
   "late completion not attempted at the first sampled deadline")
  local cb=listener(late.id)
  assert(cb,"missing late completion listener")
  cb(late.id,0,late.command)
  if active() then noChange(active(),a,b,c) end
  late=nil
 end
 if not fault and current.completedRounds==1 then
  local returnBeat=pair(2,actorSlots[4] or 2)[3]
  if returnBeat.sent.initiator and returnBeat.sent.receiver then
   if scenario=="cancel_during_return" then
    fault=returnBeat.sent.initiator;afterStop=#records
    life.Command("cqc_stop",now)
    break
   elseif scenario=="ownership_during_return" then
    fault=returnBeat.sent.initiator
    info[fault.id].activityOwner="foreign-owner"
   end
  end
 end
 if fullDelay and current.state=="PLAYING" and current.completedRounds==0 then timingUpdates[#timingUpdates+1]=now end
 Core.Step(world,now,now,observations())
 api.Update(roster,observations())
 if not active() then break end
end

local last=assert(api.Snapshot().last,"session never terminated")
local run=assert(last.rehearsal)
if good[scenario] or fullDelay and last.state=="FINISHED" then
 assert(last.state=="FINISHED" and run.finished and last.completedRounds==4 and last.completedCycles==2,
  string.format("%s at t=%.3f round=%d opening/reply/return %d/%d/%d",
   tostring(last.reason),now,last.completedRounds,#run.openingEnds,#run.replyEnds,#run.ends))
 assert(#run.openingEnds==16 and #run.replyEnds==16 and #run.ends==16 and #run.returns==12 and last.cleanupComplete)
 local groups={run.openingEnds,run.replyEnds,run.ends}
 for stage,events in ipairs(groups) do
  for _,e in ipairs(events) do
   local t=assert(received[e.commandId])
   assert(t.stage==stage and e.id==t.id and e.staff==100+e.id and e.identity=="staff-"..e.id)
   assert(e.path==root..t.motion..".gani" and e.round==t.round and e.slot==t.slot and e.role==t.role)
   assert(e.receivedAt>e.sentAt and e.reportedPosition,"missing report or acknowledgement timestamp")
   assert(e.receivedAt==pair(e.round,e.slot)[stage].ack[t.role],"reused a different message receipt timestamp")
   local stages=pair(e.round,e.slot)
   if stage==1 then
    assert(e.replySentAt>=e.receivedAt and e.replySentAt==stages[2].sent[t.role].sentAt)
   elseif stage==2 then
    assert(e.returnSentAt>=e.receivedAt and e.returnSentAt==stages[3].sent[t.role].sentAt)
   else
    local expected=points[e.round][e.slot][t.motion]
    assert(e.horizontalError<1e-7 and e.sourceTerminal and at(e.sourceTerminal,expected),
     "final terminal differs from source-root basis")
   end
  end
 end
 for id=1,4 do assert(swaps[id]==3 and moves[id]==1) end
 if scenario=="delayed_station" then
  for round=1,4 do
   local fast,slow=pair(round,1),pair(round,2)
   for stage=1,2 do
    local early=fast[stage+1].sent.initiator.sentAt
    local slowBoth=math.max(slow[stage].ack.initiator,slow[stage].ack.receiver)
    assert(early<slowBoth,"fast station waited for the delayed station")
   end
  end
 end
elseif scenario=="incompatible_spacing" then
 assert(last.state=="INTERRUPTED" and last.completedRounds==0 and last.reason=="phase deadline",last.reason)
 assert(not next(preps) and not next(trace),"stationary soldiers were snapped across a wrong approach gap")
 assert(last.cleanupComplete)
elseif fullDelay then
 assert(last.state=="INTERRUPTED" and last.reason=="phase deadline" and last.completedRounds==0,last.reason)
 assert(#run.openingEnds==4 and #run.replyEnds==4 and #run.ends==2,"unexpected full-duration timeout counts")
 local fast,slow=pair(1,1)[3],pair(1,2)[3]
 assert(fast.ack.initiator and fast.ack.receiver and not next(slow.ack),"unexpected station affected by timeout")
else
 assert(fault and last.state=="INTERRUPTED" and last.completedRounds==1 and not run.finished,last.reason)
 if omissions[scenario] then
  local beat=omissions[scenario]
  local ends={#run.openingEnds,#run.replyEnds,#run.ends}
  assert(last.reason=="phase deadline",last.reason)
  for stage=1,3 do
   assert(ends[stage]==(stage<beat and 8 or stage==beat and 7 or 6),
    "unexpected accepted count for omitted "..stageNames[beat].." at stage "..stage..": "..ends[stage])
  end
  if scenario:sub(1,5)=="late_" then assert(not late,"late completion was never delivered") end
  if beat<3 then assert(not next(pair(2,fault.slot)[beat+1].sent),"omitted beat allowed next beat") end
 elseif scenario=="cancel_during_return" then
  assert(last.reason=="manual cancellation" and #records==afterStop,last.reason)
  assert(#run.ends==4,"cancelled return accepted completion in the cancelled round")
 elseif scenario=="change_staff" or scenario=="ownership_during_return" then
  assert(not last.cleanupComplete,"changed ownership unexpectedly classified as complete cleanup")
 elseif scenario=="departure_at_join" or scenario=="departure_at_return" then
  local nextBeat=fault.stage+1
  assert(not next(pair(2,fault.slot)[nextBeat].sent),last.reason)
 elseif scenario=="bad_return_position" then
  assert(last.reason:find("station positions",1,true),last.reason)
 end
end
for id=1,4 do
 if actors[id].staff==100+id and info[id].activityOwner~="foreign-owner" then
  assert(not actors[id].unarmed and not info[id].activityOwner and not world.actors[id].activityOwner,
   "cleanup did not restore actor "..id)
 end
end
if scenario=="ownership_during_return" then assert(info[fault.id].activityOwner=="foreign-owner") end
if terminal_sink then terminal_sink(last) end
local traceText,playingUpdates
if fullDelay then
 local rows={}
 for command,t in pairs(trace) do
  if t.round==1 then
   local function stamp(x) return x and string.format("%.3f",x) or "-" end
   rows[#rows+1]=string.format("slot=%d stage=%d role=%s actor=%d command=%d issued=%.3f due=%.6f delivered=%s ack=%s deadline=%.3f",
    t.slot,t.stage,t.role,t.id,command,t.sentAt,t.due,stamp(t.deliveredAt),stamp(t.ackAt),t.deadline)
  end
 end
 table.sort(rows)
 traceText=table.concat(rows,"\n")
 playingUpdates=table.concat(timingUpdates,",")
end
return {trace=traceText,updateCallsWhilePlaying=playingUpdates, terminalTime=fullDelay and now or nil,state=last.state,rounds=last.completedRounds,cycles=last.completedCycles,openingEnds=#run.openingEnds,
 replyEnds=#run.replyEnds,returnEnds=#run.ends,preparationReturns=#run.returns,cleanup=last.cleanupComplete,reason=last.reason}