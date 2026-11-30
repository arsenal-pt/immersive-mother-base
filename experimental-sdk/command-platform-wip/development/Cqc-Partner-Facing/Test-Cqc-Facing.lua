-- A mocked scene drives the real Lua controller through initial preparation, recovery and a role swap.
loadfile = function(path)
  local name = path:match("([^/]+)$")
  return assert(loadstring(read_module(name), "@" .. name))
end
local Core = assert(loadfile("NpcLifeCore.lua"))()
local Native = assert(loadfile("NativeCqcTraining.lua"))()
local proof = assert(loadfile("CqcTrainingProof.lua"))()
local layout = assert(loadfile("LifeLayout.lua"))()
local now, pending, records = 0, {}, {}
local actors, roster, info = {}, {}, {}
local byCommand = {}
local function hash(s)
  local h = 0
  for i = 1, #s do h = (h * 31 + s:byte(i)) % 4294967296 end
  byCommand[h] = s
  return h
end
InfCore = {paths={mod=""}, StrCode32=hash}
InfMain = {messageExecTable={}}
Time = {GetRawElapsedTimeSinceStartUp=function() return now end}
vars = {missionCode=30050}
gvars = {usingNormalMissionSlot=true}
MotherBaseStage = {GetCurrentCluster=function() return 0 end, GetCurrentLayout=function() return 3 end,
                   IsLoading=function() return false end, IsActivating=function() return false end}
TppGameObject = {NPC_STATE_DISABLE=9, NPC_LIFE_STATE_NORMAL=0}
function Vector3(x,y,z)
  return {GetX=function() return x end, GetY=function() return y end, GetZ=function() return z end}
end
Player = setmetatable({}, {__index=function() error("unexpected player operation") end})
TppPlayer, TppCamera, Pad = Player, Player, Player
GameObject = {SendCommand=function(id, c)
  local a = assert(actors[id])
  if c.id=="GetStaffId" then return a.staff end
  if c.id=="GetPosition" then return Vector3(a.x,a.y,a.z) end
  if c.id=="GetLifeStatus" or c.id=="GetStatus" or c.id=="GetStateFlag" then return 0 end
  if c.id=="GetCurrentEquipId" then return a.unarmed and 0 or 32 end
  if c.id=="SetUnarmed" then a.unarmed=c.enabled end
  if c.id=="SpecialAction" and not c.isDisable then
    if c.startPos then a.x,a.y,a.z = c.startPos:GetX(),c.startPos:GetY(),c.startPos:GetZ() end
    records[#records+1] = {id=id, name=assert(byCommand[c.commandId]), path=c.path, angle=c.startRot,
                            x=a.x, z=a.z, frame=c.startFrame, blend=c.interpFrame}
    pending[#pending+1] = {id=id, command=c.commandId, due=now+1.25}
  end
  return true
end}
local soldiers = {GetNativeInfo=function() return info end}
function soldiers.ApplyLifeAction(action)
  if action.kind=="move" then
    local a,t = actors[action.actor],action.target
    a.x,a.y,a.z=t.x,t.y,t.z
  end
  return true
end
local function observations()
  local items={}
  for id,a in pairs(actors) do items[id]={x=a.x,y=a.y,z=a.z,real=true,available=true,alive=true} end
  return items
end
for id=1,4 do
  actors[id] = {x=10+id,y=0,z=-20,staff=100+id}
  roster[id] = {id=id,name="staff-"..id,label="Fixture soldier",role="soldier",native=true,
                nativeStaffId=100+id,index=id,cluster=1,platform=0}
  info[id] = {lifeControlled=false,route="patrol",routePoint=0}
end
local config={facilities={},gather=layout.gather,muster={hours={},slots={},holdSeconds=120},
              autonomousNeeds=false,autonomousSocial=false,autonomousDuties=false,deferUnboundNeeds=true}
local world=Core.Create(config,roster,0)
Core.Step(world,0,0,observations())
local api=Native.Create(Core,world,config,soldiers,proof)
api.Start(roster,observations(),4,false,true)
local active
for step=1,3000 do
  now=step/8
  for i=#pending,1,-1 do
    local p=pending[i]
    if p.due<=now then
      table.remove(pending,i)
      local listeners=InfMain.messageExecTable[hash("GameObject")]
      local ends=listeners and listeners[hash("SpecialActionEnd")]
      local cb=ends and ends.sender[p.id]
      if cb then cb(p.id,0,p.command) end
    end
  end
  Core.Step(world,now,now,observations())
  api.Update(roster,observations())
  local s=api.Snapshot()
  assert(s.active, s.last and s.last.reason or "no active fixture")
  active=s.active
  if active.completedCycles>=1 then break end
end
assert(active.completedCycles>=1 and active.completedRounds>=2,"both roles must finish")
local roleSeen={}
local directionsTested=0
local coverage = {}
for round=1,2 do
  for pair=1,2 do
    local marks=layout.gather.sites[pair].formations["2"][1]
    local ids={2*pair-1,2*pair}
    local prepare,neutral,throw,receive,recover={},{},{},{},{}
    local function tested(a,b)
      local dx,dz=b.x-a.x,b.z-a.z
      local d=math.sqrt(dx*dx+dz*dz)
      assert(d>0.5 and d<1.25,"partner separation")
      local dot=(math.sin(a.angle)*dx+math.cos(a.angle)*dz)/d
      assert(dot>0.999999,"stance does not face partner")
      directionsTested=directionsTested+1
    end
    for _,r in ipairs(records) do
      local id=r.id
      if id==ids[1] or id==ids[2] then
        local suffix=":"..round..":"..id
        if r.name:find(":align"..suffix,1,true) then prepare[id]=r
        elseif r.name:find(":neutral"..suffix..":1",1,true) and not neutral[id] then neutral[id]=r
        elseif r.name:find(":recover"..suffix,1,true) then recover[id]=r
        elseif r.name:sub(-#suffix)==suffix then
          if r.path==proof.techniquePath then throw[id]=r elseif r.path==proof.receiverPath then receive[id]=r end
        end
      end
    end
    for i,id in ipairs(ids) do
      local other=ids[3-i]
      assert(prepare[id] and neutral[id],"missing initial or swapped preparation and neutral")
      tested(prepare[id],prepare[other])
      tested(neutral[id],neutral[other])
      assert(prepare[id].frame==0 and neutral[id].frame==0,"standing alias frame")
      local contact=assert(throw[id] or receive[id])
      assert(contact.x==marks.x and contact.z==marks.z and contact.angle==0,"paired contact anchor/heading changed")
      local role=throw[id] and "throw" or "receive"
      if round==2 then assert(roleSeen[id]~=role,"roles did not swap") end
      roleSeen[id]=role
      if receive[id] then assert(recover[id] and recover[id].angle==0,"get-up heading changed") end
      coverage[#coverage+1]={round=round,station=pair,actor=id,role=role,heading=prepare[id].angle}
    end
  end
end
api.Stop("fixture complete")
assert(api.Snapshot().last.cleanupComplete,"interrupted trial failed to clean up")
for id=1,4 do assert(not actors[id].unarmed and not info[id].activityOwner and not world.actors[id].activityOwner) end
return {rounds=active.completedRounds,cycles=active.completedCycles,directions=directionsTested,coverage=coverage}
