-- Actual ordinary NpcLife.Command + NativeCqcTraining/Core/Session/observer; simulated engine and route completion.
local oldOpen=io.open;io.open=function()return nil end
local life=assert(loadstring(read_adapter(),"@NpcLife.lua"))();io.open=oldOpen
local profile=assert(loadstring(read_module("ArmCycleProfile.lua")))()
local function bind(key,value)
 for i=1,64 do local n=debug.getupvalue(life.Command,i);if n==key then debug.setupvalue(life.Command,i,value);return end;if not n then break end end
 error("missing normal command dependency "..key)
end
bind("initialize",function()return true end);bind("world",world)
bind("registryApi",{Collect=function()return roster,observations()end});bind("cqcTraining",api)
local function copy(x)if type(x)~="table"then return x end;local y={};for k,v in pairs(x)do y[k]=copy(v)end;return y end
local function p(x)return{x=x.x,y=x.y,z=x.z}end
local function near(a,b,t)return math.abs(a.y-b.y)<=t and(a.x-b.x)^2+(a.z-b.z)^2<=t*t end
local function active()return api.Snapshot().active end
local function current(id)
 for slot,row in ipairs(assert(active()).pairSessions)do if row.active then
  for _,a in ipairs(row.active.participants)do if a.id==id then return row.active,slot end end
 end end;error("active arm child absent "..id)
end
local function handler(id)local t=InfMain.messageExecTable[hash("GameObject")];t=t and t[hash("SpecialActionEnd")];return t and t.sender[id]end
local paths={}
for round,roles in ipairs(profile.rounds)do for side,b in pairs(roles)do
 paths[b.path]={round=round,side=side,frames=b.frames,body=b}
 paths[b.holdPath]={round=round,side=side,frames=b.holdFrames,hold=true,body=b}
end end
local original=GameObject.SendCommand;local move=soldiers.ApplyLifeAction
local played,arrival,moves,fullEnds,priorFull,priorHold,foreignWrites={},{},{},{},{},{},{}
local starts,ends,holds,moveCount,maxGap,maxDisplacement=0,0,0,0,0,0
local maxWalkedPartnerWait=0
local firstStart,finished,foreign,mutation,initial={},{},nil,nil,nil
local function expected(id)local slot=id<=2 and 1 or 2;local side=id%2==1 and 1 or 2;return profile.stations[slot].marks[side],slot,side==1 and"a"or"b"end
GameObject.SendCommand=function(id,cmd)
 assert(cmd.id~="Warp"and cmd.id~="SetPosition"and cmd.id~="SetRotation"and cmd.id~="GetRotationY","unexpected transform operation")
 if actors[id]and actors[id].disabled and cmd.id=="GetStatus"then return TppGameObject.NPC_STATE_DISABLE end
 if foreign and id==foreign and cmd.id:sub(1,3)~="Get"then foreignWrites[#foreignWrites+1]=cmd.id end
 if cmd.id~="SpecialAction"or cmd.isDisable then return original(id,cmd)end
 local spec=assert(paths[cmd.path],"unregistered path "..tostring(cmd.path));local child,slot=current(id)
 local m,_,side=expected(id);local round=child.completedRounds+1
 assert(spec.side==side and spec.round==((round-1)%2)+1,"wrong physical side/round alias")
 assert(cmd.startFrame==0 and cmd.enableMessage and cmd.override and not cmd.autoFinish and not cmd.enableGravity and not cmd.enableCollision)
 assert(cmd.startRot==m.heading,"physical heading changed")
 local before=p(actors[id]);local target={x=cmd.startPos:GetX(),y=cmd.startPos:GetY(),z=cmd.startPos:GetZ()}
 maxDisplacement=math.max(maxDisplacement,math.sqrt((before.x-target.x)^2+(before.y-target.y)^2+(before.z-target.z)^2))
 assert(near(before,target,.00000001),"animation moved actor to an old/ideal mark")
 assert(not played[cmd.commandId],"reused command ID")
 local row={id=id,slot=slot,side=side,round=round,command=cmd.commandId,path=cmd.path,issued=now,deadline=child.phaseDeadline,hold=spec.hold,start=before,heading=cmd.startRot}
 if spec.hold then
  assert(child.state=="ALIGNING"and cmd.interpFrame==6,"hold outside real setup")
  if round>1 then assert(mutation=="moved"or mutation=="blocked","frozen pose inserted into undisturbed swap")end
  holds=holds+1;priorHold[id]=row
 else
  assert(child.state=="PLAYING"and cmd.interpFrame==0,"wrong full action state/blend")
  assert(math.abs(child.phaseDeadline-now-12)<.000001,"action deadline changed")
  if round==1 or(priorHold[id]and priorHold[id].round==round)then
   assert(priorHold[id]and priorHold[id].round==round and priorHold[id].acked,"full action before actual setup ACK")
  else
   local old=assert(priorFull[id]);assert(old.round==round-1 and fullEnds[old.command],"own previous end missing")
   local other=id%2==1 and id+1 or id-1;local otherOld=assert(priorFull[other])
   -- The partner may already have received the next request, so find the preceding accepted round directly.
   local lastOther;for _,v in pairs(played)do if v.id==other and not v.hold and v.round==round-1 then lastOther=v end end
   local latest=math.max(assert(fullEnds[old.command]),assert(fullEnds[assert(lastOther).command]))
   if scenario=="moved_actor"and round==2 then maxWalkedPartnerWait=math.max(maxWalkedPartnerWait,now-latest)
   else maxGap=math.max(maxGap,now-latest);assert(now-latest<=.050001,"clean swap waited for unrelated station/poll")end
  end
  starts=starts+1;priorFull[id]=row;firstStart[slot]=firstStart[slot]or now
 end
 played[cmd.commandId]=row;local r=original(id,cmd);local event=pending[#pending];event.due=now+spec.frames/30
 if scenario=="independent_pair_delay"and slot==2 and not spec.hold then event.due=event.due+1.5 end
 return r
end
soldiers.ApplyLifeAction=function(action,...)
 local before=p(actors[action.actor]);local result=move(action,...)
 if action.kind=="move"then
  local id=action.actor;local m,slot,side=expected(id)
  assert(action.target.route==m.name and action.target.routePoint==0 and action.target.standingNode==1,"wrong real approach route/point")
  assert(near(action.target,{x=m.xyz[1],y=m.xyz[2],z=m.xyz[3]},.000001),"route target does not match standing node")
  moves[#moves+1]={id=id,slot=slot,side=side,time=now,from=before,route=m.name,routePoint=0}
  moveCount=moveCount+1
  local delay=scenario=="delayed_arrivals"and({.1,1.5,3,3.5})[id]or .15
  local blocked=scenario=="blocked_recovery"and mutation=="blocked"and id==2
  arrival[id]={start=now,finish=now+delay,from=before,target={x=m.xyz[1],y=m.xyz[2],z=m.xyz[3]},blocked=blocked}
  actors[id].x,actors[id].y,actors[id].z=before.x,before.y,before.z
 end
 return result
end
local started,err=pcall(life.Command,"cqc_arm_check_cycle",now);assert(started,err)
initial={snapshot=copy(api.Snapshot()),participants={}}
for id=1,4 do local m,slot,side=expected(id);initial.participants[id]={id=id,staff=actors[id].staff,identity=roster[id].name,station=slot,side=side,role=roster[id].role,native=roster[id].native,model="UNKNOWN_NOT_OBSERVED",initialPosition=p(actors[id]),route=m.name,requestedHeading=m.heading}end
for step=1,4400 do
 now=step/20
 for id,a in pairs(arrival)do if not a.blocked then
  local f=math.min(1,(now-a.start)/(a.finish-a.start));local x=actors[id]
  x.x=a.from.x+(a.target.x-a.from.x)*f;x.y=a.from.y+(a.target.y-a.from.y)*f;x.z=a.from.z+(a.target.z-a.from.z)*f
  if f==1 then arrival[id]=nil end
 end end
 for i=#pending,1,-1 do local msg=pending[i]
  if msg.due<=now then table.remove(pending,i);local cb=handler(msg.id);local row=played[msg.command]
   if cb and row and active()then
    local count=#current(msg.id).sceneEnds
    cb(msg.id,0,-987654);local other=msg.id%2==1 and msg.id+1 or msg.id-1;handler(other)(other,0,msg.command)
    assert(#current(msg.id).sceneEnds==count,"wrong/other actor callback accepted")
    if priorHold[msg.id]and not row.hold then cb(msg.id,0,priorHold[msg.id].command);assert(#current(msg.id).sceneEnds==count,"stale hold accepted")end
    local fault=row.id==2 and((scenario=="missing_setup"and row.hold)or(scenario=="missing_full"and not row.hold and row.round==2))
    local late=row.id==2 and scenario=="late_full"and not row.hold and row.round==2
    if fault then mutation="missing"
    elseif late and not row.late then row.late=true;msg.due=row.deadline+.05;pending[#pending+1]=msg;mutation="late"
    else
     cb(msg.id,0,msg.command)
     if row.hold then row.acked=true
     elseif not late then
      assert(#current(msg.id).sceneEnds==count+1,"real end was not accepted")
      ends=ends+1;fullEnds[msg.command]=now
      cb(msg.id,0,msg.command);assert(#current(msg.id).sceneEnds==count+1,"duplicate end accepted")
      if msg.id==2 and row.round==1 and(scenario=="moved_actor"or scenario=="blocked_recovery")then
       actors[2].x=actors[2].x+.12;mutation=scenario=="moved_actor"and"moved"or"blocked"
      end
     end
    end
   end
  end
 end
 if not active()then break end
 if not mutation and priorFull[4]and now>=priorFull[4].issued+.5 then
  if scenario=="cancel"then mutation="cancel";life.Command("cqc_stop",now);break
  elseif scenario=="foreign_native"then info[4].activityOwner="foreign";foreign=4;mutation="foreign"
  elseif scenario=="foreign_logical"then world.actors[4].activityOwner="foreign";foreign=4;mutation="foreign"
  elseif scenario=="life_uncontrolled"then info[4].lifeControlled=false;foreign=4;mutation="uncontrolled"
  elseif scenario=="stopped_actor"then actors[4].disabled=true;mutation="stopped"
  elseif scenario=="replaced_actor"then actors[4].staff=999;foreign=4;mutation="replaced"
  elseif scenario=="departure"then actors[4].x=actors[4].x+3;mutation="departure"end
 end
 if api.kickHandoffPending then api.AdvanceCompletedKickAction()end
 if step%5==0 and active()then Core.Step(world,now,now,observations());api.Update(roster,observations())end
 if not active()then break end
end
local last=assert(api.Snapshot().last,"arm cycle did not terminate");fixture_terminal={initial=initial,last=last,starts=starts,ends=ends,holds=holds,moves=moves}
local nominal=scenario=="normal"or scenario=="delayed_arrivals"or scenario=="independent_pair_delay"or scenario=="moved_actor"
if nominal then
 assert(last.state=="FINISHED"and last.completedRounds==4 and last.completedCycles==2 and last.cleanupComplete,last.reason)
 assert(starts==16 and ends==16,"expected both stations/four rounds/both roles")
 assert(holds==(scenario=="moved_actor"and 5 or 4),"extra/missing real setup holds")
 assert(moveCount==(scenario=="moved_actor"and 5 or 4),"extra/missing walked approaches")
 assert(maxDisplacement<.00000001,"pose placement displaced actor")
else
 assert(last.state=="INTERRUPTED",last.reason)
 if foreign then assert(#foreignWrites==0,"foreign/replaced actor received cleanup writes");assert(not last.cleanupComplete,"foreign cleanup falsely complete")end
end
local pairMetrics={}
for slot,v in ipairs(last.pairSessions)do
 local q=assert(v.last);local e=assert(q.armCycle);local n={starts=#e.starts,ends=#e.ends,holds=#e.setupHolds,continuations=#e.continuations,walked=#e.walkedRecoveries,state=q.state,rounds=q.completedRounds,cycles=q.completedCycles,cleanup=q.cleanupComplete,firstActionAt=firstStart[slot]}
 if nominal then
  assert(q.state=="FINISHED"and q.completedRounds==4 and #e.starts==8 and #e.ends==8 and #e.cleanup==2)
  for _,r in ipairs(e.starts)do local checker=(r.round%2==1 and r.side=="a")or(r.round%2==0 and r.side=="b");assert(r.role==(checker and"initiator"or"receiver"),"logical role/path mismatch");assert(r.sentAt==played[r.commandId].issued and r.nextSentAt==r.sentAt)
   if r.round>1 then assert(r.priorEndCommandId and r.priorEndReceivedAt==fullEnds[r.priorEndCommandId])end
  end
  for _,r in ipairs(e.ends)do assert(r.receivedAt==fullEnds[r.commandId]and r.sentAt==played[r.commandId].issued)end
  for _,r in ipairs(e.setupHolds)do assert(r.ackedAt and r.ackedAt>=r.sentAt and played[r.commandId].acked)end
  for _,r in ipairs(e.continuations)do assert(r.priorEndReceivedAt==fullEnds[r.priorEndCommandId]and r.nextSentAt==played[r.nextCommandId].issued)end
  n.finalEndAt=0;for _,r in ipairs(e.ends)do n.finalEndAt=math.max(n.finalEndAt,r.receivedAt)end
 end
 pairMetrics[slot]=n
end
for id=1,4 do if id~=foreign then assert(not actors[id].unarmed and not info[id].activityOwner and not world.actors[id].activityOwner,"owned actor not restored")end end
if scenario=="delayed_arrivals"then assert(firstStart[1]<firstStart[2],"early pair waited for delayed station")end
if scenario=="independent_pair_delay"then assert(pairMetrics[1].finalEndAt<pairMetrics[2].finalEndAt,"stations not independent")end
return{state=last.state,reason=last.reason,rounds=last.completedRounds,cycles=last.completedCycles,cleanup=last.cleanupComplete,starts=starts,ends=ends,holds=holds,moves=moveCount,maximumCleanHandoffSeconds=maxGap,maximumPlacementDisplacementMetres=maxDisplacement,walkedPartnerWaitSeconds=maxWalkedPartnerWait,pairs=pairMetrics,foreignWrites=#foreignWrites,native=false,terminal={initial=initial,last=last}}