-- Our dependency adapter never spawns, rewrites appearance or edits saved staff.
-- IH retains allocation/assets/settings. Verified ordinary adults use our bounded routines.
-- Returning control invokes the original IH initialization, including its original placement.
local this={version="0.2.6-ih-inspection",updateRate=0,execState={nextUpdate=0}}
local definitions={
 DOCTOR_0={role="doctor",profession="Medical doctor",gender="male",pilot="doctor"},
 NURSE_3_FEMALE={role="nurse",profession="Medical nurse",gender="female",pilot="nurse"},
 DDS_RESEARCHER={role="contractor",profession="Researcher",gender="male",pilot="researcher"},
 DDS_RESEARCHER_FEMALE={role="contractor",profession="Researcher",gender="female",pilot="researcher"},
 DDS_GROUNDCREW={role="contractor",profession="Ground crew",gender="unresolved",pilot="groundcrew"},
 KAZ={role="contractor",profession="Executive officer",named="Miller",protected=true},
}
local candidates,roster,observations,details,errors={},{},{},{},{}
local scope,nextDiscovery,nextObserve,lastCapture=nil,0,0,-1
local pilot,epoch=nil,0
local manualLease,manualLast,manualSerial=nil,nil,0
local pilotEvidence=nil
local measurePilot
local owners,pending,observationCache={},{},{}
local failedOwners={}
local namesApi=assert(loadfile(InfCore.paths.mod.."nlab/IHStaffNames.lua"))()
local nameState=namesApi.Create()
local inspectionApi=assert(loadfile(InfCore.paths.mod.."nlab/IHInspectionPlan.lua"))()
local inspectionLayout=assert(loadfile(InfCore.paths.mod.."nlab/LifeLayout.lua"))()
local inspection,lastInspection,inspectionBlocked=nil,nil,false
local inspectionReady=false
local refreshInspection
local autoRequested=false
local nativeProofs={}
local ownershipTick
local hook,hookError=nil,nil
local frameAt,frameWrites,flushCursor,frameIHRestores=-1,0,0,0
local quarantined=false
local stats={discoveryPasses=0,captures=0,readCommands=0,writeCommands=0}
local limits={slots=30,discoverySeconds=1,observerSeconds=1,pilotSeconds=1,controlledSeconds=.25,writesPerTick=12,pendingPerActor=1}
local function finite(v)return type(v)=="number"and v==v and math.abs(v)<1e9 end
local function read(fn)
 local ok,v=pcall(fn);if ok then return v end
 if #errors<12 then errors[#errors+1]=tostring(v)end
end
local function command(id,c,write)
 if write then stats.writeCommands=stats.writeCommands+1 else stats.readCommands=stats.readCommands+1 end
 return read(function()return GameObject.SendCommand(id,c)end)
end
local function realPosition(p)
 if not p then return end
 local x=read(function()return p:GetX()end)
 local y=read(function()return p:GetY()end)
 local z=read(function()return p:GetZ()end)
 if finite(x)and finite(y)and finite(z)then return {x=x,y=y,z=z}end
end
local function setting(name)
 local iv=Ivars and Ivars[name]
 if not iv then return {known=false,enabled=false}end
 return {known=true,value=read(function()return iv:Get()end),enabled=read(function()return iv:EnabledForMission(30050)end)==true}
end
local function context()
 if not vars or vars.missionCode~=30050 or not gvars or not gvars.usingNormalMissionSlot then return end
 if not MotherBaseStage or MotherBaseStage.IsLoading()or MotherBaseStage.IsActivating()then return end
 if InfMainTpp and InfMainTpp.IsMbEvent and InfMainTpp.IsMbEvent(30050)then return end
 if TppDemo and TppDemo.GetMBDemoName and TppDemo.GetMBDemoName()then return end
 local cluster=MotherBaseStage.GetCurrentCluster()
 if not finite(cluster)or cluster<0 or cluster>6 then return end
 return {mission=30050,cluster0=cluster,layout=MotherBaseStage.GetCurrentLayout()}
end
local function component(v)
 if v==nil then return "default"end
 if type(v)=="number"and finite(v)then return string.format("%.0f",v)end
 if type(v)=="string"and #v<80 and v:match("^[%w_%-]+$")then return v end
 return nil
end
local function persona(info)
 local def=type(info)=="table"and definitions[info.bodyType]
 if not def then return end
 local body,face=component(info.bodyId),component(info.faceId)
 if not body or not face then return end
 if def.named then return "ih_named_"..def.named,def end
 return "ih_person_"..info.bodyType.."_"..body.."_"..face,def
end
local function platformAt(pos,ctx)
 if not ctx.centres then
  ctx.centres={};ctx.grade=TppLocation.GetMbStageClusterGrade(ctx.cluster0+1)
  if finite(ctx.grade)and ctx.grade>=1 and ctx.grade<=4 then
   for p=0,ctx.grade-1 do ctx.centres[p]=realPosition(read(function()return MotherBaseStage.GetDemoCenter(ctx.cluster0,p)end))end
  end
 end
 local best,dist
 for p,center in pairs(ctx.centres)do
  if center then
   local d=(pos.x-center.x)^2+(pos.z-center.z)^2
   if not dist or d<dist then best,dist=p,d end
  end
 end
 -- Nearest built centre is a bounded inference, not navigation/path reachability proof.
 if dist and dist<=60*60 then return best end
end
local function discover(ctx)
 stats.discoveryPasses=stats.discoveryPasses+1;candidates={};details={}
 if not InfNPC or not InfBodyInfo then return end
 local keys={}
 for name in pairs(InfNPC.npcInfo or{})do
  if type(name)=="string"and name:match("^ih_hostage_%d%d%d%d$")then keys[#keys+1]=name end
 end
 table.sort(keys);local count={}
 for i=1,math.min(#keys,limits.slots)do
  local locator=keys[i];local info=InfNPC.npcInfo[locator];local base,def=persona(info)
  if base and setting("mbNpc_"..info.bodyType).enabled then
   count[base]=(count[base]or 0)+1
   local name=def.named and base or(base.."_"..count[base])
   local id=read(function()return GameObject.GetGameObjectId("TppHostage2",locator)end)
   if type(id)=="number"and id>0 and id~=GameObject.NULL_ID then
    candidates[#candidates+1]={id=id,name=name,locator=locator,bodyType=info.bodyType,bodyId=info.bodyId,faceId=info.faceId,
     def=def,info=info,cluster=ctx.cluster0+1,scope=scope,epoch=epoch}
   end
  end
 end
 -- Ocelot stays in IH's own controller. Merely observe it; no Soldier2/Hostage2 commands.
 if ctx.cluster0==0 and InfNPCOcelot and setting("mbEnableOcelot").enabled then
  local id=read(function()return InfNPCOcelot.GetGameObjectId()end)
  if type(id)=="number"and id>0 and id~=GameObject.NULL_ID then
   candidates[#candidates+1]={id=id,name="ih_named_Ocelot",locator="IH.Ocelot",bodyType="OCELOT_0",engineType="TppOcelot2",
    def={role="contractor",profession="Executive officer",named="Ocelot",protected=true},cluster=1,scope=scope,epoch=epoch}
  end
 end
 namesApi.Prepare(nameState,candidates)
end
local function eligible(c,ctx)
 local uniqueCluster=InfNPC and InfNPC.npcOnClusters and InfNPC.npcOnClusters[c.bodyType]
 if uniqueCluster~=nil and uniqueCluster~=ctx.cluster0 then return false end
 if c.engineType=="TppOcelot2"then return ctx.cluster0==0 end
 local info=c.info
 if info.clusters then
  local names={"Command","Combat","Develop","Support","Medical","Spy","BaseDev"}
  if info.clusters[names[ctx.cluster0+1]]~=true then return false end
 end
 -- Respect IH's known outer-cluster layout gate; do not invent alternate placements.
 if ctx.cluster0~=0 then
  if ctx.commandGrade==nil then ctx.commandGrade=TppLocation.GetMbStageClusterGrade(1)end
  if not finite(ctx.commandGrade)or ctx.commandGrade<4 then return false end
 end
 return true
end
local function observe(c,ctx,now)
 if not eligible(c,ctx)then observationCache[c.id]=nil;return end
 if c.engineType~="TppOcelot2"then
  local current=InfNPC and InfNPC.npcInfo and InfNPC.npcInfo[c.locator]
  if not current or current.bodyType~=c.bodyType or component(current.bodyId)~=component(c.bodyId)or component(current.faceId)~=component(c.faceId)then observationCache[c.id]=nil;return end
 end
 local owner=owners[c.id]
 local interval=owner and owner.state=="controlled"and limits.controlledSeconds or limits.observerSeconds
 local cache=observationCache[c.id]
 if cache and cache.name==c.name and cache.epoch==epoch and now-cache.at<interval then return cache.spec,cache.observation end
 local real
 if c.engineType=="TppOcelot2"then
  local status=command(c.id,{id="GetStatus"});real=type(status)=="number"and status~=TppGameObject.NPC_STATE_DISABLE
 else real=command(c.id,{id="IsReal"})==true end
 if not real then return end
 local life=c.engineType=="TppOcelot2"and nil or command(c.id,{id="GetLifeStatus"})
 if life==TppGameObject.NPC_LIFE_STATE_DEAD then return end
 local pos=realPosition(command(c.id,{id="GetPosition"}));if not pos then return end
 local controlled=pilot and pilot.name==c.name and pilot.id==c.id and pilot.epoch==epoch
 local owned=owner and owner.name==c.name and owner.epoch==epoch and owner.state=="controlled"
 local available=owned and life==TppGameObject.NPC_LIFE_STATE_NORMAL or false
 local displayName,nameSource=namesApi.Resolve(nameState,c.name,c.def)
 local nameMetadata=namesApi.Metadata(nameState,c.name,c.def)
 local inspecting=owner and owner.inspection==true
 local platform=platformAt(pos,ctx)
 local spec={id=c.id,name=c.name,locator=c.locator,role=c.def.role,kind="civilian",cluster=c.cluster,platform=platform,
  pilotEligible=owned and c.cluster==1 and platform==0 and pos.y<2 or false,
  codeName=displayName,nameSource=nameSource,nameStyle=nameMetadata.style,previousDisplayNames=nameMetadata.aliases,
  profession=c.def.profession,bodyType=c.bodyType,engineType=c.engineType or"TppHostage2",appearance={bodyId=c.bodyId,faceId=c.faceId,gender=c.def.gender},
  source="Infinite Heaven dependency",identitySource="body type + appearance + duplicate ordinal; not a saved MGSV staff ID",
  simulationEligible=owned or false,professionDuty=owned and"department_rounds"or nil,
  controlMode=inspecting and(owner.state=="restore_pending"and"inspection_restoring"or(owner.state=="inspection_placed"and"inspection_placed"or"inspection_preparing"))or(owned and"simulation_owned"or(controlled and"walking_validation_pilot"or"observe_only")),
  capabilities={walk=owned or controlled or false,hold=owned or false,services=false,group=false,cqc=false,conversation=false,nativeDuty=owned or false},native=false}
 local o={x=pos.x,y=pos.y,z=pos.z,real=true,alive=life~=TppGameObject.NPC_LIFE_STATE_DEAD,available=available,
  nativeLifeStatus=life,observeOnly=not owned,conversationSupported=false,walkingPilot=controlled or false,capturedAt=now,scopeEpoch=epoch,presenceSource="existing IH actor; no duplicate spawned",
  unavailableReason=inspecting and"Temporary IH inspection placement; walking unproved"or owner and("IH ownership: "..owner.state)or(not controlled and"IH actor observed; native capability proof pending"or"Isolated walking validation; shared routines suspended")}
 observationCache[c.id]={name=c.name,epoch=epoch,at=now,spec=spec,observation=o}
 return spec,o
end
function this.OnAllocateTop()
 if manualLease then manualLast=manualLease;manualLast.state="lifecycle_abandoned_no_native_write";manualLease=nil end
 if inspection then lastInspection={state="cancelled",reason="Mission/cluster lifecycle changed; original IH reinitialization restores placement",requiresReload=true,participants=#inspection.members}end
 inspection=nil;inspectionReady=false;inspectionBlocked=false
 if this.DetachController then this.DetachController()end
 owners,pending,observationCache={},{},{};failedOwners={}
 candidates,roster,observations,details,errors={},{},{},{},{}
 pilot=nil;pilotEvidence=nil;quarantined=false;hookError=nil;scope=nil;epoch=epoch+1;nextDiscovery=0;nextObserve=0;lastCapture=-1
end
function this.Capture(now)
 if manualLease and finite(now)and(now>=manualLease.deadline or manualLease.state=="cleanup_pending")then this.StopManualEvidence(manualLease.token,now,"deadline_or_pending_cleanup")end
 if not finite(now)then return end
 local ctx=context()
 local key=ctx and(ctx.mission..":"..ctx.cluster0..":"..tostring(ctx.layout))or nil
 if not key then if scope~=nil or #roster>0 or pilot then this.OnAllocateTop()end;return end
 if key~=scope then this.OnAllocateTop();scope=key end
 if now<lastCapture then this.OnAllocateTop();scope=key end
 lastCapture=now
 inspectionReady=inspectionApi.PadReady(ctx,{x=vars.playerPosX,y=vars.playerPosY,z=vars.playerPosZ})or false
 if now>=nextDiscovery then discover(ctx);nextDiscovery=now+limits.discoverySeconds end
 if manualLease and manualLease.state=="walking"then this.ObserveManualEvidence(now)end
 if now<nextObserve then return end
 nextObserve=now+(next(owners)and limits.controlledSeconds or limits.observerSeconds);stats.captures=stats.captures+1
 roster,observations={},{ };local ids,names={},{}
 for _,c in ipairs(candidates)do
  local spec,o=observe(c,ctx,now)
  if spec and not ids[spec.id]and not names[spec.name]then
   ids[spec.id]=true;names[spec.name]=true;spec.index=#roster+1;roster[#roster+1]=spec;observations[spec.id]=o
  end
 end
 if measurePilot then measurePilot(now)end
 if ownershipTick then ownershipTick(ctx,now)end
 if refreshInspection then refreshInspection(now)end
 if pilot then
  local found
  for _,s in ipairs(roster)do if s.id==pilot.id and s.name==pilot.name then found=true end end
  if not found then pilot=nil end -- never write to a reused, unloaded or replaced handle
 end
end
function this.GetRoster()return roster end
function this.GetObservations()return observations end
local function routesFor(s)
 if s.platform==nil then return {}end
 local fn=TppEnemy.GetMBEnemyAssetTable or(mvars and mvars.mbSoldier_funcGetAssetTable)
 local a=fn and fn(s.cluster);local p=a and a["plnt"..s.platform]
 local out,seen={},{}
 for _,category in ipairs({"Sneak","Night"})do
  for _,group in ipairs(p and p.soldierRouteList and p.soldierRouteList[category]or{})do
   for _,route in ipairs(group.inPlnt or{})do
    if type(route)=="string"and not seen[route]then seen[route]=true;out[#out+1]=route end
   end
  end
 end
 return out
end
local function freshGuard(s)
 local ctx=context();if not ctx or s.cluster~=ctx.cluster0+1 then return false end
 if read(function()return GameObject.GetGameObjectId("TppHostage2",s.locator)end)~=s.id then return false end
 local info=InfNPC and InfNPC.npcInfo and InfNPC.npcInfo[s.locator];local base=persona(info)
 if not base or not s.name:match("^"..base.."_%d+$")or component(info.bodyId)~=component(s.appearance.bodyId)or component(info.faceId)~=component(s.appearance.faceId)or not setting("mbNpc_"..s.bodyType).enabled then return false end
 return command(s.id,{id="IsReal"})==true and command(s.id,{id="GetLifeStatus"})==TppGameObject.NPC_LIFE_STATE_NORMAL
end
local function walk(s,route,point)
 if not freshGuard(s)then return false end
 -- Reuse our previously observed walking command family. Compatibility of each IH appearance/pool still needs a native pilot.
 local commands={
  {id="SpecialAction",action="PlayStance",stance="Stand",autoFinish=true,override=true,enableFinishInterrupted=true},
  {id="SetHostage2Flag",flag="commonNpc",on=true},
  {id="SetPlayerDistanceCheck",enabled=false},
  {id="SetForceScared",scared=false,ever=false,time=0},
  {id="SetEverDown",enabled=false},
  {id="SetHostage2Flag",flag="unlocked",on=false,updateModel=false},
  {id="SetFollowed",enable=false},
  {id="SetSneakRoute",route=route,point=point or 0},
 }
 for _,c in ipairs(commands)do
  local ok,e=pcall(GameObject.SendCommand,s.id,c);stats.writeCommands=stats.writeCommands+1
  if not ok then if #errors<12 then errors[#errors+1]=c.id..": "..tostring(e)end;return false end
 end
 return true
end
function this.StartPilot(role,now)
 assert(not manualLease,"manual evidence reservation exists")
 assert(not pilot,"one IH adult walking pilot is already active")
 assert(not quarantined,"partial native setup failed; reload the cluster before another walking pilot")
 assert(role=="doctor"or role=="nurse"or role=="researcher"or role=="researcher_male"or role=="researcher_female"or role=="groundcrew","unsupported pilot role")
 this.Capture(now);local selected,list
 for _,s in ipairs(roster)do
  local def=definitions[s.bodyType]
  if def and not def.protected and (def.pilot==role or(role=="researcher_male"and s.bodyType=="DDS_RESEARCHER")or(role=="researcher_female"and s.bodyType=="DDS_RESEARCHER_FEMALE"))and not owners[s.id] then
   local routes=routesFor(s)
   if #routes>0 and freshGuard(s)then selected,list=s,routes;break end
  end
 end
 assert(selected,"no present eligible IH adult with a built-platform route is available")
 if not walk(selected,list[1],0)then quarantined=true;error("IH walking pilot setup failed; reload the cluster before another attempt")end
 local initial=observations[selected.id];assert(initial,"pilot initial native observation missing")
 pilotEvidence={id=selected.id,name=selected.name,bodyType=selected.bodyType,epoch=epoch,started=now,phase="walk",spec=selected,initial={x=initial.x,y=initial.y,z=initial.z},walkMaxMeters=0,walkSamples=0}
 pilot={id=selected.id,name=selected.name,epoch=epoch,started=now,route=list[1],routes=list,routeIndex=1}
 nextObserve=0;this.Capture(now)
 return pilot.name
end
function this.ReleasePilot()
 if pilot and this.ReturnPilotToIH and context()then local ok,v=pcall(this.ReturnPilotToIH,lastCapture);if ok then return v end;if #errors<12 then errors[#errors+1]="pilot restore: "..tostring(v)end end
 local last=pilot;pilot=nil;nextObserve=0
 -- No guessed inverse commands. IH recreates its own normal pose/flags on the next cluster/mission initialization.
 return {released=last~=nil,restore="reload cluster or mission to restore IH's original static placement and pose"}
end
function this.ApplyLifeAction(action,now)
 local owner=owners[action.actor]
 if not owner or owner.state~="controlled"or owner.epoch~=epoch then return false end
 if action.kind~="roam"and action.kind~="move"and action.kind~="hold"and action.kind~="nativeDuty"then return false end
 if action.kind=="nativeDuty"and action.target and action.target.duty~="department_rounds"then return false end
 if action.kind=="move"and(not action.target or(not(type(action.target.route)=="string"and #action.target.route>0)))then return false end
 local target
 if action.target then target={};for k,v in pairs(action.target)do target[k]=v end end
 pending[action.actor]={kind=action.kind,target=target,epoch=epoch,name=owner.name,created=now}
 return true
end
function this.Snapshot()
 local evidence;if pilotEvidence then evidence={};for k,v in pairs(pilotEvidence)do if type(v)~="table"or k=="initial"or k=="holdPosition"then evidence[k]=v end end end
 local types={};local named={}
 for _,s in ipairs(roster)do
  types[s.bodyType]=(types[s.bodyType]or 0)+1
  if s.codeName=="Miller"or s.codeName=="Ocelot"then named[s.codeName]={present=true,actor=s.id,controlMode=s.controlMode,engineType=s.engineType}end
 end
 local settings={}
 for key in pairs(definitions)do settings["mbNpc_"..key]=setting("mbNpc_"..key)end
 settings.mbEnableOcelot=setting("mbEnableOcelot");settings.mbOcelotRailMode=setting("mbOcelotRailMode")
 local errorsCopy={};for i,v in ipairs(errors)do errorsCopy[i]=v end
 return {schema=1,version=this.version,dependencyReady=InfNPC~=nil and InfBodyInfo~=nil,ready=scope~=nil and not quarantined,quarantined=quarantined,
  realTime=lastCapture,scope=scope,scopeEpoch=epoch,adultCount=#roster,types=types,named=named,settings=settings,
  policy="our logical names/life/history; automatic ordinary-adult routines after per-body native proof; original named controllers protected",
  nameMigration=namesApi.Summary(nameState),inspection=this.GetInspectionSnapshot(),
  limits=limits,pilot=pilot and{id=pilot.id,name=pilot.name,started=pilot.started,route=pilot.route}or nil,
  nativeProof=next(nativeProofs)and"per-body native capabilities recorded"or"pending for this IH adapter",
  authority={names="ours; authored simulation names",needs="shared NpcLifeCore",history="shared identity archive",ordinaryAdults="automatic after native walk/hold/release proof",namedXOs="logical records; original physical controllers protected"},
  controlRequested=autoRequested,controllerHookInstalled=hook~=nil and hook.module==InfNPC and hook.module.InitCluster==hook.wrapper,controllerHookError=hookError,
  pilotEvidence=evidence,
  budgetScope="our dispatch units; reserve eight for one reviewed original-IH reset; unrelated IH callbacks/native queries are outside this write budget",
  ownedCount=this.OwnedCount and this.OwnedCount()or 0,controlStates=this.ControlStates and this.ControlStates()or {},
  proofs=nativeProofs,suspendedPersonas=failedOwners,statistics=stats,errors=errorsCopy}
end
function this.EnrichSnapshot(s)
 s.ihStaff=this.Snapshot()
 local meta={};for _,v in ipairs(roster)do meta[v.id]=v end
 for _,a in ipairs(s.actors or{})do
  local m=meta[a.id]
  if m and m.name==a.name then
   a.staffSource=m.source;a.profession=m.profession;a.bodyType=m.bodyType;a.engineType=m.engineType
   a.controlMode=m.controlMode;a.capabilities=m.capabilities;a.identitySource=m.identitySource
    a.nameStyle=m.nameStyle;a.previousDisplayNames=m.previousDisplayNames;a.nameSource=m.nameSource
  end
 end
 if s.hierarchy then
  for _,c in ipairs(s.hierarchy.commanders or{})do
   local n=s.ihStaff.named[c.id]
   if n then c.physical="existing IH named actor observed; original controller retained";c.actor=n.actor;c.controlMode=n.controlMode end
  end
 end
 return s
end
function this.PostAllModulesLoad()
 if this.AttachController then this.AttachController()end
 if NpcLife and NpcLife.RegisterProvider then NpcLife.RegisterProvider("ih_staff",this)end
end
-- Owned controller extension: IH retains spawning/parts/settings; our core owns ordinary routines.
local function recordFor(s)
 return {id=s.id,name=s.name,locator=s.locator,bodyType=s.bodyType,appearance=s.appearance,cluster=s.cluster,platform=s.platform,epoch=epoch,spec=s}
end
function this.Save()
 local savedNames=namesApi.Save(nameState)
 return {version=3,names=savedNames.names,nameMetadata=savedNames.nameMetadata,nameVersion=2,controlRequested=autoRequested,proofs=nativeProofs}
end
function this.Restore(saved)
 if type(saved)~="table"then return end
 nameState=namesApi.Create(saved)
 if type(saved.controlRequested)=="boolean"then autoRequested=saved.controlRequested end
 for body,proof in pairs(saved.proofs or{})do
  if definitions[body]and not definitions[body].protected and type(proof)=="table"and proof.walk==true and proof.hold==true and proof.release==true and type(proof.evidence)=="string"and #proof.evidence>=8 then nativeProofs[body]=proof end
 end
 observationCache={};nextObserve=0
end
function this.SetDisplayName(identity,value)
 namesApi.Set(nameState,identity,value);observationCache={};nextObserve=0
end
function this.RegisterNativeProof(body,proof)
 assert(definitions[body]and not definitions[body].protected,"protected or unknown body type")
 assert(type(proof)=="table"and proof.walk==true and proof.hold==true and proof.release==true and type(proof.evidence)=="string"and #proof.evidence>=8,"native walk, hold and IH release evidence is required")
 nativeProofs[body]={walk=true,hold=true,release=true,evidence=proof.evidence,scope="ordinary Hostage2 body family; no CQC/conversation/special fixture proof"}
 observationCache={};nextDiscovery=0;nextObserve=0
end
function this.DetachController()
 if hook and hook.module.InitCluster==hook.wrapper then hook.module.InitCluster=hook.original end
 hook=nil
end
function this.AttachController()
 if not InfNPC or type(InfNPC.InitCluster)~="function"then return false end
 if hook then
  if hook.module==InfNPC and InfNPC.InitCluster==hook.wrapper then return true end
  hookError="IH InitCluster was replaced externally; our actor dispatch is suspended"
  if inspection then for _,o in ipairs(inspection.members)do if o.touched then inspectionBlocked=true;o.state="stale"end end end
  owners,pending,observationCache={},{},{};nextObserve=0;return false
 end
 local module=InfNPC;local original=module.InitCluster;local wrapper
 wrapper=function(...)
  local ctx=context();local source=module.npcInfo
  if not ctx or type(source)~="table"or not next(owners)then return original(...)end
  local filtered={};local removed=0
  for locator,info in pairs(source)do
   local keep=true
   for _,o in pairs(owners)do
    if o.epoch==epoch and o.cluster==ctx.cluster0+1 and o.locator==locator and o.state~="restore_pending"and(not o.manualEvidence or(GameObject.GetGameObjectId("TppHostage2",locator)==o.id and GameObject.GetGameObjectId(locator)==o.id))then
     local base=persona(info)
     if base and o.name:match("^"..base.."_%d+$")and component(info.bodyId)==component(o.appearance.bodyId)and component(info.faceId)==component(o.appearance.faceId)then keep=false;removed=removed+1 end
    end
   end
   if keep then filtered[locator]=info end
  end
  if removed==0 then return original(...)end
  module.npcInfo=filtered
  local result={pcall(original,...)};module.npcInfo=source
  stats.staticResetsSuppressed=(stats.staticResetsSuppressed or 0)+removed
  if not result[1]then error(result[2])end
  return unpack(result,2)
 end
 hook={module=module,original=original,wrapper=wrapper,originalEnv=type(getfenv)=="function"and getfenv(original)or nil};module.InitCluster=wrapper;hookError=nil;return true
end
local function setupCommands(route)
 return {
  {id="SpecialAction",action="PlayStance",stance="Stand",autoFinish=true,override=true,enableFinishInterrupted=true},
  {id="SetHostage2Flag",flag="commonNpc",on=true},{id="SetPlayerDistanceCheck",enabled=false},
  {id="SetForceScared",scared=false,ever=false,time=0},{id="SetEverDown",enabled=false},
  {id="SetHostage2Flag",flag="unlocked",on=false,updateModel=false},{id="SetFollowed",enable=false},
  {id="SetSneakRoute",route=route,point=0}}
end
function this.SetAutomatic(enabled)
 assert(not manualLease,"manual evidence reservation exists")
 assert(type(enabled)=="boolean","control mode must be a boolean")
 assert(not enabled or not inspection and not inspectionBlocked,"Restore the IH inspection before enabling routines")
 if not enabled and inspection then inspection.state="restoring";inspection.reason="IH control-mode change requested original return"end
 autoRequested=enabled;pending={};observationCache={};nextObserve=0
 if pilot then
  for _,spec in ipairs(roster)do if spec.id==pilot.id and spec.name==pilot.name and spec.engineType=="TppHostage2"and this.AttachController()then
   local o=recordFor(spec);o.state="restore_pending";o.reason="pilot released by control-mode change";owners[o.id]=o;break
  end end
  pilot=nil;pilotEvidence=nil
 end
 if not enabled then for _,o in pairs(owners)do o.state="restore_pending";o.commands=nil end end
end
function this.OwnedCount()
 local n=0;for _,o in pairs(owners)do if o.state=="controlled"then n=n+1 end end;return n
end
function this.ControlStates()
 local rows={};for id,o in pairs(owners)do rows[tostring(id)]={name=o.name,state=o.state,epoch=o.epoch,route=o.route,reason=o.reason}end;return rows
end
ownershipTick=function(ctx,now)
 if autoRequested and this.AttachController()then
  for _,s in ipairs(roster)do
   local def=definitions[s.bodyType];local proof=nativeProofs[s.bodyType];local existing=owners[s.id]
   if def and not def.protected and proof and not(pilot and pilot.id==s.id)and not existing and failedOwners[s.id]~=s.name then
    local routes=routesFor(s)
    if #routes>0 and freshGuard(s)then
     local owner=recordFor(s);owner.state="setup";owner.routes=routes;owner.routeIndex=1;owner.route=routes[1]
     owner.commands=setupCommands(owner.route);owner.commandIndex=1;owner.reason="bounded automatic admission"
     owners[s.id]=owner
    end
   end
  end
 end
 local present={};for _,s in ipairs(roster)do present[s.id]=s.name end
 for id,name in pairs(failedOwners)do if present[id]~=name then failedOwners[id]=nil end end
 for id,o in pairs(owners)do
  if o.epoch~=epoch or present[id]~=o.name then if o.inspection then o.state="stale";inspectionBlocked=o.touched or inspectionBlocked end;owners[id]=nil;pending[id]=nil;observationCache[id]=nil
  elseif o.state=="controlled"and not setting("mbNpc_"..o.bodyType).enabled then
   -- Setting changes do not grant writes to an actor IH no longer exposes. IH will restore on its next initialization.
   owners[id]=nil;pending[id]=nil;observationCache[id]=nil
  end
 end
end
local function resetBudget(now)
 if frameAt~=now then frameAt=now;frameWrites=0;frameIHRestores=0 end
end
local function budgetSend(o,commands)
 if frameWrites+#commands>limits.writesPerTick then return false,"budget"end
 for _,c in ipairs(commands)do
  frameWrites=frameWrites+1;stats.writeCommands=stats.writeCommands+1
  local ok,err=pcall(GameObject.SendCommand,o.id,c)
  if not ok then return false,tostring(err)end
 end
 return true
end
local function restoreOriginal(o)
 if not hook or not freshGuard(o.spec)then return false,"identity/context unavailable"end
 local module=hook.module;local source=module.npcInfo;local info=source and source[o.locator]
 if not info then return false,"IH source persona unavailable"end
 -- Invoke IH's own original initialization for THIS adult only. Restore source table even on error.
 -- This is normal IH pose/flags/placement restoration, not a claim of byte-exact prior animation phase.
 local original=hook.original;local savedEnv=hook.originalEnv;local proxy
 local canScope=type(getfenv)=="function"and type(setfenv)=="function"and type(savedEnv)=="table"
 if canScope then
  if getfenv(original)~=savedEnv then return false,"original IH function environment changed; reload before restoring"end
  local originalLocation=savedEnv.TppLocation or TppLocation;local gradeFn=originalLocation and originalLocation.GetMbStageClusterGrade
  if type(gradeFn)~="function"then return false,"IH grade function unavailable"end
  local location={};for k,v in pairs(originalLocation)do location[k]=v end
  -- InitCluster uses cluster0, whereas the actual TppLocation Lua API uses cluster1.
  -- Only this original callback gets a proxy environment; the global table/method never changes.
  location.GetMbStageClusterGrade=function(cluster0)
   assert(finite(cluster0)and cluster0%1==0 and cluster0>=0 and cluster0<=6,"IH restore requires cluster0")
   return gradeFn(cluster0+1)
  end
  proxy=setmetatable({TppLocation=location},{__index=savedEnv})
  local ok,err=pcall(setfenv,original,proxy);if not ok then return false,"IH grade environment could not be scoped: "..tostring(err)end
 else
  -- Source convention mismatch is harmless only when both affected completed grades agree.
  local current=read(function()return TppLocation.GetMbStageClusterGrade(o.cluster)end)
  local old=read(function()return TppLocation.GetMbStageClusterGrade(o.cluster-1)end)
  local commandGrade=read(function()return TppLocation.GetMbStageClusterGrade(1)end)
  local oldCommand=read(function()return TppLocation.GetMbStageClusterGrade(0)end)
  if not finite(current)or current<1 or current~=old or commandGrade~=oldCommand then return false,"IH grade mismatch; scoped restoration unavailable"end
 end
 module.npcInfo={[o.locator]=info};local ok,err=pcall(original,o.cluster-1);module.npcInfo=source
 if proxy then local restored,e=pcall(setfenv,original,savedEnv);if not restored then return false,"IH function environment restore failed: "..tostring(e)end end
 if not ok then return false,tostring(err)end
 return true
end

function this.GetInspectionSnapshot()
 local out={ready=inspectionReady and not inspectionBlocked,active=inspection~=nil,reservesPad=inspection~=nil or inspectionBlocked,
  walkingProven=false,mode="temporary_IH_placement",maxParticipants=inspectionApi.maxParticipants,holdSeconds=inspectionApi.holdSeconds,
  state=inspection and inspection.state or(inspectionBlocked and"reload_required"or"idle"),reason=inspectionBlocked and"Touched actor cleanup could not be safely verified; reload the cluster"or(not inspectionReady and"Return to the main Command Platform inspection pad"or nil),last=lastInspection}
 if inspection then
  out.participants=#inspection.members;out.verifiedPositions=0;out.commandsPlaced=0;out.restoresIssued=0;out.members={}
  for _,o in ipairs(inspection.members)do
   if o.state=="inspection_placed"then out.commandsPlaced=out.commandsPlaced+1 end
   if o.positionVerified then out.verifiedPositions=out.verifiedPositions+1 end
   if o.state=="restore_issued"then out.restoresIssued=out.restoresIssued+1 end
   out.members[#out.members+1]={identity=o.name,locator=o.locator,state=o.state,slot=o.slot,origin=o.origin,positionVerified=o.positionVerified or false}
  end
  out.holdUntil=inspection.holdUntil;out.omitted=inspection.omitted
 end
 return out
end
function this.BeginInspection(now)
 assert(not manualLease,"manual evidence reservation exists")
 assert(finite(now),"real time required");this.Capture(now)
 assert(not inspection and not inspectionBlocked and not pilot and not next(owners)and not autoRequested,"Release other IH tests/automatic control before inspection")
 assert(gvars and gvars.usingNormalMissionSlot==true,"Explicit normal Mother Base required")
 local ctx=context();assert(ctx,"Live safe Mother Base context required")
 -- Verify the original known30 pool, with source-supported name-only and typed lookup.
 local seen={}
 for slot=0,29 do
  local locator=string.format("ih_hostage_%04d",slot)
  local id=read(function()return GameObject.GetGameObjectId("TppHostage2",locator)end)
  local named=read(function()return GameObject.GetGameObjectId(locator)end)
  assert(type(id)=="number"and id>0 and id~=GameObject.NULL_ID and not seen[id]and named==id,"Original30 IH pool lookup not verified; inspection blocked")
  seen[id]=true
 end
 local plan,omitted=inspectionApi.Create(roster,observations,ctx,{x=vars.playerPosX,y=vars.playerPosY,z=vars.playerPosZ},inspectionLayout)
 for _,v in ipairs(plan)do assert(freshGuard(v.spec),"Inspection persona became stale")end
 local staged={}
 for _,v in ipairs(plan)do
  local o=recordFor(v.spec);o.inspection=true;o.state="inspection_setup";o.slot=v.slot;o.origin=v.origin;o.reason="Manual IH-only temporary inspection placement"
  local info=InfNPC.npcInfo[o.locator];o.commands=inspectionApi.Commands(o.slot,info.offsetY);staged[#staged+1]=o
 end
 assert(this.AttachController(),"IH controller ownership hook unavailable")
 inspection={state="preparing",started=now,members=staged,omitted=omitted}
 for _,o in ipairs(staged)do owners[o.id]=o end
 observationCache={};nextObserve=0
 return {participants=#plan,omitted=omitted,mode="temporary placement; walking unproved",holdSeconds=inspectionApi.holdSeconds}
end
function this.RestoreInspection(now)
 assert(inspection,"No IH inspection active")
 inspection.state="restoring";inspection.reason="Original IH return queued; permitted random pose/position may differ"
 for _,o in ipairs(inspection.members)do if owners[o.id]==o then o.state="restore_pending";o.commands=nil end end
 observationCache={};nextObserve=0
 return {participants=#inspection.members,mode="original IH restore queued; not an exact old animation/position guarantee"}
end
refreshInspection=function(now)
 if not inspection then return end
 local active,placed=0,0
 for _,o in ipairs(inspection.members)do
  if owners[o.id]==o then active=active+1 end
  if o.state=="inspection_placed"then
   placed=placed+1;local p=observations[o.id]
   if p and p.capturedAt>o.placeIssuedAt and(p.x-o.slot.x)^2+(p.z-o.slot.z)^2<.75*.75 and math.abs(p.y-o.slot.y)<1.5 then o.positionVerified=true end
  end
 end
 if active==0 then
  lastInspection={state=inspectionBlocked and"reload_required"or"finished",participants=#inspection.members,reason=inspection.reason or"Original IH restore commands issued; native verification remains required",restoreCommandsOnly=true}
  inspection=nil;return
 end
 if inspection.state=="preparing"and placed==#inspection.members then inspection.state="placed";inspection.holdUntil=now+inspectionApi.holdSeconds end
 if inspection.state=="placed"and now>=inspection.holdUntil or inspection.state=="preparing"and now-inspection.started>=15 then this.RestoreInspection(now)end
end

function this.Flush(now)
 resetBudget(now)
 local ctx=context();if not ctx then return end
 if hook and(hook.module~=InfNPC or hook.module.InitCluster~=hook.wrapper)then this.AttachController();return end
 local ids={};for id in pairs(owners)do ids[#ids+1]=id end;table.sort(ids)
 if #ids==0 then return end
 local start=flushCursor%#ids+1
 for offset=0,#ids-1 do
  local id=ids[(start+offset-1)%#ids+1];local o=owners[id]
  if frameWrites>=limits.writesPerTick then break end
  if o and o.epoch==epoch and(o.state~="controlled"and o.state~="inspection_placed"or pending[id])then
   if not freshGuard(o.spec)then
    if o.inspection then o.state="stale";inspectionBlocked=o.touched or inspectionBlocked end
    -- No writes to an incapacitated/reused/unloaded handle. Reacquisition requires a fresh observation.
    owners[id]=nil;pending[id]=nil;observationCache[id]=nil
   elseif o.state=="restore_pending"then
    -- Reviewed IH InitCluster issues seven native commands per ordinary persona; reserve eight slots.
    if frameWrites+8<=limits.writesPerTick then
     frameWrites=frameWrites+8;frameIHRestores=frameIHRestores+1;stats.upstreamRestores=(stats.upstreamRestores or 0)+1
     local ok,err=restoreOriginal(o);if not ok then failedOwners[id]=o.name;stats.restorationFailures=(stats.restorationFailures or 0)+1;if #errors<12 then errors[#errors+1]="IH restore requires reload: "..tostring(err)end end
     if o.inspection then o.state=ok and"restore_issued"or"restore_failed";o.restoreIssuedAt=now;if not ok then inspectionBlocked=true end end
     owners[id]=nil;pending[id]=nil;observationCache[id]=nil
    end
   elseif o.state=="inspection_setup"then
    o.touched=true
    local ok,err=budgetSend(o,o.commands)
    if ok then o.state="inspection_placed";o.commands=nil;o.placeIssuedAt=now;observationCache[id]=nil;nextObserve=0
    elseif err=="budget"then o.touched=false
    else o.state="restore_pending";o.reason="Inspection placement failed: "..err end
   elseif o.state=="setup"then
    local ok,err=budgetSend(o,{o.commands[o.commandIndex]})
    if ok then
     o.commandIndex=o.commandIndex+1
     if o.commandIndex>#o.commands then o.state="controlled";o.commands=nil;o.reason="our daily-life controller";observationCache[id]=nil;nextObserve=0 end
    elseif err~="budget"then o.state="restore_pending";o.reason="setup failed: "..err;failedOwners[id]=o.name;observationCache[id]=nil end
   elseif pending[id]then
    local a=pending[id]
    if a.name~=o.name or a.epoch~=epoch or now-a.created>5 then pending[id]=nil
    else
     local commands,key,held
     if a.kind=="roam"or a.kind=="nativeDuty"then
      o.routeIndex=o.routeIndex%#o.routes+1;local route=o.routes[o.routeIndex]
      commands={{id="SetSneakRoute",route=route,point=0}};key="route:"..route..":0";held=false
      if o.held then table.insert(commands,1,{id="SpecialAction",action="PlayStance",stance="Stand",autoFinish=true,override=true,enableFinishInterrupted=true})end
     elseif a.kind=="move"then
      local t=a.target
      commands={{id="SetSneakRoute",route=t.route,point=t.routePoint or 0}};key="route:"..t.route..":"..(t.routePoint or 0);held=false
      if o.held then table.insert(commands,1,{id="SpecialAction",action="PlayStance",stance="Stand",autoFinish=true,override=true,enableFinishInterrupted=true})end
     elseif a.kind=="hold"then
      local t=a.target;local p=realPosition(command(id,{id="GetPosition"}))
      if t and p and finite(t.x)and finite(t.y)and finite(t.z)and(p.x-t.x)^2+(p.z-t.z)^2<.5*.5 and math.abs(p.y-t.y)<.5 then
       local yaw=finite(t.yaw)and t.yaw or 0
       commands={{id="SetHostage2Flag",flag="unlocked",on=true,updateModel=true},
        {id="SpecialAction",action="PlayMotion",path="/Assets/tpp/motion/SI_game/fani/bodies/ptn0/ptn0/ptn0_guilty_c_idl.gani",autoFinish=false,override=true,
         startPosition=Vector3(p.x,p.y,p.z),startAngleY=yaw*math.pi/180,disableMove=true,enableGravity=true,enableCollision=true,enableFinishInterrupted=true}}
       key="hold:"..tostring(t.x)..":"..tostring(t.y)..":"..tostring(t.z)..":"..yaw;held=true
      end
     end
     if not commands or key==o.commandKey then pending[id]=nil
     else
      local ok,err=budgetSend(o,commands)
      if ok then o.commandKey=key;o.held=held;o.route=a.target and a.target.route or o.routes[o.routeIndex];o.reason=a.kind;pending[id]=nil
      elseif err~="budget"then o.state="restore_pending";o.reason="action failed: "..err;failedOwners[id]=o.name;pending[id]=nil;observationCache[id]=nil end
     end
    end
   end
  end
 end
 flushCursor=start
 if refreshInspection then refreshInspection(now)end
 stats.lastTickIHRestores=frameIHRestores;stats.maximumTickIHRestores=math.max(stats.maximumTickIHRestores or 0,frameIHRestores)
 stats.lastTickWrites=frameWrites;stats.maximumTickWrites=math.max(stats.maximumTickWrites or 0,frameWrites)
 if not autoRequested and not next(owners)and not pilot then this.DetachController()end
end
function this.PilotHold(now)
 assert(pilot and pilot.epoch==epoch,"walking validation pilot required")
 local s;for _,v in ipairs(roster)do if v.id==pilot.id and v.name==pilot.name then s=v end end
 assert(s and freshGuard(s),"stale or unavailable pilot")
 local p=realPosition(command(s.id,{id="GetPosition"}));assert(p,"pilot position unavailable")
 resetBudget(now)
 local ok,err=budgetSend(recordFor(s),{
  {id="SetHostage2Flag",flag="unlocked",on=true,updateModel=true},
  {id="SpecialAction",action="PlayMotion",path="/Assets/tpp/motion/SI_game/fani/bodies/ptn0/ptn0/ptn0_guilty_c_idl.gani",autoFinish=false,override=true,
   startPosition=Vector3(p.x,p.y,p.z),startAngleY=0,disableMove=true,enableGravity=true,enableCollision=true,enableFinishInterrupted=true}})
 assert(ok,err)
 if pilotEvidence and pilotEvidence.name==s.name then pilotEvidence.phase="hold";pilotEvidence.holdPosition=p;pilotEvidence.holdStarted=now;pilotEvidence.holdSamples=0;pilotEvidence.holdMaxDrift=0;pilotEvidence.holdSeconds=0 end
 observationCache[s.id]=nil;nextObserve=0
 return {identity=s.name,bodyType=s.bodyType,position=p}
end
local function originalPlacementCandidates(spec)
 local map=InfNPC and InfNPC.npcPositions and InfNPC.npcPositions[vars.missionCode]
 local cluster=map and map[spec.cluster];local info=InfNPC and InfNPC.npcInfo and InfNPC.npcInfo[spec.locator]
 local out={};local grade=TppLocation.GetMbStageClusterGrade(spec.cluster)
 for _,plat in ipairs(info and info.plats or{1})do
  if plat<=grade then for _,entry in ipairs(cluster and cluster[plat]or{})do
   local p=entry.pos;if p and finite(p[1])and finite(p[2])and finite(p[3])then out[#out+1]={x=p[1],y=p[2]+(info.offsetY or 0),z=p[3]}end
  end end
 end
 return out
end
function this.ReturnPilotToIH(now)
 assert(pilot and pilot.epoch==epoch,"walking validation pilot required")
 local s;for _,v in ipairs(roster)do if v.id==pilot.id and v.name==pilot.name then s=v end end
 assert(s and this.AttachController()and freshGuard(s),"pilot cannot be restored safely")
 resetBudget(now);assert(frameWrites+8<=limits.writesPerTick,"native command budget exhausted")
 frameWrites=frameWrites+8;frameIHRestores=frameIHRestores+1;stats.upstreamRestores=(stats.upstreamRestores or 0)+1
 local positions=originalPlacementCandidates(s)
 local ok,err=restoreOriginal(recordFor(s));assert(ok,err)
 if pilotEvidence and pilotEvidence.name==s.name then pilotEvidence.phase="returned";pilotEvidence.returnStarted=now;pilotEvidence.returnObserved=false;pilotEvidence.returnCandidates=positions end
 pilot=nil;observationCache[s.id]=nil;nextObserve=0
 return {restored=true,identity=s.name,method="original IH initialization scoped to one ordinary actor"}
end
local function distance3(a,b)return math.sqrt((a.x-b.x)^2+(a.y-b.y)^2+(a.z-b.z)^2)end
measurePilot=function(now)
 local e=pilotEvidence;if not e or e.epoch~=epoch then return end
 local o=observations[e.id];local spec
 for _,v in ipairs(roster)do if v.id==e.id and v.name==e.name and v.bodyType==e.bodyType then spec=v end end
 if not spec or not o or not o.real or o.nativeLifeStatus~=TppGameObject.NPC_LIFE_STATE_NORMAL then e.valid=false;return end
 local p={x=o.x,y=o.y,z=o.z}
 if e.phase=="walk"then e.walkSamples=e.walkSamples+1;e.walkMaxMeters=math.max(e.walkMaxMeters,distance3(p,e.initial))
 elseif e.phase=="hold"then e.holdSamples=e.holdSamples+1;e.holdSeconds=now-e.holdStarted;e.holdMaxDrift=math.max(e.holdMaxDrift,distance3(p,e.holdPosition))
 elseif e.phase=="returned"then
  local nearest;for _,q in ipairs(e.returnCandidates or{})do local d=distance3(p,q);nearest=nearest and math.min(nearest,d)or d end;e.returnDistanceMeters=nearest;e.returnObserved=nearest~=nil and nearest<=1
  e.valid=e.walkSamples>=2 and e.walkMaxMeters>=2 and(e.holdSamples or 0)>=3 and(e.holdSeconds or 0)>=3 and(e.holdMaxDrift or 99)<=.5 and e.returnObserved or false
 end
end
function this.AcceptNativeProof(body,now)
 this.Capture(now);local e=pilotEvidence
 assert(e and e.epoch==epoch and e.bodyType==body and e.valid==true,"native position delta, stable hold and original-IH return are not yet verified")
 assert(context()and definitions[body]and not definitions[body].protected and freshGuard(e.spec),"ordinary live Mother Base adult with the same native identity required")
 local f=assert(io.open(InfCore.paths.mod.."nlab/ih-staff-proof-receipt.txt","rb"),"fixed native proof receipt missing")
 local raw=f:read(4097);f:close();assert(type(raw)=="string"and #raw<=4096,"proof receipt exceeds limit")
 local r={};local allowed={schema=true,body=true,identity=true,evidence=true,visual=true}
 for line in raw:gmatch("[^\r\n]+")do local k,v=line:match("^([a-z]+)=(.+)$");assert(k and allowed[k]and not r[k],"invalid or duplicate receipt field");r[k]=v end
 assert(r.schema=="1"and r.body==body and r.identity==e.name and r.visual=="passed"and type(r.evidence)=="string"and #r.evidence>=8,"receipt body/identity does not match measured native pilot")
 this.RegisterNativeProof(body,{walk=true,hold=true,release=true,evidence=r.evidence});pilotEvidence=nil
 return {accepted=true,bodyType=body,evidence=r.evidence}
end
function this.PostModuleReload(previous)
 -- Never stack competing closures. Old active native ownership becomes observation-only until fresh admission.
 if previous and previous.Save then this.Restore(previous.Save())end
 if previous and previous.DetachController then previous.DetachController()end
end

-- Manual collect-evidence probe. Automatic nativeProofs and original IH behavior are retained.
-- Cleanup intentionally returns this one actor to normal randomized IH initialization.
local function manualOwned(m)
 return m and manualLease==m and owners[m.id]==m.owner and epoch==m.epoch and InfNPC==m.module
  and hook==m.hook and InfNPC.InitCluster==m.wrapper and InfNPC.npcInfo==m.source and m.source[m.locator]==m.row
end
local function manualLive(m)
 return manualOwned(m)and type(InfNPC.IsMbAdditionalNpcsEnabled)=="function"and InfNPC.IsMbAdditionalNpcsEnabled()==true and freshGuard(m.spec)and GameObject.GetGameObjectId(m.locator)==m.id
end
local function manualRetire(m,state)
 if owners[m.id]==m.owner then owners[m.id]=nil;pending[m.id]=nil;observationCache[m.id]=nil end
 if hook==m.hook and not next(owners)then this.DetachController()end
 m.state=state;manualLast=m;manualLease=nil
end
function this.ManualEvidenceStatus()
 local m=manualLease or manualLast
 if not m then return {active=false,state="idle",nativeWalkingProven=false}end
 local out={};for _,k in ipairs({"id","name","locator","bodyType","route","routePoint","started","deadline","measurementStarted","measurementEnded","state","travelled","netMeters","sampleCount","movingSamples","maxObservedSpeed","arrivalDistance","arrived","discontinuous","safetyAborted","cleanupBy","cleanupReason"})do out[k]=m[k]end
 out.active=manualLease~=nil;out.samples=m.samples;out.nativeWalkingProven=false;out.nativeCleanupProven=false
 out.telemetryCandidate=(m.sampleCount or 0)>=12 and(m.movingSamples or 0)>=6 and(m.netMeters or 0)>=2 and(m.measurementEnded or m.lastSample or 0)-(m.measurementStarted or 0)>=6 and m.arrived==true and not m.discontinuous and not m.safetyAborted
 out.cleanupContract="same identity returned to original IH ownership with randomized normal pose/placement; prior pose/route not restored"
 return out
end
function this.ReserveManualEvidence(locator,now,r)
 assert(finite(now)and now>=0,"finite nonnegative time required")
 assert(type(locator)=="string"and locator:match("^ih_hostage_%d%d%d%d$"),"exact original locator required")
 assert(not manualLease and not pilot and not inspection and not inspectionBlocked and not autoRequested and not next(owners)and not hook,"another owner, hook or test is active")
 assert(type(r)=="table"and r.ordinaryAdult==true and r.namedChildStoryExcluded==true and r.foreignOwnershipExcluded==true and r.original30Verified==true and type(r.evidence)=="string"and #r.evidence>=8,"root identity/protected-actor evidence required")
 this.Capture(now)
 assert(context()and not manualLease and not pilot and not inspection and not autoRequested and not next(owners)and not hook,"context or owner changed during observation")
 local s;for _,v in ipairs(roster)do if v.locator==locator then assert(not s,"duplicate locator");s=v end end
 assert(s,"exact adult locator not observed")
 local def=definitions[s.bodyType]
 assert(def and not def.protected and s.engineType=="TppHostage2"and not s.bodyType:match("CHILD")and not s.bodyType:match("KAZ")and not s.bodyType:match("OCELOT"),"ordinary adult body required")
 assert(r.id==s.id and r.name==s.name and r.epoch==epoch and r.bodyType==s.bodyType,"receipt identity mismatch")
 assert(freshGuard(s)and GameObject.GetGameObjectId(locator)==s.id,"fresh typed/name identity required")
 assert(InfNPC and type(InfNPC.InitCluster)=="function"and type(InfNPC.npcInfo)=="table"and type(InfNPC.IsMbAdditionalNpcsEnabled)=="function"and InfNPC.IsMbAdditionalNpcsEnabled()==true,"original controller unavailable")
 local source=InfNPC.npcInfo;local row=assert(source[locator],"source row absent")
 local o=recordFor(s);o.state="manual_reserved";o.manualEvidence=true
 manualSerial=manualSerial+1;local token={serial=manualSerial}
 local m={token=token,id=s.id,name=s.name,locator=locator,bodyType=s.bodyType,epoch=epoch,spec=s,owner=o,module=InfNPC,source=source,row=row,callback=InfNPC.InitCluster,
  started=now,deadline=now+30,state="reserved",route="nlab_muster_00",routePoint=0,samples={},sampleCount=0,movingSamples=0,travelled=0,netMeters=0,maxObservedSpeed=0}
 -- Own the exact actor before installing a hook or issuing the first native write.
 owners[s.id]=o;manualLease=m
 if not this.AttachController()then if owners[s.id]==o then owners[s.id]=nil end;manualLease=nil;error("controller reservation failed")end
 m.hook=hook;m.wrapper=hook.wrapper
 return token,this.ManualEvidenceStatus()
end
function this.BeginManualEvidence(token,now,r)
 local m=manualLease
 if not m or m.token~=token then return false,"not_owned"end
 if not finite(now)or now<m.started then return false,"invalid_time"end
 if now>=m.deadline then this.StopManualEvidence(token,now,"deadline");return false,"deadline"end
 if m.state~="reserved"then return false,"already_started_or_cleaning"end
 if not manualLive(m)then this.StopManualEvidence(token,now,"identity_or_owner_changed");return false,"identity_or_owner_changed"end
 -- floorReviewed attests ROOT visual inspection of a continuous short ground path, not navigation/physics proof.
 if type(r)~="table"or r.route~="nlab_muster_00"or r.point~=0 or r.currentLoadedRoute~=true or r.floorReviewed~=true or type(r.routeEvidence)~="string"or #r.routeEvidence<8 or type(r.currentFRTSha256)~="string"or not r.currentFRTSha256:match("^%x+$")or #r.currentFRTSha256~=64 then return false,"current_route_binding_or_floor_unproved"end
 local q=r.endpointWorld
 if type(q)~="table"or not finite(q.x)or not finite(q.y)or not finite(q.z)or not finite(r.arrivalTolerance)or r.arrivalTolerance<=0 or r.arrivalTolerance>1 or not finite(r.maxStepSpeed)or r.maxStepSpeed<=0 or r.maxStepSpeed>10 then return false,"geometry_or_safety_speed_cap_invalid"end
 local p=realPosition(command(m.id,{id="GetPosition"}));if not p then return false,"position_unavailable"end
 -- Compare the supplied endpoint against this ACTUAL fresh native position before setup writes.
 if (q.x-p.x)^2+(q.y-p.y)^2+(q.z-p.z)^2>25 or math.abs(q.y-p.y)>.25 then return false,"short_path_endpoint_out_of_bounds"end
 m.endpoint={x=q.x,y=q.y,z=q.z};m.arrivalTolerance=r.arrivalTolerance;m.maxStepSpeed=r.maxStepSpeed;m.currentFRTSha256=r.currentFRTSha256;m.routeEvidence=r.routeEvidence
 resetBudget(now)
 local commands=setupCommands(m.route)
 if frameWrites+#commands>limits.writesPerTick then return false,"setup_budget_unavailable"end
 m.initial=p;m.previous=p;m.lastSample=now;m.measurementStarted=now;m.state="setup";m.touched=true
 local ok,err=budgetSend(m.owner,commands)
 if not ok then m.state="cleanup_pending";this.StopManualEvidence(token,now,"setup_failed:"..tostring(err));return false,"setup_failed"end
 m.state="walking";m.owner.state="manual_walking"
 return true,this.ManualEvidenceStatus()
end
function this.ObserveManualEvidence(now)
 local m=manualLease;if not m or m.state~="walking"then return end
 if not finite(now)or now<m.lastSample then return end
 if not manualLive(m)then this.StopManualEvidence(m.token,now,"identity_or_owner_changed");return end
 if now-m.lastSample<.5 then return end
 local p=realPosition(command(m.id,{id="GetPosition"}));if not p then this.StopManualEvidence(m.token,now,"position_unavailable");return end
 local dt=now-m.lastSample;local dx,dz=p.x-m.previous.x,p.z-m.previous.z;local d=math.sqrt(dx*dx+dz*dz);local speed=d/dt
 m.travelled=m.travelled+d;m.netMeters=math.sqrt((p.x-m.initial.x)^2+(p.z-m.initial.z)^2);m.maxObservedSpeed=math.max(m.maxObservedSpeed,speed)
 m.arrivalDistance=math.sqrt((p.x-m.endpoint.x)^2+(p.z-m.endpoint.z)^2);m.arrived=m.arrivalDistance<=m.arrivalTolerance and math.abs(p.y-m.endpoint.y)<=m.arrivalTolerance
 m.sampleCount=m.sampleCount+1;if d>.03 then m.movingSamples=m.movingSamples+1 end
 m.samples[#m.samples+1]={time=now,x=p.x,y=p.y,z=p.z,deltaHorizontal=d,speed=speed,arrivalDistance=m.arrivalDistance}
 m.previous=p;m.lastSample=now
 if math.abs(p.y-m.initial.y)>.5 then m.safetyAborted=true;this.StopManualEvidence(m.token,now,"vertical_envelope_exceeded");return end
 if m.netMeters>6 then m.safetyAborted=true;this.StopManualEvidence(m.token,now,"distance_envelope_exceeded");return end
 -- maxStepSpeed is an explicit test safety cap; measured native baseline speed is still unknown.
 if speed>m.maxStepSpeed then m.discontinuous=true;this.StopManualEvidence(m.token,now,"speed_discontinuity")end
end
function this.StopManualEvidence(token,now,reason)
 local m=manualLease;if not m or m.token~=token then return false,"not_owned"end
 if not finite(now)or now<m.started then return false,"invalid_time"end
 -- Close measured walking BEFORE any restoration command or cleanup-only Warp.
 if not m.measurementEnded then m.measurementEnded=now;m.cleanupBy=now+5;m.cleanupReason=reason or "manual_stop"end
 if not manualLive(m)then manualRetire(m,"cleanup_held_foreign_or_stale_no_write");return false,this.ManualEvidenceStatus()end
 if not m.touched then manualRetire(m,"released_unmodified");return true,this.ManualEvidenceStatus()end
 resetBudget(now)
 if frameWrites+8>limits.writesPerTick then
  if now>=m.cleanupBy then manualRetire(m,"cleanup_budget_expired_reload_required");return false,this.ManualEvidenceStatus()end
  m.state="cleanup_pending";return false,this.ManualEvidenceStatus()
 end
 m.state="cleaning";frameWrites=frameWrites+8;frameIHRestores=frameIHRestores+1
 -- restoreOriginal scopes npcInfo to this exact ordinary adult and restores table/environment on error.
 local ok,err=restoreOriginal(m.owner)
 m.cleanupError=not ok and tostring(err)or nil
 manualRetire(m,ok and "original_IH_handoff_issued"or "cleanup_failed_reload_required")
 return ok,this.ManualEvidenceStatus()
end
return this
