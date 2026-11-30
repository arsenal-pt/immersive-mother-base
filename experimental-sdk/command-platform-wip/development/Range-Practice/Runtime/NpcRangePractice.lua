-- Observe the stock Command range without participating in its quest or commanding an actor.
local this = {updateRate = 0.5, execState = {nextUpdate = 0}}
local dataSet = "/Assets/tpp/level/mission2/quest/mtbs/Command/quest_q42010.fox2"
local function boardName(short)
  return "mtbs_bord001_vrtn003_ev_gim_" .. short .. "|srt_mtbs_bord001_vrtn003_ev"
end
local boards = {
  {name = "n0000", locator = boardName("n0000"), hash = 0xc817711b},
  {name = "n0001", locator = boardName("n0001"), hash = 0xeba7f4e7},
}
local byHash = {[boards[1].hash] = boards[1], [boards[2].hash] = boards[2]}
local datasetHash = 0xde55259e
local messageClass = InfCore.StrCode32("GameObject")
local breakMessage = InfCore.StrCode32("BreakGimmick")
local windowSeconds, eventLimit = 240, 64
local window, lastRunning, visit, sequence = nil, false, false, 0

local function u32(value)
  if type(value) == "number" and value % 1 == 0 and value >= -2147483648 and value <= 4294967295 then
    return value % 4294967296
  end
end

local function commandQuest()
  return vars.missionCode == 30050 and gvars.usingNormalMissionSlot == true
    and MotherBaseStage.GetCurrentCluster() == 0
    and not MotherBaseStage.IsLoading() and not MotherBaseStage.IsActivating()
    and TppQuest.GetCurrentQuestName() == "mtbs_q42010"
end

local function running()
  return TppGimmick.IsStartQuestShootingPractice() == true
end

local function writeEvent(kind, now, fields)
  InfCore.Log(string.format("IMB_RANGE window=%d time=%.4f event=%s %s", sequence, now, kind, fields))
end

local function close(now, reason)
  if window then
    writeEvent("end", now, string.format("reason=%s rawBreaks=%d", reason, window.breaks))
    window = nil
  end
end

local function start(now, reason)
  sequence = sequence + 1
  window = {deadline = now + windowSeconds, breaks = 0, states = {}}
  writeEvent("begin", now, "quest=mtbs_q42010 primary=n0000 control=n0001 source=" .. reason)
end

local function reportedState(board)
  local getter = Gimmick and Gimmick.IsBrokenGimmick
  if not getter then return "unknown" end
  local ok, broken = pcall(getter, TppGameObject.GAME_OBJECT_TYPE_IMPORTANT_BREAKABLE, board.locator, dataSet, 1)
  if not ok or type(broken) ~= "boolean" then return "unknown" end
  return broken and "broken" or "unbroken"
end

local function sample(board, now, reason)
  local state = reportedState(board)
  if state ~= window.states[board.name] then
    writeEvent("state", now, string.format("board=%s previous=%s reported=%s source=%s", board.name,
      window.states[board.name] or "unsampled", state, reason))
    window.states[board.name] = state
  end
  return state
end

local function raw(value)
  if type(value) == "number" then return string.format("number:%.17g", value) end
  if value == nil then return "nil" end
  if type(value) == "boolean" then return "boolean:" .. tostring(value) end
  return type(value)
end

-- A match identifies a value in the message. The fourth field has no proven shooter meaning.
local function identity(value, playerId, roster)
  if value == nil then return "missing" end
  if type(value) ~= "number" then return "unknown" end
  if value == GameObject.NULL_ID then return "null_id" end
  if value == playerId then return "player" end
  local actor = roster[value]
  if actor and actor.existing and actor.active and actor.cluster == 1 and type(actor.name) == "string" then
    local ok, id = pcall(GameObject.GetGameObjectId, "TppSoldier2", actor.name)
    if ok and id == value then return "rostered_Soldier2:" .. actor.name end
  end
  return "unknown"
end

function this.OnMessage(class, message, objectId, locator, dataset, fourth)
  if class ~= messageClass or message ~= breakMessage or u32(dataset) ~= datasetHash then return end
  local board = byHash[u32(locator)]
  if not board or not commandQuest() then return end
  local now = Time.GetRawElapsedTimeSinceStartUp()
  if window and now >= window.deadline then close(now, "time_limit") end
  if not window then
    if lastRunning or not running() then return end
    visit, lastRunning = true, true
    start(now, "first_break")
  end
  local roster = NpcSoldiers and NpcSoldiers.GetNativeInfo and NpcSoldiers.GetNativeInfo() or {}
  local ok, player = pcall(GameObject.GetGameObjectIdByIndex, "TppPlayer2", 0)
  if not ok then player = nil end
  window.breaks = window.breaks + 1
  local before = window.states[board.name] or "unsampled"
  writeEvent("break", now, string.format(
    "ordinal=%d board=%s arg0=%s arg1=%s arg2=%s arg3=%s playerReference=%s arg0Identity=%s arg3Identity=%s priorReport=%s",
    window.breaks, board.name, raw(objectId), raw(locator), raw(dataset), raw(fourth), raw(player),
    identity(objectId, player, roster), identity(fourth, player, roster), before))
  sample(board, now, "break")
  if window.breaks >= eventLimit then close(now, "event_limit") end
end

function this.Update(checks, now)
  if not checks.inGame or not checks.missionCanStart or not commandQuest() then
    if visit then
      close(now, "left_quest")
      visit, lastRunning = false, false
    end
    return
  end
  visit = true
  local active = running()
  if window and now >= window.deadline then close(now, "time_limit") end
  if active and not lastRunning and not window then start(now, "stock_start") end
  if window then
    if active ~= lastRunning then writeEvent("practice", now, "active=" .. tostring(active)) end
    for _, board in ipairs(boards) do sample(board, now, "update") end
  end
  lastRunning = active
end

function this.OnAllocateTop()
  if window then close(Time.GetRawElapsedTimeSinceStartUp(), "mission_allocation") end
  visit, lastRunning = false, false
end

return this
