-- Inlined inside Start: ordinary identity/lease, provider and message registry are retained.
local arm
if r.scene == "arm_check_cycle" then
 assert(armChild and armProfile.registered, "arm cycle needs checked registered resources")
 arm = {issued={}};r.armAdapter=arm
 local stationNumber = counterOptions.station
 local marks = armProfile.stations[stationNumber].marks
 r.armCycle = {schema="arm-cycle-native-v1", version=armProfile.version, station=stationNumber, epoch=r.epoch,
  profile=armProfile.provenance, physicalActors={}, starts={}, ends={}, setupHolds={},
  continuations={}, walkedRecoveries={}, callbacks={}, cleanup={}, nativeContinuityVerified=false,
  actualYaw="UNKNOWN_NOT_QUERIED"}
 local evidence = r.armCycle
 local function own(a)
  local actor=world.actors[a.id]
  assert(same(a) and actor==a.logicalActor and actor.name==a.identity
   and actor.activityOwner==r.epoch and a.info.activityOwner==r.epoch
   and a.info.lifeControlled==true, "arm participant identity or lease changed")
  return actor
 end
 local function item(a,round)
  return armProfile.rounds[((round-1)%2)+1][a.armSide]
 end
 local function mark(a)return marks[a.armSide=="a" and 1 or 2]end
 local function point(m)return {x=m.xyz[1],y=m.xyz[2],z=m.xyz[3]}end
 local function shapeReady()
  local aa=evidence.physicalActors.a;local bb=evidence.physicalActors.b
  if not aa or not bb then return false end
  local a,b=r.byId[aa.id],r.byId[bb.id]
  local p,q=a.observedPosition,b.observedPosition
  if not p or not q then return false end
  local dx,dz=q.x-p.x,q.z-p.z
  local mx,mz=marks[2].xyz[1]-marks[1].xyz[1],marks[2].xyz[3]-marks[1].xyz[3]
  return (dx-mx)^2+(dz-mz)^2<=.01^2 and math.abs(q.y-p.y)<=.01
 end
 local function currentEnd(a,e)
  local motion=a.lastMotion
  return e and e.id==a.id and e.staff==a.staff and e.identity==a.identity and e.epoch==r.epoch
   and e.round==r.session.roundSerial-1 and e.path==item(a,e.round).path
   and motion and not motion.disabled and motion.commandId==e.commandId and motion.path==e.path
   and e.motionRequests==a.motionRequests and a.motionOwned==true
 end
 function arm.Arrange(round,leases,places,mode)
  assert(mode=="parallel" and #round==1, "arm cycle requires one fixed pair per child")
  local firstAssembly=not r.stations;local previous={}
  if not firstAssembly then
   assert(port.ContextSafe(),"arm exchange context changed")
   for _,a in ipairs(r.actors)do
    local actor=own(a);local ended=a.roleEndProof
    assert(not policy.UrgentNeed(actor,world.config.deferUnboundNeeds),"arm urgent need")
    assert(a.ended==true and currentEnd(a,ended),"arm missing previous real round end")
    local live=position(a.id);local expected=point(mark(a))
    assert(nearMark(live,expected,1.25,.25),"arm participant left the station")
    previous[a.id]={ended=diagnosticCopy(ended,0),anchor=copyPoint(a.armAnchor),live=live}
   end
  end
  local pair=round[1];local first=pair.reverse and pair.receiver or pair.initiator
  local second=pair.reverse and pair.initiator or pair.receiver
  r.stations=r.stations or {};local station=r.stations[1]
  if not station then station={first=first,second=second};r.stations[1]=station end
  assert(station.first==first and station.second==second,"arm physical partners changed")
  local active={initiator=pair.initiator,receiver=pair.receiver,slot=1,sourceSlot=stationNumber,
   reverse=pair.reverse,anchor=point(marks[1]),heading=marks[1].heading}
  r.pairs={active};setPhase(r,firstAssembly and "assembling" or "practising")
  for index,id in ipairs({station.first,station.second})do
   local a=r.byId[id];own(a);local side=index==1 and "a" or "b";local m=marks[index]
   if a.armSide then assert(a.armSide==side,"arm physical side changed")end
   a.armSide=side;a.armHeading=m.heading;a.pair=active;a.armRound=r.session.roundSerial
   evidence.physicalActors[side]={id=a.id,staff=a.staff,identity=a.identity,side=side,station=stationNumber,epoch=r.epoch,model="UNKNOWN_NOT_OBSERVED",
    route=m.name,routePoint=0,standingNode=1,registeredMark=point(m),requestedHeading=m.heading}
   local target={};for k,v in next,layout.gather.sites[1].formations["2"][index]do target[k]=v end
   target.x,target.y,target.z=m.xyz[1],m.xyz[2],m.xyz[3]
   target.route=m.name;target.routePoint=0;target.point=nil;target.standingNode=1;a.target=target
   local old=previous[id]
   a.armPriorEnd=old and old.ended or nil;a.armContinueEnd=a.armPriorEnd;a.armPreviousAnchor=old and old.anchor or nil
   a.armWalk=nil;a.armArrival=nil;a.armAdmission=nil;a.armSetup=nil
   a.prepared=false;a.prepareEndProof=nil;a.ended=false;a.played=false;a.sceneExit=nil
   a.roleEndProof=nil;a.roleExchangeRound=nil
   a.expectedNeutralAnchor=copyPoint(old and old.anchor or target)
   a.alignCommand=InfCore.StrCode32(epoch..":align:"..r.session.roundSerial..":"..id)
   if firstAssembly then
    request(a,{id="SpecialAction",action="PlayMotion",isDisable=true});a.motionOwned=false
    assert(soldiers.ApplyLifeAction({actor=id,kind="move",target=target},world.realNow)~=false,
     "arm approach route refused")
    a.armState="walking";r.assemblyMoves=(r.assemblyMoves or 0)+1
   elseif nearMark(old.live,old.anchor,.005,.01) and nearMark(old.live,target,.02,.025)then
    a.motionStage="arm_continued";a.armState="continued"
   else a.armContinueEnd=nil;a.motionStage="arm_return_needed";a.armState="needs_walk" end
  end
  return true
 end
 function arm.Observe(a,actor,p,phase,life,status,supported)
  local allowed=status~=TppGameObject.NPC_STATE_DISABLE and life==TppGameObject.NPC_LIFE_STATE_NORMAL
  local aligned=false
  if phase=="align" and allowed and supported and a.target and nearMark(p,a.target,.02,.025)then
   if a.armContinueEnd and currentEnd(a,a.armContinueEnd) and nearMark(p,a.armPreviousAnchor,.005,.01)then
    aligned=shapeReady()
    if aligned then a.armAdmission={kind="completed_round_at_own_mark",previousEnd=diagnosticCopy(a.armContinueEnd,0)}end
   elseif a.prepared==true and a.prepareEndProof and a.prepareEndProof.epoch==r.epoch
    and a.prepareEndProof.round==r.session.roundSerial and a.prepareEndProof.commandId==a.alignCommand
    and a.motionStage=="prepare" and a.lastMotion and not a.lastMotion.disabled
    and a.lastMotion.commandId==a.alignCommand and a.lastMotion.path==item(a,r.session.roundSerial).holdPath then
    aligned=shapeReady()
    if aligned then a.armAdmission={kind="real_setup_hold_end",setupCommandId=a.alignCommand,
     setupReceivedAt=a.prepareEndProof.receivedAt,previousEnd=a.armPriorEnd and diagnosticCopy(a.armPriorEnd,0)or nil,walkedRecovery=a.armWalk and diagnosticCopy(a.armWalk,0)or nil}end
   end
   if aligned then a.armAdmission.observedAt=raw();a.armAdmission.update=r.neutralUpdateSerial
    a.armAdmission.position=copyPoint(p)else a.armAdmission=nil end
  elseif phase=="align"then a.armAdmission=nil end
  if phase=="recover" and a.ended then
   assert(nearMark(p,a.target,1.25,.25),"arm ended outside its own station")
   a.sceneExit=copyPoint(p)
   if a.roleEndProof then a.roleEndProof.reportedPosition=copyPoint(p)
    a.roleEndProof.sourceTerminal=formation.ScenePoint(a.armAnchor,a.armHeading,item(a,r.session.roundSerial).finish)
    a.roleEndProof.positionBasis=nearMark(p,a.armAnchor,.02,.025)and"own_mark"or"displaced_within_station"end
  end
  local result={identity=a.identity,available=allowed,supported=supported or(phase=="align"and not a.played),
   aligned=aligned==true,recovered=a.ended==true and supported,armAdmission=aligned and a.armAdmission.kind or nil}
  diagnosticTry(r,completeReadinessObservation,r,a,phase,p,a.target,result,supported)
  return result
 end
 function arm.AlignUpdate()
  if r.session.state~="ALIGNING"then return end
  for _,a in ipairs(r.actors)do
   own(a)
   if not a.armContinueEnd and not a.prepared and not a.armSetup then
    local p=position(a.id)
    if a.armState=="needs_walk"then
     local walk={id=a.id,staff=a.staff,identity=a.identity,side=a.armSide,round=r.session.roundSerial,
      route=a.target.route,routePoint=0,standingNode=1,from=copyPoint(p),issuedAt=raw(),priorEndCommandId=a.armPriorEnd and a.armPriorEnd.commandId or nil,priorEndReceivedAt=a.armPriorEnd and a.armPriorEnd.receivedAt or nil}
     a.armWalk=walk;evidence.walkedRecoveries[#evidence.walkedRecoveries+1]=walk
     request(a,{id="SpecialAction",action="PlayMotion",isDisable=true});a.motionOwned=false
     assert(soldiers.ApplyLifeAction({actor=a.id,kind="move",target=a.target},world.realNow)~=false,
      "arm recovery route refused");a.armState="walking";a.motionStage="arm_return_walk"
    end
    if nearMark(p,a.target,.02,.025)then
     local last=a.armArrival;a.armArrival=copyPoint(p)
     if last and nearMark(p,last,.002,.002)then
      local resource=item(a,r.session.roundSerial);a.armAnchor=copyPoint(p);a.expectedNeutralAnchor=copyPoint(p)
      a.motionOwned=true;a.motionStage="prepare";a.info.target=nil
      local record={id=a.id,staff=a.staff,identity=a.identity,side=a.armSide,station=stationNumber,
       round=r.session.roundSerial,path=resource.holdPath,bodySha256=resource.holdSha256,
       commandId=a.alignCommand,kind="setup",frames=6,walkedRecovery=a.armWalk and diagnosticCopy(a.armWalk,0)or nil}
      assert(not arm.issued[a.alignCommand],"arm setup command reused")
      a.armSetup=record;arm.issued[a.alignCommand]=record;evidence.setupHolds[#evidence.setupHolds+1]=record
      if a.armWalk then a.armWalk.arrived=copyPoint(p);a.armWalk.settledAt=raw()end
      request(a,{id="SpecialAction",action="PlayMotion",path=resource.holdPath,autoFinish=false,override=true,
       enableMessage=true,enableFinishInterrupted=false,enableGravity=false,enableCollision=false,
       interpFrame=6,startFrame=0,startPos=Vector3(p.x,p.y,p.z),startRot=a.armHeading,commandId=a.alignCommand},record)
     end
    else a.armArrival=nil end
   end
  end
 end
 function arm.Play(id,identity,role,partner,command)
  local a=r.byId[id];own(a);local admission=assert(a.armAdmission,"arm play lacks observed admission")
  assert(admission.update==r.neutralUpdateSerial and shapeReady(),"arm alignment changed before playback")
  local resource=item(a,r.session.roundSerial);local previous=a.lastMotion
  if admission.kind=="completed_round_at_own_mark"then
   assert(currentEnd(a,admission.previousEnd) and previous.startRot==a.armHeading,
    "arm continuation lost previous physical frame")
  else assert(a.prepared and a.prepareEndProof.commandId==a.alignCommand and previous.commandId==a.alignCommand
    and previous.path==resource.holdPath,"arm setup did not really end")end
  local p=copyPoint(a.observedPosition)
  assert(nearMark(p,a.target,.02,.025) and nearMark(p,admission.position,.002,.002),"arm actor moved before play")
  local record={id=id,staff=a.staff,identity=identity,side=a.armSide,station=stationNumber,epoch=r.epoch,
   round=r.session.roundSerial,role=role,path=resource.path,bodySha256=resource.sha256,frames=290,holdPath=resource.holdPath,holdSha256=resource.holdSha256,
   commandId=command,kind="full",admission=diagnosticCopy(admission,0),phaseDeadline=r.session.phaseDeadline,
   priorEndCommandId=admission.previousEnd and admission.previousEnd.commandId or nil,
   priorEndReceivedAt=admission.previousEnd and admission.previousEnd.receivedAt or nil,
   requestedHeading=a.armHeading,registeredMark=point(mark(a))}
  assert(not arm.issued[command],"arm round command reused")
  local continuation
  if admission.kind=="completed_round_at_own_mark"then
   continuation={id=id,staff=a.staff,identity=identity,side=a.armSide,station=stationNumber,
    round=r.session.roundSerial,priorEndCommandId=record.priorEndCommandId,
    priorEndReceivedAt=record.priorEndReceivedAt,nextCommandId=command,path=resource.path}
   evidence.continuations[#evidence.continuations+1]=continuation
  end
  arm.issued[command]=record;evidence.starts[#evidence.starts+1]=record
  a.armStart=record;a.armAnchor=copyPoint(p);a.expectedNeutralAnchor=copyPoint(p)
  a.command=command;a.ended=false;a.played=true;a.prepared=false;a.motionOwned=true;a.info.target=nil
  a.motionStage="arm_round";a.armContinueEnd=nil
  setPhase(r,"practising")
  request(a,{id="SpecialAction",action="PlayMotion",path=resource.path,startPos=Vector3(p.x,p.y,p.z),
   startRot=a.armHeading,autoFinish=false,override=true,enableMessage=true,enableFinishInterrupted=false,
   enableGravity=false,enableCollision=false,interpFrame=0,startFrame=0,commandId=command},record)
  record.nextSentAt=record.sentAt
  if continuation then continuation.nextSentAt=record.sentAt end
  return true
 end
 function arm.Receive(a,id,command)
  local now=raw();local issued=arm.issued[command]
  local event={id=id,staff=a.staff,identity=a.identity,commandId=command,receivedAt=now,
   round=r.session.roundSerial,accepted=false,issuedRound=issued and issued.round or nil,
   path=issued and issued.path or nil,kind=issued and issued.kind or"unrelated"}
  if #evidence.callbacks<128 then evidence.callbacks[#evidence.callbacks+1]=event
   else evidence.droppedCallbacks=(evidence.droppedCallbacks or 0)+1 end
  if not issued or issued.id~=id or issued.identity~=a.identity or issued.staff~=a.staff then event.reason="unrelated_actor_or_command";return end
  if issued.acceptedAt then event.reason="duplicate";return end
  if issued.round~=r.session.roundSerial then event.reason="stale_round";return end
  own(a);local motion=a.lastMotion
  if not motion or motion.disabled or motion.commandId~=command or motion.path~=issued.path
   or a.motionRequests~=issued.motionRequests or now<motion.sentAt
   or now>=r.session.phaseDeadline then event.reason="request_or_deadline_changed";return end
  a.lastEnd={commandId=command,receivedAt=now,stage=a.motionStage}
  if issued.kind=="setup" and command==a.alignCommand and a.motionStage=="prepare" and not a.prepared then
   a.prepareEndProof={epoch=r.epoch,round=r.session.roundSerial,commandId=command,stage="prepare",receivedAt=now}
   a.prepared=true;issued.ackedAt=now
  elseif issued.kind=="full" and a.armStart==issued and a.motionStage=="arm_round" and not a.ended
   and r.session.state=="PLAYING" and r.session.OnEnd(id,command)then
   a.ended=true;a.motionStage="scene_ended"
   local ended={id=id,staff=a.staff,identity=a.identity,slot=1,side=a.armSide,role=issued.role,
    epoch=r.epoch,round=r.session.roundSerial,path=issued.path,bodySha256=issued.bodySha256,
    commandId=command,sentAt=motion.sentAt,receivedAt=now,motionRequests=a.motionRequests}
   a.roleEndProof=ended;r.sceneEnds[#r.sceneEnds+1]=ended;evidence.ends[#evidence.ends+1]=ended
   if r.session.pendingActionHandoff then api.kickHandoffPending=true
    if counterOptions.Pending then counterOptions.Pending()end end
  else event.reason="stage_changed";return end
  event.accepted=true;issued.acceptedAt=now;r.events=r.events+1
 end
end
