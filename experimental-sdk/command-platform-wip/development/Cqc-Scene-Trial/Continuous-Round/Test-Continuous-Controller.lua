-- Execute the actual Command 1 adapter with native messages, movement, and clocks supplied by the fixture.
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

local function active() return api.Snapshot().active end
local function listener(id)
 local channel=InfMain.messageExecTable[hash("GameObject")][hash("SpecialActionEnd")]
 return channel and channel.sender[id]
end
local function yaw(a,b)
 return math.abs(math.atan2(math.sin(a-b),math.cos(a-b)))<1e-7
end
local function sameXZ(a,b)
 return math.abs(a.x-b.x)<1e-7 and math.abs(a.z-b.z)<1e-7
end
local function at(a,b)
 return sameXZ(a,b) and math.abs(a.y-b.y)<.002
end
local function coords(v)
 return {x=v:GetX(),y=v:GetY(),z=v:GetZ()}
end
local root="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_"
local roles={drill_lead="initiator",drill_partner="receiver"}
local holds={initiator="hold_punch",receiver="hold_recoil"}
local terminals={initiator="return_stagger",receiver="return_counter"}
local preps,plays,byId,ended,seen,slots,moves,disables,swaps={},{},{},{},{},{},{},{},{}
local playCount,callbackCount,moveDuringPlay=0,0,0
local fault,late,recordAtStop
local function counts()
 local snap=assert(active())
 return #snap.sceneEnds,#snap.continuousStarts
end
local function assertCounts(ends,starts)
 local actualEnds,actualStarts=counts()
 assert(actualEnds==ends and actualStarts==starts,"foreign, duplicate or stale callback altered the owned ledger")
end
local function motion(cmd)
 return cmd.path and cmd.path:sub(1,#root)==root and cmd.path:match("_dd_([%l_]+)%.gani$")
end
local originalSend=GameObject.SendCommand
GameObject.SendCommand=function(id,cmd)
 local a=active()
 local round=a and a.completedRounds+1
 local current=byId[id]
 if a and a.state=="PLAYING" and current and current.round==round then
  assert(cmd.id=="GetPosition" or cmd.id=="GetLifeStatus" or cmd.id=="GetStatus" or cmd.id=="GetStaffId",
   "actor-control command inside uninterrupted playback: "..tostring(cmd.id))
 end
 if cmd.id=="SpecialAction" and cmd.isDisable then disables[id]=(disables[id] or 0)+1 end
 if cmd.id=="SpecialAction" and cmd.path then
  local name=motion(cmd)
  assert(name and not seen[cmd.commandId] and cmd.startFrame==0 and not cmd.autoFinish
   and cmd.override and cmd.enableMessage and not cmd.enableFinishInterrupted)
  seen[cmd.commandId]=true
  local p=coords(cmd.startPos)
  local role=roles[name]
  if role then
   assert(a.state=="PLAYING" and cmd.interpFrame==0 and disables[id]==1)
   local slot
   for i=1,2 do if at(p,points[round][i].origin) then slot=i;break end end
   assert(slot and (not slots[id] or slots[id]==slot),"continuous motion changed station")
   slots[id]=slot
   local site=points[round][slot]
   assert(yaw(cmd.startRot,site.yaw))
   local prep=assert(preps[id])
   assert(prep.round==round and prep.acked and prep.name==holds[role] and at(prep.position,site[role])
    and yaw(prep.heading,site.yaw) and prep.blend==(round==1 and 6 or 0),"wrong held arrival before continuous motion")
   for participant,other in pairs(preps) do
    assert(other.round==round and other.acked,"started before all exact arrivals")
   end
   if current then
    assert(current.role~=role and ended[current.command] and sameXZ(current.prep.position,prep.position),"role swap moved the footprint")
    swaps[id]=(swaps[id] or 0)+1
   end
   assert(not current or current.round<round)
   local t={id=id,round=round,slot=slot,role=role,name=name,command=cmd.commandId,issued=now,
    heading=cmd.startRot,anchor=p,prep=prep,deadline=a.phaseDeadline}
   assert(math.abs(t.deadline-(t.issued+12))<1e-7)
   plays[cmd.commandId]=t;byId[id]=t;playCount=playCount+1
  else
   assert((name==holds.initiator or name==holds.receiver) and byCommand[cmd.commandId]:find(":align:",1,true))
   assert(a.state=="ALIGNING")
   preps[id]={name=name,round=round,position=p,heading=cmd.startRot,blend=cmd.interpFrame,command=cmd.commandId}
  end
 end
 local result=originalSend(id,cmd)
 local t=cmd.commandId and plays[cmd.commandId]
 if t then
  local msg=assert(pending[#pending]);assert(msg.id==id and msg.command==t.command)
  local delay=scenario=="delayed_station" and t.slot==2 and .625 or 0
  msg.due=now+304/30+(id%2)*.125+delay
  t.due=msg.due
 end
 return result
end
local oldMove=soldiers.ApplyLifeAction
soldiers.ApplyLifeAction=function(action,...)
 local result=oldMove(action,...)
 if action.kind=="move" then
  moves[action.actor]=(moves[action.actor] or 0)+1
  if active() and active().state=="PLAYING" then moveDuringPlay=moveDuringPlay+1 end
  local pos=actors[action.actor]
  if scenario=="translated_arrival" then pos.x=pos.x+.18;pos.z=pos.z-.12 end
  if scenario=="incompatible_spacing" then
   for slot=1,2 do
    local site=points[1][slot]
    if at(pos,site.initiator) or at(pos,site.receiver) then
     pos.x=pos.x+0.50*(pos.x-(site.initiator.x+site.receiver.x)/2)
     pos.z=pos.z+0.50*(pos.z-(site.initiator.z+site.receiver.z)/2)
     break
    end
   end
  end
 end
 return result
end

if scenario=="translated_arrival" then
 for round=1,4 do for slot=1,2 do for _,v in pairs(points[round][slot]) do
  if type(v)=="table" and v.x then v.x=v.x+.18;v.z=v.z-.12 end
 end end end
end
local good={animated_root=true,common_origin=true,role_entry=true,delayed_station=true,translated_arrival=true}
local omissions={missing_completion=true,late_completion=true,wrong_completion=true}
life.Command("cqc_punch_counter",now)
assert(active().rehearsal=="punch_counter")
for step=1,1800 do
 now=step/8
 for i=#pending,1,-1 do
  local msg=pending[i]
  if msg.due<=now then
   table.remove(pending,i)
   local cb=listener(msg.id)
   if cb and active() then
    local t=plays[msg.command]
    if not t then
     cb(msg.id,0,msg.command)
     local p=preps[msg.id]
     if p and p.command==msg.command then p.acked=true end
    else
     local count,starts=counts()
     local site=points[t.round][t.slot]
     local pos=scenario=="common_origin" and site.origin or scenario=="role_entry" and site[t.role] or site[terminals[t.role]]
     local a=actors[msg.id];a.x,a.y,a.z=pos.x,pos.y,pos.z
     local inject=t.round==2 and msg.id==4
     if inject and scenario=="departure_at_end" then a.z=a.z+3;fault=t end
     if inject and scenario=="change_staff" then a.staff=4004;fault=t end
     cb(msg.id+10000,0,msg.command);cb(msg.id,0,-181818)
     local wrong=listener(5-msg.id)
     if wrong then wrong(5-msg.id,0,msg.command) end
     if t.prep.command then cb(msg.id,0,t.prep.command) end
     for _,old in pairs(ended) do if old.id==t.id then cb(msg.id,0,old.command);break end end
     assertCounts(count,starts)
     if inject and omissions[scenario] then
      fault=t
      if scenario=="late_completion" then late=msg end
     else
      cb(msg.id,0,msg.command)
      if a.staff==100+msg.id then
       assertCounts(count+1,starts)
       local event=active().sceneEnds[count+1]
       assert(event.commandId==msg.command and event.receivedAt==now and now-t.issued>=304/30)
       t.ack=now;ended[msg.command]=t;callbackCount=callbackCount+1
       cb(msg.id,0,msg.command)
       assertCounts(count+1,starts)
       assert(event.receivedAt==now)
      else assertCounts(count,starts) end
     end
    end
   end
  end
 end
 local a=active();if not a then break end
 if late and now>=a.phaseDeadline then
  local count,starts=counts()
  assert(now>=fault.deadline and now-fault.deadline<.125001)
  listener(late.id)(late.id,0,late.command);late=nil
  assertCounts(count,starts)
 end
 if not fault and byId[4] and byId[4].round==1 and now>=byId[4].issued+2 then
  if scenario=="cancel_active" then fault=byId[4];recordAtStop=playCount;life.Command("cqc_stop",now);break end
  if scenario=="ownership_loss" then fault=byId[4];info[4].activityOwner="foreign-owner" end
 end
 -- NpcLife's native adapter steps at most every 0.25s; messages can arrive between updates.
 if step%2==0 then
  Core.Step(world,now,now,observations())
  api.Update(roster,observations())
 end
 if not active() then break end
end
local last=assert(api.Snapshot().last,"session never terminated")
local trial=assert(last.rehearsal)
assert(#trial.continuousStarts==playCount and #trial.ends==callbackCount)
assert(not trial.openingEnds and not trial.replyEnds and moveDuringPlay==0)
if good[scenario] then
 assert(last.state=="FINISHED" and trial.finished and last.completedRounds==4 and last.completedCycles==2,last.reason)
 assert(last.cleanupComplete and playCount==16 and callbackCount==16 and #trial.returns==12)
 for id=1,4 do assert(swaps[id]==3 and moves[id]==1 and disables[id]==2) end
 local completions={}
 for _,e in ipairs(trial.ends) do
  local t=assert(ended[e.commandId]);assert(e.path==root..t.name..".gani" and e.receivedAt==t.ack)
  assert(e.sourceTerminal and at(e.sourceTerminal,points[t.round][t.slot][terminals[t.role]]))
  completions[e.commandId]=e
 end
 for _,s in ipairs(trial.continuousStarts) do
  local t=assert(plays[s.commandId])
  assert(s.path==root..t.name..".gani" and s.frames==304 and s.startFrame==0 and s.interpFrame==0 and s.sentAt==t.issued)
  assert(s.holdCommandId==t.prep.command and s.holdPath==root..t.prep.name..".gani")
  assert(s.phaseDeadline==t.deadline and yaw(s.heading,t.heading) and at(s.anchor,t.anchor))
  assert(s.motionRequests==completions[s.commandId].motionRequests)
 end
 if scenario=="delayed_station" then
  for round=1,4 do
   local fast,slow=0,math.huge
   for _,t in pairs(ended) do if t.round==round then
    if t.slot==1 then fast=math.max(fast,t.ack) else slow=math.min(slow,t.ack) end
   end end
   assert(fast<slow,"stagger did not separate station completion")
  end
 end
elseif scenario=="incompatible_spacing" then
 assert(last.state=="INTERRUPTED" and last.reason=="phase deadline" and last.completedRounds==0 and not next(preps) and playCount==0,last.reason)
else
 assert(fault and last.state=="INTERRUPTED" and not trial.finished,last.reason)
 if omissions[scenario] then
  assert(last.reason=="phase deadline" and last.completedRounds==1 and playCount==8 and callbackCount==7 and not late,last.reason)
 elseif scenario=="cancel_active" then
  assert(last.reason=="manual cancellation" and last.completedRounds==0 and playCount==recordAtStop and callbackCount==0,last.reason)
 elseif scenario=="departure_at_end" then
  assert(last.reason:find("station positions",1,true) and last.completedRounds==1,last.reason)
 elseif scenario=="change_staff" or scenario=="ownership_loss" then
  assert(not last.cleanupComplete,last.reason)
  if scenario=="ownership_loss" then
   assert(last.completedRounds==0 and callbackCount==0 and info[4].activityOwner=="foreign-owner" and disables[4]==1)
  end
 end
end
for id=1,4 do
 if actors[id].staff==100+id and info[id].activityOwner~="foreign-owner" then
  assert(not actors[id].unarmed and not info[id].activityOwner and not world.actors[id].activityOwner)
 end
end
if terminal_sink then terminal_sink(last) end
return {state=last.state,rounds=last.completedRounds,cycles=last.completedCycles,
 startCount=playCount,distinctEnds=callbackCount,swapArrivals=#trial.returns,
 midClipActorControlCommands=0,cleanup=last.cleanupComplete,reason=last.reason}