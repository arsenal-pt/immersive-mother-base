-- Runs after the original facing fixture's setup, against actual copied Lua.
local originalOpen=io.open
io.open=function()return nil end
local life=assert(loadstring(read_adapter(),"@NpcLife.lua"))()
io.open=originalOpen
local profile=assert(loadstring(read_module("CounterPhaseProfile.lua")))()
local formation=assert(loadstring(read_module("CqcTrainingPlan.lua")))()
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
local function point(p)return {x=p.x,y=p.y,z=p.z}end
local function near(a,b,t)return (a.x-b.x)^2+(a.z-b.z)^2<=t*t and math.abs(a.y-b.y)<=t end
local function wrap(x)return math.atan2(math.sin(x),math.cos(x))end
local function active()return api.Snapshot().active end
local function current(id)
 local a=assert(active())
 for slot,snap in ipairs(a.pairSessions)do
  local child=snap.active
  if child then
   for _,p in ipairs(child.participants)do if p.id==id then return child,slot end end
  end
 end
 error("active counter child missing "..id)
end
local function handler(id)
 local t=InfMain.messageExecTable[hash("GameObject")]
 t=t and t[hash("SpecialActionEnd")]
 return t and t.sender[id]
end
local paths={}
for role,h in pairs(profile.holds)do paths[h.path]={role=role,hold=true,frames=6}end
for index,score in ipairs(profile.actions)do for _,role in ipairs({"initiator","receiver"})do
 paths[score[role].path]={role=role,index=index,frames=score.frames,body=score[role]}
end end
local original=GameObject.SendCommand
local moves,arrival,walked,visual,played,prior,holds,ends,disabled,foreignWrites={},{},{},{},{},{},{},{},{},{}
local starts,accepted,holdCount,maxPairWait,maxWorldError=0,0,0,0,0
local firstStart={}
local maxHiddenJump=0
local hiddenReset=scenario=="nav_anchor_visual_reset"
local delayedProof=false
local fault,foreignAt,foreignRegistry
local function expected(slot,round,role,index,terminal)
 local station=profile.stations[slot]
 local rev=round%2==0
 local o=station[rev and "oppositeWorldOrigin"or"openingWorldOrigin"]
 local yaw=station[rev and "oppositeYawRadians"or"openingYawRadians"]
 local row=profile.actions[index][role]
 local p=row.sourceEntry
 if terminal then p=formation.ScenePoint(p,row.sourceEntryYawRadians,row.finish)end
 return formation.ScenePoint({x=o[1],y=o[2],z=o[3]},yaw,p)
end
GameObject.SendCommand=function(id,cmd)
 assert(cmd.id~="SetPosition"and cmd.id~="SetRotation"and cmd.id~="Warp"and cmd.id~="GetRotationY","unexpected transform/yaw command")
 if foreignAt and id==4 and cmd.id:sub(1,3)~="Get"then foreignWrites[#foreignWrites+1]=cmd.id end
 if cmd.id~="SpecialAction"then return original(id,cmd)end
 if cmd.isDisable then disabled[id]=(disabled[id]or 0)+1;return original(id,cmd)end
 local spec=assert(paths[cmd.path],cmd.path)
 assert(cmd.startPos==nil and cmd.startRot==nil,"transform override on counter motion")
 assert(cmd.startFrame==0 and cmd.override and cmd.enableMessage and not cmd.enableGravity and not cmd.enableCollision and not cmd.autoFinish)
 local child,slot=current(id)
 local round=child.completedRounds+1
 local key=cmd.commandId
 assert(not played[key],"duplicate motion command")
 local v=assert(visual[id],"motion before witnessed simulated arrival")
 if hiddenReset then
  local nav=assert(walked[id])
  maxHiddenJump=math.max(maxHiddenJump,math.sqrt((v.x-nav.x)^2+(v.y-nav.y)^2+(v.z-nav.z)^2))
  v.x,v.y,v.z=nav.x,nav.y,nav.z
 end
 local before=point(v)
 local row={id=id,command=key,slot=slot,round=round,role=spec.role,index=spec.index,
  issued=now,deadline=child.phaseDeadline,path=cmd.path,hold=spec.hold,start=before}
 if spec.hold then
  assert(child.state=="ALIGNING"and near(before,walked[id],.002),"ready wait moved early actor")
  if round>1 then assert(prior[id]and prior[id].index==4 and ends[prior[id].command],"swap before own final end")end
  holds[id]=row;holdCount=holdCount+1
  row.finish=point(v);row.finishYaw=v.yaw
 else
  assert(child.state=="PLAYING"and child.actionIndex==spec.index and cmd.interpFrame==0)
  assert(math.abs(child.phaseDeadline-now-12)<.000001,"changed action deadline")
  if spec.index==1 then
   assert(holds[id]and holds[id].round==round and holds[id].acked,"action before own ready end")
  else
   local p=assert(prior[id])
   assert(p.round==round and p.index==spec.index-1 and ends[p.command],"action before its own previous end")
   assert(hiddenReset or near(before,p.finish,.000001),"handoff reset visual origin")
   local other=id%2==1 and id+1 or id-1
   local partnerPrevious
   for _,old in pairs(played)do if old.id==other and old.round==round and old.index==spec.index-1 then partnerPrevious=old end end
   local latest=math.max(assert(ends[p.command]),assert(ends[assert(partnerPrevious).command]))
   maxPairWait=math.max(maxPairWait,now-latest)
   assert(now-latest<=.100001,"pair waited for unrelated station or simulation poll")
  end
  local target=formation.ScenePoint(before,v.yaw,spec.body.finish)
  row.finish=target;row.finishYaw=wrap(v.yaw+spec.body.exitYawRadians)
  local sourceEnd=expected(slot,round,spec.role,spec.index,true)
  local delta=math.sqrt((target.x-sourceEnd.x)^2+(target.y-sourceEnd.y)^2+(target.z-sourceEnd.z)^2)
  maxWorldError=math.max(maxWorldError,delta)
  assert(hiddenReset or delta<.002,"phase-local world trajectory broke")
  prior[id]=row;starts=starts+1
  firstStart[slot]=firstStart[slot]or now
 end
 played[key]=row
 local result=original(id,cmd)
 local event=pending[#pending]
 event.due=now+spec.frames/30
 if scenario=="independent_pair_delay"and slot==2 and not spec.hold then event.due=event.due+1.5 end
 if scenario=="delayed_arrivals"and slot==1 and not spec.hold and not firstStart[2]then delayedProof=true end
 return result
end
local move=soldiers.ApplyLifeAction
soldiers.ApplyLifeAction=function(action,...)
 local result=move(action,...)
 if action.kind=="move"then
  assert(not moves[action.actor],"reassigned a route during the counter")
  local id=action.actor
  local slot=id<=2 and 1 or 2
  local side=id%2==1 and 1 or 2
  local mark=profile.stations[slot].marks[side]
  assert(action.target.route==mark.name and action.target.routePoint==0,"wrong real named route/point")
  walked[id]={x=mark.xyz[1],y=mark.xyz[2],z=mark.xyz[3]}
  moves[id]=true
  local due=scenario=="delayed_arrivals"and({.1,1.5,3,3.5})[id]or .1
  arrival[id]={due=due,point=walked[id],yaw=mark.routeYawDegrees*math.pi/180}
  actors[id].x,actors[id].y,actors[id].z=10+id,0,-20
 end
 return result
end
if scenario=="foreign_activity"then world.externalActivities=1 end
local failedAdmission=scenario=="wrong_profile_origin"or scenario=="wrong_alias"or scenario=="foreign_activity"
local ok,startError=pcall(life.Command,"cqc_grounded_counter",now)
if failedAdmission then
 assert(not ok and starts==0 and holdCount==0 and not next(moves),"bad basis was admitted")
 for id=1,4 do assert(not info[id].activityOwner and not world.actors[id].activityOwner and not actors[id].unarmed)end
 return {state="REFUSED",reason=tostring(startError),moves=0}
end
assert(ok,startError)
for step=1,4400 do
 now=step/20
 for id,a in pairs(arrival)do if a.due<=now then
  actors[id].x,actors[id].y,actors[id].z=a.point.x,a.point.y,a.point.z
  visual[id]=point(a.point);visual[id].yaw=wrap(a.yaw);arrival[id]=nil
 end end
 for i=#pending,1,-1 do
  local msg=pending[i]
  if msg.due<=now then
   table.remove(pending,i)
   local cb=handler(msg.id)
   local row=played[msg.command]
   if cb and row and active()then
    local child=current(msg.id)
    local count=#child.sceneEnds
    if not row.hold then
     local wrong=msg.id%2==1 and msg.id+1 or msg.id-1
     cb(msg.id,0,-987654);handler(wrong)(wrong,0,msg.command)
     if holds[msg.id]then cb(msg.id,0,holds[msg.id].command)end
     assert(#current(msg.id).sceneEnds==count,"wrong/stale/other-role end accepted")
    end
    local stage=tonumber(scenario:match("_(%d)$"))
    local inject=not row.hold and row.round==1 and row.index==stage and msg.id==2
    if inject and scenario:match("^missing_")then fault=row
    elseif inject and scenario:match("^wrong_")then cb(msg.id,0,msg.command+123);fault=row
    elseif inject and scenario:match("^late_")then
     if not row.wasLate then fault=row;row.wasLate=true;msg.due=row.deadline+.05;pending[#pending+1]=msg
     else cb(msg.id,0,msg.command);fault=row end
    else
     visual[msg.id]=point(row.finish);visual[msg.id].yaw=row.finishYaw
     local p=(scenario=="nav_anchor"or hiddenReset)and walked[msg.id]or row.finish
     actors[msg.id].x,actors[msg.id].y,actors[msg.id].z=p.x,p.y,p.z
     if scenario=="departure"and not row.hold and row.round==1 and row.index==2 and msg.id==2 then actors[2].x=actors[2].x+3;fault=row end
     cb(msg.id,0,msg.command)
     if row.hold then row.acked=true
     else
      assert(#current(msg.id).sceneEnds==count+1)
      ends[msg.command]=now;accepted=accepted+1
      cb(msg.id,0,msg.command)
      assert(#current(msg.id).sceneEnds==count+1,"duplicate end accepted")
     end
    end
   end
  end
 end
 if not active()then break end
 if scenario=="registry_changed"and not foreignRegistry then
  local row=prior[1]
  if row and row.index==2 and now>=row.issued+.5 then
   foreignRegistry={sender={}}
   InfMain.messageExecTable[hash("GameObject")][hash("SpecialActionEnd")]=foreignRegistry
   life.Command("cqc_stop",now);break
  end
 end
 if scenario=="cancel_return"then
  local row=prior[2]
  if row and row.index==4 and now>=row.issued+.5 then life.Command("cqc_stop",now);break end
 end
 if scenario=="foreign_owner"and not foreignAt then
  local row=prior[4]
  if row and row.index==2 and now>=row.issued+.5 then info[4].activityOwner="foreign-owner";foreignAt=now end
 end
 if api.kickHandoffPending then api.AdvanceCompletedKickAction()end
 if step%5==0 and active()then Core.Step(world,now,now,observations());api.Update(roster,observations())end
 if not active()then break end
end
local last=assert(api.Snapshot().last,"counter did not terminate")
fixture_terminal={state=last.state,reason=last.reason,cleanup=last.cleanupComplete,rounds=last.completedRounds,cycles=last.completedCycles,
 starts=starts,ends=accepted,holds=holdCount,pairs={}}
for i,v in ipairs(last.pairSessions or{})do
 local x=v.active or v.last
 fixture_terminal.pairs[i]={state=x and x.state,reason=x and x.reason,rounds=x and x.completedRounds,cycles=x and x.completedCycles,
 cleanup=x and x.cleanupComplete,errors=x and x.cleanupErrors}
end
local nominal=scenario=="animated_endpoint"or scenario=="nav_anchor"or hiddenReset or scenario=="delayed_arrivals"or scenario=="independent_pair_delay"
if nominal then
 assert(last.state=="FINISHED"and last.completedRounds==4 and last.completedCycles==2 and last.cleanupComplete,last.reason)
 assert(starts==64 and accepted==64 and holdCount==16)
 assert(#last.actionStarts==64 and #last.sceneEnds==64)
 for _,e in ipairs(last.sceneEnds)do assert(e.receivedAt==ends[e.commandId]and e.transformOverridesOmitted and e.actualYaw=="UNKNOWN_NOT_QUERIED")end
 if scenario=="delayed_arrivals"then assert(delayedProof and firstStart[1]<firstStart[2])end
 if hiddenReset then assert(maxHiddenJump>.3,"negative visual model did not expose a reset")end
else
 assert(last.state=="INTERRUPTED",last.reason)
 if scenario=="foreign_owner"then assert(info[4].activityOwner=="foreign-owner"and #foreignWrites==0 and not last.cleanupComplete)end
 if scenario=="registry_changed"then
  assert(foreignRegistry and InfMain.messageExecTable[hash("GameObject")][hash("SpecialActionEnd")]==foreignRegistry)
  assert(not last.cleanupComplete,"foreign registry cleanup falsely claimed")
 end
 if scenario:match("^missing_")or scenario:match("^late_")or scenario:match("^wrong_")then
  assert(fault and fault.index==tonumber(scenario:match("_(%d)$")),"fault scenario ended before its intended injection")
  for _,row in pairs(played)do if row.id==2 and not row.hold then assert(row.index<=tonumber(scenario:match("_(%d)$"))or row.round>1)end end
 end
end
for id=1,4 do
 if info[id].activityOwner~="foreign-owner"then assert(not actors[id].unarmed and not info[id].activityOwner and not world.actors[id].activityOwner)end
end
local pairMetrics={}
for slot=1,2 do
 local q={starts=0,ends=0,holds=0,firstActionAt=firstStart[slot]}
 for _,row in pairs(played)do if row.slot==slot then
  if row.hold then q.holds=q.holds+1 else
   q.starts=q.starts+1;if ends[row.command]then q.ends=q.ends+1 end
   if row.round==4 and row.index==4 and ends[row.command]then q.finalEndAt=math.max(q.finalEndAt or 0,ends[row.command])end
  end
 end end
 pairMetrics[slot]=q
end
local extra={}
if scenario=="animated_endpoint"then
 -- Start a second campaign at exactly the same clock, then deliver an old ID.
 local priorEpoch=last.epoch
 local oldRow;for _,row in pairs(played)do if not row.hold then oldRow=row;break end end
 GameObject.SendCommand=original;soldiers.ApplyLifeAction=move
 assert(api.Start(roster,observations(),4,false,true,"grounded_counter"))
 local nextState=assert(api.Snapshot().active)
 assert(nextState.epoch~=priorEpoch,"same-clock campaign epoch reused")
 local acceptedBefore=#nextState.sceneEnds
 handler(oldRow.id)(oldRow.id,0,oldRow.command)
 assert(#api.Snapshot().active.sceneEnds==acceptedBefore,"previous campaign callback accepted")
 assert(api.Stop("restart fixture complete"))
 assert(world.externalActivities==0 and api.Snapshot().last.cleanupComplete)
 extra.sameClockRestart=true;extra.oldCampaignIgnored=true;extra.restartCleanup=true
 -- Existing normal admission still uses the unchanged ordinary implementation.
 assert(api.Start(roster,observations(),4,false,true))
 assert(not api.Snapshot().counterDiagnostic and api.Snapshot().active)
 api.Stop("normal regression complete")
 assert(world.externalActivities==0 and api.Snapshot().last.cleanupComplete)
 extra.normalAfterCounter=true
end
local bases={}
for _,e in ipairs(last.sceneEnds)do local basis=e.positionBasis or"UNKNOWN_NOT_OBSERVED";bases[basis]=(bases[basis]or 0)+1 end
return {state=last.state,reason=last.reason,rounds=last.completedRounds,cycles=last.completedCycles,
 starts=starts,ends=accepted,holds=holdCount,cleanup=last.cleanupComplete,maximumPairHandoffSeconds=maxPairWait,
 maximumRootWorldErrorMetres=maxWorldError,positionBases=bases,transformOverrides=0,
 nativeYawRead=false,nativeContinuityVerified=false,pairMetrics=pairMetrics,maximumHiddenVisualJumpMetres=maxHiddenJump,
 visualResetModel=hiddenReset,logicalCompletionDoesNotProveVisual=hiddenReset,extraRegressions=extra,terminal=last}
