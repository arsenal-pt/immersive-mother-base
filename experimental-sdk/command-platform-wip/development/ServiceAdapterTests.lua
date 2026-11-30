-- Actual adapters exercised with engine/file APIs replaced by deterministic stubs.
local Tests={}
function Tests.Run(S)
 local results={}
 local function test(name,fn)local ok,e=pcall(fn);results[#results+1]={name=name,passed=ok,error=not ok and tostring(e)or nil}end
 local checks={inGame=true,missionCanStart=true}
 local function registry()return assert(loadstring(S.registry))()end
 local function soldier()
  local state={x=10,status=1,life=0,sent={}}
  InfCore={paths={mod="memory/"}};vars={missionCode=30050};mvars={}
  MotherBaseStage={GetCurrentCluster=function()return 0 end}
  TppLocation={GetMbStageClusterGrade=function()return 1 end}
  TppGameObject={NPC_STATE_DISABLE=0,NPC_LIFE_STATE_NORMAL=0,NPC_LIFE_STATE_DEAD=2}
  TppMotherBaseManagement={GetMbsStaffCombatRank=function()return 3 end}
  TppEnemy={GetMBEnemyAssetTable=function()return {plnt0={soldierList={"native_1"},soldierRouteList={Sneak={{inPlnt={"patrol_a","patrol_b"}}},Night={}}}}end}
  GameObject={NULL_ID=65535,GetGameObjectId=function()return 1060 end}
  GameObject.SendCommand=function(id,c)
   if c.id=="GetPosition"then return {GetX=function()return state.x end,GetY=function()return 0 end,GetZ=function()return 10 end}end
   if c.id=="GetStatus"then return state.status end
   if c.id=="GetLifeStatus"then return state.life end
   if c.id=="GetStaffId"then return 10001 end
   if c.id=="GetCurrentEquipId"then return 0 end
   assert(c.id=="SetSneakRoute","unexpected engine request "..tostring(c.id))
   state.sent[#state.sent+1]=c;return true
  end
  io={open=function(path,mode)
   if mode=="r"then return nil end
   return {write=function()end,close=function()end}
  end}
  loadfile=function(path)
   if path:match("StaffConfig.lua$")then return function()return {nativeMode=true}end end
   if path:match("NpcRegistry.lua$")then return registry end
   if path:match("native%-staff%-names.lua$")then return nil end
   error("unexpected loadfile "..path)
  end
  local api=assert(loadstring(S.soldier))();api.Update(checks,0);return api,state
 end
 local function wrapper()
  local state={now=0,clock=43200,cluster=0,grade=2,layoutCode=3,loading=false,activating=false,
   writes={},files={},builds={},steps=0,actions={}}
  InfCore={paths={mod="memory/"}};gvars={usingNormalMissionSlot=true};mvars={}
  vars={missionCode=30050,playerPosX=0,playerPosY=0,playerPosZ=0,playerRotY=0,playerCameraRotation={[0]=0,[1]=0}}
  MotherBaseStage={GetCurrentCluster=function()return state.cluster end,
   GetCurrentLayout=function()if state.contextError then error("unavailable layout")end;return state.layoutCode end,
   IsLoading=function()return state.loading end,IsActivating=function()return state.activating end}
  TppLocation={GetMbStageClusterGrade=function(cluster)assert(cluster==state.cluster+1);return state.grade end}
  TppClock={GetTime=function()return state.clock end,Start=function()end}
  TppPlayer={Warp=function()error("player warp forbidden")end}
  PlayerInfo={OrCheckStatus=function()return state.playerShowerBusy==true end};PlayerStatusEx={SHOWER=1,TOILET_DOOR=2}
  GameObject={SendCommand=function()error("unexpected native request")end}
  NpcCivilians=nil
  NpcSoldiers={GetRoster=function()return{{id=1060,index=1,name="mb_staff_10001",label="DD",role="soldier",
   kind="soldier",cluster=1,platform=state.platform or 0,pilotEligible=state.platform~=1,nativeStaffId=state.staffId or 10001}}end,
   GetObservations=function()return{[1060]={x=100,y=0,z=100,yaw=0,real=state.real~=false,available=state.available~=false,alive=true,nativeLifeStatus=0}}end,
   ApplyLifeAction=function(a,now)state.actions[#state.actions+1]=a end}
  io={open=function(path,mode)
   if mode=="r"then
    local text=state.files[path];if not text then return nil end
    return{read=function()return text end,close=function()end}
   end
   assert(mode=="w")
   return{write=function(_,data)
    state.files[path]=data;state.writes[#state.writes+1]={path=path,data=data,time=state.now}
   end,close=function()end}
  end}
  loadfile=function(path)
   local name=path:match("[^/\\]+$")
   if name=="NpcRegistry.lua"then return registry end
   if name=="NpcLifeCore.lua"then return function()
    local core=assert(loadstring(S.core))();local original=core.Step
    core.Step=function(...)state.steps=state.steps+1;return original(...)end;return core
   end end
   if name=="LifeLayout.lua"then return function()state.loadedLayout=assert(loadstring(S.layout))();if state.initialNeeds~=nil then state.loadedLayout.autonomousNeeds=state.initialNeeds end;return state.loadedLayout end end
   if name=="StaffConfig.lua"then return function()return{nativeMode=true}end end
   if name=="NativeServiceData.lua"then return function()return{privateFixture=true}end end
   if name=="NativeServiceBindings.lua"then return function()return{Build=function(context,catalog)
    assert(catalog.privateFixture);state.builds[#state.builds+1]=context
    local defs={}
     if state.pilotDefinitions and context.ready and context.layoutCode==3 and context.completedGrade>=2 and context.normalSlot then
      defs.command_2_water={service="water",cluster=1,platform=1,minimumGrade=2,enabled=context.validationMode==true or state.verified==true,
       capacity=1,serviceSeconds=90,relief={thirst=80},queue={{route=123,routePoint=0,x=10,y=0,z=10,yaw=0}},
       uses={{route=124,routePoint=0,x=12,y=0,z=10,yaw=0}}}
     end
     return defs,{enabled=context.ready,reason="mocked private catalog",context=context,facilities={},enabledCount=0,ready=false}
   end}end end
   if name=="CqcTrainingProof.lua"then return function()return{}end end
   if name=="NativeCqcTraining.lua"then return function()return{Create=function()
    return{Start=function(roster,observations,limit,validation,manual)
     state.trainingStart={limit=limit,validation=validation,manual=manual}
    end,Stop=function()end,CancelForAction=function()end,Update=function()end,
     Snapshot=function()return{automatic=false,ready=false}end}
   end}end end
   if name=="NativeHierarchy.lua"then return function()return{
    Create=function()return{}end,Sync=function()end,Save=function()return{}end,Snapshot=function()return{}end}
   end end
   if name=="life-save.lua"or name=="native-ranks.lua"then
    return state.files[path]and assert(loadstring(state.files[path]))or nil
   end
   error("unexpected wrapper load "..path)
  end
  local api=assert(loadstring(S.wrapper))()
  local function update(now)state.now=now;api.Update(checks,now)end
  local function statusWrites()
   local rows={};for _,r in ipairs(state.writes)do if r.path=="memory/nlab_life_status.json"then rows[#rows+1]=r end end;return rows
  end
  return api,state,update,statusWrites
 end
 test("shower entrance gives priority to the player on its deck",function()
  local a,s,update=wrapper();update(0)
  local entry=s.loadedLayout.facilities.shower.entry
  vars.playerPosX,vars.playerPosY,vars.playerPosZ=entry.x,entry.y,entry.z
  update(1);assert(a.GetSnapshot().facilities.shower.blockedByPlayer)
 end)
 test("recorded raised shower use keeps player priority",function()
  local a,s,update=wrapper();update(0)
  local inside=s.loadedLayout.facilities.shower.recordedPlayerInside
  vars.playerPosX,vars.playerPosY,vars.playerPosZ=inside.x,inside.y,inside.z
  s.playerShowerBusy=true
  update(1);assert(a.GetSnapshot().facilities.shower.blockedByPlayer)
 end)
 test("shower priority ignores a player on a different deck",function()
  local a,s,update=wrapper();update(0)
  local entry=s.loadedLayout.facilities.shower.entry
  vars.playerPosX,vars.playerPosZ=entry.x,entry.z
  vars.playerPosY=entry.y-3
  update(1);assert(not a.GetSnapshot().facilities.shower.blockedByPlayer)
  vars.playerPosY=entry.y+3
  s.playerShowerBusy=true
  update(2);assert(not a.GetSnapshot().facilities.shower.blockedByPlayer)
 end)
 test("adapter propagates explicit native service route point",function()
  local a,s=soldier();a.ApplyLifeAction({actor=1060,kind="move",target={route="service_endpoint",routePoint=5}},0)
  local c=s.sent[#s.sent];assert(c.point==5 and c.route=="service_endpoint"and c.isRelaxed==true)
 end)
 test("adapter preserves the legacy default route point zero",function()
  local a,s=soldier();a.ApplyLifeAction({actor=1060,kind="move",target={route="service_endpoint"}},0)
  assert(s.sent[#s.sent].point==0)
 end)
 test("adapter propagates numeric route identifiers without coercion",function()
  local a,s=soldier();a.ApplyLifeAction({actor=1060,kind="move",target={route=1058141126,routePoint=2}},0)
  assert(s.sent[#s.sent].route==1058141126 and s.sent[#s.sent].point==2)
 end)
 test("navigation retry restores the service point and urgency",function()
  local a,s=soldier();a.ApplyLifeAction({actor=1060,kind="move",target={route="endpoint",routePoint=5,urgency="muster"}},0)
  a.Update(checks,31);assert(a.GetNativeInfo()[1060].detourUntil==46)
  s.x=11;a.Update(checks,40);s.x=12;a.Update(checks,46)
  local c=s.sent[#s.sent];assert(c.route=="endpoint"and c.point==5 and c.isRelaxed==false)
 end)
 test("unavailable native staff reject service points and retry commands",function()
  local a,s=soldier();a.ApplyLifeAction({actor=1060,kind="move",target={route="endpoint",routePoint=5}},0)
  a.Update(checks,31);local count=#s.sent;s.life=4
  a.ApplyLifeAction({actor=1060,kind="move",target={route="new_endpoint",routePoint=7}},40);a.Update(checks,46)
  assert(#s.sent==count)
 end)
 test("wrapper retains four-Hz behavior and one two-Hz canonical status file",function()
  local a,s,update,writes=wrapper();for i=0,24 do update(i*.25)end
  assert(s.steps==25 and #writes()==13)
  for _,r in ipairs(s.writes)do assert(not r.path:match("Debug[/\\]status.json$"))end
  local cfg=s.loadedLayout;assert(cfg.strictNativeObservations and cfg.deferUnboundNeeds and cfg.allowConcurrentLocalServices)
 end)
 test("wrapper refreshes native service context every two seconds",function()
  local a,s,update=wrapper();update(0)
  s.cluster=1;s.grade=3;s.layoutCode=2;s.loading=true
  for i=1,8 do update(i*.25)end
  assert(#s.builds==2)
  local c=s.builds[2];assert(c.cluster==2 and c.completedGrade==3 and c.layoutCode==2 and c.ready==false and c.normalSlot==true)
  s.loading=false;s.activating=true;for i=9,16 do update(i*.25)end
  assert(#s.builds==3 and s.builds[3].ready==false)
 end)
 test("wrapper context errors disable bindings and recover on refresh",function()
  local a,s,update=wrapper();update(0);s.contextError=true;update(2)
  local snap=a.GetSnapshot();assert(snap.serviceCoverage.enabled==false and snap.serviceCoverage.reason=="native service context unavailable")
  s.contextError=false;update(4);assert(a.GetSnapshot().serviceCoverage.enabled==true and #s.builds==2)
 end)
 test("explicit commands publish on the next behavior update before the deadline",function()
  local a,s,update,writes=wrapper();update(0);assert(#writes()==1)
  s.now=.25;a.Command("roam",.25);update(.25)
  assert(#writes()==2 and writes()[2].time==.25)
 end)
 test("manual and validation practice keep different preparation policies",function()
  local a,s,update=wrapper();update(0)
  a.Command("cqc_four",.25);assert(s.trainingStart.limit==4 and s.trainingStart.manual==true and s.trainingStart.validation==false)
  a.Command("cqc_verify",.5);assert(s.trainingStart.manual==false and s.trainingStart.validation==true)
 end)
 test("allocation clears context cache and rebuilds current services",function()
  local a,s,update=wrapper();update(0);assert(#s.builds==1)
  a.OnAllocateTop();s.layoutCode=1;s.grade=1;update(1)
  assert(#s.builds==2 and s.builds[2].layoutCode==1 and s.builds[2].completedGrade==1)
 end)

  local function pilot()
   local a,s,update=wrapper();s.platform=1;s.pilotDefinitions=true;update(0);return a,s,update
  end
  test("pilot rejects unavailable observation before changing autonomy",function()
   local a,s=pilot();s.available=false
   assert(type(a.BeginServicePilot)=="function");assert(not pcall(a.BeginServicePilot,1060,"water",120,0))
   local snap=a.GetSnapshot();assert(snap.autonomousNeeds and snap.autonomousSocial and not snap.servicePilot)
  end)
  test("pilot rejects stale heartbeat and invalid timeout",function()
   local a,s=pilot()
   assert(not pcall(a.BeginServicePilot,1060,"water",120,5))
   assert(not pcall(a.BeginServicePilot,1060,"water",9999,0))
   assert(not a.GetSnapshot().servicePilot)
  end)
  test("pilot preserves scoped binding on refresh and restores on explicit end",function()
   local a,s,update=pilot();a.BeginServicePilot(1060,"water",120,0)
   a.Request({kind="facility",facility="command_2_water",actors={1060}},0)
   assert(a.GetSnapshot().actors[1].state=="FACILITY_QUEUE")
   update(2);local snap=a.GetSnapshot()
   assert(snap.servicePilot and snap.facilities.command_2_water.enabled and not snap.autonomousNeeds)
   a.EndServicePilot("test cleanup",2);snap=a.GetSnapshot()
   assert(not snap.servicePilot and not snap.facilities.command_2_water.enabled)
   assert(snap.autonomousNeeds and snap.autonomousSocial and snap.actors[1].state=="ROAMING")
  end)
  test("pilot watchdog removes override without external sampling",function()
   local a,s,update=pilot();a.BeginServicePilot(1060,"water",10,0);update(10)
   local snap=a.GetSnapshot();assert(not snap.servicePilot and not snap.facilities.command_2_water.enabled)
   assert(snap.autonomousNeeds and snap.autonomousSocial)
  end)
  test("pilot cancels when enrolled staff identity changes",function()
   local a,s,update=pilot();a.BeginServicePilot(1060,"water",120,0);s.staffId=10002;update(.25)
   assert(not a.GetSnapshot().servicePilot)
  end)
  test("pilot cancels when the stage starts loading",function()
   local a,s,update=pilot();a.BeginServicePilot(1060,"water",120,0);s.loading=true;update(.25)
   assert(not a.GetSnapshot().servicePilot)
  end)


 test("pilot restores mixed autonomy flags independently",function()
  local a,s,update=wrapper();s.platform=1;s.pilotDefinitions=true;s.initialNeeds=false;update(0)
  a.BeginServicePilot(1060,"water",120,0);a.EndServicePilot("mixed cleanup",0)
  local snap=a.GetSnapshot();assert(not snap.autonomousNeeds and snap.autonomousSocial)
 end)
 test("pilot rejects unsupported location before changing behavior",function()
  local a,s=pilot();s.layoutCode=2
  assert(not pcall(a.BeginServicePilot,1060,"water",120,0));assert(a.GetSnapshot().autonomousNeeds)
 end)

 test("pilot accepts the latest four-Hz snapshot within a newer frame",function()
  local a,s,update=pilot();update(.1)
  a.BeginServicePilot(1060,"water",120,0);assert(a.GetSnapshot().servicePilot)
  a.EndServicePilot("snapshot/frame clock cleanup",.1)
 end)

 test("pilot cleanup preserves a newer independent assembly",function()
  local a,s,update=pilot();a.BeginServicePilot(1060,"water",120,0)
  local original=NpcSoldiers.GetRoster
  NpcSoldiers.GetRoster=function()
   local r=original();r[2]={id=1061,index=2,name="mb_staff_10002",nativeStaffId=10002,role="soldier",kind="soldier",cluster=1,platform=0,pilotEligible=true};return r
  end
  local originalObs=NpcSoldiers.GetObservations
  NpcSoldiers.GetObservations=function()
   local o=originalObs();o[1061]={x=100,y=0,z=100,real=true,available=true,alive=true};return o
  end
  update(.25);a.Request({kind="muster",actors={1061}},.25)
  local before=a.GetSnapshot();assert(before.group and before.group.kind=="MUSTER")
  a.EndServicePilot("newer assembly priority",.25)
  assert(a.GetSnapshot().group and a.GetSnapshot().group.kind=="MUSTER")
 end)

 test("already verified water cannot be replaced by a validation override",function()
  local a,s,update=wrapper();s.platform=1;s.pilotDefinitions=true;s.verified=true;update(0)
  local ok,e=pcall(a.BeginServicePilot,1060,"water",120,0)
  assert(not ok and tostring(e):match("already verified"))
  local snap=a.GetSnapshot();assert(snap.facilities.command_2_water.enabled and snap.autonomousNeeds and not snap.servicePilot)
 end)
 return{results=results}
end
return Tests
