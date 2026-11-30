-- Local single-player NPC lab using native Mother Base navigation and actor pools.
local this={updateRate=0,execState={nextUpdate=0}}
this.registerMenus={"npcTrainingMenu"}
this.npcTrainingMenu={parentRefs={"InfMenuDefs.inMissionMenu","InfMenuDefs.safeSpaceMenu"},options={"NpcTraining.StartTraining","NpcTraining.ReturnToPreviousMission"}}
this.langStrings={eng={npcTrainingMenu="NPC training",startTraining="Enter NPC training area",returnToPreviousMission="Return to previous mission"},help={eng={npcTrainingMenu="Friendly NPC movement and behavior testing at Mother Base.",startTraining="Start the local NPC test scene. Your previous mission checkpoint is preserved.",returnToPreviousMission="Leave the NPC test and reload your previous mission checkpoint."}}}
function this.StartTraining()
 if vars.missionCode==30050 and not gvars.usingNormalMissionSlot then return end
 _G.NlabRestoreCommanderOnNextStart=true;Ivars.mbDemoSelection:Set(2);InfMenu.MenuOff();TppMission.AbortMission{nextMissionId=30050,isNoSave=true,isInterrupt=true}
end
function this.ReturnToPreviousMission()
 _G.NpcLabStayInTraining=false
 if vars.missionCode~=30050 or gvars.usingNormalMissionSlot then return end
 InfMenu.MenuOff();local previous=vars.missionCode;TppMission.SafeStopSettingOnMissionReload();TppMission.ResetEmegerncyMissionSetting()
 TppSave.VarRestoreOnContinueFromCheckPoint();TppMain.ReservePlayerLoadingPosition(TppDefine.MISSION_LOAD_TYPE.CONTINUE_FROM_CHECK_POINT)
 TppMission.RequestLoad(vars.missionCode,previous,{showLoadingTips=false})
end
local names={};for i=0,3 do names[#names+1]=string.format("ly003_cl00_npc0000|cl00pl0_uq_0000_npc2|sol_plnt0_%04d",i)end
local routes={"bapl_pedestrian_loop","npc_training_reverse"}
local started,walking,nextStatus,activateAt=false,false,0,0
local phase,retryAfter,errors={},{},{}
local function active()return vars.missionCode==30050 and not gvars.usingNormalMissionSlot end
local function cmd(id,c)local ok,err=pcall(GameObject.SendCommand,id,c);if not ok then errors[#errors+1]=c.id..": "..tostring(err)end end
function this.AddMissionPacks(missionCode,packPaths)
 if missionCode==30050 then packPaths[#packPaths+1]="/Assets/tpp/pack/mission2/nlab/nlab_training.fpk" end
end
function this.OnAllocateTop()started=false;walking=false;phase={};retryAfter={};errors={}end
function this.SetupActors(now)
 TppClock.SetTime("12:00:00");TppClock.Stop()
 for i,name in ipairs(names)do
  local id=GameObject.GetGameObjectId("TppSoldier2",name)
  if id~=GameObject.NULL_ID then
   -- Native MB actors initialize their models in DD mode. Switch AI only after initialization.
   TppEnemy.SetSoldierType(id,EnemyType.TYPE_DD)
   cmd(id,{id="ChangeFova",faceId=222,balaclavaFaceId=222,bodyId=TppEnemyBodyId.dds3_main0_v00})
   cmd(id,{id="SetFriendly",enabled=true});cmd(id,{id="SetUnarmed",enabled=true})
   cmd(id,{id="SetEnabled",enabled=true,noAssignRoute=true})
   cmd(id,{id="SetIgnoreDisableNpc",enable=true});cmd(id,{id="SetForceRealize",forceRealize=true})
   cmd(id,{id="SetSneakRoute",route=routes[1],point=i-1,isRelaxed=true})
  else errors[#errors+1]="Missing actor "..name end
 end
 started=true;activateAt=now+2
end
function this.StartWalking(now)
 for i,name in ipairs(names)do
  local id=GameObject.GetGameObjectId("TppSoldier2",name)
  if id~=GameObject.NULL_ID then
   TppEnemy.SetSoldierType(id,EnemyType.TYPE_SOVIET)
   cmd(id,{id="SetFriendly",enabled=true});cmd(id,{id="SetUnarmed",enabled=true})
   cmd(id,{id="SetSaluteDisable",enabled=true});cmd(id,{id="SetSaluteMoraleDisable",enabled=true})
   cmd(id,{id="SetDisableOccasionalChat",disable=true})
   phase[id]=1;retryAfter[id]=now+3
   cmd(id,{id="SetSneakRoute",route=routes[1],point=i-1,isRelaxed=true})
  end
 end
 walking=true;InfCore.Log("NPC TRAINING walking enabled on four friendly actors; errors="..#errors,false,true)
end
function this.Update(checks,now)
 if NpcCivilians and NpcCivilians.GetRoster and #NpcCivilians.GetRoster()==8 then return end
 if not active()or not checks.inGame or not checks.missionCanStart then return end
 if not started then this.SetupActors(now)end
 if not walking and now>=activateAt then this.StartWalking(now)end
 if now<nextStatus then return end;nextStatus=now+.5
 local rows,errRows={},{}
 for _,name in ipairs(names)do
  local id=GameObject.GetGameObjectId("TppSoldier2",name)
  if id~=GameObject.NULL_ID then
   local route=routes[phase[id]or 1];local p=GameObject.SendCommand(id,{id="GetPosition"})
   local onRoute=GameObject.SendCommand(id,{id="IsOnRoute",route=route})
   if walking and not onRoute and now>=(retryAfter[id]or now+1)then
    phase[id]=(phase[id]==1)and 2 or 1;route=routes[phase[id]]
    cmd(id,{id="SetSneakRoute",route=route,point=0,isRelaxed=true});retryAfter[id]=now+3
   end
   rows[#rows+1]=string.format('{"id":%d,"configuredFriendly":true,"route":"%s","onRoute":%s,"x":%.4f,"y":%.4f,"z":%.4f}',id,route,tostring(onRoute==true),p:GetX(),p:GetY(),p:GetZ())
  end
 end
 for _,v in ipairs(errors)do errRows[#errRows+1]='"'..v:gsub('"',"'"):gsub('[\r\n]',' ')..'"'end
 local f=io.open(InfCore.paths.mod.."nlab_training_status.json","w")
 if f then f:write(string.format('{"version":"0.1.3","mission":30050,"time":%.3f,"walking":%s,"actors":[%s],"errors":[%s]}',now,tostring(walking),table.concat(rows,','),table.concat(errRows,',')));f:close()end
end
return this
