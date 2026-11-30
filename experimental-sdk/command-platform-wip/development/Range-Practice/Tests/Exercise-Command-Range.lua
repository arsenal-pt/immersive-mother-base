-- Run with the private checked fragments of Infinite Heaven and the staged module payload.
local class, message = 100, 101
local primary, control, dataset = 0xc817711b, 0xeba7f4e7, 0xde55259e
local prefix = "mtbs_bord001_vrtn003_ev_gim_"
local suffix = "|srt_mtbs_bord001_vrtn003_ev"
local stockPath = "/Assets/tpp/level/mission2/quest/mtbs/Command/quest_q42010.fox2"
local now, quest, stockRunning, cluster, isOnline, resend = 0, nil, false, 0, false, 0
local recorded, stockCalls, engineReads, nativeLookups = {}, {}, 0, 0
local states = {n0000 = false, n0001 = false}
local soldierId, soldierName = 2145, "sol_plnt0_test"
local liveIds = {[soldierName] = soldierId}
local ready = {inGame = true, missionCanStart = true}
local expectedStock = 0
local function noop() end
local function loadCode(code, name)
  return assert(loadstring(code, "@" .. name))()
end
local function lineCount(part)
  local total = 0
  for _, line in ipairs(recorded) do if line:find(part, 1, true) then total = total + 1 end end
  return total
end
local function assertLine(...)
  for _, line in ipairs(recorded) do
    local match = true
    for i = 1, select("#", ...) do
      if not line:find(select(i, ...), 1, true) then match = false; break end
    end
    if match then return end
  end
  error("missing observation: " .. table.concat({...}, ", "))
end

vars = {missionCode = 30050}
gvars = {usingNormalMissionSlot = true}
mvars = {}
Time = {GetRawElapsedTimeSinceStartUp = function() return now end}
MotherBaseStage = {GetCurrentCluster = function() return cluster end, IsLoading = function() return false end,
  IsActivating = function() return false end}
TppQuest = {GetCurrentQuestName = function() return quest end}
TppGimmick = {IsStartQuestShootingPractice = function() return stockRunning end}
TppGameObject = {GAME_OBJECT_TYPE_IMPORTANT_BREAKABLE = 17}
GameObject = {NULL_ID = 65535, GetGameObjectIdByIndex = function(kind, index)
    assert(kind == "TppPlayer2" and index == 0); return 0
  end, GetGameObjectId = function(kind, name)
    assert(kind == "TppSoldier2"); nativeLookups = nativeLookups + 1; return liveIds[name] or 65535
  end}
Gimmick = {IsBrokenGimmick = function(kind, name, path, mode)
  assert(kind == 17 and path == stockPath and mode == 1)
  local short = name:match("^" .. prefix .. "(n000[01])" .. suffix .. "$")
  assert(short, "unexpected locator " .. name)
  engineReads = engineReads + 1
  if states[short] == "unavailable" then error("fixture read unavailable") end
  return states[short]
end}
InfCore = {Log = function(line) if line:match("^IMB_RANGE ") then recorded[#recorded+1] = line end end,
  StrCode32 = function(name) return assert(({GameObject = class, BreakGimmick = message})[name]) end,
  paths = {mod = moduleRoot}, files = {modules = {}}, LogFlow = noop, PrintInspect = noop,
  PCallDebug = function(fn, ...) return fn(...) end, PCall = function(fn, ...) return fn(...) end,
  GetFileList = function(_, ext, withoutExtension) assert(ext == ".lua" and withoutExtension); return moduleNames end}
InfModules = {coreModules = {}, baseModules = {}, isCoreModule = {}}
IvarProc = {SetupInfProfiles = noop}
InfMain = {PostAllModulesLoad = noop, CallOnModules = noop, IsOnlineMission = function() return isOnline end}
Tpp = {_requireList = {"RangeBaseConsumer"}}
TppMission = {CheckMessageOption = function() return true end}
TppDefine = {MESSAGE_GENERATION = {}, DEFAULT_MESSAGE_GENERATION = 1}
Mission = {ON_MESSAGE_RESULT_RESEND = 7}
GetCurrentMessageResendCount = function() return resend end
local baseCount = 0
RangeBaseConsumer = {OnMessage = function() baseCount = baseCount + 1 end}

InfCore.LoadExternalModule = function(name)
  if name == "NpcRangePractice" then
    _G[name] = loadCode(observerSource, name)
  elseif name == "NpcSoldiers" then
    _G[name] = loadCode(soldierSource, name)
  else
    _G[name] = {}
  end
end
loadCode("local this=InfMain\n" .. discoverCode, "InfMain.lua")
loadCode("local this=Tpp\n" .. dispatchCode, "Tpp.lua")
InfMain.LoadExternalModules(false)
assert(NpcRangePractice and NpcSoldiers and #InfModules == #moduleNames)
NpcSoldiers.GetNativeInfo()[soldierId] = {name = soldierName, active = true, existing = true, cluster = 1}
local main = loadCode("local this={}\nlocal onMessageTable,onMessageTableSize,messageExecTable,messageExecTableSize\n"
  .. forwardCode .. "\nreturn this", "TppMain.lua")
local stock = {sideop = {_messageExecTable = {[class] = {[message] = {func = function(a,b,c,d)
  stockCalls[#stockCalls+1] = {a, b, c, d}
end}}}}}
main.SetMessageFunction(stock)
local function send(cl, msg, a, b, c, d)
  local prior = baseCount
  resend = 0
  assert(main.OnMessage(stock, cl, msg, a, b, c, d) == 7 and baseCount == prior)
  resend = 1
  main.OnMessage(stock, cl, msg, a, b, c, d)
  assert(baseCount == prior + 1)
  if cl == class and msg == message then
    expectedStock = expectedStock + 1
    local r = assert(stockCalls[expectedStock])
    assert(#stockCalls == expectedStock and r[1] == a and r[2] == b and r[3] == c and r[4] == d)
  end
end
local function boardHit(locator, fourth)
  send(class, message, 4012, locator, dataset, fourth)
end
local function tick(t)
  now = t
  NpcRangePractice.Update(ready, t)
end

tick(1)
quest = "mtbs_q42010"
tick(2)
boardHit(primary, 0)
assert(#recorded == 0 and engineReads == 0)
stockRunning = true
tick(10)
assert(engineReads == 2 and lineCount("event=begin") == 1)
send(99, message, 4012, primary, dataset, 0)
send(class, 102, 4012, primary, dataset, 0)
send(class, message, 4012, primary, 12, 0)
boardHit(12345, 0)
assert(lineCount("event=break") == 0)
now = 10.25; states.n0000 = true
send(class, message, 4012, primary - 4294967296, dataset - 4294967296, 0)
assertLine("event=break", "arg1=number:" .. tostring(primary-4294967296), "arg2=number:" .. tostring(dataset-4294967296),
  "arg3=number:0", "playerReference=number:0", "arg3Identity=player", "priorReport=unbroken")
assertLine("board=n0000 previous=unbroken reported=broken source=break")
now = 11; states.n0001 = true; boardHit(control, soldierId)
assertLine("event=break", "board=n0001", "arg3Identity=rostered_Soldier2:" .. soldierName)
stockRunning = false; states.n0000 = false; tick(12)
assertLine("board=n0000 previous=broken reported=unbroken source=update")
stockRunning = true; tick(13)
states.n0000 = true; now = 13.1; boardHit(primary, soldierId)
assertLine("event=break","ordinal=3 board=n0000","arg3Identity=rostered_Soldier2:" .. soldierName,"priorReport=unbroken")
boardHit(primary, nil); boardHit(primary, 65535)
assertLine("ordinal=4", "arg3=nil", "arg3Identity=missing", "priorReport=broken")
assertLine("ordinal=5", "arg3=number:65535", "arg3Identity=null_id")
liveIds[soldierName] = 901; boardHit(primary, soldierId)
assertLine("ordinal=6", "arg3Identity=unknown")
states.n0000 = "unavailable"; tick(14)
assertLine("board=n0000 previous=broken reported=unknown")
states.n0000 = nil; tick(15)
states.n0000 = false; tick(16)
assertLine("board=n0000 previous=unknown reported=unbroken")
local breaks = lineCount("event=break")
cluster = 1; boardHit(primary, soldierId); tick(17)
assert(lineCount("event=break") == breaks); assertLine("event=end reason=left_quest")
cluster = 0; now = 18; boardHit(primary, 0)
assertLine("window=2", "source=first_break")
assertLine("window=2", "event=break", "priorReport=unsampled")
NpcRangePractice.OnAllocateTop()
assertLine("window=2", "event=end reason=mission_allocation")
tick(20); tick(260)
breaks = lineCount("event=break"); boardHit(primary, nil)
assert(lineCount("event=break") == breaks and lineCount("event=begin") == 3)
assertLine("window=3", "event=end reason=time_limit")
stockRunning = false; tick(261); stockRunning = true; tick(262)
for i = 1, 65 do boardHit(control, nil) end
assert(lineCount("window=4 time=262.0000 event=break") == 64)
assertLine("window=4", "event=end reason=event_limit rawBreaks=64")
NpcRangePractice.OnAllocateTop()
isOnline = true; main.SetMessageFunction(stock)
now = 300; boardHit(primary, 0)
assert(lineCount("event=begin") == 4 and #stockCalls == expectedStock)
assert(nativeLookups == 3)
return {logs = recorded, stockMessages = #stockCalls, baseCallbacks = baseCount, nativeReads = engineReads,
  namedActorLookups = nativeLookups, verifiedWindows = 4}
