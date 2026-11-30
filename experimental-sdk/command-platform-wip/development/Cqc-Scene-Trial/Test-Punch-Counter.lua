-- Two independent Command 1 stations, with native movement and messages supplied by the test.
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
local function near(a,b)return math.abs(a-b)<1e-7 end
local function yaw(a,b)return math.abs(math.atan2(math.sin(a-b),math.cos(a-b)))<1e-7 end
local function at(pos,p)return near(pos.x,p.x) and near(pos.z,p.z) end
local function slotFor(pos,round)
 for slot=1,2 do if at(pos,points[round][slot].origin) then return slot end end
 error("motion placed outside the original station")
end
local function listener(id)
 local channel=InfMain.messageExecTable[hash("GameObject")][hash("SpecialActionEnd")]
 return channel and channel.sender[id]
end
local root="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_"
local roles={punch="initiator",recoil="receiver",stagger="initiator",counter="receiver"}
local trace,accepted,opening,slots,preps,owed,previous={}, {}, {}, {}, {}, {}, {}
local changes,returns,disables,moves={},{},{},{}
local affectedSlot
local hadFault=false;local late;local afterStop
local originalSend=GameObject.SendCommand
GameObject.SendCommand=function(id,cmd)
 if cmd.id=="SpecialAction" and cmd.isDisable then disables[id]=(disables[id] or 0)+1 end
 if cmd.id=="SpecialAction" and cmd.path then
  local motion=cmd.path:sub(1,#root)==root and cmd.path:match("_dd_(%l+)%.gani$")
  local round=api.Snapshot().active.completedRounds+1
  if motion then
   assert(roles[motion] and cmd.startFrame==0 and cmd.interpFrame==0 and cmd.autoFinish==false
    and cmd.override and cmd.enableMessage and cmd.enableFinishInterrupted==false)
   assert(disables[id]==1,"released to native duty mid-exchange")
   local p={x=cmd.startPos:GetX(),z=cmd.startPos:GetZ()}
   local slot=slotFor(p,round);local site=points[round][slot];local role=roles[motion]
   if slots[id] then assert(slot==slots[id]) else slots[id]=slot end
   assert(yaw(cmd.startRot,site.yaw))
   local key=round.."/"..slot
   if motion=="punch" or motion=="recoil" then
    local prep=assert(preps[id]);assert(at(prep,site[role]) and yaw(prep.angle,site[role.."Yaw"]))
    assert(prep.blend==(round==1 and 0 or 8))
    if changes[id] then
     assert(changes[id].role~=role and at(changes[id],site[role]))
     returns[id]=(returns[id] or 0)+1
    end
    changes[id]={role=role,x=site[role].x,z=site[role].z}
    owed[id]={round=round,role=role,cmd=cmd.commandId,slot=slot}
   else
    assert(opening[key]==2,"reply started before both partners had completed the opening")
    assert(owed[id] and owed[id].round==round and owed[id].role==role and owed[id].slot==slot)
   end
   assert(not trace[cmd.commandId],"command reused")
   trace[cmd.commandId]={motion=motion,round=round,slot=slot,role=role,id=id}
  else
   assert(byCommand[cmd.commandId]:find(":align:",1,true))
   preps[id]={x=cmd.startPos:GetX(),z=cmd.startPos:GetZ(),angle=cmd.startRot,blend=cmd.interpFrame}
  end
 end
 local result=originalSend(id,cmd)
 local t=cmd.commandId and trace[cmd.commandId]
 if t and pending[#pending] and pending[#pending].command==cmd.commandId then
  local first=t.motion=="punch" or t.motion=="recoil"
  -- Simulated durations with staggered receipt times exercise the station-local barrier.
  pending[#pending].due=now+(first and 2.125 or 4.875)+(id%2)*.25
 end
 return result
end
local oldMove=soldiers.ApplyLifeAction
soldiers.ApplyLifeAction=function(action,...)
 if action.kind=="move" then moves[action.actor]=(moves[action.actor] or 0)+1 end
 return oldMove(action,...)
end

life.Command("cqc_punch_counter",now)
assert(api.Snapshot().active.rehearsal=="punch_counter")
for step=1,1700 do
 now=step/8
 for i=#pending,1,-1 do
  local msg=pending[i]
  if msg.due<=now then
   table.remove(pending,i)
   local cb=listener(msg.id)
   local snap=api.Snapshot().active
   if cb and snap then
    local t=trace[msg.command]
    if not t then cb(msg.id,0,msg.command)
    else
     local first=t.motion=="punch" or t.motion=="recoil"
     local key=t.round.."/"..t.slot
     local site=points[t.round][t.slot]
     local p=scenario=="common_origin" and site.origin or scenario=="role_entry" and site[t.role] or site[t.motion]
     local a=actors[msg.id];a.x,a.y,a.z=p.x,p.y,p.z
     local inject=t.round==2 and msg.id==4
     if inject and first then affectedSlot=t.slot end
     if inject and first and scenario=="departure_at_join" then a.x=a.x+3;hadFault=true end
     if inject and first and scenario=="change_staff" then a.staff=4004;hadFault=true end
     if inject and not first and scenario=="bad_reply_position" then a.z=a.z+3;hadFault=true end
     local oldOpen,oldFinal=#snap.openingEnds,#snap.sceneEnds
     cb(msg.id+10000,0,msg.command)
     cb(msg.id,0,msg.command+19)
     if previous[msg.id] then cb(msg.id,0,previous[msg.id]) end
     assert(#api.Snapshot().active.openingEnds==oldOpen and #api.Snapshot().active.sceneEnds==oldFinal)
     local suspend=inject and ((first and (scenario=="missing_open" or scenario=="late_open")) or
      (not first and (scenario=="missing_reply" or scenario=="late_reply")))
     if suspend then hadFault=true
      if scenario=="late_open" or scenario=="late_reply" then late=msg end
     else
      cb(msg.id,0,msg.command);cb(msg.id,0,msg.command)
      local result=api.Snapshot().active
      if a.staff==100+msg.id then
       assert(#result.openingEnds==oldOpen+(first and 1 or 0) and #result.sceneEnds==oldFinal+(first and 0 or 1))
       if first then opening[key]=(opening[key] or 0)+1 end
       accepted[msg.command]=true
      end
     end
     previous[msg.id]=msg.command
    end
   end
  end
 end
 local current=api.Snapshot().active
 if not current then break end
 if late and now>=current.phaseDeadline then
  local a,b=#current.openingEnds,#current.sceneEnds
  listener(late.id)(late.id,0,late.command);late=nil
  assert(a==#current.openingEnds and b==#current.sceneEnds)
 end
 if scenario=="cancel_between_strikes" and not hadFault and current.completedRounds==1 and #current.openingEnds>4 then
  hadFault=true;afterStop=#records;life.Command("cqc_stop",now);break
 end
 Core.Step(world,now,now,observations())
 api.Update(roster,observations())
 if not api.Snapshot().active then break end
end
local last=assert(api.Snapshot().last,"session never terminated")
local run=last.rehearsal
local ok=scenario=="animated_root" or scenario=="common_origin" or scenario=="role_entry"
if ok then
 assert(last.state=="FINISHED" and run.finished and last.completedRounds==4 and last.completedCycles==2,last.reason)
 assert(#run.openingEnds==16 and #run.ends==16 and #run.returns==12 and last.cleanupComplete)
 for _,e in ipairs(run.openingEnds) do
  assert(accepted[e.commandId] and e.staff==100+e.id and e.identity=="staff-"..e.id)
  assert(e.receivedAt>e.sentAt and e.replySentAt>=e.receivedAt and e.reportedPosition)
 end
 for _,e in ipairs(run.ends) do
  assert(accepted[e.commandId] and e.horizontalError<1e-7 and e.reportedPosition)
  assert(e.path==root..(e.role=="initiator" and "stagger" or "counter")..".gani")
 end
 for id=1,4 do assert(returns[id]==3 and moves[id]==1) end
else
 assert(hadFault and last.state=="INTERRUPTED" and last.completedRounds==1 and not run.finished,last.reason)
 if scenario=="missing_open" or scenario=="late_open" then
  assert(last.reason=="phase deadline" and #run.openingEnds==7 and #run.ends==6)
  for _,e in ipairs(run.ends) do assert(e.round~=2 or e.slot~=affectedSlot) end
 elseif scenario=="missing_reply" or scenario=="late_reply" then
  assert(last.reason=="phase deadline" and #run.openingEnds==8 and #run.ends==7)
 elseif scenario=="cancel_between_strikes" then
  assert(last.reason=="manual cancellation" and #records==afterStop)
 elseif scenario=="change_staff" then assert(not last.cleanupComplete)
 elseif scenario=="departure_at_join" then assert(last.reason:find("before counter",1,true))
 elseif scenario=="bad_reply_position" then assert(last.reason:find("station positions",1,true)) end
end
for id=1,4 do if actors[id].staff==100+id then
 assert(not actors[id].unarmed and not info[id].activityOwner and not world.actors[id].activityOwner)
end end
if terminal_sink then terminal_sink(last) end
return {state=last.state,rounds=last.completedRounds,cycles=last.completedCycles,openingEnds=#run.openingEnds,
 replyEnds=#run.ends,returns=#run.returns,cleanup=last.cleanupComplete,reason=last.reason}
