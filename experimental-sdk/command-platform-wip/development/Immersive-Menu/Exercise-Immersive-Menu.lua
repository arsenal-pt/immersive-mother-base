-- Exercises the menu assembled from the installed IH definitions. Engine state and
-- camera calls in this file are doubles; the separate two-station test runs the controller.
local results={}
local function check(label,condition) assert(condition,label);table.insert(results,label) end
local function count(items,ref)
  local n=0;for _,v in ipairs(items) do if v==ref then n=n+1 end end;return n
end
local main,mission,acc=ImbActivities.imbMainMenu,InfMenuDefs.inMissionMenu,InfMenuDefs.safeSpaceMenu
local mainRef="ImbActivities.imbMainMenu"
check("one Immersive Mother Base entry in mission and ACC",count(mission.options,mainRef)==1 and count(acc.options,mainRef)==1)
check("watch is the first item",main.options[1]=="ImbActivities.ImbWatchMontage")
for _,ref in ipairs({"NpcTraining.npcTrainingMenu","NpcLife.npcLifeMenu","NpcStaffControl.npcStaffControlMenu","NlabActionRecorder.actionRecorderMenu"}) do
  check("no old root for "..ref,count(mission.options,ref)==0 and count(acc.options,ref)==0)
end
check("one daily life path",count(main.options,"NpcLife.npcLifeMenu")==1 and count(NpcTraining.npcTrainingMenu.options,"NpcLife.npcLifeMenu")==0)
local tools=ImbActivities.imbToolsMenu.options
check("keeps original lab actions under tools",count(tools,"NpcTraining.npcTrainingMenu")==1 and NpcTraining.npcTrainingMenu.options[1]=="NpcTraining.StartTraining")
check("optional test staff",count(tools,"NpcStaffControl.npcStaffControlMenu")==expectedOptional and count(NpcLife.npcLifeMenu.options,"NpcStaffControl.npcStaffControlMenu")==0)
check("optional player action recorder",count(tools,"NlabActionRecorder.actionRecorderMenu")==expectedOptional)
check("IH staff stays in the in-mission root",count(mission.options,"InfMBStaff.mbStaffInMissionMenu")==1 and count(main.options,"InfMBStaff.mbStaffInMissionMenu")==0)
check("unrelated submenu and third-party reference survive",count(mission.options,"OtherAddon.otherMenu")==1 and count(OtherAddon.otherMenu.options,"NpcLife.npcLifeMenu")==1)
check("normal back navigation",main.options[#main.options]=="InfMenuCommands.GoBackItem")
check("search follows the generated tree",count(InfMenuDefs.allItems.inMissionMenu,"ImbActivities.ImbWatchMontage")==1 and count(InfMenuDefs.allItems.safeSpaceMenu,"ImbActivities.ImbWatchMontage")==1)
local gunRef="ImbActivities.ImbWatchDisarm"
check("matches installed weapon-counter support",count(main.options,gunRef)==expectedGun and count(InfMenuDefs.allItems.inMissionMenu,gunRef)==expectedGun)
for _,name in ipairs({"ImbWatchStrikes","ImbWatchKicks","ImbWatchArmCheck","ImbWatchThrows"}) do
  check(name.." is a direct action",count(main.options,"ImbActivities."..name)==1)
end
local commands,notices,positions,cameras,cameraModes={},{},{},{},{}
local state,serial,now,pplaying={},0,0,false
vars={missionCode=30050,playerCameraRotation={[0]=13,[1]=22}};gvars={usingNormalMissionSlot=true}
MotherBaseStage={GetCurrentCluster=function()return 0 end,GetCurrentLayout=function()return 3 end,IsLoading=function()return false end,IsActivating=function()return false end}
TppMission={IsFOBMission=function()return false end};DemoDaemon={IsDemoPlaying=function()return pplaying end}
TppUiCommand={AnnounceLogView=function(s)table.insert(notices,s)end}
function Vector3(x,y,z)
  return {GetX=function()return x end,GetY=function()return y end,GetZ=function()return z end}
end
Player={SetAroundCameraManualMode=function(active)table.insert(cameraModes,active)end,
  SetAroundCameraManualModeParams=function(params)table.insert(cameras,params)end,UpdateAroundCameraManualModeParams=noop}
local occupied,dirtyStop=false,false
local scenes={cqc_punch_counter="punch_counter",cqc_kick_cycle="kick_cycle",cqc_arm_check_cycle="arm_check_cycle",cqc_grounded_counter="grounded_counter",cqc_gun_counter="gun_counter"}
for i=1,4 do positions[i]=Vector3(i*2,0,1) end
GameObject.SendCommand=function(id,request)assert(request.id=="GetPosition");return positions[id]end
local function running(scene)
 serial=serial+1
 local function pair(i)return {active={participants={{id=i},{id=i+1}}}} end
 return {epoch="session"..serial,rehearsal=scene,state="PLAYING",completedRounds=0,pairSessions={pair(1),pair(3)}}
end
NpcLife.GetSnapshot=function()return {cqcTraining=state} end
NpcLife.Command=function(cmd)
 if occupied then error("Four available ordinary soldiers are required.") end
 commands[#commands+1]=cmd
 if cmd=="cqc_stop" then state.last={epoch=state.active.epoch,state="INTERRUPTED",cleanupComplete=not dirtyStop};state.active=nil;return end
 assert(not state.active and scenes[cmd],"unexpected command "..cmd);state.active=running(scenes[cmd])
end
local function click(name)
 local item=assert(InfMenu.GetOptionFromRef("ImbActivities."..name),name)
 assert(item.optionType=="COMMAND" and type(item.OnChange)=="function")
 InfMenu.menuOn=true;item.OnChange(item,1,0)
end
local function tick(seconds)
 now=now+(seconds or 1);ImbActivities.Update({missionCanStart=true,inGame=true},now)
end
local function ended(clean)
 local group=assert(state.active);state.active=nil
 state.last={epoch=group.epoch,state=clean and "FINISHED" or "INTERRUPTED",cleanupComplete=true}
end
vars.missionCode=0;click("ImbWatchMontage");check("outside Command gives directions only",#commands==0 and notices[#notices]:find("Command platform 1",1,true));vars.missionCode=30050
gvars.usingNormalMissionSlot=false;click("ImbWatchStrikes");check("lab does not start a live staff drill",#commands==0);gvars.usingNormalMissionSlot=true
pplaying=true;click("ImbWatchStrikes");check("does not intervene in a demo",#commands==0);pplaying=false
occupied=true;click("ImbWatchMontage");check("staff shortage stays visible",#commands==0 and notices[#notices]:find("Four available",1,true) and InfMenu.menuOn);occupied=false
click("ImbWatchMontage");tick()
check("real menu command selects strikes",commands[1]=="cqc_punch_counter" and InfMenu.menuOn)
check("starting or ticking a drill never takes the player camera",#cameras==0 and #cameraModes==0 and vars.playerCameraRotation[1]==22)
click("ImbWatchCurrent");tick()
check("following a pair leaves F3 open",InfMenu.menuOn)
check("frames the first two actual positions",cameras[1].target:GetX()==3 and cameras[1].target:GetY()==1 and cameraModes[1]==true)
local yaw=cameras[1].rotationLimitMinY
positions[1],positions[2]=positions[2],positions[1];tick()
check("camera holds its side when roles cross",cameras[#cameras].rotationLimitMinY==yaw)
click("ImbWatchMontage");check("a double selection cannot launch twice",#commands==1)
state.active.completedRounds=1;tick()
check("second pair has its own camera",cameras[#cameras].target:GetX()==7)
click("ImbSwitchPair");tick();check("manual pair switch",cameras[#cameras].target:GetX()==3)
click("ImbReleaseCamera");local frames=#cameras;tick()
check("releases original player view during class",cameraModes[#cameraModes]==false and vars.playerCameraRotation[0]==13 and vars.playerCameraRotation[1]==22 and #cameras==frames and state.active~=nil)
local order={"cqc_punch_counter","cqc_kick_cycle","cqc_arm_check_cycle","cqc_grounded_counter"}
if expectedGun==1 then order[#order+1]="cqc_gun_counter" end
for i,cmd in ipairs(order) do
 assert(commands[i]==cmd)
 ended(true);tick()
 if i<#order then local old=#commands;tick(1);assert(#commands==old);tick(4) end
end
check("all supported drills run in order after cleanup",#commands==#order)
click("ImbWatchCurrent");check("explicit empty current class",notices[#notices]:find("No drill",1,true)~=nil)
state.active=running("arm_check_cycle");local previous=#commands
click("ImbWatchCurrent");tick();click("ImbEndMontage")
check("leaving an outside class never dismisses its soldiers",#commands==previous and state.active~=nil and cameraModes[#cameraModes]==false)
click("ImbWatchKicks");tick()
check("a direct selection replaces a scheduled CQC drill",commands[#commands-1]=="cqc_stop" and commands[#commands]=="cqc_kick_cycle" and InfMenu.menuOn)
local startedCount=#commands
click("ImbWatchKicks");tick()
check("selecting the same exercise keeps its current exchange",#commands==startedCount and InfMenu.menuOn)
click("ImbWatchArmCheck");tick()
check("selecting another exercise changes to it immediately",commands[#commands-1]=="cqc_stop" and state.active.rehearsal=="arm_check_cycle" and InfMenu.menuOn)
local frameCount=#cameras;tick(2)
check("switching drills does not enable the spectator",#cameras==frameCount and InfMenu.menuOn)
dirtyStop=true;click("ImbWatchThrows");tick()
check("incomplete cleanup blocks replacement",commands[#commands]=="cqc_stop" and not state.active and InfMenu.menuOn)
dirtyStop=false;state.last.cleanupComplete=true
state.active={epoch="unrelated",rehearsal="unrelated"};local countBefore=#commands;click("ImbWatchStrikes")
check("preserves an unrelated activity",#commands==countBefore and state.active.epoch=="unrelated" and InfMenu.menuOn)
state.active=nil;click("ImbWatchMontage");ended(true);tick()
click("ImbWatchThrows");tick(6)
check("a new selection replaces the pending montage",commands[#commands]=="cqc_grounded_counter" and state.active.rehearsal=="grounded_counter")
click("ImbEndMontage");check("ends the owned class and leaves F3 open",commands[#commands]=="cqc_stop" and not state.active and InfMenu.menuOn)
click("ImbWatchKicks");tick();local before=#commands;state.active=running("arm_check_cycle");click("ImbEndMontage")
check("a replacement class keeps ownership",state.active.rehearsal=="arm_check_cycle" and #commands==before)
state.active=nil;click("ImbWatchThrows");tick();ended(false);tick();before=#commands;tick(10)
check("an interrupted class cannot advance the playlist",#commands==before and not state.active and cameraModes[#cameraModes]==false)
click("ImbWatchMontage");ended(true);tick();state.active=running("kick_cycle");before=#commands;tick(5)
check("scheduled work gets the pads between drills",#commands==before and state.active.rehearsal=="kick_cycle")
state.active=nil;ivars.cameraMode=1;frames=#cameras;click("ImbWatchArmCheck");tick()
check("existing IH free camera stays with its owner",#cameras==frames);click("ImbEndMontage");ivars.cameraMode=0
click("ImbWatchStrikes");tick();pplaying=true;tick()
check("story transition releases the viewing camera",cameraModes[#cameraModes]==false)
pplaying=false;state.active=nil;click("ImbWatchKicks");tick();ImbActivities.OnAllocateTop()
check("mission allocation releases the viewing camera",cameraModes[#cameraModes]==false)
local previousOpen,previousPipe,helperPresent,launchCount=io.open,io.popen,false,0
io.open=function(path)
 assert(path:match("imb%-planner/Open%-FloorPlanner%.ps1$"))
 return helperPresent and {close=function()end} or nil
end
io.popen=function(command)
 assert(command:find("Open-FloorPlanner.ps1",1,true));launchCount=launchCount+1
 return {close=function()return true end}
end
check("floor planner has a direct entry",count(main.options,"ImbActivities.ImbOpenPlanner")==1)
click("ImbOpenPlanner");check("missing helper gives a message and leaves F3 open",launchCount==0 and InfMenu.menuOn)
helperPresent=true;click("ImbOpenPlanner");check("only an explicit planner click starts the launcher",launchCount==1 and InfMenu.menuOn)
io.open,io.popen=previousOpen,previousPipe
return results
