-- Engine adapter for the shared daily-life core. NPCs only; no player input/camera control.
local this={updateRate=0,execState={nextUpdate=0}}
this.registerMenus={"npcLifeMenu"}
this.npcLifeMenu={parentRefs={"InfMenuDefs.inMissionMenu","NpcTraining.npcTrainingMenu"},options={
 "NpcLife.MusterNow","NpcLife.GatherNow","NpcLife.ToiletQueue","NpcLife.ShowerQueue","NpcLife.RoamNow","NpcLife.ToggleAutonomy"}}
this.langStrings={eng={npcLifeMenu="Mother Base daily life",musterNow="Muster now (size follows population)",gatherNow="Gather together",
 toiletQueue="Line up: toilet prototype",showerQueue="Line up: real shower doorway",roamNow="Dismiss and roam",toggleAutonomy="Toggle personal routines"},
 help={eng={npcLifeMenu="Shared needs, roles and daily activities. Facility pads are temporary prototype locations."}}}
local core,layout,world,registry,registryApi
local providers={}
local serviceApi,serviceCatalog,legacyFacilities,serviceStatus,nextServiceRefresh=nil,nil,nil,{},0
local servicePilot,lastPilot
local hierarchyApi,hierarchy
local cqcTraining
local conversations={};local nextHierarchy=0;local nextDialogue=0;local dialogueHistory={}
function this.RegisterProvider(key,adapter)providers[key]=adapter;if registry then registryApi.AddProvider(registry,key,adapter)end end
local restoreCommander=false
local nextUpdate,nextSave,nextPublish,lastNow=0,0,0,0
local errors={}
local lastCommand,lastCommandError="none",""
-- Ignore commands from an earlier run/reload; only a new command id is executed.
local previousCommand=io.open(InfCore.paths.mod.."nlab_life_command.txt","r")
if previousCommand then
 local data=previousCommand:read("*a");previousCommand:close()
 lastCommand=data:match("^([%w_%-]+)%s+")or "none"
end
local function serializedScalarText(value)
 -- Lua 5.1 tostring can round large staff IDs. These integers are exact in a double.
 if type(value)=="number" and (value>=1e14 or value<=-1e14)
  and math.abs(value)<=9007199254740991 and value==math.floor(value) then
  return string.format("%.0f",value)
 end
 return tostring(value)
end
local function serialize(v,lua)
 local t=type(v)
 if t=="nil"then return lua and "nil"or "null"end
 if t=="boolean"or t=="number"then return serializedScalarText(v)end
 if t=="string"then
  if lua then return string.format("%q",v)end
  return '"'..v:gsub('\\','\\\\'):gsub('"','\\"'):gsub('\n','\\n'):gsub('\r','\\r'):gsub('\t','\\t')..'"'
 end
 if t~="table"then return serialize(tostring(v),lua)end
 local count,max=0,0;local array=true
 for k in pairs(v)do count=count+1;if type(k)~="number"or k<1 or k%1~=0 then array=false else max=math.max(max,k)end end
 array=array and max==count
 local rows={}
 if array then for i=1,count do rows[#rows+1]=serialize(v[i],lua)end
 else for k,val in pairs(v)do rows[#rows+1]=(lua and "["..serialize(k,true).."]="or serialize(serializedScalarText(k),false)..":")..serialize(val,lua)end end
 return (lua and "{"or(array and "["or "{"))..table.concat(rows,",")..(lua and "}"or(array and "]"or "}"))
end
local function write(path,data)local f=io.open(path,"w");if f then f:write(data);f:close();return true end;return false end
local function active()return vars.missionCode==30050 and MotherBaseStage.GetCurrentCluster()<7 end
local function save()
 if world then local saved=core.Save(world);if NpcIHStaff then saved.ihStaff=NpcIHStaff.Save()end;write(InfCore.paths.mod.."nlab/life-save.lua","return "..serialize(saved,true))end
 if hierarchy then write(InfCore.paths.mod.."nlab/native-ranks.lua","return "..serialize(hierarchyApi.Save(hierarchy),true))end
end
local function apply(actions,now)
 for _,action in ipairs(actions)do
  if cqcTraining then cqcTraining.CancelForAction(action)end
  local ok,e=pcall(registryApi.Apply,registry,action,now)
  if not ok and #errors<32 then errors[#errors+1]=tostring(e)end
 end
end
local function serviceContext()
 local cluster=MotherBaseStage.GetCurrentCluster()+1
 return {missionCode=vars.missionCode,normalSlot=gvars.usingNormalMissionSlot==true,
  cluster=cluster,completedGrade=TppLocation.GetMbStageClusterGrade(cluster),
  layoutCode=MotherBaseStage.GetCurrentLayout(),routeHashValidated=serviceCatalog.routeHashValidated==true,
  validatedRoutes=serviceCatalog.validatedRoutes or{},
  ready=not MotherBaseStage.IsLoading()and not MotherBaseStage.IsActivating()}
end
-- Service locations are resolved at low frequency from completed native platforms.
-- The private catalog contains owned-game route coordinates; it is not distributed.
local function refreshServices(now,force)
 if not serviceApi or not layout or(not force and now<nextServiceRefresh)then return end
 nextServiceRefresh=now+2
 local ok,definitions,status=pcall(function()
  local context=serviceContext()
  local defs,status=serviceApi.Build(context,serviceCatalog)
  if servicePilot then
   context.validationMode=true
   local candidates,candidateStatus=serviceApi.Build(context,serviceCatalog)
   local cfg=candidates[servicePilot.key]
   assert(cfg and cfg.enabled,"pilot binding became unavailable")
   cfg.allowActors={[servicePilot.actor]=true};cfg.travelTimeoutReal=servicePilot.deadline-servicePilot.started
   defs[servicePilot.key]=cfg
   status.productionEnabledCount=status.enabledCount
   status.enabledCount=status.enabledCount+1;status.ready=true;status.validationMode=true
   status.reason="One-actor controlled service pilot; production validation unchanged"
   status.facilities[servicePilot.key]=candidateStatus.facilities and candidateStatus.facilities[servicePilot.key]or{enabled=true,bindingState="validation_only"}
  end
  return defs,status
 end)
 if not ok then
  if #errors<32 then errors[#errors+1]="service bindings: "..tostring(definitions)end
  definitions={};status={enabled=false,reason="native service context unavailable"}
 end
 serviceStatus=status or {}
 local merged={};for key,value in pairs(legacyFacilities or{})do merged[key]=value end
 for key,value in pairs(definitions or{})do merged[key]=value end
 if world then apply(core.SyncFacilities(world,merged,now),now)else layout.facilities=merged end
end
local function initialize(now)
 if world then return true end
 if not active()then return false end
 if NpcIHStaff then local ok,e=pcall(NpcIHStaff.Capture,now);if not ok and #errors<32 then errors[#errors+1]="IH staff: "..tostring(e)end end
 registryApi=assert(loadfile(InfCore.paths.mod.."nlab/NpcRegistry.lua"))()
 registry=registryApi.Create()
 if NpcCivilians then registryApi.AddProvider(registry,"civilians",NpcCivilians)end
 if NpcSoldiers then registryApi.AddProvider(registry,"soldiers",NpcSoldiers)end
 if NpcIHStaff then registryApi.AddProvider(registry,"ih_staff",NpcIHStaff)end
 for key,adapter in pairs(providers)do registryApi.AddProvider(registry,key,adapter)end
 local roster=registryApi.Collect(registry);if #roster==0 then return false end
 core=assert(loadfile(InfCore.paths.mod.."nlab/NpcLifeCore.lua"))()
 layout=assert(loadfile(InfCore.paths.mod.."nlab/LifeLayout.lua"))()
 local saved
 local fn=loadfile(InfCore.paths.mod.."nlab/life-save.lua")
 if fn then local ok,s=pcall(fn);if ok then saved=s end end
 if NpcIHStaff then NpcIHStaff.Restore(saved and saved.ihStaff);NpcIHStaff.Capture(now);roster=registryApi.Collect(registry)end
 local profile=assert(loadfile(InfCore.paths.mod.."nlab/StaffConfig.lua"))()
 layout.nativeMode=profile.nativeMode;layout.version="0.1.21";layout.autonomousDuties=true
  layout.strictNativeObservations=profile.nativeMode;layout.deferUnboundNeeds=profile.nativeMode
  layout.allowConcurrentLocalServices=true;legacyFacilities=layout.facilities
  local bindingFn=loadfile(InfCore.paths.mod.."nlab/NativeServiceBindings.lua")
  local dataFn=loadfile(InfCore.paths.mod.."nlab/NativeServiceData.lua")
  if bindingFn and dataFn then
   local ok,api=pcall(bindingFn);local dataOk,catalog=pcall(dataFn)
   if ok and dataOk then serviceApi=api;serviceCatalog=catalog
   elseif #errors<32 then errors[#errors+1]="native service module/catalog could not load"end
  end
  refreshServices(now,true)
 hierarchyApi=assert(loadfile(InfCore.paths.mod.."nlab/NativeHierarchy.lua"))()
 local hf=loadfile(InfCore.paths.mod.."nlab/native-ranks.lua");local hs;if hf then local ok,v=pcall(hf);if ok then hs=v end end
 hierarchy=hierarchyApi.Create(hs)
 world=core.Create(layout,roster,TppClock.GetTime("number"),saved);world.realNow=now;apply(world.actions,now)
 local trainingApi=assert(loadfile(InfCore.paths.mod.."nlab/NativeCqcTraining.lua"))()
 local proof=assert(loadfile(InfCore.paths.mod.."nlab/CqcTrainingProof.lua"))()
 cqcTraining=trainingApi.Create(core,world,layout,NpcSoldiers,proof)
 if restoreCommander then
  restoreCommander=false
  local c=layout.muster.commander
  TppPlayer.Warp{pos={c.x,c.y,c.z},rotY=c.commanderYawDegrees}
  vars.playerCameraRotation[0]=c.cameraPitch;vars.playerCameraRotation[1]=c.cameraYaw
 end
 TppClock.Start();nextSave=now+30
 return true
end
-- Private Command 1 fixture test. Start only after an observed doorway arrival.
local showerFixtureTrial
local function showerContextReady()
 return vars.missionCode==30050 and gvars.usingNormalMissionSlot==true
  and MotherBaseStage.GetCurrentCluster()==0 and MotherBaseStage.GetCurrentLayout()==3
  and not MotherBaseStage.IsLoading() and not MotherBaseStage.IsActivating()
end
local function sameShowerVisitor(trial)
 local actor=world and world.actors[trial.actor]
 if actor and actor.name==trial.name and actor.nativeStaffId==trial.staff then return actor end
end
local function finishShowerFixtureTrial(reason,now,canControl)
 local trial=showerFixtureTrial
 if not trial or not trial.active then return end
 trial.active=false
 trial.reason=reason
 trial.endedAt=now
 if trial.listener then
  trial.listenerDetached,trial.listenerConflicts=trial.listener.Detach()
  trial.listener=nil
 end
 local actor=sameShowerVisitor(trial)
 if canControl and actor then
  if trial.playAttempted and not trial.correlatedEnd then
   trial.cancelReturned=pcall(GameObject.SendCommand,actor.id,{id="SpecialAction",action="PlayMotion",isDisable=true})
  end
  local actions=core.EndShowerFixtureVisit(world,actor.id,actor.name,now)
  apply(actions,now)
  trial.returnRequested=#actions>0
 end
 nextPublish=0
end
function this.BeginShowerFixtureTrial(now)
 now=now or lastNow
 assert(world and showerContextReady() and not showerFixtureTrial,"fresh ordinary Command 1 fixture trial required")
 assert(not world.group and not world.assemblyReservation and (world.externalActivities or 0)==0 and not servicePilot,
  "finish the current shared activity")
 local training=cqcTraining and cqcTraining.Snapshot()
 assert(not(training and training.active),"training owns a current actor activity")
 local facility=assert(world.facilities.shower)
 assert(facility.config.fixtureBinding=="doorway_only" and not facility.blocked,"unblocked shower doorway required")
 local actor=assert(world.actors[assert(facility.users[1],"no actor at the doorway")])
 local observation=assert(actor.observation)
 local entry=assert(facility.config.entry)
 assert(actor.state=="FACILITY_USE" and actor.phase=="using" and actor.facility=="shower"
  and actor.role=="soldier" and actor.pilotEligible and actor.nativeStaffId and observation.real==true
  and observation.available==true and observation.alive~=false,"ordinary soldier at the shower doorway required")
 local dx,dz=observation.x-entry.x,observation.z-entry.z
 assert(dx*dx+dz*dz<.42^2 and math.abs(observation.y-entry.y)<.4,"observed doorway arrival required")
 local observer=assert(loadfile(InfCore.paths.mod.."nlab/NativeMotionObserver.lua"))()
 local path="/Assets/tpp/motion/SI_game/fani/bodies/snap/snapswer/snapswer_s.gani"
 local trial={actor=actor.id,name=actor.name,staff=actor.nativeStaffId,active=true,start=now,deadline=now+12,
  path=path,command=InfCore.StrCode32("nlab_c1_shower_fixture_trial"),anchor={x=entry.x,y=entry.y,z=entry.z},
  observed={x=observation.x,y=observation.y,z=observation.z},samples={}}
 showerFixtureTrial=trial
 actor.phase="fixture_motion"
 actor.target=nil
 actor.serviceUntil=nil
 local gameObject=InfCore.StrCode32("GameObject")
 local function interrupted(id)
  if id==trial.actor then trial.interrupted=true end
 end
 local ok,errorText=pcall(function()
  trial.listener=observer.Attach(assert(InfMain.messageExecTable),{
   {class=gameObject,message=InfCore.StrCode32("SpecialActionEnd"),sender=trial.actor,
    handler=function(id,action,command)
     if trial.active and id==trial.actor and command==trial.command then
      trial.correlatedEnd=true
      trial.nativeEndAction=action
     end
    end},
   {class=gameObject,message=InfCore.StrCode32("Damage"),sender=trial.actor,handler=interrupted},
   {class=gameObject,message=InfCore.StrCode32("Unconscious"),sender=trial.actor,handler=interrupted},
  })
  trial.playAttempted=true
  local reply=GameObject.SendCommand(trial.actor,{id="SpecialAction",action="PlayMotion",path=path,
   autoFinish=true,override=true,enableFinishInterrupted=true,enableMessage=true,enableGravity=true,
   enableCollision=true,startPos=Vector3(entry.x,entry.y,entry.z),startRot=entry.yaw,
   commandId=trial.command,startFrame=0,interpFrame=0})
  trial.replyType=type(reply)
 end)
 if not ok then
  trial.error=tostring(errorText)
  finishShowerFixtureTrial("playback setup error",now,true)
  error(errorText)
 end
 nextPublish=0
end
function this.CancelShowerFixtureTrial(now)
 finishShowerFixtureTrial("trial cancelled",now or lastNow,showerContextReady())
end
local function updateShowerFixtureTrial(now,observations)
 local trial=showerFixtureTrial
 if not trial or not trial.active then return end
 local actor=sameShowerVisitor(trial)
 local o=observations[trial.actor]
 if o and o.real==true and #trial.samples<48 then
  trial.samples[#trial.samples+1]={elapsed=now-trial.start,x=o.x,y=o.y,z=o.z,life=o.nativeLifeStatus}
 end
 local facility=world.facilities.shower
 local valid=showerContextReady()
 if not valid or not actor or not o or o.real~=true or o.alive==false or trial.interrupted
  or not facility or facility.users[1]~=trial.actor or actor.phase~="fixture_motion" then
  finishShowerFixtureTrial("visitor or fixture interrupted",now,valid)
 elseif trial.correlatedEnd then
  finishShowerFixtureTrial("matching native action end",now,true)
 elseif now>=trial.deadline then
  finishShowerFixtureTrial("native action deadline",now,true)
 end
end
local function addShowerFixtureTrial(s)
 local trial=showerFixtureTrial
 if trial then
  local published={}
  for key,value in pairs(trial)do if key~="listener"then published[key]=value end end
  s.showerFixtureTrial=published
 end
 return s
end

function this.OnAllocateTop()finishShowerFixtureTrial("mission allocation",lastNow,false);if cqcTraining then cqcTraining.Stop("allocation");cqcTraining=nil end;if servicePilot then this.EndServicePilot("allocation",lastNow)end;save();world=nil;core=nil;layout=nil;registry=nil;serviceApi=nil;serviceCatalog=nil;legacyFacilities=nil;serviceStatus={};nextServiceRefresh=0;nextUpdate=0;nextPublish=0;errors={}end
function this.OnMissionCanStart()
 if active()and not gvars.usingNormalMissionSlot then restoreCommander=true end
end
local function refreshAssemblyReservation()
 if not world then return end
 local s=NpcIHStaff and NpcIHStaff.GetInspectionSnapshot and NpcIHStaff.GetInspectionSnapshot()
 world.assemblyReservation=s and s.reservesPad and"ih_inspection"or nil
end
function this.Command(command,now)
 now=now or lastNow
 assert(initialize(now),"daily life requires registered Mother Base staff")
 refreshAssemblyReservation()
 if command=="ih_staff_inspection"then
  assert(NpcIHStaff and NpcIHStaff.BeginInspection,"IH inspection adapter missing")
  assert(not world.group and(world.externalActivities or 0)==0 and not servicePilot,"Finish the current assembly, training or service pilot first")
  local training=cqcTraining and cqcTraining.Snapshot();assert(not(training and training.active),"Finish the CQC session first")
  NpcIHStaff.BeginInspection(now);refreshAssemblyReservation();nextPublish=0;save();return
 elseif command=="ih_staff_inspection_restore"then
  assert(NpcIHStaff and NpcIHStaff.RestoreInspection,"IH inspection adapter missing")
  NpcIHStaff.RestoreInspection(now);refreshAssemblyReservation();nextPublish=0;save();return
 end
 if command=="ih_staff_enable"or command=="ih_staff_disable"then assert(NpcIHStaff,"IH staff adapter missing");NpcIHStaff.SetAutomatic(command=="ih_staff_enable");nextPublish=0;save();return end
 if command=="ih_staff_pilot_hold"then assert(NpcIHStaff,"IH staff adapter missing");NpcIHStaff.PilotHold(now);nextPublish=0;return end
 if command=="ih_staff_pilot_return"then assert(NpcIHStaff,"IH staff adapter missing");NpcIHStaff.ReturnPilotToIH(now);nextPublish=0;return end
 local ihBody=command:match("^ih_staff_accept_([A-Z0-9_]+)$");if ihBody then assert(NpcIHStaff,"IH staff adapter missing");NpcIHStaff.AcceptNativeProof(ihBody,now);nextPublish=0;save();return end
 if command=="ih_staff_release"then assert(NpcIHStaff,"IH staff adapter missing");NpcIHStaff.ReleasePilot();nextPublish=0;return end
 local ihRole=command:match("^ih_staff_pilot_([a-z_]+)$")
 if ihRole then assert(NpcIHStaff,"IH staff adapter missing");NpcIHStaff.StartPilot(ihRole,now);nextPublish=0;return end
 if command=="cqc_shift_trial" then
  assert(cqcTraining and cqcTraining.ArmShiftTrial,"shift trial requires the four-drill Command profile")
  cqcTraining.ArmShiftTrial()
  nextPublish=0
  return
 end
 if command=="cqc"or command=="cqc_verify"or command=="cqc_four"or command=="cqc_arm_check"or command=="cqc_punch"or command=="cqc_punch_counter"or command=="cqc_kick_cycle"or command=="cqc_grounded_counter"or command=="cqc_arm_check_cycle"or command=="cqc_gun_counter"then
  local roster,observations=registryApi.Collect(registry)
  local scene=command=="cqc_gun_counter" and "gun_counter" or command=="cqc_arm_check_cycle"and"arm_check_cycle"or command=="cqc_arm_check" and "arm_check" or command=="cqc_punch" and "punch" or command=="cqc_punch_counter" and "punch_counter" or command=="cqc_kick_cycle" and "kick_cycle" or command=="cqc_grounded_counter" and "grounded_counter" or nil
  local count=(command=="cqc_four" or scene) and 4 or 6
  cqcTraining.Start(roster,observations,count,command=="cqc_verify",command~="cqc_verify",scene)
  nextPublish=0;return
 elseif command=="cqc_stop"then cqcTraining.Stop("manual cancellation");nextPublish=0;return
 elseif command=="cqc_auto"then cqcTraining.ToggleAutomatic();nextPublish=0;return end
 if cqcTraining then cqcTraining.Stop("manual routine: "..command)end
 local r={kind=command}
 if command=="toilet"or command=="shower"or command=="mess"or command=="water"or command=="bunk"then r={kind="facility",facility=command}
 elseif command=="duty"then r={kind="native_duty",duty="patrol",reason="leader assigned patrol",durationSeconds=90}
 elseif command=="guard"then r={kind="native_duty",duty="guard",reason="leader assigned guard posts",durationSeconds=120}
  elseif command=="autonomy"then r={kind="autonomy",enabled=not world.autonomousNeeds}
 elseif command=="morning_test"or command=="evening_test"then
  local seconds=command=="morning_test"and 21580 or 64780
  TppClock.SetTime(command=="morning_test"and "05:59:40"or "17:59:40")
  core.RebaseClock(world,seconds);TppClock.Start();nextPublish=0;return
 end
 apply(core.Request(world,r,TppClock.GetTime("number"),now),now)
 nextPublish=0;save()
end
function this.Request(request,now)
 now=now or lastNow;assert(initialize(now),"daily life requires registered staff")
 apply(core.Request(world,request,TppClock.GetTime("number"),now),now);nextPublish=0;save()
end

-- Explicit bounded native proof only. The ordinary catalog validation flags are never changed.
function this.BeginServicePilot(actor,service,timeout,now)
 now=now or lastNow;timeout=timeout or 300
 refreshAssemblyReservation()
 assert(not world.assemblyReservation,"IH inspection reserves the assembly pad")
 assert(not servicePilot,"service pilot already active")
 assert(world and serviceApi and serviceCatalog,"native services unavailable")
 assert(type(now)=="number"and now==now and math.abs(now-lastNow)<=1,"stale core heartbeat")
 assert(type(timeout)=="number"and timeout==timeout and timeout>=10 and timeout<=300,"invalid pilot timeout")
 assert(service=="water","only the water pilot has approved endpoint evidence")
 local context=serviceContext()
 assert(context.missionCode==30050 and context.normalSlot and context.ready and context.cluster==1 and context.layoutCode==3 and context.completedGrade>=2,"unsafe pilot context")
 assert(not(world.facilities.command_2_water and world.facilities.command_2_water.config.enabled),"water is already verified; use the ordinary service request")
 assert(not world.group,"finish the active assembly before a service pilot")
 local selected
 for _,person in ipairs(NpcSoldiers.GetRoster())do if person.id==actor and person.native~=false then selected=person;break end end
 local o=NpcSoldiers.GetObservations()[actor]
 assert(selected and selected.cluster==1 and selected.platform==1 and o and o.real==true and o.available==true and o.alive~=false,"fresh native actor unavailable")
 for _,key in ipairs({"x","y","z"})do assert(type(o[key])=="number"and o[key]==o[key]and math.abs(o[key])<math.huge,"native position unavailable")end
 local a=world.actors[actor]
 assert(a and a.name==selected.name and a.nativeStaffId==selected.nativeStaffId,"stale native identity")
 context.validationMode=true
 local defs=serviceApi.Build(context,serviceCatalog);local key="command_2_"..service
 assert(defs[key]and defs[key].enabled,"service candidate unavailable")
 servicePilot={actor=actor,name=a.name,staffId=a.nativeStaffId,key=key,started=now,deadline=now+timeout,
  autonomyNeeds=world.autonomousNeeds,autonomySocial=world.autonomousSocial}
 world.autonomousNeeds=false;world.autonomousSocial=false
 local ok,e=pcall(refreshServices,now,true)
 if not ok or not(world.facilities[key]and world.facilities[key].config.enabled)then
  this.EndServicePilot("begin failed",now);error(e or"pilot binding rejected")
 end
 nextPublish=0;return this.GetSnapshot().servicePilot
end
function this.EndServicePilot(reason,now)
 local old=servicePilot;if not old then return false end
 now=now or lastNow;servicePilot=nil
 if world then
  world.autonomousNeeds=old.autonomyNeeds;world.autonomousSocial=old.autonomySocial
  refreshServices(now,true)
  -- SyncFacilities retires an active visit. Do not dismiss a newer muster/gathering here.
 end
 lastPilot={reason=reason or"manual cleanup",ended=now};nextPublish=0;save();return true
end
local function pilotGuard(roster,observations,now)
 if not servicePilot then return end
 local p=servicePilot;local a=world.actors[p.actor];local current
 for _,person in ipairs(roster)do if person.id==p.actor then current=person;break end end
 local o=observations[p.actor]
 local safe=active()and gvars.usingNormalMissionSlot==true and MotherBaseStage.GetCurrentLayout()==3
  and not MotherBaseStage.IsLoading()and not MotherBaseStage.IsActivating()and TppLocation.GetMbStageClusterGrade(1)>=2
 if now>=p.deadline or not safe or world.group or not current or current.name~=p.name or current.nativeStaffId~=p.staffId
  or not a or a.name~=p.name or not o or o.real~=true or o.available~=true or o.alive==false then
  this.EndServicePilot(now>=p.deadline and"pilot timeout"or"pilot context or actor interrupted",now)
 end
end
local function addPilotStatus(s)
 if servicePilot then s.servicePilot={actor=servicePilot.actor,facility=servicePilot.key,started=servicePilot.started,deadline=servicePilot.deadline,productionEnabled=false}end
 s.lastServicePilot=lastPilot;return s
end

function this.MusterNow()this.Command("muster")end
function this.GatherNow()this.Command("gather")end
function this.ToiletQueue()this.Command("toilet")end
function this.ShowerQueue()this.Command("shower")end
function this.RoamNow()this.Command("roam")end
function this.ToggleAutonomy()this.Command("autonomy")end
function this.Update(checks,now)
 lastNow=now
 if not active()or not checks.inGame or not checks.missionCanStart then
  if showerFixtureTrial and showerFixtureTrial.active then
   finishShowerFixtureTrial("game context left",now,showerContextReady())
  end
  if cqcTraining then cqcTraining.Stop("game context left")end
  if servicePilot then this.EndServicePilot("game context left",now)end;return
 end
 if now<nextUpdate then
  if cqcTraining and cqcTraining.kickHandoffPending then
   local ok,e=pcall(cqcTraining.AdvanceCompletedKickAction)
   if not ok then cqcTraining.Stop("kick handoff error");if #errors<32 then errors[#errors+1]=tostring(e)end end
  end
  return
 end
 nextUpdate=now+.25
 if NpcIHStaff then local ok,e=pcall(NpcIHStaff.Capture,now);if not ok and #errors<32 then errors[#errors+1]="IH staff: "..tostring(e)end end
 if not initialize(now)then return end
 refreshAssemblyReservation()
 local f=io.open(InfCore.paths.mod.."nlab_life_command.txt","r")
 if f then
  local text=f:read("*a");f:close()
  local id,command=text:match("^([%w_%-]+)%s+([%w_]+)%s*$")
  if id and id~=lastCommand then
   lastCommand=id
   local ok,e=pcall(this.Command,command,now)
   lastCommandError=ok and ""or tostring(e)
   if not ok and #errors<32 then errors[#errors+1]=lastCommandError end
  end
 end
 if NpcSoldiers and not registry.providers.soldiers then registryApi.AddProvider(registry,"soldiers",NpcSoldiers)end
 local roster,observations=registryApi.Collect(registry)
 pilotGuard(roster,observations,now)
 refreshServices(now)
  apply(core.SyncRoster(world,roster,now),now)
 local entry=layout.facilities.shower.entry
 local available=true
 -- Include the raised in-shower player position while leaving other decks independent.
 if entry and math.abs(vars.playerPosY-entry.y)<=1.25 then
  local dx,dz=vars.playerPosX-entry.x,vars.playerPosZ-entry.z
  local distanceSquared=dx*dx+dz*dz
  available=distanceSquared>1.2*1.2
  if available and distanceSquared<9 then
   local ok,busy=pcall(function()return PlayerInfo.OrCheckStatus{PlayerStatusEx.SHOWER,PlayerStatusEx.TOILET_DOOR}end)
   available=not(ok and busy)
  end
 end
 local clock=TppClock.GetTime("number")
 local bells=core.ScheduledMusters(world,clock)
 local deferMuster=false
 local returnOrders
 if #bells>0 and cqcTraining then
  returnOrders={}
  deferMuster=not cqcTraining.YieldForMuster(returnOrders)
  if not deferMuster and NpcSoldiers then
   -- Never send a muster route to a trainee whose provider still owns the actor.
   local staff=NpcSoldiers.GetNativeInfo()
   for _,s in ipairs(roster)do
    if s.pilotEligible and staff[s.id] and staff[s.id].activityOwner then deferMuster=true;break end
   end
  end
 end
 local cue = cqcTraining and cqcTraining.AudienceCue()
 local audienceStaff
 if cue or world.trainingAudience then
  audienceStaff = {}
  local native = NpcSoldiers and NpcSoldiers.GetNativeInfo() or {}
  for _, entry in ipairs(roster) do
   local actor = native[entry.id]
   if entry.provider == "soldiers" and entry.native and actor and not actor.activityOwner then
audienceStaff[entry.id] = entry.name
   end
  end
 end
 local scheduledActions=core.Step(world,clock,now,observations,{shower=available,scheduledMusters=bells,deferMuster=deferMuster,
   trainingCue=cue,audienceStaff=audienceStaff})
 if returnOrders and #returnOrders>0 then
  -- A pending normal-duty restoration is useful only for staff without a newer order.
  local assigned={}
  for _,action in ipairs(scheduledActions)do assigned[action.actor]=true end
  local remaining={}
  for _,order in ipairs(returnOrders)do
   if not assigned[order.actor]then remaining[#remaining+1]=order end
  end
  apply(remaining,now)
 end
 apply(scheduledActions,now)
 updateShowerFixtureTrial(now,observations)
 if cqcTraining then local ok,e=pcall(cqcTraining.Update,roster,observations);if not ok then cqcTraining.Stop("coordinator error");if #errors<32 then errors[#errors+1]=tostring(e)end end end
 if NpcIHStaff then local ok,e=pcall(NpcIHStaff.Flush,now);if not ok and #errors<32 then errors[#errors+1]="IH dispatch: "..tostring(e)end end
 refreshAssemblyReservation()
 if now>=nextHierarchy then hierarchyApi.Sync(hierarchy,roster,observations);nextHierarchy=now+2 end
 -- Dialogue uses the authoritative group; full dashboard snapshots are sampled separately.
 local group=world.group
 if now>=nextDialogue and group and group.kind=="GATHERING"then
  local started=false
  for _,g in ipairs(group.groups or{})do if g.phase=="talking"and #g.ids>=2 then
   local a,b=observations[g.ids[1]],observations[g.ids[2]]
   if a and b and a.available and b.available and a.conversationSupported~=false and b.conversationSupported~=false and (a.x-b.x)^2+(a.z-b.z)^2<16 and math.abs(a.y-b.y)<1 then
    local label=({"MB_story_03","MB_story_07","MB_story_08","MB_story_18"})[(#dialogueHistory%4)+1]
    local ok,e=pcall(GameObject.SendCommand,g.ids[1],{id="CallConversation",label=label,friend=g.ids[2]})
    dialogueHistory[#dialogueHistory+1]={time=now,label=label,speaker=g.ids[1],partner=g.ids[2],accepted=ok,error=not ok and tostring(e)or nil}
    if #dialogueHistory>32 then table.remove(dialogueHistory,1)end
    nextDialogue=now+55;started=true;break
   end
  end end
  if not started then nextDialogue=now+5 end
 end
 if now>=nextPublish then
  nextPublish=now+.5
  local s=addShowerFixtureTrial(addPilotStatus(core.Snapshot(world)));s.cqcTraining=cqcTraining and cqcTraining.Snapshot();s.hierarchy=hierarchyApi.Snapshot(hierarchy);s.dialogues=dialogueHistory;s.nativeProfile=true;s.serviceCoverage=serviceStatus;s.pilotScope="Command platform 1 assemblies; platform-local daily service prototypes follow verified bindings";s.errors=errors;s.playerControlsFree=true;s.commanderRemainsPlayer=true;s.lastCommand=lastCommand;s.commandError=lastCommandError
 if NpcIHStaff then NpcIHStaff.EnrichSnapshot(s)end
 s.player={x=vars.playerPosX,y=vars.playerPosY,z=vars.playerPosZ,yaw=vars.playerRotY,
  cameraYaw=vars.playerCameraRotation[1],cameraPitch=vars.playerCameraRotation[0]}
 local data=serialize(s,false)
 write(InfCore.paths.mod.."nlab_life_status.json",data)
 end -- one canonical status feed at 2 Hz; simulation remains 4 Hz
 if now>=nextSave then save();nextSave=now+30 end
end
function this.GetSnapshot()if not world then return end;local s=addShowerFixtureTrial(addPilotStatus(core.Snapshot(world)));s.serviceCoverage=serviceStatus;s.cqcTraining=cqcTraining and cqcTraining.Snapshot();if NpcIHStaff then NpcIHStaff.EnrichSnapshot(s)end;return s end
return this
