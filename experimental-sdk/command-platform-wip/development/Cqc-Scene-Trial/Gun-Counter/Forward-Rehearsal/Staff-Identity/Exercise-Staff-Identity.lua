-- Run the real publish and save callbacks with the game services and file handles in memory.
return function(source, records, training)
 local files, opens = {}, {}
 local env = setmetatable({
  InfCore={paths={mod="fixture/"}}, vars={missionCode=30050,playerPosX=0,playerPosY=0,playerPosZ=0,
    playerRotY=0,playerCameraRotation={[0]=0,[1]=0}},gvars={usingNormalMissionSlot=true},
  MotherBaseStage={GetCurrentCluster=function()return 0 end},TppClock={GetTime=function()return 0 end},
  io={open=function(path,mode)
   if mode=="r" then return nil end
   assert(mode=="w" and path:sub(1,8)=="fixture/","Unexpected file operation")
   opens[path]=(opens[path]or 0)+1
   return {write=function(_,value) files[path]=value end,close=function()end}
  end}
 },{__index=_G})
 local module=setfenv(assert(loadstring(source,"@NpcLife.lua")),env)()
 local rows,lookup={},{}
 for index,text in ipairs(records) do
  local number=assert(tonumber(text))
  assert(string.format("%.0f",number)==text,"Input not exactly representable in Lua")
  local name="mb_staff_"..text
  rows[index]={id=index,identity=name,name=name,nativeStaffId=number}
  lookup[number]=name
 end
 local function packet() return {actors=rows,byStaffId=lookup,ordinary={active=true,count=3,position=-14.25,label="a\nb\"c"}} end
 local empty=function() return {} end
 local core={Save=packet,Snapshot=packet,SyncRoster=empty,ScheduledMusters=empty,Step=empty}
 local deps={core=core,world={actors={},config={}},layout={facilities={shower={}}},
  registry={providers={}},registryApi={Collect=function()return {},{} end},hierarchy={},
  hierarchyApi={Save=packet,Snapshot=empty,Sync=function()end}, refreshServices=function()end}
 if training then deps.cqcTraining={Snapshot=function()return training end,AudienceCue=function()end,
  Update=function()end,CancelForAction=function()end,Stop=function()end} end
 local bound={}
 for i=1,100 do
  local key=debug.getupvalue(module.Update,i)
  if not key then break end
  if deps[key]~=nil then debug.setupvalue(module.Update,i,deps[key]);bound[key]=true end
 end
 for _,key in ipairs({"world","core","registryApi","layout","hierarchyApi"}) do assert(bound[key],key) end
 module.Update({inGame=true,missionCanStart=true},1)
 local status=assert(files["fixture/nlab_life_status.json"])
 local save=assert(files["fixture/nlab/life-save.lua"])
 local ranks=assert(files["fixture/nlab/native-ranks.lua"])
 module.OnAllocateTop()
 assert(opens["fixture/nlab/life-save.lua"]==2 and opens["fixture/nlab/native-ranks.lua"]==2,"Mission allocation did not persist")
 assert(save==files["fixture/nlab/life-save.lua"] and ranks==files["fixture/nlab/native-ranks.lua"])
 local function reload(text)
  local restored=setfenv(assert(loadstring(text,"@private-save")), {})()
  local result={}
  for _,input in ipairs(records) do
   local match=false
   for _,row in ipairs(restored.actors) do
    if row.name=="mb_staff_"..input and string.format("%.0f",row.nativeStaffId)==input then match=true end
   end
   result[#result+1]=match and restored.byStaffId[tonumber(input)]=="mb_staff_"..input or false
  end
  return result
 end
 return status,reload(save),reload(ranks)
end
