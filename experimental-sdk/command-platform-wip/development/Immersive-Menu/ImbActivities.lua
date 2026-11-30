-- Immersive Mother Base's Infinite Heaven menu and opt-in spectator camera.
local this = {updateRate=0, execState={nextUpdate=0}}
local prefix = "ImbActivities."
local drills = {
  {scene="punch_counter", command="cqc_punch_counter", item="ImbWatchStrikes", label="Standing strikes"},
  {scene="kick_cycle", command="cqc_kick_cycle", item="ImbWatchKicks", label="Kick sparring"},
  {scene="arm_check_cycle", command="cqc_arm_check_cycle", item="ImbWatchArmCheck", label="Arm checks"},
  {scene="grounded_counter", command="cqc_grounded_counter", item="ImbWatchThrows", label="Counter throws"},
  {scene="gun_counter", command="cqc_gun_counter", item="ImbWatchDisarm", label="Weapon counter"},
}

this.registerMenus = {"imbMainMenu", "imbFightMenu", "imbToolsMenu"}
this.imbMainMenu = {
  parentRefs={"InfMenuDefs.inMissionMenu", "InfMenuDefs.safeSpaceMenu"},
  options={prefix.."ImbWatchMontage"},
}
this.imbFightMenu = {options={prefix.."ImbWatchCurrent"}}
this.imbToolsMenu = {options={}}
this.langStrings = {
  eng={
    imbMainMenu="Immersive Mother Base", imbFightMenu="Spectator camera",
    imbToolsMenu="Test tools", imbWatchMontage="Run all CQC drills",
    imbWatchCurrent="Follow the active pair", imbSwitchPair="Switch to the other pair",
    imbReleaseCamera="Return to player camera", imbEndMontage="Stop training",
    imbTrainingStatus="Show training status", imbOpenPlanner="Open floor planner in browser",
  },
  help={eng={
    imbMainMenu="Mother Base activities, training and test tools.",
    imbWatchMontage="Start both pairs on Command platform 1. The next drill starts after both pairs finish.",
    imbWatchCurrent="Attach the spectator camera to a drill already under way.",
    imbOpenPlanner="Open your local Mother Base floor planner. Start the configured workspace if needed.",
    imbReleaseCamera="Keep the training going and return the view to your character.",
    imbEndMontage="End this viewing session. Soldiers called by this montage return to their routines.",
  }},
}
for _, drill in ipairs(drills) do
  table.insert(this.imbMainMenu.options, prefix..drill.item)
  this.langStrings.eng[drill.item:sub(1,1):lower()..drill.item:sub(2)] = drill.label
end
for _, item in ipairs({"ImbSwitchPair", "ImbReleaseCamera"}) do
  table.insert(this.imbFightMenu.options, prefix..item)
end

for _,item in ipairs({"ImbEndMontage", "ImbTrainingStatus", "ImbOpenPlanner", "imbFightMenu", "imbToolsMenu"}) do
  table.insert(this.imbMainMenu.options, prefix..item)
end

local available = {}
local show
local nextUpdate = 0
local function notice(message)
  if TppUiCommand and TppUiCommand.AnnounceLogView then
    TppUiCommand.AnnounceLogView("Immersive Mother Base | "..message)
  end
end
local function removeRef(options, ref)
  for i=#options,1,-1 do
    if options[i]==ref then table.remove(options,i) end
  end
end
local function insertBefore(options, ref, before)
  removeRef(options,ref)
  for i,item in ipairs(options) do
    if item==before or item=="InfMenuCommands.GoBackItem" or item=="InfMenuCommands.MenuOffItem" then
      table.insert(options,i,ref)
      return
    end
  end
  table.insert(options,ref)
end

-- The existing releases expose a text-command dispatcher, but no list of supported
-- drills. Read its comparisons once at menu registration. Never send a probe command:
-- an unrecognised command on an older build can cancel another routine.
local function offeredDrills()
  local supported = {}
  local file = io.open(InfCore.paths.mod.."modules/NpcLife.lua", "r")
  if file then
    -- Fox's Lua line iterator can fault in the native CRT. NpcLife reads files
    -- through this whole-file path. Close the handle before parsing in Lua.
    local source = file:read("*a")
    file:close()
    for command in (source or ""):gmatch('command%s*==%s*"([%w_]+)"') do
      supported[command] = true
    end
  end
  return supported
end
-- IH calls GenerateMenus before it registers commands, adds back buttons or builds search.
function this.GenerateMenus()
  available = offeredDrills()
  for _,drill in ipairs(drills) do
    if not available[drill.command] then removeRef(this.imbMainMenu.options,prefix..drill.item) end
  end
  -- These four menus belong to the NPC lab. Other mods, including IH's priority
  -- Staff menu and the separate city project, retain all of their registrations.
  local function move(module, name, destination, oldParents, before)
    local child=module and module[name]
    if not child or not child.options then return end
    local ref=module.name.."."..name
    for _,parentRef in ipairs(oldParents) do
      local parent=InfCore.GetStringRef(parentRef)
      if parent and parent.options then removeRef(parent.options,ref) end
      if child.parentRefs then removeRef(child.parentRefs,parentRef) end
    end
    insertBefore(destination.options,ref,before)
  end
  local mission,acc="InfMenuDefs.inMissionMenu","InfMenuDefs.safeSpaceMenu"
  move(NpcLife,"npcLifeMenu",this.imbMainMenu,{mission,"NpcTraining.npcTrainingMenu"},prefix.."imbToolsMenu")
  move(NpcTraining,"npcTrainingMenu",this.imbToolsMenu,{mission,acc})
  move(NpcStaffControl,"npcStaffControlMenu",this.imbToolsMenu,{mission,"NpcLife.npcLifeMenu"})
  move(NlabActionRecorder,"actionRecorderMenu",this.imbToolsMenu,{mission})
end

local function commandPlatform()
  return vars and vars.missionCode==30050 and gvars and gvars.usingNormalMissionSlot==true
    and MotherBaseStage and MotherBaseStage.GetCurrentCluster()==0 and MotherBaseStage.GetCurrentLayout()==3
    and not MotherBaseStage.IsLoading() and not MotherBaseStage.IsActivating()
    and not (TppMission and TppMission.IsFOBMission and TppMission.IsFOBMission(vars.missionCode))
    and not (DemoDaemon and DemoDaemon.IsDemoPlaying and DemoDaemon.IsDemoPlaying())
end
local function training()
  if not NpcLife or not NpcLife.GetSnapshot then return nil end
  local snapshot=NpcLife.GetSnapshot()
  return snapshot and snapshot.cqcTraining
end
local function otherCamera()
  return (InfMain and InfMain.usingAltCamera) or (ivars and (ivars.cameraMode or 0)~=0)
end
local function releaseView(s)
  if s.cameraOwned then
    s.cameraOwned=false
    if not otherCamera() then
      pcall(Player.SetAroundCameraManualMode,false)
      if vars and vars.playerCameraRotation and s.savedPitch and s.savedYaw then
        vars.playerCameraRotation[0],vars.playerCameraRotation[1]=s.savedPitch,s.savedYaw
      end
    end
  end
  s.savedPitch,s.savedYaw,s.bearing=nil,nil,nil
end
local function endShow(message,stopClass)
  local s=show
  if not s then return end
  show=nil
  releaseView(s)
  if stopClass and s.owns and s.epoch and commandPlatform() then
    local ok,current=pcall(training)
    if ok and current and current.active and current.active.epoch==s.epoch then
      local stopped,err=pcall(NpcLife.Command,"cqc_stop")
      if not stopped then notice("Could not dismiss the drill. "..tostring(err)) end
    end
  end
  if message then notice(message) end
end
local function reason(err)
  return tostring(err):gsub("^.-:%d+:%s*","")
end
local function startDrill(s)
  local drill=s.playlist[s.index]
  local ok,err=pcall(NpcLife.Command,drill.command)
  if not ok then return false,reason(err) end
  local got,state=pcall(training)
  local active=got and state and state.active
  if not active or not active.epoch or active.rehearsal~=drill.scene then
    return false,"The training coordinator did not confirm this drill."
  end
  s.epoch,s.owns,s.waitUntil=active.epoch,true,nil
  s.pair,s.bearing=1,nil
  notice(drill.label..". The soldiers have been called to their marks.")
  return true
end
local function begin(playlist,watchCurrent)
  if not commandPlatform() then notice("Visit Command platform 1 in Mother Base free roam to watch training.");return end
  local ok,state=pcall(training)
  if not ok or not state then notice("Mother Base daily life is still loading.");return end
  local active=state.active
  if active and (not active.epoch or type(active.pairSessions)~="table") then
    notice("Another exercise is using these pads.");return
  end
  if watchCurrent then
    if not active then notice("No drill is running. Select an exercise first.");return end
    if otherCamera() then notice("Return from the Infinite Heaven camera to follow a training pair.");return end
    if not show or show.epoch~=active.epoch then
      endShow(nil,false)
      show={playlist={},index=0,pair=1,autoPair=true,epoch=active.epoch,owns=false}
    end
    show.wantsCamera=true;nextUpdate=0
    notice("Following training pair "..show.pair..".");return
  end
  if not playlist or #playlist==0 then notice("This build has no supported CQC drills installed.");return end
  local selected=playlist[1]
  if active and active.rehearsal==selected.scene then
    if not show or show.epoch~=active.epoch then
      endShow(nil,false)
      show={epoch=active.epoch,owns=false,pair=1,autoPair=true,wantsCamera=false}
    end
    show.playlist,show.index,show.waitUntil=playlist,1,nil
    notice(selected.label.." is already running.");return
  end
  local follow=show and show.wantsCamera and not otherCamera()
  if active then
    local known=false
    for _,drill in ipairs(drills) do if active.rehearsal==drill.scene then known=true;break end end
    if not known then notice("Another exercise is using these pads.");return end
    -- Stop just this CQC class. Its two station owners release their four leases
    -- synchronously. Read back the same epoch before sending a different order.
    local stopped,err=pcall(NpcLife.Command,"cqc_stop")
    if not stopped then notice(reason(err));return end
    endShow(nil,false)
    ok,state=pcall(training)
    if not ok or not state or state.active or not state.last or state.last.epoch~=active.epoch
      or state.last.cleanupComplete~=true then
      notice("The previous class is still releasing its soldiers.");return
    end
  elseif state.last and state.last.cleanupComplete==false then
    notice("The previous class is still releasing its soldiers.");return
  else
    endShow(nil,false)
  end
  local s={playlist=playlist,index=1,pair=1,autoPair=true,wantsCamera=follow==true}
  local started,detail=startDrill(s)
  if not started then notice(detail);return end
  show=s;nextUpdate=0
end
function this.ImbWatchMontage()
  local playlist={}
  for _,drill in ipairs(drills) do
    if available[drill.command] then playlist[#playlist+1]=drill end
  end
  begin(playlist,false)
end
function this.ImbWatchCurrent() begin(nil,true) end
for _,drill in ipairs(drills) do
  local selected=drill
  this[selected.item]=function()
    if available[selected.command] then begin({selected},false) end
  end
end

function this.ImbOpenPlanner()
  local path="imb-planner/Open-FloorPlanner.ps1"
  local helper=io.open(InfCore.paths.mod..path,"r")
  if not helper then notice("Install the floor planner launcher with the Immersive Mother Base menu.");return end
  helper:close()
  -- The Windows command and its arguments are constant. Only a deliberate menu
  -- click opens a browser. The detached helper checks the Project's loopback URL.
  local ok,launched=pcall(function()
    local pipe=io.popen([[start "" /b powershell.exe -NoLogo -NoProfile -WindowStyle Hidden -File "mod\imb-planner\Open-FloorPlanner.ps1" <NUL >NUL 2>&1]],"r")
    if not pipe then return false end
    return pipe:close()~=nil
  end)
  notice(ok and launched and "Opening the floor planner in your browser." or "Could not open the floor planner launcher.")
end

local function fighterPosition(fighter)
  if not fighter or type(fighter.id)~="number" then return end
  return GameObject.SendCommand(fighter.id,{id="GetPosition"})
end
local function frame(s,active)
  local pair=active.pairSessions and active.pairSessions[s.pair]
  local people=pair and pair.active and pair.active.participants
  if not people or #people~=2 then return end
  local a,b=fighterPosition(people[1]),fighterPosition(people[2])
  if not a or not b then return end
  local x,y,z=a:GetX(),a:GetY(),a:GetZ()
  local dx,dy,dz=b:GetX()-x,b:GetY()-y,b:GetZ()-z
  local separation=math.sqrt(dx*dx+dz*dz)
  if separation>8 or math.abs(dy)>2.5 then return end
  if not s.cameraOwned then
    s.savedPitch,s.savedYaw=vars.playerCameraRotation[0],vars.playerCameraRotation[1]
    s.cameraOwned=true
    Player.SetAroundCameraManualMode(true)
  end
  -- Hold a side view through a role exchange; the partners' crossing must not
  -- swing the camera round. Choose the nearest of the two side views on entry.
  if not s.bearing then
    local yaw=separation>0.25 and math.deg(math.atan2(dz,-dx)) or s.savedYaw
    if math.abs((yaw-vars.playerCameraRotation[1]+180)%360-180)>90 then yaw=yaw+180 end
    s.bearing=(yaw+180)%360-180
  end
  local pitch=-8
  vars.playerCameraRotation[0],vars.playerCameraRotation[1]=pitch,s.bearing
  Player.SetAroundCameraManualModeParams{
    target=Vector3(x+dx/2,y+dy/2+1.0,z+dz/2),distance=math.max(5.5,separation*1.25),
    focalLength=26,focusDistance=8,aperture=16,targetInterpTime=0.45,
    ignoreCollisionGameObjectName="Player",rotationLimitMinX=pitch,rotationLimitMaxX=pitch,
    rotationLimitMinY=s.bearing,rotationLimitMaxY=s.bearing,alphaDistance=0.5,
  }
  Player.UpdateAroundCameraManualModeParams()
end
function this.ImbSwitchPair()
  if not show then notice("Start watching a drill first.");return end
  show.pair=3-show.pair;show.autoPair=false;show.bearing=nil
  show.wantsCamera=not otherCamera();nextUpdate=0
  notice("Watching training pair "..show.pair..".")
end
function this.ImbReleaseCamera()
  if not show then notice("The player camera is already free.");return end
  show.wantsCamera=false;releaseView(show);notice("Player camera restored. Training continues.")
end
function this.ImbEndMontage()
  if not show then notice("No montage is running.");return end
  endShow("Montage ended.",true)
end
function this.ImbTrainingStatus()
  if not commandPlatform() then notice("Training takes place on Command platform 1.");return end
  local ok,state=pcall(training)
  local a=ok and state and state.active
  if not a then notice(show and "Between drills." or "No drill is running.");return end
  local label="Training"
  for _,drill in ipairs(drills) do if drill.scene==a.rehearsal then label=drill.label;break end end
  local phase=({ALIGNING="walking to marks",PLAYING="sparring"})[a.state] or tostring(a.state)
  notice(string.format("%s | %s | %d complete rounds at both pads",label,phase,tonumber(a.completedRounds) or 0))
end

function this.Update(checks,now)
  local s=show
  if not s then return end
  if not commandPlatform() or not checks.inGame or not checks.missionCanStart then
    endShow("Left the training area.",true);return
  end
  if now<nextUpdate then return end
  nextUpdate=now+0.75
  local ok,state=pcall(training)
  if not ok or not state then endShow("Training status became unavailable.",true);return end
  if otherCamera() then s.wantsCamera=false;releaseView(s) end
  if s.waitUntil then
    if state.active then endShow("A scheduled class is using the pads.",false);return end
    if now<s.waitUntil then return end
    local started,detail=startDrill(s)
    if not started then endShow(detail,false) end
    return
  end
  local active=state.active
  if active and active.epoch==s.epoch then
    if s.wantsCamera then
      if s.autoPair and s.pair==1 and (active.completedRounds or 0)>=1 then
        s.pair=2;s.bearing=nil
      end
      local viewed=pcall(frame,s,active)
      if not viewed then
        s.wantsCamera=false;releaseView(s);notice("Spectator camera unavailable. Training continues.")
      end
    end
    return
  end
  local last=state.last
  if active or not last or last.epoch~=s.epoch then endShow("The training session changed.",false);return end
  if last.state~="FINISHED" or last.cleanupComplete~=true then
    endShow("Drill interrupted. "..tostring(last.reason or last.state),false);return
  end
  if s.index>=#s.playlist then endShow("Training finished.",false);return end
  s.index=s.index+1;s.owns=false;s.epoch=nil;s.waitUntil=now+4
end
function this.OnAllocateTop() endShow(nil,false) end
return this
