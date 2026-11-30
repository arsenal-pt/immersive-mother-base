-- One ArmShiftTrial, then normal actual core/provider/controller updates. Native engine and route interpolation are doubles.
local function copy(x)if type(x)~="table"then return x end;local y={};for k,v in pairs(x)do y[k]=copy(v)end;return y end
local function point(x)return{x=x.x,y=x.y,z=x.z}end
local present=4;local clockBase=7*3600
if scenario=="night_gate"then clockBase=20*3600 end
local assets={plnt0={soldierList={"fixture_dd_1","fixture_dd_2","fixture_dd_3","fixture_dd_4","fixture_dd_5","fixture_dd_6"},soldierRouteList={Sneak={{inPlnt={"fixture_native_patrol"}}},Night={}}}}
if scenario=="nonlocal_gate"then
 assets.plnt0.soldierList={"fixture_dd_1","fixture_dd_2","fixture_dd_3"}
 assets.plnt1={soldierList={"fixture_dd_4"},soldierRouteList={Sneak={{inPlnt={"fixture_other_platform_patrol"}}},Night={}}}
end
TppEnemy={GetMBEnemyAssetTable=function(cluster)assert(cluster==1);return assets end}
TppLocation={GetMbStageClusterGrade=function()return scenario=="nonlocal_gate"and 2 or 1 end};TppMotherBaseManagement={GetMbsStaffCombatRank=function()return 3 end};mvars={}
GameObject.NULL_ID=-1;GameObject.GetGameObjectId=function(kind,name)assert(kind=="TppSoldier2");local id=tonumber(name:match("fixture_dd_(%d)"));return id and id<=present and id or -1 end
TppGameObject.NPC_LIFE_STATE_DEAD=7
local oldLoad=loadfile;loadfile=function(path)if path:match("native%-staff%-names.lua$")then return nil end;return oldLoad(path)end
soldiers=assert(loadstring(read_provider(),"@Actual-NpcSoldiers.lua"))()
local oldOpen=io.open;io.open=function()return nil end
soldiers.Update({inGame=true,missionCanStart=true},0)
info=soldiers.GetNativeInfo();roster=soldiers.GetRoster();observations=function()return soldiers.GetObservations()end
local musterSlots={}
for id=1,4 do musterSlots[id]={x=10+id,y=0,z=-20,route="fixture_muster_"..id,routePoint=0}end
local config={facilities={},gather=layout.gather,muster={hours={},slots=musterSlots,holdSeconds=120},autonomousNeeds=false,autonomousSocial=false,autonomousDuties=true,deferUnboundNeeds=scenario~="urgent_needs_gate",nativeMode=true,strictNativeObservations=true}
local world=Core.Create(config,roster,clockBase)
Core.Step(world,clockBase,0,observations())
local prepareEvents={};local originalPrepare=Core.PrepareActivity
Core.PrepareActivity=function(...)
 prepareEvents[#prepareEvents+1]={at=now,clock=world.clock,trace=debug.traceback("Core.PrepareActivity was called",2)}
 return originalPrepare(...)
end
local api=Native.Create(Core,world,config,soldiers,proof)
local specs=assert(loadstring(read_frames(),"@SourceMotionFrames.lua"))()
local routeClasses=assert(loadstring(read_routes(),"@SourceApproachRoutes.lua"))()
local commands,providerEvents,played,arrivals,approaches,terminals,classes,seenTerminal,seenClasses={},{},{},{},{},{},{},{},{}
local fullCount,holdCount,callbackCount=0,0,0;local missed=false;local maxPlacement=0
local callbackDeliveries,duplicates,lastDelivered,punchHolds,punchFulls,punchCounts={},{},{},{},{},{}
local faultActor,faultInjected,suspendUntil,foreignActor,foreignAt,musterRequested,musterIssued
local foreignWrites={}
local negativePunch=scenario=="punch_missing_full"or scenario=="punch_missing_hold"or scenario=="punch_foreign_native"or scenario=="punch_foreign_logical"or scenario=="punch_replaced_staff"or scenario=="punch_muster"
local function active()return api.Snapshot().active end
local function handler(id)local t=InfMain.messageExecTable[hash("GameObject")];t=t and t[hash("SpecialActionEnd")];return t and t.sender[id]end
local function leafFor(id)
 local a=active();if not a then return nil end
 if a.pairSessions then for slot,v in ipairs(a.pairSessions)do if v.active then for _,p in ipairs(v.active.participants)do if p.id==id then return v.active,slot end end end end
 else
  for slot,st in ipairs(a.stations or{})do if st.first==id or st.second==id then return a,slot end end
  return a,nil
 end
end
local original=GameObject.SendCommand
GameObject.SendCommand=function(id,cmd)
 assert(cmd.id~="SetPosition"and cmd.id~="SetRotation"and cmd.id~="Warp","unexpected explicit transform setter")
 if foreignActor==id and cmd.id:sub(1,3)~="Get"then local trace=debug.traceback("foreign write origin",2);foreignWrites[#foreignWrites+1]={actor=id,id=cmd.id,at=now,trace=trace,cqcOrigin=trace:find("NativeCqcTraining.lua",1,true)~=nil}end
 if cmd.id:sub(1,3)~="Get"then commands[#commands+1]={actor=id,id=cmd.id,at=now,path=cmd.path,disabled=cmd.isDisable==true,route=cmd.route,point=cmd.point,position=point(actors[id]),startFrame=cmd.startFrame,speed=cmd.speed,playSpeed=cmd.playSpeed,startRot=cmd.startRot,startPos=cmd.startPos and{x=cmd.startPos:GetX(),y=cmd.startPos:GetY(),z=cmd.startPos:GetZ()}}end
 if cmd.id~="SpecialAction"or cmd.isDisable then return original(id,cmd)end
 local spec=assert(specs[cmd.path],"unqualified motion timing "..tostring(cmd.path));local leaf,slot=leafFor(id);assert(leaf,"motion without active ordinary drill")
 assert(leaf.rehearsal==spec.scene,"wrong drill motion")
 local record={id=id,command=cmd.commandId,path=cmd.path,scene=spec.scene,hold=spec.hold,phase=spec.phase,issuedAt=now,frames=spec.frames,round=leaf.round,slot=slot,deadline=leaf.phaseDeadline}
 assert(not played[cmd.commandId],"reused command id")
 if not spec.hold then
  assert(approaches[id]and approaches[id].scene==spec.scene and approaches[id].arrivedAt,"body before own ordinary route arrival")
  fullCount=fullCount+1;record.classEpoch=active().epoch
 else holdCount=holdCount+1 end
 if spec.scene=="punch_counter"then
  if spec.hold then punchHolds[id]=record
  else
   faultActor=faultActor or id;punchCounts[id]=(punchCounts[id]or 0)+1;record.punchOrdinal=punchCounts[id]
   assert(punchHolds[id]and punchHolds[id].firstDeliveredAt,"punch before its real current hold callback")
   if record.punchOrdinal>1 then
    local previous=0
    for _,old in pairs(played)do if old.scene=="punch_counter"and not old.hold and old.punchOrdinal==record.punchOrdinal-1 then
     assert(old.firstDeliveredAt,"next punch before a real previous-round callback");previous=previous+1
    end end
    assert(previous==4,"previous round actor census changed")
   end
   punchFulls[id]=record
  end
 end
 local result=original(id,cmd);played[cmd.commandId]=record;local e=pending[#pending];e.due=now+spec.frames/30
 if spec.scene=="punch_counter"and not spec.hold and record.punchOrdinal==1 then
  if scenario=="punch_callbacks"and id==faultActor then e.due=e.due+.4 end
  if scenario=="punch_late_processing"then e.due=record.deadline-.05;suspendUntil=record.deadline+.1 end
 end
 if scenario=="late_recruit_and_paces"and slot==2 and not spec.hold then e.due=e.due+.1 end
 return result
end
local moveOrdinals={}
local apply=soldiers.ApplyLifeAction
soldiers.ApplyLifeAction=function(action,...)
 local id=action.actor;local before=point(actors[id]);local at=select(1,...)
 local route=action.target and action.target.route;local scene=route and routeClasses[route];local owner=info[id]and info[id].activityOwner
 local moveKey=scene and(id..":"..tostring(owner)..":"..scene)or nil
 if action.kind=="move"and moveKey then moveOrdinals[moveKey]=(moveOrdinals[moveKey]or 0)+1 end
 providerEvents[#providerEvents+1]={actor=id,kind=action.kind,at=now,providerAt=at,route=route,routePoint=action.target and action.target.routePoint,scene=scene,activityOwner=owner,sourcePhase=world.actors[id]and world.actors[id].activityPhase,classMoveOrdinal=moveKey and moveOrdinals[moveKey]}
 local v=apply(action,...)
 if action.kind=="move"and action.target and action.target.x then
  local t=action.target;local scene=routeClasses[t.route]
  if scene then assert(t.routePoint==0,"class approach did not use named route point0");approaches[id]={scene=scene,route=t.route,issuedAt=now,target=point(t)}end
  local delay=scenario=="late_recruit_and_paces"and id%2==0 and 1.0 or .2
  arrivals[id]={from=before,target=point(t),issuedAt=now,due=now+delay,scene=scene}
 end
 return v
end
local function applyOrders(actions)for _,a in ipairs(actions or{})do soldiers.ApplyLifeAction(a,now)end end
if scenario=="muster_gate"then applyOrders(Core.Request(world,{kind="muster",reason="offline existing household muster"},clockBase,0))end
if scenario=="reservation_gate"then world.assemblyReservation={kind="fixture_existing_inspection",token="fixture"}end
if scenario=="urgent_needs_gate"then for _,a in pairs(world.actors)do a.needs.hunger=95 end end
local available=type(api.ArmShiftTrial)=="function"
if available then assert(api.ArmShiftTrial()~=false,"trial arm refused");assert(api.Snapshot().shiftTraining.mode=="trial")end
local gateReleased=false;local lateAdded=false;local nextUpdate=0;local notes={};local lastShift
local function inspect()
 local s=api.Snapshot();local st=s.shiftTraining
 if st and(st.mode~=lastShift or st.lastReason~=notes.lastReason)then notes[#notes+1]={at=now,clock=world.clock,mode=st.mode,nextScene=st.nextScene,activeScene=st.activeScene,completedClasses=st.completedClasses,lastReason=st.lastReason};lastShift=st.mode;notes.lastReason=st.lastReason end
 if s.active then
  local a=s.active;local scene=a.rehearsal
  assert(st and st.activeScene==scene,"active shift scene differs from real drill")
  if not seenClasses[a.epoch]then
   if scenario=="muster_gate"or scenario=="reservation_gate"or scenario=="urgent_needs_gate"or scenario=="night_gate"then assert(gateReleased,"class began before gate was cleared")end
   local row={scene=scene,epoch=a.epoch,at=now,clock=world.clock,participants={}}
   if a.pairSessions then for _,v in ipairs(a.pairSessions)do for _,p in ipairs(v.active.participants)do row.participants[#row.participants+1]={id=p.id,identity=p.identity}end end
   else for _,p in ipairs(a.participants)do row.participants[#row.participants+1]={id=p.id,identity=p.identity}end end
   classes[#classes+1]=row;seenClasses[a.epoch]=row
  end
 end
 local terminalEpoch=s.last and(s.last.epoch or(s.last.terminalReadiness and s.last.terminalReadiness.epoch))
 if s.last then assert(type(terminalEpoch)=="string"and terminalEpoch~="UNKNOWN","terminal has no actual captured epoch")end
 if s.last and not seenTerminal[terminalEpoch]then
  seenTerminal[terminalEpoch]=true;local t=copy(s.last);terminals[#terminals+1]={at=now,correlationEpoch=terminalEpoch,terminal=t}
  local terminalScene=type(t.rehearsal)=="table"and t.rehearsal.technique or t.rehearsal
  local row=assert(seenClasses[terminalEpoch],"terminal does not match captured active class")
  assert(row.scene==terminalScene,"terminal technique differs from captured class")
  row.endedAt=now;row.state=t.state;row.cleanup=t.cleanupComplete;row.rounds=t.completedRounds;row.cycles=t.completedCycles
  if t.state=="FINISHED"then
   assert(t.cleanupComplete and t.completedRounds>=4 and t.completedCycles>=2,"class credited without final role cycles and cleanup")
   if t.pairSessions then for _,v in ipairs(t.pairSessions)do local x=assert(v.last);assert(x.state=="FINISHED"and x.cleanupComplete and x.completedRounds>=4 and x.completedCycles>=2,"one station incomplete")end end
  end
 end
 fixture_diagnostic={at=now,clock=world.clock,shift=copy(st),active=s.active and{state=s.active.state,rehearsal=s.active.rehearsal,completedRounds=s.active.completedRounds,completedCycles=s.active.completedCycles,epoch=s.active.epoch},last=s.last and{state=s.last.state,reason=s.last.reason,cleanup=s.last.cleanupComplete,rehearsal=s.last.rehearsal,rounds=s.last.completedRounds,cycles=s.last.completedCycles},classes=copy(classes),prepareEvents=copy(prepareEvents),fullCount=fullCount,coreActors={}}
 for id,a in pairs(world.actors)do fixture_diagnostic.coreActors[id]={state=a.state,duty=a.duty,available=a.available,owner=a.activityOwner,hunger=a.needs.hunger,unserved=copy(a.unservedNeeds)}end
 return s
end
local s=inspect()
while now<6000 do
 local a=active();now=now+(a and .05 or 5)
 if not gateReleased and now>=120 then
  if scenario=="reservation_gate"then world.assemblyReservation=nil
  elseif scenario=="urgent_needs_gate"then for _,x in pairs(world.actors)do x.needs.hunger=20 end
  elseif scenario=="night_gate"then clockBase=7*3600-now end
  gateReleased=true
 end
 if scenario=="late_recruit_and_paces"and not lateAdded and #terminals>=1 and not active()then
  for id=5,6 do actors[id]={x=10+id,y=0,z=-20,staff=100+id}end;present=6;lateAdded=true
 end
 for id,m in pairs(arrivals)do
  local f=math.min(1,(now-m.issuedAt)/(m.due-m.issuedAt));local p=actors[id]
  p.x=m.from.x+(m.target.x-m.from.x)*f;p.y=m.from.y+(m.target.y-m.from.y)*f;p.z=m.from.z+(m.target.z-m.from.z)*f
  if f==1 then if m.scene and approaches[id]then approaches[id].arrivedAt=now end;arrivals[id]=nil end
 end
 for i=#pending,1,-1 do local e=pending[i];if e.due<=now+.0000001 then
  table.remove(pending,i);local cb=handler(e.id);local rec=played[e.command]
  if cb and rec then
   local skip=(scenario=="missing_end"and not missed and not rec.hold and rec.id==2)
    or(scenario=="punch_missing_full"and not faultInjected and rec.scene=="punch_counter"and not rec.hold)
    or(scenario=="punch_missing_hold"and not faultInjected and rec.scene=="punch_counter"and rec.hold)
   if skip then missed=true;faultInjected=true
   else
    if scenario=="punch_callbacks"and rec.scene=="punch_counter"then
     local before=#assert(leafFor(e.id)).sceneEnds
     cb(e.id,0,-987654)
     local other;for id in pairs(punchHolds)do if id~=e.id then other=id;break end end
     if other and handler(other)then handler(other)(other,0,e.command)end
     if lastDelivered[e.id]then cb(e.id,0,lastDelivered[e.id])end
     assert(#assert(leafFor(e.id)).sceneEnds==before,"wrong/stale/other-actor callback accepted")
    end
    callbackDeliveries[#callbackDeliveries+1]={actor=e.id,command=e.command,at=now,kind="matching"}
    cb(e.id,0,e.command);rec.deliveredAt=rec.deliveredAt or now;rec.firstDeliveredAt=rec.firstDeliveredAt or now;callbackCount=callbackCount+1
    if scenario=="punch_callbacks"and rec.scene=="punch_counter"then
     local before=#assert(leafFor(e.id)).sceneEnds;cb(e.id,0,e.command)
     assert(#assert(leafFor(e.id)).sceneEnds==before,"duplicate callback accepted")
     duplicates[#duplicates+1]={id=e.id,command=e.command,due=now+.1}
    end
    lastDelivered[e.id]=e.command
    if scenario=="punch_walked_recovery"and not faultInjected and rec.scene=="punch_counter"and not rec.hold then actors[e.id].x=actors[e.id].x+.12;faultActor=e.id;faultInjected=true end
   end
  end
 end end
 for i=#duplicates,1,-1 do local e=duplicates[i];if e.due<=now then table.remove(duplicates,i);local cb=handler(e.id);if cb then cb(e.id,0,e.command);callbackDeliveries[#callbackDeliveries+1]={actor=e.id,command=e.command,at=now,kind="duplicate_later"}end end end
 if faultActor and punchFulls[faultActor]and now>=punchFulls[faultActor].issuedAt+.5 and not faultInjected then
  if scenario=="punch_foreign_native"then info[faultActor].activityOwner="FOREIGN";foreignActor=faultActor;foreignAt=now;faultInjected=true
  elseif scenario=="punch_foreign_logical"then world.actors[faultActor].activityOwner="FOREIGN";foreignActor=faultActor;foreignAt=now;faultInjected=true
  elseif scenario=="punch_replaced_staff"then actors[faultActor].staff=999;foreignActor=faultActor;foreignAt=now;faultInjected=true
  elseif scenario=="punch_muster"then api.HoldForMuster();musterRequested=true;faultInjected=true end
 end
 if musterRequested and not musterIssued and active()and api.HoldForMuster()then
  api.Stop("scheduled muster");applyOrders(Core.Request(world,{kind="muster",reason="offline caller priority"},world.clock,now));musterIssued=true
 end
 if now>=nextUpdate-.0000001 then
  soldiers.Update({inGame=true,missionCanStart=true},now)
  roster=soldiers.GetRoster();applyOrders(Core.SyncRoster(world,roster,now))
  local clock=(clockBase+now)%86400
  applyOrders(Core.Step(world,clock,now,observations()))
  if not suspendUntil or now>=suspendUntil then api.Update(roster,observations())end;nextUpdate=now+.25
 elseif api.kickHandoffPending and(not suspendUntil or now>=suspendUntil)then api.AdvanceCompletedKickAction()end
 s=inspect()
 if scenario=="nonlocal_gate"and now>=120 then assert(not s.active and fullCount==0 and s.shiftTraining.completedClasses==0,"off-platform soldier admitted to local class");break end
 if not available and now>=120 then assert(not s.active and fullCount==0,"baseline unexpectedly started shift classes");break end
 if negativePunch and #terminals>=2 then
  assert(faultInjected and s.shiftTraining.completedClasses==1 and s.shiftTraining.nextScene=="punch_counter","incomplete punch credited or wrong fault")
  if foreignActor then for _,write in ipairs(foreignWrites)do assert(not write.cqcOrigin,"CQC wrote to foreign/replaced actor: "..write.trace)end;assert(not s.last.cleanupComplete,"foreign/replaced cleanup falsely complete")end
  if scenario=="punch_muster"then assert(musterIssued and s.last.completedRounds==1,"muster did not finish exactly the current round")end
  break
 end
 if scenario=="missing_end"and #terminals>0 then assert(s.shiftTraining.completedClasses==0 and s.shiftTraining.nextScene=="arm_check_cycle","failed class advanced rotation");break end
 if available and s.shiftTraining.completedClasses==4 and not s.active then break end
end
if available and not negativePunch and scenario~="missing_end"and scenario~="nonlocal_gate"then
 assert(s.shiftTraining.completedClasses==4 and s.shiftTraining.mode=="off"and not s.active,"four-class trial did not finish: "..tostring(s.shiftTraining.lastReason))
 local want={"arm_check_cycle","punch_counter","kick_cycle","grounded_counter"};assert(#classes==4,"wrong class census")
 for i,row in ipairs(classes)do assert(row.scene==want[i]and row.state=="FINISHED"and row.cleanup,"wrong/incomplete class")
  if i>1 then assert(row.at-classes[i-1].endedAt>=1199.999,"class started before1200-second spacing")end
 end
 if scenario=="late_recruit_and_paces"then
  assert(lateAdded,"recruit did not enter through actual discovery")
  local count=0;for _,p in ipairs(classes[2].participants)do if p.id==5 or p.id==6 then count=count+1 end end
  assert(count==2,"new least-trained recruits were not selected next")
 end
end
assert(#prepareEvents==0,"shift origin called manual Core.PrepareActivity")
if active()then api.Stop("offline shift fixture complete")end
io.open=oldOpen
local ledger={};for _,row in pairs(played)do ledger[#ledger+1]=copy(row)end;table.sort(ledger,function(a,b)return a.issuedAt==b.issuedAt and a.command<b.command or a.issuedAt<b.issuedAt end)
return{callbackLedger=ledger,callbackDeliveries=callbackDeliveries,foreignWrites=foreignWrites,faultInjected=faultInjected,foreignAt=foreignAt,musterIssued=musterIssued,supported=available,classes=classes,terminals=terminals,shift=copy(s.shiftTraining),commands=commands,providerEvents=providerEvents,fullCommands=fullCount,holdCommands=holdCount,callbacks=callbackCount,lateRecruit=lateAdded,changes=notes,native=false,positionModel="navigation anchor plus explicit engine override, simulated route interpolation; no skeletal oracle",updateCadence={activeEngineStep=.05,controller=.25,idle=5},fixtureDirectPerClassStartCalls=0,prepareActivityCalls=prepareEvents}