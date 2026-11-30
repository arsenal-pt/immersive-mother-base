-- The shipped staff provider, roster registry, daily-life scheduler and drill run together.
-- Only the clock, navigation and action-completion callbacks stand in for the game engine.
local prefixSend=GameObject.SendCommand
local paths={};local atBell={};local returnCompleted={}
local navigation={};local routesSent={};local counts={};local roundsAt={}
local assets={plnt0={soldierList={},soldierRouteList={Sneak={{inPlnt={"fixture_patrol_a","fixture_patrol_b"}}},Night={}}}}
for id=1,5 do
 local label="staff"..id
 assets.plnt0.soldierList[id]=label
 actors[id]={x=id==5 and 70 or 10+id,y=0,z=id==5 and 70 or -20,staff=100+id}
 counts[id]={starts=0,ends=0,holding=0}
end
loadfile=function(path)
 local name=assert(path:match("([^/]+)$"))
 local source=read_optional(name)
 if source then return assert(loadstring(source,"@"..name)) end
 return nil,"fixture has no prior persistent save"
end
io.open=function()return nil end
TppEnemy={GetMBEnemyAssetTable=function()return assets end}
TppLocation={GetMbStageClusterGrade=function()return 1 end}
TppMotherBaseManagement={GetMbsStaffCombatRank=function()return 4 end}
TppGameObject.NPC_LIFE_STATE_DEAD=8
GameObject.NULL_ID=65535
GameObject.GetGameObjectId=function(kind,name)
 assert(kind=="TppSoldier2")
 return tonumber(name:match("^staff(%d+)$")) or 65535
end
vars.playerPosX,vars.playerPosY,vars.playerPosZ,vars.playerRotY=0,10,0,0
vars.playerCameraRotation={[0]=0,[1]=0}
TppClock={GetTime=function(format)assert(format=="number");return initial_clock+now end,Start=function()end}
local sections={strike=1,watch=2,rise=3,["return"]=4}
local frames={318,256,145,247}
local function close(a,b)
 return math.abs(a.x-b.x)<1e-4 and math.abs(a.y-b.y)<1e-4 and math.abs(a.z-b.z)<1e-4
end
local function station(round,role,mark)
 for i=1,2 do
  local site=proof_points[round][i][role]
  if close(site.mark,mark) then return site,i end
 end
 error("motion did not begin on its walked station")
end
GameObject.SendCommand=function(id,cmd)
 assert(cmd.id~="Warp" and cmd.id~="SetPosition" and cmd.id~="SetRotation","direct soldier placement")
 if cmd.id=="SetSneakRoute"then
  local native=NpcSoldiers and NpcSoldiers.GetNativeInfo()[id]
  routesSent[#routesSent+1]={id=id,time=now,route=cmd.route,owned=native and native.activityOwner~=nil}
  navigation[id]=route_dest[cmd.route]
 end
 if cmd.id~="SpecialAction" or cmd.isDisable then return prefixSend(id,cmd) end
 local role,label=cmd.path:match("nlab_p51_010040_dd_([a-z]+)_([a-z]+)%.gani$")
 assert(role and label,"unexpected motion "..tostring(cmd.path))
 local c=counts[id]
 paths[id]=label
 if label=="hold"then
  c.holding=c.holding+1
  if not roundsAt[c.holding]then roundsAt[c.holding]=now end
 else c.starts=c.starts+1 end
 local index=sections[label];local round=c.holding
 local mark={x=cmd.startPos:GetX(),y=cmd.startPos:GetY(),z=cmd.startPos:GetZ()}
 local site,slot=station(round,role,mark)
 assert(cmd.startFrame==0 and cmd.enableMessage and (label=="hold" or cmd.interpFrame==0))
 if label=="hold"then assert(close(mark,actors[id]),"ready or role swap moved the soldier");assert(navigation[id]==nil)end
 local value=prefixSend(id,cmd)
 local message=pending[#pending]
 message.due=now+(index and frames[index]/30 or .2)
 message.pose=index and site.sections[index]["end"] or mark
 message.isAction=index~=nil
 message.isReturn=index==4
 return value
end
local function tick(t)
 now=t
 for id,target in pairs(navigation)do
  local a=actors[id];local dx,dy,dz=target.x-a.x,target.y-a.y,target.z-a.z
  local length=math.sqrt(dx*dx+dy*dy+dz*dz)
  local max=.05*(1.1+id*.15)
  if length<=max then a.x,a.y,a.z=target.x,target.y,target.z;navigation[id]=nil
  else a.x=a.x+max*dx/length;a.y=a.y+max*dy/length;a.z=a.z+max*dz/length end
 end
 for i=#pending,1,-1 do
  local msg=pending[i]
  if now>=msg.due then
   table.remove(pending,i)
   local group=InfMain.messageExecTable[hash("GameObject")]
   local ends=group and group[hash("SpecialActionEnd")]
   local cb=ends and ends.sender[msg.id]
   if cb then
    if msg.isReturn then returnCompleted[msg.id]=now end
    local a=actors[msg.id];a.x,a.y,a.z=msg.pose.x,msg.pose.y,msg.pose.z
    cb(msg.id,0,msg.command)
    if msg.isAction then counts[msg.id].ends=counts[msg.id].ends+1 end
   end
  end
 end
 if expected_bell>=0 and now>=expected_bell and #atBell==0 then
  for id=1,4 do atBell[id]=paths[id] or "between duties"end
 end
 local checks={inGame=true,missionCanStart=true}
 NpcSoldiers.Update(checks,now)
 NpcLife.Update(checks,now)
end
NpcSoldiers=assert(loadfile("NpcSoldiers.lua"))();NpcLife=assert(loadfile("NpcLife.lua"))()
tick(0)
if test_drill then NpcLife.Command("cqc_kick_cycle",0)end
local last,firstMuster,terminalAt
for step=1,3600 do
 tick(step/20)
 if step%5==0 then
  local snap=NpcLife.GetSnapshot()
  if snap.group and snap.group.kind=="MUSTER" and not firstMuster then firstMuster=now end
  if snap.cqcTraining and snap.cqcTraining.last then
   last=snap.cqcTraining.last
   terminalAt=terminalAt or now
   if now>=terminalAt+1 then break end
  elseif not test_drill and firstMuster and now>firstMuster+1 then break end
 end
end
if test_drill then assert(last,"missing drill outcome")end
local native=NpcSoldiers.GetNativeInfo()
local retained,unarmed,orders,staffRoute,starts,ends,holds=0,0,0,0,0,0,0
for id=1,4 do
 if native[id].activityOwner then retained=retained+1 end
 if actors[id].unarmed then unarmed=unarmed+1 end
 starts=starts+counts[id].starts;ends=ends+counts[id].ends;holds=holds+counts[id].holding
end
local routesByPerson={}
for _,r in ipairs(routesSent)do
 if r.owned and not route_dest[r.route]then orders=orders+1 end
 if r.route:match("^nlab_muster_")or r.route:match("muster") then
  routesByPerson[r.id]=true
 end
end
for _ in pairs(routesByPerson)do staffRoute=staffRoute+1 end
local snap=NpcLife.GetSnapshot()
return {state=last and last.state or "NO_DRILL",reason=last and last.reason or "",
 cleanup=last and last.cleanupComplete or false,rounds=last and last.completedRounds or 0,
 cycles=last and last.completedCycles or 0,starts=starts,ends=ends,holds=holds,
 actualSecondHold=roundsAt[2] or -1,actualThirdHold=roundsAt[3] or -1,
 retainedPhysicalOwners=retained,retainedUnarmed=unarmed,foreignRoutesWhileOwned=orders,
 scheduledMusterAt=firstMuster or -1,musterRouteRecipients=staffRoute,remainingLogicalOwners=snap.externalActivities,
 phaseAtBell=table.concat(atBell,","),lastWalkedReturn=math.max(returnCompleted[1]or -1,returnCompleted[2]or -1,returnCompleted[3]or -1,returnCompleted[4]or -1),routeTrace=routesSent}
