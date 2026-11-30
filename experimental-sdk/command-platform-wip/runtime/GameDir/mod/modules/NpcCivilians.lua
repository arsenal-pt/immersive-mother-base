-- Private walking-only Mother Base lab. Player input and camera are untouched.
local this={updateRate=0,execState={nextUpdate=0}}
local specs={
 {body="PRISONER_AFGH",bodyId=TppEnemyBodyId.prs2_main0_v00,faceId=195},
 {body="PRISONER_AFGH",bodyId=TppEnemyBodyId.prs2_main0_v01,faceId=201},
 {body="DOCTOR_0",bodyId=TppEnemyBodyId.dct0_v00},
 {body="DOCTOR_0",bodyId=TppEnemyBodyId.dct0_v01},
 {body="PRISONER_AFGH_FEMALE",bodyId=TppEnemyBodyId.prs3_main0_v00,faceId=400},
 {body="PRISONER_AFGH_FEMALE",bodyId=TppEnemyBodyId.prs3_main0_v01,faceId=410},
 {body="NURSE_3_FEMALE",bodyId=TppEnemyBodyId.nrs0_v00},
 {body="NURSE_3_FEMALE",bodyId=TppEnemyBodyId.nrs0_v02},
}
for i,s in ipairs(specs)do s.name=string.format("ih_hostage_%04d",i-1)end
local started,nextStatus=false,0
local staffHidden=false
local actors,errors,routes={},{},{}
local function errorOnce(e)
 if #errors<32 then errors[#errors+1]=tostring(e)end
end
local function send(id,c)
 local ok,e=pcall(GameObject.SendCommand,id,c)
 if not ok then errorOnce(c.id..": "..tostring(e))end
 return ok
end
function this.AddMissionPacks(missionCode,packPaths)
 -- Only the explicitly selected private lab owns these shared locator parts/packs.
 local known=gvars and type(gvars.usingNormalMissionSlot)=="boolean"or false
 local slot;if known then slot=gvars.usingNormalMissionSlot end
 this.packPhase={schema=1,version="0.2.3-lab-pack-gate",mission=missionCode,normalSlotKnown=known,normalSlot=slot,admitted=false,packsAdded=0,partsAssigned=0,fovaSettings=0}
 if missionCode~=30050 or not known or slot~=false then return end
 local before=#packPaths
 local added,settings={},{}
 for _,s in ipairs(specs)do
  local body=assert(InfBodyInfo.bodyInfo[s.body]);assert(body.partsPathHostage,"civilian parts missing")
  if not added[s.body]then InfEneFova.AddBodyPackPaths(body,"HOSTAGE");added[s.body]=true end
  TppHostage2.SetUniquePartsPath{gameObjectType="TppHostage2",locatorName=s.name,parts=body.partsPathHostage}
  settings[#settings+1]={type="hostage",name=s.name,bodyId=s.bodyId,faceId=s.faceId}
 end
 TppEneFova.AddUniqueSettingPackage(settings)
 packPaths[#packPaths+1]="/Assets/tpp/pack/mission2/ih/ih_hostage_loc30.fpk"
 packPaths[#packPaths+1]="/Assets/tpp/pack/mission2/nlab/nlab_civilians.fpk"
 this.packPhase.admitted=true;this.packPhase.packsAdded=#packPaths-before;this.packPhase.partsAssigned=#specs;this.packPhase.fovaSettings=#settings
end
function this.OnAllocateTop()
 started=false;nextStatus=0;staffHidden=false;actors={};errors={};routes={}
 _G.NlabCivilianGroupActive=false;_G.NlabCivilianFreeze=false
end
local function collectRoutes()
 local cid=MotherBaseStage.GetCurrentCluster()+1
 local fn=TppEnemy.GetMBEnemyAssetTable or mvars.mbSoldier_funcGetAssetTable
 if not fn then return end
 local assets=fn(cid);local seen={}
 local grade=TppLocation.GetMbStageClusterGrade(cid)
 for p=0,grade-1 do
  local platform=assets and assets["plnt"..p]
  if platform and platform.soldierRouteList then
   for _,category in ipairs({"Sneak","Night"})do
    for _,group in ipairs(platform.soldierRouteList[category]or {})do
     for _,r in ipairs(group.inPlnt or {})do
      if type(r)=="string"and not seen[r]then
       seen[r]=true;routes[#routes+1]=r
      end
     end
    end
   end
  end
 end
end
local function walk(id,route,urgent)
 -- This complete native command combination was verified in game on all eight actors.
 send(id,{id="SetHostage2Flag",flag="commonNpc",on=true})
 send(id,{id="SetPlayerDistanceCheck",enabled=false})
 send(id,{id="SetForceScared",scared=false,ever=false,time=0})
 send(id,{id="SetEverDown",enabled=false})
 send(id,{id="SetHostage2Flag",flag="unlocked",on=false,updateModel=false})
 send(id,{id="SetFollowed",enable=false})
 send(id,{id="SetSneakRoute",route=route,point=0})
end
local function assign(id,a,now,index,reason)
 if #routes==0 then return end
 if not index then
  index=math.random(1,#routes)
  if routes[index]==a.route and #routes>1 then index=(index%#routes)+1 end
 end
 a.route=routes[index];a.assignedAt=now;a.lastMoved=now
 a.nextChange=now+math.random(150,260);a.reason=reason
 a.routeChanges=a.routeChanges+1
 walk(id,a.route)
end
function this.Setup(now,adopt)
 collectRoutes()
 if #routes==0 then errorOnce("No native paths on the built Mother Base cluster");return end
 for i,s in ipairs(specs)do
  local id=GameObject.GetGameObjectId("TppHostage2",s.name)
  if id~=GameObject.NULL_ID then
   if not adopt then
    send(id,{id="SetEnabled",enabled=true})
    send(id,{id="SetHostage2Flag",flag="unlocked",on=true,updateModel=true})
    send(id,{id="SetHostage2Flag",flag="disableFulton",on=true})
    send(id,{id="SetDisableDamage",life=true,faint=true,sleep=true})
    send(id,{id="SetIgnoreDisableNpc",enable=true})
    -- Initial placement only. Route changes and recovery never teleport an NPC.
    send(id,{id="Warp",degRotationY=180,position=Vector3(4+((i-1)%4)*3,0,-40+math.floor((i-1)/4)*6)})
   end
   local p=GameObject.SendCommand(id,{id="GetPosition"})
   local a={index=i,travelled=0,lastMoved=now,routeChanges=0,recoveries=0,
    x=p:GetX(),y=p:GetY(),z=p:GetZ(),minY=p:GetY(),maxY=p:GetY()}
   actors[id]=a
   assign(id,a,now,((i-1)%#routes)+1,adopt and "live-adoption"or "spawn")
   a.nextChange=now+90+(i-1)*11+math.random(0,15)
  else errorOnce("Missing "..s.name)end
 end
 started=true
end
function this.AdoptExisting(now)
 this.OnAllocateTop();this.Setup(now,true)
end
function this.GetRoster()
 local list={}
 for i,s in ipairs(specs)do
  local id=GameObject.GetGameObjectId("TppHostage2",s.name)
  if actors[id]and GameObject.SendCommand(id,{id="GetLifeStatus"})~=TppGameObject.NPC_LIFE_STATE_DEAD then
   local role=s.body=="DOCTOR_0"and "doctor"or(s.body=="NURSE_3_FEMALE"and "nurse"or "contractor")
   list[#list+1]={id=id,name=s.name,index=i,label=string.format("%s %02d",role,i),role=role,kind="civilian"}
  end
 end
 return list
end
function this.GetObservations()
 local out={}
 for id in pairs(actors)do
  local p=GameObject.SendCommand(id,{id="GetPosition"})
  local r=GameObject.SendCommand(id,{id="GetRotationY"})
  out[id]={x=p:GetX(),y=p:GetY(),z=p:GetZ(),yaw=r and r*180/math.pi or nil,
   nativeLifeStatus=GameObject.SendCommand(id,{id="GetLifeStatus"}),available=GameObject.SendCommand(id,{id="GetLifeStatus"})==TppGameObject.NPC_LIFE_STATE_NORMAL,real=GameObject.SendCommand(id,{id="IsReal"})==true,equip=GameObject.SendCommand(id,{id="GetCurrentEquipId"})}
 end
 return out
end
function this.ApplyLifeAction(action,now)
 local id=action.actor;local a=actors[id]
 if not a or GameObject.SendCommand(id,{id="GetLifeStatus"})~=TppGameObject.NPC_LIFE_STATE_NORMAL then return end
 if action.kind=="roam"or action.kind=="move"then
  if a.poseHeld then
   send(id,{id="SpecialAction",action="PlayStance",stance="Stand",autoFinish=true,override=true,enableFinishInterrupted=true})
   a.poseHeld=false
  end
  a.lifeControlled=action.kind~="roam";a.controlTarget=action.kind=="move"and action.target or nil;a.detourUntil=nil
  if action.kind=="roam"then assign(id,a,now,nil,"life: roaming")
  else
   a.route=action.target.route;a.lastMoved=now;a.assignedAt=now;a.reason="life: destination"
   walk(id,a.route,action.target.urgency=="muster")
  end
 elseif action.kind=="hold"then
  a.lifeControlled=true;a.poseHeld=true;a.controlTarget=nil;a.detourUntil=nil;a.reason="life: standing"
  send(id,{id="SetHostage2Flag",flag="unlocked",on=true,updateModel=true})
  send(id,{id="SpecialAction",action="PlayMotion",path="/Assets/tpp/motion/SI_game/fani/bodies/ptn0/ptn0/ptn0_guilty_c_idl.gani",autoFinish=false,override=true,
   startPosition=Vector3(action.target.x,action.target.y,action.target.z),startAngleY=action.target.yaw*math.pi/180,
   disableMove=true,enableGravity=true,enableCollision=true,enableFinishInterrupted=true})
 end
end
function this.Update(checks,now)
 if vars.missionCode~=30050 or gvars.usingNormalMissionSlot or not checks.inGame or not checks.missionCanStart then return end
 if not started then this.Setup(now,false)end
 if now<nextStatus then return end;nextStatus=now+.5
 local rows,ee={},{};local realCount=0
 for i,s in ipairs(specs)do
  local id=GameObject.GetGameObjectId("TppHostage2",s.name);local a=actors[id]
  if a then
   local p=GameObject.SendCommand(id,{id="GetPosition"});local real=GameObject.SendCommand(id,{id="IsReal"})
   if real then realCount=realCount+1 end
   local x,y,z=p:GetX(),p:GetY(),p:GetZ()
   local delta=math.sqrt((x-a.x)^2+(y-a.y)^2+(z-a.z)^2)
   a.travelled=a.travelled+delta;if delta>.03 then a.lastMoved=now end
   a.x=x;a.y=y;a.z=z;a.minY=math.min(a.minY,y);a.maxY=math.max(a.maxY,y)
   if a.lifeControlled and a.controlTarget and not a.poseHeld then
    if a.detourUntil and now>=a.detourUntil then
     a.route=a.controlTarget.route;a.detourUntil=nil;a.lastMoved=now;a.assignedAt=now
     a.reason="life: retry destination";walk(id,a.route,a.controlTarget.urgency=="muster")
    elseif not a.detourUntil and real and now-a.lastMoved>25 and now-a.assignedAt>25 then
     a.recoveries=a.recoveries+1;assign(id,a,now,nil,"life: walking detour")
     a.detourUntil=now+18
    end
   end
   if not _G.NlabCivilianFreeze and not a.lifeControlled then
    if real and now-a.lastMoved>25 and now-a.assignedAt>25 then
     a.recoveries=a.recoveries+1;assign(id,a,now,nil,"stuck-recovery")
    elseif now>=a.nextChange then assign(id,a,now,nil,"random-roaming")end
   end
   local eq=GameObject.SendCommand(id,{id="GetCurrentEquipId"})
   local action=GameObject.SendCommand(id,{id="GetActionStatus"})
   rows[#rows+1]=string.format('{"id":%d,"gender":"%s","body":"%s","real":%s,"equip":%d,"route":"%s","moving":%s,"travelled":%.3f,"stalledFor":%.1f,"routeChanges":%d,"recoveries":%d,"reason":"%s","nextChange":%.1f,"action":"%s","minY":%.3f,"maxY":%.3f,"x":%.3f,"y":%.3f,"z":%.3f}',id,i<=4 and "male"or "female",s.body,tostring(real==true),eq or -1,a.route,tostring(delta>.03),a.travelled,now-a.lastMoved,a.routeChanges,a.recoveries,a.reason,a.nextChange,tostring(action),a.minY,a.maxY,x,y,z)
  end
 end
 if realCount==8 and not staffHidden then
  staffHidden=true
  _G.NlabCivilianGroupActive=true
  for i=0,3 do
   local id=GameObject.GetGameObjectId("TppSoldier2",string.format("ly003_cl00_npc0000|cl00pl0_uq_0000_npc2|sol_plnt0_%04d",i))
   if id~=GameObject.NULL_ID then send(id,{id="SetEnabled",enabled=false})end
  end
 end
 for _,e in ipairs(errors)do ee[#ee+1]='"'..e:gsub('"',"'"):gsub('[\r\n]',' ')..'"'end
 local f=io.open(InfCore.paths.mod.."nlab_civilian_status.json","w")
 if f then f:write('{"version":"0.1.15","time":'..now..',"realCount":'..realCount..',"routeCount":'..#routes..',"actors":['..table.concat(rows,',')..'],"errors":['..table.concat(ee,',')..']}');f:close()end
end
return this
