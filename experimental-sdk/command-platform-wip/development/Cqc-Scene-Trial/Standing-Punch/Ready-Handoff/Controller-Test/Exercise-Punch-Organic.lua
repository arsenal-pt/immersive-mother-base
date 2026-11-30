-- Real ordinary Lua path; owned game/route callbacks and transforms are explicit doubles.
local function copy(x)if type(x)~="table"then return x end;local y={};for k,v in pairs(x)do y[k]=copy(v)end;return y end
local function point(x)return{x=x.x,y=x.y,z=x.z}end
local which,variant,side=scenario:match("^([^_]+)_([^_]+)_?(%d*)$")
local targetScene=which=="punch"and"punch_counter"or(which=="kick"and"kick_cycle"or nil)
local targetSlot=tonumber(side)or 1
local targetClass=targetScene=="punch_counter"and 2 or 3
local negative=variant=="missing"or variant=="foreignnative"or variant=="foreignlogical"or variant=="replaced"or variant=="muster"or variant=="owned"or variant=="directhold"or(variant=="walked"and targetScene=="kick_cycle")
local present,clockBase=4,7*3600
local assets={plnt0={soldierList={"fixture_dd_1","fixture_dd_2","fixture_dd_3","fixture_dd_4"},soldierRouteList={Sneak={{inPlnt={"fixture_native_patrol"}}},Night={}}}}
TppEnemy={GetMBEnemyAssetTable=function(cluster)assert(cluster==1);return assets end}
TppLocation={GetMbStageClusterGrade=function()return 1 end}
TppMotherBaseManagement={GetMbsStaffCombatRank=function()return 3 end};mvars={}
GameObject.NULL_ID=-1
GameObject.GetGameObjectId=function(kind,name)assert(kind=="TppSoldier2");local id=tonumber(name:match("fixture_dd_(%d)"));return id and id<=present and id or -1 end
TppGameObject.NPC_LIFE_STATE_DEAD=7
local oldLoad=loadfile;loadfile=function(path)if path:match("native%-staff%-names.lua$")then return nil end;return oldLoad(path)end
soldiers=assert(loadstring(read_provider(),"@Actual-NpcSoldiers.lua"))()
local oldOpen=io.open;io.open=function()return nil end
soldiers.Update({inGame=true,missionCanStart=true},0)
info=soldiers.GetNativeInfo();roster=soldiers.GetRoster()
observations=function()return soldiers.GetObservations()end
local musterSlots={};for id=1,4 do musterSlots[id]={x=10+id,y=0,z=-20,route="fixture_muster_"..id,routePoint=0}end
local config={facilities={},gather=layout.gather,muster={hours={},slots=musterSlots,holdSeconds=120},autonomousNeeds=false,autonomousSocial=false,autonomousDuties=true,deferUnboundNeeds=true,nativeMode=true,strictNativeObservations=true}
local world=Core.Create(config,roster,clockBase);Core.Step(world,clockBase,0,observations())
local prepareEvents={};local originalPrepare=Core.PrepareActivity
Core.PrepareActivity=function(...)prepareEvents[#prepareEvents+1]={at=now,trace=debug.traceback("unexpected manual preparation",2)};return originalPrepare(...)end
local api=Native.Create(Core,world,config,soldiers,proof)
local specs=assert(loadstring(read_frames(),"@SourceMotionFrames.lua"))()
local routeClasses=assert(loadstring(read_routes(),"@SourceApproachRoutes.lua"))()
local played,commands,providerEvents,arrivals,approaches,terminals,classes,seen={},{},{},{},{},{},{},{}
local callbacks,duplicates,lastDelivered,holds,counts,stationOf={},{},{},{},{},{}
local faultRecord,faultInjected,delayRecord,musterRequested,musterIssued,foreignActor,driftBoundary,priorityBoundary,musterIssuedAt,musterBell,musterDelivery,directHoldBoundary,directHoldRequested,directHoldStopAt
local foreignWrites={};local fullCount,holdCount=0,0
local function active()return api.Snapshot().active end
local function handler(id)local t=InfMain.messageExecTable[hash("GameObject")];t=t and t[hash("SpecialActionEnd")];return t and t.sender[id]end
local function leafFor(id)
 local a=active();if not a then return nil end
 if a.pairSessions then
  for slot,v in ipairs(a.pairSessions)do if v.active then for _,p in ipairs(v.active.participants)do if p.id==id then return v.active,slot end end end end
 else
  for slot,st in ipairs(a.stations or{})do if st.first==id or st.second==id then return a,slot end end
 end
end
local function endCount()
 local a=active();if not a then return 0 end
 if not a.pairSessions then return #(a.sceneEnds or{})end
 local n=0;for _,v in ipairs(a.pairSessions)do if v.active then n=n+#(v.active.sceneEnds or{})end end;return n
end
local original=GameObject.SendCommand
GameObject.SendCommand=function(id,cmd)
 assert(cmd.id~="SetPosition"and cmd.id~="SetRotation"and cmd.id~="Warp","explicit transform setter")
 assert(not cmd.speed or cmd.speed>=0,"reverse speed");assert(not cmd.playSpeed or cmd.playSpeed>=0,"reverse play speed")
 local row
 if cmd.id:sub(1,3)~="Get"then
  row={actor=id,id=cmd.id,at=now,path=cmd.path,disabled=cmd.isDisable==true,route=cmd.route,point=cmd.point,position=point(actors[id]),startFrame=cmd.startFrame,interpFrame=cmd.interpFrame,speed=cmd.speed,playSpeed=cmd.playSpeed,startRot=cmd.startRot,startPos=cmd.startPos and{x=cmd.startPos:GetX(),y=cmd.startPos:GetY(),z=cmd.startPos:GetZ()}}
  commands[#commands+1]=row
  if foreignActor==id then local trace=debug.traceback("write origin",2);foreignWrites[#foreignWrites+1]={command=copy(row),trace=trace,cqcOrigin=trace:find("NativeCqcTraining.lua",1,true)~=nil}end
 end
 if cmd.id~="SpecialAction"or cmd.isDisable then return original(id,cmd)end
 local spec=assert(specs[cmd.path],"unknown clip timing");local leaf,slot=leafFor(id);assert(leaf and slot,"motion without actual station")
 assert(leaf.rehearsal==spec.scene,"wrong scene");stationOf[spec.scene..":"..id]=slot
 local key=spec.scene..":"..id
 local rec={id=id,command=cmd.commandId,path=cmd.path,scene=spec.scene,hold=spec.hold,phase=spec.phase,issuedAt=now,frames=spec.frames,round=leaf.round,slot=slot,deadline=leaf.phaseDeadline,classEpoch=active().epoch,startPos=row.startPos,startRot=row.startRot,startFrame=cmd.startFrame,interpFrame=cmd.interpFrame}
 assert(not played[cmd.commandId],"command reused")
 if spec.hold then holds[key]=rec;holdCount=holdCount+1
 else
  fullCount=fullCount+1;counts[key]=(counts[key]or 0)+1;rec.ordinal=counts[key]
  assert(approaches[id]and approaches[id].scene==spec.scene and approaches[id].arrivedAt,"body before own ordinary route arrival")
  if spec.scene=="punch_counter"or spec.scene=="kick_cycle"then
   assert(holds[key]and holds[key].firstDeliveredAt,"body before own matched setup end")
   if rec.ordinal>1 then
    local prior=0
    for _,old in pairs(played)do if old.scene==spec.scene and not old.hold and old.slot==slot and old.ordinal==rec.ordinal-1 then assert(old.firstDeliveredAt,"next action before partner end");prior=prior+1 end end
    assert(prior==2,"pair previous-action census changed")
   end
  end
  if spec.scene==targetScene and slot==targetSlot and not faultRecord and ((variant~="walked"and variant~="latedrift")or spec.scene~="kick_cycle"or rec.ordinal==4)then faultRecord=rec end
 end
 played[cmd.commandId]=rec;local result=original(id,cmd);local e=pending[#pending];e.due=now+spec.frames/30;rec.nominalDue=e.due
 if (variant=="slow"or variant=="muster"or variant=="released"or variant=="directhold")and rec==faultRecord then e.due=e.due+.8;delayRecord=rec;rec.extraDelay=.8 end
 return result
end
local apply=soldiers.ApplyLifeAction
soldiers.ApplyLifeAction=function(action,...)
 local id=action.actor;local before=point(actors[id]);local t=action.target
 local scene=t and routeClasses[t.route]
 providerEvents[#providerEvents+1]={actor=id,kind=action.kind,at=now,route=t and t.route,routePoint=t and t.routePoint,scene=scene,position=before,activityOwner=info[id]and info[id].activityOwner,sourcePhase=world.actors[id]and world.actors[id].activityPhase}
 local value=apply(action,...)
 if action.kind=="move"and t and t.x then
  if scene then assert(t.routePoint==0,"wrong route point");approaches[id]={scene=scene,route=t.route,issuedAt=now,target=point(t)}end
  arrivals[id]={from=before,target=point(t),issuedAt=now,due=now+.2,scene=scene}
 end
 return value
end
-- Match NpcLife.lua:52: cancellation precedes the ordinary registry/provider action.
local function applyOrders(actions)for _,a in ipairs(actions or{})do api.CancelForAction(a);soldiers.ApplyLifeAction(a,now)end end
assert(type(api.ArmShiftTrial)=="function");assert(api.ArmShiftTrial()~=false)
local nextUpdate=0
local function inspect()
 local s=api.Snapshot();local a=s.active
 if a and not seen[a.epoch]then
  assert(s.shiftTraining.activeScene==a.rehearsal,"shift class differs")
  local c={scene=a.rehearsal,epoch=a.epoch,at=now,participants={},originalActive=copy(a)}
  if a.pairSessions then for slot,v in ipairs(a.pairSessions)do for _,p in ipairs(v.active.participants)do c.participants[#c.participants+1]={id=p.id,identity=p.identity,slot=slot}end end
  else for _,p in ipairs(a.participants)do c.participants[#c.participants+1]={id=p.id,identity=p.identity}end end
  classes[#classes+1]=c;seen[a.epoch]=c
 end
 if s.last then
  local epoch=s.last.epoch or(s.last.terminalReadiness and s.last.terminalReadiness.epoch)
  assert(type(epoch)=="string"and epoch~="UNKNOWN","unbound terminal")
  local c=assert(seen[epoch],"terminal without captured class")
  if not c.endedAt then
   local t=copy(s.last);terminals[#terminals+1]={at=now,terminal=t};c.endedAt=now;c.state=t.state;c.cleanup=t.cleanupComplete;c.rounds=t.completedRounds;c.cycles=t.completedCycles
   if t.state=="FINISHED"then
    c.releasedActors={}
    for _,p in ipairs(c.participants)do local n=assert(info[p.id]);local a=assert(world.actors[p.id]);assert(not n.activityOwner and not a.activityOwner,"finished actor still CQC-owned");c.releasedActors[#c.releasedActors+1]={id=p.id,nativeLifeControlled=n.lifeControlled,nativeReason=n.reason,nativeRoute=n.route,logicalState=a.state,position=point(actors[p.id])}end
    assert(t.cleanupComplete and t.completedRounds>=4 and t.completedCycles>=2,"false class success")
    if t.pairSessions then for _,p in ipairs(t.pairSessions)do assert(p.last and p.last.state=="FINISHED"and p.last.cleanupComplete and p.last.completedRounds>=4 and p.last.completedCycles>=2,"incomplete station credited")end end
   end
  end
 end
 fixture_diagnostic={at=now,active=a,last=s.last,shift=s.shiftTraining,classes=classes,faultRecord=faultRecord,commands=commands,foreignWrites=foreignWrites,priorityBoundary=priorityBoundary}
 return s
end
local s=inspect()
while now<6000 do
 now=now+(active()and .05 or 5)
 for id,m in pairs(arrivals)do local f=math.min(1,(now-m.issuedAt)/(m.due-m.issuedAt));local p=actors[id];p.x=m.from.x+(m.target.x-m.from.x)*f;p.y=m.from.y+(m.target.y-m.from.y)*f;p.z=m.from.z+(m.target.z-m.from.z)*f;if f==1 then if m.scene then approaches[id].arrivedAt=now end;arrivals[id]=nil end end
 for i=#pending,1,-1 do local e=pending[i];if e.due<=now+.0000001 then
  table.remove(pending,i);local cb=handler(e.id);local rec=played[e.command]
  if cb and rec then
   local skip=variant=="missing"and rec==faultRecord
   if skip then faultInjected=true
   else
    if variant=="callbacks"and rec.scene==targetScene then
     local n=endCount();cb(e.id,0,-987654)
     local other;for id=1,4 do if id~=e.id and stationOf[rec.scene..":"..id]~=rec.slot then other=id;break end end
     if other and handler(other)then handler(other)(other,0,e.command)end
     if lastDelivered[e.id]then cb(e.id,0,lastDelivered[e.id])end
     assert(endCount()==n,"wrong/stale/cross-station end accepted")
    end
    if position_report_model=="encoded_endpoint" and rec.scene=="punch_counter" then
     local endpoint=assert(punch_endpoint_oracle[rec.path]);local o=assert(rec.startPos);local h=assert(rec.startRot)
     actors[e.id].x=o.x+math.cos(h)*endpoint[1]+math.sin(h)*endpoint[3]
     actors[e.id].y=o.y+endpoint[2]
     actors[e.id].z=o.z-math.sin(h)*endpoint[1]+math.cos(h)*endpoint[3]
    end
    callbacks[#callbacks+1]={actor=e.id,command=e.command,at=now,kind="matching"};cb(e.id,0,e.command);rec.firstDeliveredAt=rec.firstDeliveredAt or now;lastDelivered[e.id]=e.command
    if variant=="callbacks"and rec.scene==targetScene then local n=endCount();cb(e.id,0,e.command);assert(endCount()==n,"duplicate accepted");duplicates[#duplicates+1]={id=e.id,command=e.command,due=now+.1}end
    if variant=="walked"and rec==faultRecord then actors[e.id].x=actors[e.id].x+.12;faultInjected=true;rec.displacedAt=now end
   end
  end
 end end
 for i=#duplicates,1,-1 do local e=duplicates[i];if e.due<=now then table.remove(duplicates,i);local cb=handler(e.id);if cb then cb(e.id,0,e.command);callbacks[#callbacks+1]={actor=e.id,command=e.command,at=now,kind="late_duplicate"}end end end
 if faultRecord and now>=faultRecord.issuedAt+.5 and not faultInjected then
  local id=faultRecord.id
  if variant=="foreignnative"then info[id].activityOwner="FOREIGN";foreignActor=id;faultInjected=true
  elseif variant=="foreignlogical"then world.actors[id].activityOwner="FOREIGN";foreignActor=id;faultInjected=true
  elseif variant=="replaced"then actors[id].staff=999;foreignActor=id;faultInjected=true
  elseif variant=="directhold"then
   directHoldBoundary={at=now,snapshot=copy(active()),readyAtRequest=api.HoldForMuster()}
   fixture_diagnostic.directHoldBoundary=directHoldBoundary
   assert(directHoldBoundary.readyAtRequest==false,"direct HoldForMuster returned ready while a station was playing")
   directHoldRequested=true;faultInjected=true
  elseif variant=="owned"then
   priorityBoundary={at=now,actor=id,kind="nativeDuty",nativeOwner=info[id].activityOwner,logicalOwner=world.actors[id].activityOwner,lifeControlled=info[id].lifeControlled,before=copy(active())}
   assert(priorityBoundary.nativeOwner and priorityBoundary.logicalOwner and priorityBoundary.lifeControlled==true,"owned control lacks a real lease")
   applyOrders({{kind="nativeDuty",actor=id,target={duty="patrol"}}});faultInjected=true;priorityBoundary.afterSnapshot=copy(api.Snapshot());fixture_diagnostic.priorityBoundary=priorityBoundary
  elseif variant=="muster"and now>=faultRecord.nominalDue+(targetScene=="punch_counter"and .65 or .2)then
   musterBell={at=now,snapshot=copy(active()),requiredOrdinals={}}
   for actor=1,4 do local latest;for _,r in pairs(played)do if r.scene==targetScene and r.id==actor and not r.hold and(not latest or r.ordinal>latest.ordinal)then latest=r end end;assert(latest,"bell before actor had an action");musterBell.requiredOrdinals[actor]=targetScene=="punch_counter"and latest.ordinal or(math.floor((latest.ordinal-1)/4)+1)*4 end
   -- Exercise the documented pending bell, without jumping the simulated clock.
   world.pendingMuster=world.absolute;musterBell.pendingBell=world.pendingMuster;musterRequested=true;faultInjected=true end
 end
 if now>=nextUpdate-.0000001 then
  soldiers.Update({inGame=true,missionCanStart=true},now);roster=soldiers.GetRoster();applyOrders(Core.SyncRoster(world,roster,now))
  if directHoldRequested and not directHoldStopAt and api.HoldForMuster()then api.Stop("direct hold compatibility");directHoldStopAt=now end
  local clock=(clockBase+now)%86400;local bells=Core.ScheduledMusters(world,clock);local deferMuster=false;local returnOrders
  if #bells>0 then
   returnOrders={};deferMuster=not api.YieldForMuster(returnOrders)
   if not deferMuster then for _,entry in ipairs(roster)do if entry.pilotEligible and info[entry.id]and info[entry.id].activityOwner then deferMuster=true;break end end end
  end
  local scheduledActions=Core.Step(world,clock,now,observations(),{scheduledMusters=bells,deferMuster=deferMuster})
  local remaining={}
  if returnOrders and #returnOrders>0 then local assigned={};for _,a in ipairs(scheduledActions)do assigned[a.actor]=true end;for _,a in ipairs(returnOrders)do if not assigned[a.actor]then remaining[#remaining+1]=a end end;applyOrders(remaining)end
  applyOrders(scheduledActions)
  if musterRequested and #bells>0 and not deferMuster then musterIssued=true;musterIssuedAt=now;musterDelivery={at=now,bells=copy(bells),returnOrders=copy(returnOrders),remainingRestores=copy(remaining),scheduledActions=copy(scheduledActions)}end
  api.Update(roster,observations());nextUpdate=now+(ordinary_cadence or .25)
 elseif api.kickHandoffPending then api.AdvanceCompletedKickAction()end
 if variant=="latedrift"and faultRecord and not faultInjected then
  local leaf=leafFor(faultRecord.id)
  if leaf and leaf.state=="RESTING"and leaf.completedRounds==1 then
   assert(faultRecord.firstDeliveredAt,"drift before matching terminal callback")
   driftBoundary={at=now,actor=faultRecord.id,before=point(actors[faultRecord.id]),verifiedRestingSnapshot=copy(leaf)}
   actors[faultRecord.id].x=actors[faultRecord.id].x+.12;faultInjected=true;faultRecord.displacedAt=now;driftBoundary.after=point(actors[faultRecord.id])
  end
 end
 if variant=="released"and not faultInjected then
  local a=active()
  if a and a.rehearsal==targetScene and a.pairSessions then
   for slot,child in ipairs(a.pairSessions)do if child.last and child.last.state=="FINISHED"then
    local other=a.pairSessions[3-slot]
    if other and other.active then
     local id=child.last.participants[1].id
     priorityBoundary={at=now,actor=id,releasedSlot=slot,otherSlot=3-slot,kind="nativeDuty",nativeOwner=info[id].activityOwner,logicalOwner=world.actors[id].activityOwner,lifeControlled=info[id].lifeControlled,before=copy(a)}
     assert(not priorityBoundary.nativeOwner and not priorityBoundary.logicalOwner,"released control still CQC-owned")
     applyOrders({{kind="nativeDuty",actor=id,target={duty="patrol"}}});faultInjected=true;priorityBoundary.afterSnapshot=copy(api.Snapshot());fixture_diagnostic.priorityBoundary=priorityBoundary
     assert(active()and active().rehearsal==targetScene,"released actor duty stopped the other station")
     break
    end
   end end
  end
 end
 s=inspect()
 if negative and #terminals>=targetClass then
  assert(faultInjected and s.shiftTraining.completedClasses==targetClass-1 and s.shiftTraining.nextScene==targetScene,"failed class credited")
  if foreignActor then for _,write in ipairs(foreignWrites)do assert(not write.cqcOrigin,"foreign actor CQC write: "..write.trace)end;assert(not s.last.cleanupComplete,"foreign cleanup called complete")end
  if variant=="muster"then
   assert(musterIssued,"muster did not take priority")
   for id=1,4 do local ordinal=assert(musterBell.requiredOrdinals[id]);local found=false;for _,r in pairs(played)do if r.scene==targetScene and r.id==id and not r.hold then assert(r.ordinal<=ordinal,"new round started after muster");if r.ordinal==ordinal then assert(r.firstDeliveredAt and r.firstDeliveredAt<=musterIssuedAt,"muster before both stations completed current round");found=true end end end;assert(found,"missing station current-round terminal")end
  end
  if variant=="directhold"then assert(directHoldStopAt,"direct hold never became ready");for actor=1,4 do local found=false;for _,r in pairs(played)do if r.scene==targetScene and r.id==actor and not r.hold then assert(r.ordinal==1,"direct hold allowed another round");assert(r.firstDeliveredAt and r.firstDeliveredAt<=directHoldStopAt,"direct hold stopped before own terminal");found=true end end;assert(found,"missing direct-hold station terminal")end end
  if variant=="walked"and targetScene=="kick_cycle"then assert(s.shiftTraining.lastReason:find("action ended outside its registered station positions",1,true),"kick displacement guard changed unexpectedly")end
  break
 end
 if s.shiftTraining.completedClasses==4 and not s.active then break end
end
if not negative then
 assert(#classes==4 and s.shiftTraining.completedClasses==4 and s.shiftTraining.mode=="off"and not s.active,"four-class trial incomplete")
 local order={"arm_check_cycle","punch_counter","kick_cycle","grounded_counter"}
 for i,row in ipairs(classes)do assert(row.scene==order[i]and row.state=="FINISHED"and row.cleanup,"class truth mismatch");if i>1 then assert(row.at-classes[i-1].endedAt>=1199.999,"class spacing lost")end end
end
if(variant=="walked"and not negative)or variant=="latedrift"then local walked=0;for _,event in ipairs(providerEvents)do if event.actor==faultRecord.id and event.kind=="move"and event.scene==targetScene and event.at>=faultRecord.displacedAt then walked=walked+1 end end;assert(faultInjected and walked>0,"off-mark actor did not receive a genuine normal walk")end
if variant=="released"then assert(faultInjected and priorityBoundary,"no released-before-other-finish boundary was observed")end
assert(#prepareEvents==0,"manual per-class preparation called")
if active()then api.Stop("fixture complete")end
io.open=oldOpen
local ledger={};for _,row in pairs(played)do ledger[#ledger+1]=copy(row)end;table.sort(ledger,function(a,b)return a.issuedAt==b.issuedAt and a.command<b.command or a.issuedAt<b.issuedAt end)
return{native=false,driftBoundary=driftBoundary,priorityBoundary=priorityBoundary,musterIssuedAt,musterBell,musterDelivery,directHoldBoundary,directHoldRequested,directHoldStopAt=musterIssuedAt,scenario=scenario,expectedOutcome=negative and "SAFE_INTERRUPTION"or"FOUR_CLASSES_COMPLETE",targetScene=targetScene,targetSlot=targetSlot,callbackLedger=ledger,callbackDeliveries=callbacks,classes=classes,terminals=terminals,commands=commands,providerEvents=providerEvents,fullCommands=fullCount,holdCommands=holdCount,prepareActivityCalls=prepareEvents,fixtureDirectPerClassStartCalls=0,shift=copy(s.shiftTraining),faultInjected=faultInjected,delayRecord=copy(delayRecord),foreignWrites=foreignWrites,musterIssued=musterIssued,positionModel="navigation anchor and explicit engine override, simulated routes; no skeletal/visual oracle",updateCadence={engine=.05,ordinary=ordinary_cadence or .25,idle=5}}
