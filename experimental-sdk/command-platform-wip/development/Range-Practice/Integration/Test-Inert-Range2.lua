-- Public normal IH pack hook and event dispatch; native services are spies only.
local checks = {}
local effectReads, resetRequests = 0, 0
local quest = nil
local online, pastTitle = false, true
local function expect(name, condition)
  assert(condition, name)
  checks[#checks + 1] = name
end
local function effectRead()
  effectReads = effectReads + 1
  error("inert overlay queried a native board")
end
InfCore = {
  debugMode = false,
  LogFlow = function() end,
  StrCode32 = function(name)
    if name == "GameObject" then return 101 end
    if name == "BreakGimmick" then return 202 end
    error("unexpected hash label")
  end,
  PCallDebug = function(fn, ...)
    local ok, value = pcall(fn, ...)
    assert(ok, value)
    return value
  end,
}
vars = {missionCode = 30050}
gvars = {usingNormalMissionSlot = true}
mvars = {mis_missionStateIsNotInGame = false}
TppQuest = {GetCurrentQuestName = function() return quest end}
TppGameObject = {GAME_OBJECT_TYPE_IMPORTANT_BREAKABLE = 888}
GameObject = {NULL_ID = -1, GetTypeIndex = effectRead}
Gimmick = {IsBrokenGimmick = effectRead, ResetGimmick = function()
  resetRequests = resetRequests + 1
  error("inert overlay requested a reset")
end}
MotherBaseStage = {
  GetCurrentCluster = function() return 0 end,
  GetCurrentLayout = function() return 3 end,
  IsLoading = function() return false end,
  IsActivating = function() return false end,
}
Time = {GetRawElapsedTimeSinceStartUp = function() return .2 end}
local module = assert(loadstring(moduleSource, "@Range2-Owned-Board.lua"))()
module.name = "NlabOwnedRangeBoard"
module.Init()
InfModules = {module}
local packWrapper = "local this={getMissionPackagePathReturnTime={}}\n"
  .. "local IsFunc=function(v)return type(v)=='function'end\n"
  .. "local InfCore,InfModules,IHH=InfCore,InfModules,nil\n"
  .. packHookSource
  .. "\nreturn this"
local ih = assert(loadstring(packWrapper, "@Pinned-InfMain-Pack-Hook.lua"))()
ih.IsOnlineMission = function() return online end
ih.IsPastTitle = function() return pastTitle end
local function packCall(code, paths)
  ih.AddMissionPacks(code, paths)
end
local own = "/Assets/tpp/pack/mission2/nlab/nlab_range_board01.fpk"
local stock = "/Assets/tpp/pack/mission2/quest/mtbs/Command/quest_q42010.fpk"
local paths = {"baseline.fpk", own, stock}
packCall(30050, paths)
packCall(30050, paths)
expect("normal hook leaves the prelisted own path and stock paths exact",
  #paths == 3 and paths[1] == "baseline.fpk" and paths[2] == own and paths[3] == stock)
local snap = module.Snapshot()
expect("repeated hook does not append duplicates", snap.integration.hookCalls == 2
  and snap.integration.existingFpkCount == 1 and snap.integration.appendCount == 0)
expect("normal hook reports missing placement rather than acceptance",
  snap.integration.lastReason == "safe world anchor and packed placement not verified")
packCall(10010, {})
expect("wrong mission refused", module.Snapshot().integration.lastReason == "not Mother Base mission")
for _, name in ipairs({"mtbs_q42010", "unrelated_quest"}) do
  quest = name
  local foreign = {stock}
  packCall(30050, foreign)
  expect("quest blocked: " .. name, #foreign == 1
    and module.Snapshot().integration.lastReason == "current quest present")
end
quest = nil
gvars.usingNormalMissionSlot = false
packCall(30050, {})
expect("non-normal slot refused", module.Snapshot().integration.lastReason == "normal offline slot not reported")
gvars.usingNormalMissionSlot = true
TppQuest.GetCurrentQuestName = function() error("unavailable") end
packCall(30050, {})
expect("quest errors stay unknown", module.Snapshot().integration.lastReason == "pack-selection context unknown")
TppQuest.GetCurrentQuestName = nil
packCall(30050, {})
expect("missing quest API held", module.Snapshot().integration.lastReason == "quest query unavailable")
TppQuest.GetCurrentQuestName = function() return nil end
local before = module.Snapshot().integration.hookCalls
online = true
packCall(30050, {})
expect("actual IH hook excludes online calls", module.Snapshot().integration.hookCalls == before)
online = false
pastTitle = false
packCall(30050, {})
expect("actual IH hook excludes pre-title calls", module.Snapshot().integration.hookCalls == before)
pastTitle = true
packCall(30050, nil)
expect("malformed pack list held", module.Snapshot().integration.lastReason == "pack list unavailable")

-- Execute the same pinned TppMain registrar/dispatcher used by the closed body module.
InfMain = {IsOnlineMission = function() return false end}
Tpp = {_requireList = {}, DoMessage = function() error("unexpected Messages merge") end}
TppMission = {CheckMessageOption = function() return true end}
TppDefine = {MESSAGE_GENERATION = {}, DEFAULT_MESSAGE_GENERATION = 1}
Mission = {ON_MESSAGE_RESULT_RESEND = "RESEND", GetCurrentMessageResendCount = function() return 1 end}
local eventWrapper = "local this={}\n"
  .. "local onMessageTable,onMessageTableSize,messageExecTable,messageExecTableSize\n"
  .. "local GetCurrentMessageResendCount=Mission.GetCurrentMessageResendCount\n"
  .. eventRegistration .. eventDispatch .. "\nreturn this"
local eventHost = assert(loadstring(eventWrapper, "@Pinned-TppMain.lua"))()
eventHost.SetMessageFunction({})
module.Update({inGame = true, missionCanStart = true}, 0)
eventHost.OnMessage({}, 101, 202, 100, 0x26d7f8b3, 0xf8f3d94b, 999)
module.Update({inGame = true, missionCanStart = true}, 2)
module.OnReload()
module.OnAllocateTop()
expect("inert lifecycle and actual forwarded own event have zero board effects",
  effectReads == 0 and resetRequests == 0 and module.Snapshot().confirmedBreaks == 0)
snap = module.Snapshot()
expect("placement remains accurately unknown", snap.integration.safeAnchorVerified == false
  and snap.integration.packedWorldPlacementVerified == false
  and snap.integration.qarRegistrationVerified == false
  and snap.integration.placementStatus == "QUEST_LOCAL_ONLY_WORLD_UNKNOWN")
expect("build-verified pack is distinguished from native acceptance",
  snap.integration.physicalTripletVerifiedAtBuild == true
  and snap.nativeAcceptance == "NOT_ESTABLISHED_BY_CONTROLLER")
snap.integration.optInRequested = true
snap.integration.safeAnchorVerified = true
snap.integration.packedWorldPlacementVerified = true
snap.integration.qarRegistrationVerified = true
module.optInRequested = true
packCall(30050, paths)
snap = module.Snapshot()
expect("snapshot edits cannot enable unqualified admission", snap.integration.optInRequested == false
  and snap.missionRegistrationEnabled == false and snap.ownedBoardEffectsEnabled == false and #paths == 3)
return {
  status = "PASS", checks = checks, effectReads = effectReads, resetRequests = resetRequests,
  resultingPaths = paths, snapshot = snap, activeAppendBranchTested = false,
  dedupScope = "repeated inert calls preserve one prelisted own FPK; no active registration claimed",
  modeledNativeServices = true,
}
