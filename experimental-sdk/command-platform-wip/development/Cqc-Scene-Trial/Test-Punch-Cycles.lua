-- Exercise the module's ordinary command dispatcher with four different staff identities.
local read=io.open
io.open=function()return nil end
local life=assert(loadstring(read_adapter(),"@NpcLife.lua"))()
io.open=read
local function bind(name,value)
 for i=1,64 do
  local key=debug.getupvalue(life.Command,i)
  if key==name then debug.setupvalue(life.Command,i,value);return end
  if not key then break end
 end
 error("missing normal command dependency "..name)
end
bind("initialize",function()return true end)
bind("world",world)
bind("registryApi",{Collect=function()return roster,observations()end})
bind("cqcTraining",api)
assert(not pcall(api.Start,roster,observations(),6,false,true,"punch"))
assert(not pcall(api.Start,roster,observations(),4,false,false,"punch"))
assert(not pcall(api.Start,roster,observations(),4,false,true,"unknown"))

local success=scenario=="animated_root" or scenario=="common_origin" or scenario=="role_entry"
local prefix="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_"
local function near(a,b)return math.abs(a-b)<1e-7 end
local function angle(a,b)return math.abs(math.atan2(math.sin(a-b),math.cos(a-b)))<1e-7 end
local function listener(id)
 local g=InfMain.messageExecTable[hash("GameObject")]
 local ch=g and g[hash("SpecialActionEnd")]
 return ch and ch.sender[id]
end
local function rowFor(id,command)
 for k=#records,1,-1 do
  local row=records[k]
  if row.id==id and hash(row.name)==command then return row end
 end
 error("missing requested motion")
end
local originalSend=GameObject.SendCommand
local moves,disables,prior,lastPrep,contacts,roles,seen={},{},{},{},{},{},{}
GameObject.SendCommand=function(id,c)
 if c.id=="SpecialAction" and c.isDisable then
  disables[id]=(disables[id] or 0)+1
 elseif c.id=="SpecialAction" and c.path then
  assert(c.autoFinish==false and c.enableMessage and c.override and not c.enableFinishInterrupted)
  if c.path:sub(1,#prefix)==prefix then
   assert(disables[id]==1,"actor released to route AI between roles")
  end
 end
 return originalSend(id,c)
end
local move=soldiers.ApplyLifeAction
soldiers.ApplyLifeAction=function(action,...)
 if action.kind=="move" then moves[action.actor]=(moves[action.actor] or 0)+1 end
 return move(action,...)
end
life.Command("cqc_punch",now)
assert(api.Snapshot().active.rehearsal=="punch")

local fault,late,staleChecks=false,nil,0
for step=1,1500 do
 now=step/8
 for i=#pending,1,-1 do
  local msg=pending[i]
  if msg.due<=now then
   table.remove(pending,i)
   local cb=listener(msg.id)
   local a=actors[msg.id]
   local row=rowFor(msg.id,msg.command)
   local snap=api.Snapshot().active
   if cb and snap and row.path:sub(1,#prefix)==prefix then
    local round=snap.completedRounds+1
    local slot=near(points[round][1].origin.x,row.x) and 1 or 2
    local site=points[round][slot]
    local role=row.path==prefix.."punch.gani" and "initiator" or "receiver"
    assert(row.path==prefix..(role=="initiator" and "punch" or "recoil")..".gani")
    assert(near(site.origin.x,row.x) and near(site.origin.z,row.z) and angle(site.yaw,row.angle))
    local prep=assert(lastPrep[msg.id]);local entry=site[role]
    assert(near(prep.x,entry.x) and near(prep.z,entry.z) and angle(prep.angle,site[role.."Yaw"]))
    assert(row.blend==0 and prep.blend==(round==1 and 0 or 8))
    if roles[msg.id] then
     assert(roles[msg.id].slot==slot and roles[msg.id].role~=role,"station or rotation changed")
     assert(near(roles[msg.id].x,entry.x) and near(roles[msg.id].z,entry.z),"actor crossed station")
    end
    roles[msg.id]={role=role,slot=slot,x=entry.x,z=entry.z}
    assert(not seen[msg.command]);seen[msg.command]=true
    contacts[round]=contacts[round] or {};contacts[round][msg.id]=role
    local terminal=role=="initiator" and site.punchEnd or site.recoilEnd
    local reported=scenario=="common_origin" and site.origin or scenario=="role_entry" and entry or terminal
    a.x,a.y,a.z=reported.x,reported.y,reported.z
    if round==2 and msg.id==4 and scenario=="drift" then a.x=a.x+3;fault=true end
    if round==2 and msg.id==4 and scenario=="staff_change" then a.staff=4004;fault=true end
    local before=#snap.sceneEnds
    cb(msg.id+1000,0,msg.command);cb(msg.id,0,msg.command+1)
    if prior[msg.id] then cb(msg.id,0,prior[msg.id]);staleChecks=staleChecks+1 end
    assert(#api.Snapshot().active.sceneEnds==before,"foreign or old callback was credited")
    if round==2 and msg.id==4 and (scenario=="missing" or scenario=="late" or scenario=="older_end") then
     fault=true
     if scenario=="late" then late=msg end
    else
     cb(msg.id,0,msg.command);cb(msg.id,0,msg.command)
     if scenario~="staff_change" then assert(#api.Snapshot().active.sceneEnds==before+1) end
    end
    prior[msg.id]=msg.command
   elseif cb and snap then
    assert(row.name:find(":align:",1,true),"unexpected recovery, throw or neutral sequence")
    lastPrep[msg.id]=row;cb(msg.id,0,msg.command)
   end
  end
 end
 local active=api.Snapshot().active
 if active and late and now>=active.phaseDeadline then
  local before=#active.sceneEnds
  listener(late.id)(late.id,0,late.command);late=nil
  assert(#api.Snapshot().active.sceneEnds==before)
 end
 if active and not fault and active.completedRounds==1 and active.state=="RESTING" then
  if scenario=="cancel_swap" then life.Command("cqc_stop",now);fault=true;break end
  if scenario=="leave_after_end" then actors[4].x=actors[4].x+2;fault=true end
 end
 Core.Step(world,now,now,observations())
 if active and not fault and active.completedRounds==1 and scenario=="urgent" then
  world.config.deferUnboundNeeds=false;world.actors[4].needs.thirst=99;fault=true
 end
 api.Update(roster,observations())
 if not api.Snapshot().active then break end
end
local last=assert(api.Snapshot().last,"punch cycle rehearsal is still active")
local trial=assert(last.rehearsal)
assert(trial.technique=="punch" and not last.contactThrows)
if success then
 assert(last.state=="FINISHED" and trial.finished and last.completedRounds==4 and last.completedCycles==2,last.reason)
 assert(#trial.ends==16 and #trial.returns==12 and staleChecks==12)
 local count={}
 for _,e in ipairs(trial.ends)do
  local role=assert(contacts[e.round][e.id])
  assert(role==e.role and e.staff==100+e.id and e.identity=="staff-"..e.id and e.epoch and e.receivedAt>e.sentAt)
  local desired=scenario=="animated_root" and "source_terminal" or scenario
  -- An initiator's role entry is also the common origin.
  assert(e.positionBasis==desired or (role=="initiator" and scenario=="common_origin" and e.positionBasis=="role_entry"))
  assert(e.horizontalError<1e-7 and e.reportedPosition and e.sourceTerminal)
  count[e.slot..":"..e.round]=(count[e.slot..":"..e.round] or 0)+1
 end
 for slot=1,2 do for round=1,4 do assert(count[slot..":"..round]==2) end end
 for _,r in ipairs(trial.returns)do
  assert(r.round>=2 and r.arrivedAt and near(r.arrived.x,r.requested.x) and near(r.arrived.z,r.requested.z))
 end
else
 assert(fault and last.state=="INTERRUPTED" and not trial.finished and last.completedRounds==1,last.reason)
 if scenario=="missing" or scenario=="late" or scenario=="older_end" then
  assert(last.reason=="phase deadline" and #trial.ends==7)
 elseif scenario=="cancel_swap" then assert(last.reason=="manual cancellation")
 elseif scenario=="drift" then assert(last.reason:find("station positions",1,true))
 elseif scenario=="leave_after_end" then assert(last.reason:find("station",1,true))
 elseif scenario=="staff_change" then assert(not last.cleanupComplete)
 elseif scenario=="urgent" then assert(last.reason:find("urgent",1,true)) end
end
for id=1,4 do
 assert(moves[id]==1,"a role swap dispatched an ordinary patrol move")
 if actors[id].staff==100+id then
  assert(not actors[id].unarmed and not info[id].activityOwner and not world.actors[id].activityOwner)
 end
end
if terminal_sink then terminal_sink(last) end
return {state=last.state,reason=last.reason,rounds=last.completedRounds,cycles=last.completedCycles,
 roleEnds=#trial.ends,returns=#trial.returns,cleanup=last.cleanupComplete,rejectedOldCommands=staleChecks}
