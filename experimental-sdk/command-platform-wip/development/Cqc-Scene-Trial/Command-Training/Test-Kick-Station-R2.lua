
local originalOpen=io.open
io.open=function()return nil end
local life=assert(loadstring(read_adapter(),"@NpcLife.lua"))()
io.open=originalOpen
local function bind(key,value)
 for i=1,64 do
  local name=debug.getupvalue(life.Command,i)
  if name==key then debug.setupvalue(life.Command,i,value);return end
  if not name then break end
 end
 error("missing adapter dependency "..key)
end
bind("initialize",function()return true end)
bind("world",world)
bind("registryApi",{Collect=function()return roster,observations()end})
bind("cqcTraining",api)
local function active()return api.Snapshot().active end
local function handler(id)
 local registry=InfMain.messageExecTable[hash("GameObject")][hash("SpecialActionEnd")]
 return registry and registry.sender[id]
end
local function samePoint(a,b)
 return math.abs(a.x-b.x)<.00001 and math.abs(a.y-b.y)<.00001 and math.abs(a.z-b.z)<.00001
end
local sections={strike=1,watch=2,rise=3,["return"]=4}
local frames={318,256,145,247}
local played,ended,previous,holds,moveCount,disabled,seen={}, {}, {}, {}, {}, {}, {}
local playCount,endCount,holdCount,maxWait=0,0,0,0
local failure,late
local orig=GameObject.SendCommand
GameObject.SendCommand=function(id,cmd)
 assert(cmd.id~="SetPosition" and cmd.id~="Warp" and cmd.id~="SetRotation","direct placement")
 if cmd.id~="SpecialAction" then return orig(id,cmd) end
 if cmd.isDisable then disabled[id]=(disabled[id] or 0)+1;return orig(id,cmd) end
 local a=assert(active())
 local round=a.completedRounds+1
 local role,label=cmd.path:match("nlab_p51_010040_dd_([a-z]+)_([a-z]+)%.gani$")
 assert(role=="kick" or role=="fall",cmd.path)
 assert(not seen[cmd.commandId] and cmd.startFrame==0 and not cmd.autoFinish and cmd.override and cmd.enableMessage
  and not cmd.enableFinishInterrupted and not cmd.enableGravity and not cmd.enableCollision)
 seen[cmd.commandId]=true
 local slot
 for _,s in ipairs(a.stations)do if id==s.first or id==s.second then slot=s.slot;break end end
 local site=proof_points[round][assert(slot)]
 local target={x=cmd.startPos:GetX(),y=cmd.startPos:GetY(),z=cmd.startPos:GetZ()}
 assert(samePoint(target,site[role].mark),"action attempted to rebase the soldier")
 assert(math.abs(math.atan2(math.sin(cmd.startRot-site.yaw),math.cos(cmd.startRot-site.yaw)))<.000001)
 if label=="hold" then
  assert(a.state=="ALIGNING" and cmd.interpFrame==(round==1 and 6 or 0))
  if round>1 then
   local e=assert(previous[id]);assert(ended[e.command] and e.round==round-1 and e.section==4 and role~=e.role)
   assert(samePoint(e.terminal,target),"role swap does not finish on the next walking mark")
  end
  holds[id]={round=round,cmd=cmd.commandId,role=role};holdCount=holdCount+1
 else
  local index=assert(sections[label])
  assert(a.state=="PLAYING" and a.actionIndex==index and cmd.interpFrame==0)
  if index==1 then
   local hold=assert(holds[id]);assert(hold.acked and hold.round==round and hold.role==role)
  else
   local p=assert(previous[id])
   assert(ended[p.command] and p.round==round and p.section==index-1 and p.role==role)
   assert(samePoint(p.terminal,site[role].sections[index].start))
   maxWait=math.max(maxWait,now-ended[p.command])
   assert(now-ended[p.command]<=.42,"long hold between completed normal actions")
  end
  local row={id=id,command=cmd.commandId,round=round,slot=slot,role=role,section=index,
   issued=now,terminal=site[role].sections[index]["end"],deadline=a.phaseDeadline}
  assert(math.abs(a.phaseDeadline-now-12)<.000001,"changed per-action deadline")
  played[cmd.commandId]=row;previous[id]=row;playCount=playCount+1
 end
 local result=orig(id,cmd)
 local msg=pending[#pending]
 msg.due=now+(sections[label] and frames[sections[label]]/30 or .2)
 if scenario=="staggered_callbacks" then msg.due=msg.due+.025*(id-1) end
 return result
end
local move=soldiers.ApplyLifeAction
soldiers.ApplyLifeAction=function(action,...)
 local result=move(action,...)
 if action.kind=="move" then
  assert(playCount==0 and not moveCount[action.actor],"route reassignment inside drill")
  moveCount[action.actor]=1
  local a=actors[action.actor]
  if scenario=="translated_arrival" then a.x=a.x+.12;a.z=a.z-.07 end
  if scenario=="narrow_arrival" then
   for slot=1,2 do
    local s=proof_points[1][slot]
    if samePoint(a,s.kick.mark) or samePoint(a,s.fall.mark) then
     local mx=(s.kick.mark.x+s.fall.mark.x)/2;local mz=(s.kick.mark.z+s.fall.mark.z)/2
     a.x=mx+(a.x-mx)*.47;a.z=mz+(a.z-mz)*.47;break
    end
   end
  end
 end
 return result
end
local nominal={animated_root=true,role_mark=true,section_entry=true,translated_arrival=true,staggered_callbacks=true}
life.Command("cqc_kick_cycle",now)
assert(active() and active().rehearsal=="kick_cycle")
for step=1,4800 do
 now=step/20
 for i=#pending,1,-1 do
  local msg=pending[i]
  if msg.due<=now then
   table.remove(pending,i)
   local cb=handler(msg.id)
   if cb and active() then
    local t=played[msg.command]
    if not t then
     cb(msg.id,0,msg.command)
     if holds[msg.id] and holds[msg.id].cmd==msg.command then holds[msg.id].acked=true end
    else
     local sit=proof_points[t.round][t.slot][t.role]
     local pos=scenario=="role_mark" and sit.mark or scenario=="section_entry" and sit.sections[t.section].start or t.terminal
     local a=actors[msg.id];a.x,a.y,a.z=pos.x,pos.y,pos.z
     local inject=t.round==1 and t.section==2 and msg.id==4
     local before=#active().sceneEnds
     cb(msg.id,0,holds[msg.id].cmd);cb(msg.id,0,-123456)
     local other=(msg.id%4)+1;handler(other)(other,0,msg.command)
     for k,_ in pairs(ended) do cb(msg.id,0,k);break end
     assert(#active().sceneEnds==before)
     if inject and (scenario=="missing_end" or scenario=="late_end" or scenario=="wrong_end") then
      failure=t
      if scenario=="late_end" then late=msg end
     else
      if inject and scenario=="departure" then a.x=a.x+3;failure=t end
      cb(msg.id,0,msg.command)
      assert(#active().sceneEnds==before+1)
      cb(msg.id,0,msg.command);assert(#active().sceneEnds==before+1)
      ended[msg.command]=now;endCount=endCount+1
     end
    end
   end
  end
 end
 local snap=active();if not snap then break end
 if late and now>=failure.deadline then
  local count=#snap.sceneEnds;handler(late.id)(late.id,0,late.command)
  assert(#active().sceneEnds==count);late=nil
 end
 local last=previous[4]
 if not failure and last and last.section==2 and now>=last.issued+.5 then
  if scenario=="cancel" then failure=last;life.Command("cqc_stop",now);break end
  if scenario=="foreign_owner" then failure=last;info[4].activityOwner="foreign-owner" end
  if scenario=="urgent_need" then failure=last;world.config.deferUnboundNeeds=false;world.actors[4].needs.fatigue=100 end
 end
 if step%5==0 then
  Core.Step(world,now,now,observations());api.Update(roster,observations())
 end
 if not active()then break end
end
local last=assert(api.Snapshot().last,"session did not terminate")
local trial=assert(last.rehearsal)
assert(#trial.actionStarts==playCount and #trial.ends==endCount)
if nominal[scenario]then
 assert(last.state=="FINISHED" and last.cleanupComplete and last.completedRounds==4 and last.completedCycles==2,last.reason)
 assert(holdCount==16 and playCount==64 and endCount==64)
 for id=1,4 do assert(moveCount[id]==1 and disabled[id]==2) end
 for _,e in ipairs(trial.ends)do
  local t=assert(played[e.commandId]);assert(e.receivedAt==ended[e.commandId] and e.actionIndex==t.section)
  assert(e.positionBasis and samePoint(e.sourceTerminal,t.terminal))
 end
else
 assert(last.state=="INTERRUPTED" and last.completedRounds==0 and last.completedCycles==0,last.reason)
 if scenario=="narrow_arrival" then assert(playCount==0 and holdCount==0)
 else assert(failure and playCount<=8,"failed action continued into next motion") end
 if scenario=="foreign_owner" then assert(info[4].activityOwner=="foreign-owner" and disabled[4]==1) end
end
for id=1,4 do
 if info[id].activityOwner~="foreign-owner"then assert(not actors[id].unarmed and not info[id].activityOwner and not world.actors[id].activityOwner)end
end
return {state=last.state,rounds=last.completedRounds,cycles=last.completedCycles,actionStarts=playCount,
 actionEnds=endCount,readyHolds=holdCount,maximumHandoffSeconds=maxWait,cleanup=last.cleanupComplete,reason=last.reason}
