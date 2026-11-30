-- Private standalone IH module for one owned practice board.
-- This records engine-reported chronology, never an attributed shooter.
local this = {
  version = "0.1.0-private",
  updateRate = 0.1,
  execState = {nextUpdate = 0},
}

local LOCATOR = "nlab_range_board01_gim_n0000|srt_nlab_range_board01"
local DATASET = "/Assets/tpp/level/mission2/quest/mtbs/Command/nlab_range_board01.fox2"
local LOCATOR_HASH = 0x26d7f8b3
local DATASET_HASH = 0xf8f3d94b
local DOWN_SECONDS = 1
local CLEAR_TIMEOUT = 3
local DISPATCH_SLACK = 2

local s = {
  state = "OFF",
  epoch = 0,
  confirmedBreaks = 0,
  resetRequests = 0,
  confirmedClears = 0,
  ignoredEvents = 0,
  cancellations = 0,
  faults = 0,
  history = {},
  shooterAttribution = "NOT_ESTABLISHED",
}
local cycle = nil
local lastNow = nil
local lastChecks = false

local function finite(value)
  return type(value) == "number"
    and value == value
    and math.abs(value) < math.huge
end

local function scalar(value)
  local kind = type(value)
  if kind == "number" then
    return finite(value) and value or nil
  elseif kind == "string" then
    return value:sub(1, 120)
  elseif kind == "boolean" then
    return value
  end
end

-- Only internally constructed telemetry tables reach this helper.
local function copy(value)
  if type(value) ~= "table" then
    return value
  end
  local out = {}
  for key, item in pairs(value) do
    out[key] = copy(item)
  end
  return out
end

local function u32(value)
  if not finite(value) or value % 1 ~= 0
    or value < -2147483648 or value > 4294967295 then
    return nil
  end
  return value % 4294967296
end

local function log(kind, reason, at)
  s.history[#s.history + 1] = {
    kind = kind,
    reason = reason,
    at = at or lastNow,
    epoch = s.epoch,
    cycle = cycle and cycle.serial,
  }
  if #s.history > 64 then
    table.remove(s.history, 1)
  end
end

local function cancel(reason)
  if cycle then
    cycle.status = "CANCELED"
    cycle.cancelReason = reason
    s.lastCycle = copy(cycle)
    s.cancellations = s.cancellations + 1
    cycle = nil
  end
  if s.state ~= "OFF" or s.reason ~= reason then
    log("CONTEXT_CANCELED", reason)
  end
  s.state = "OFF"
  s.reason = reason
  s.contextValid = false
end

local function fault(reason)
  s.faults = s.faults + 1
  s.state = "FAULT"
  s.reason = reason
  if cycle then
    cycle.status = "FAULT"
    cycle.failure = reason
    s.lastCycle = copy(cycle)
  end
  log("FAULT", reason)
end

local function context()
  if not lastChecks then
    return false, "ordinary update not ready"
  end
  local ok, reason = pcall(function()
    if vars.missionCode ~= 30050 or gvars.usingNormalMissionSlot ~= true then
      return "not normal Mother Base"
    end
    if mvars.mis_missionStateIsNotInGame ~= false then
      return "not ordinary gameplay"
    end
    if MotherBaseStage.GetCurrentCluster() ~= 0
      or MotherBaseStage.GetCurrentLayout() ~= 3 then
      return "not Command layout3"
    end
    if MotherBaseStage.IsLoading() ~= false
      or MotherBaseStage.IsActivating() ~= false then
      return "stage not ready"
    end
    if type(TppQuest.GetCurrentQuestName) ~= "function" then
      return "quest query unavailable"
    end
    if TppQuest.GetCurrentQuestName() ~= nil then
      return "current quest present"
    end
    if type(Gimmick.IsBrokenGimmick) ~= "function"
      or type(Gimmick.ResetGimmick) ~= "function" then
      return "gimmick API unavailable"
    end
    return nil
  end)
  if not ok then
    return false, "context query failed"
  end
  return reason == nil, reason
end

local function guard(at)
  local ok, reason = context()
  if not ok then
    cancel(reason)
    return false
  end
  if not finite(at) or (lastNow and at < lastNow) then
    fault("invalid monotonic clock")
    return false
  end
  lastNow = at
  if not s.contextValid then
    s.epoch = s.epoch + 1
    s.contextValid = true
    s.state = "WAIT_INITIAL_CLEAR"
    s.reason = "awaiting reported unbroken state"
    cycle = nil
    log("CONTEXT_READY", s.reason)
  end
  return true
end

local function expectedType()
  local ok, value = pcall(function()
    return TppGameObject.GAME_OBJECT_TYPE_IMPORTANT_BREAKABLE
  end)
  if ok and finite(value) and value % 1 == 0 then
    return value
  end
end

local function brokenState()
  local kind = expectedType()
  if kind == nil then
    return nil, "target type unavailable"
  end
  local ok, value = pcall(Gimmick.IsBrokenGimmick, kind, LOCATOR, DATASET, 1)
  if not ok then
    return nil, "broken-state query failed"
  end
  if type(value) ~= "boolean" then
    return nil, "broken-state report unknown"
  end
  s.lastBroken = value
  s.lastBrokenAt = lastNow
  return value
end

function this.Init()
  lastChecks = false
  cancel("initialization")
end

function this.OnReload()
  lastChecks = false
  cancel("module reload")
end

function this.OnAllocateTop()
  lastChecks = false
  cancel("mission allocation")
end

function this.Update(checks, now)
  lastChecks = type(checks) == "table"
    and checks.inGame == true and checks.missionCanStart == true
  if not guard(now) or s.state == "FAULT" then
    return
  end
  if s.state == "WAIT_CLEAR" and now >= cycle.clearDeadline then
    fault("reset confirmation deadline")
    return
  end
  if s.state == "DOWN_WAIT" and now >= cycle.downUntil + DISPATCH_SLACK then
    fault("reset dispatch deadline")
    return
  end

  local broken, reason = brokenState()
  if broken == nil then
    fault(reason)
    return
  end
  if s.state == "WAIT_INITIAL_CLEAR" then
    if broken == false then
      s.state = "READY"
      s.reason = "reported unbroken; waiting for own event"
      log("INITIAL_CLEAR", s.reason)
    end
  elseif s.state == "DOWN_WAIT" then
    if not broken then
      fault("down period ended before reset request")
      return
    end
    if now >= cycle.downUntil then
      if expectedType() ~= cycle.objectType then
        fault("target type changed")
        return
      end
      cycle.resetRequestedAt = now
      cycle.clearDeadline = now + CLEAR_TIMEOUT
      cycle.status = "WAIT_CLEAR"
      s.state = "WAIT_CLEAR"
      s.reason = "awaiting independent unbroken observation"
      s.resetRequests = s.resetRequests + 1
      log("RESET_REQUEST", s.reason)

      -- A request is not success: only a later query can confirm an unbroken board.
      local ok, result = pcall(Gimmick.ResetGimmick, cycle.objectType, LOCATOR, DATASET)
      cycle.resetPcallOk = ok
      cycle.resetResultType = type(result)
      cycle.resetResult = scalar(result)
      if not ok or result == false then
        fault("reset request failed")
      end
    end
  elseif s.state == "WAIT_CLEAR" and broken == false then
    cycle.clearedAt = now
    cycle.status = "CONFIRMED_CLEAR"
    s.confirmedClears = s.confirmedClears + 1
    s.lastCycle = copy(cycle)
    log("CLEAR_CONFIRMED", "reported unbroken after reset request")
    cycle = nil
    s.state = "READY"
    s.reason = "reported unbroken; waiting for own event"
  end
end

-- TppMain's InfModules dispatcher supplies the four raw event arguments unchanged.
function this.OnMessage(sender, messageId, gameObjectId, locatorHash, datasetHash, raw4)
  local ok, gameClass, breakMessage = pcall(function()
    return InfCore.StrCode32("GameObject"), InfCore.StrCode32("BreakGimmick")
  end)
  local expectedClass = u32(gameClass)
  local expectedMessage = u32(breakMessage)
  if not ok or expectedClass == nil or expectedMessage == nil
    or u32(sender) ~= expectedClass or u32(messageId) ~= expectedMessage then
    return
  end
  if u32(locatorHash) ~= LOCATOR_HASH or u32(datasetHash) ~= DATASET_HASH then
    s.ignoredEvents = s.ignoredEvents + 1
    return
  end

  local clockOk, now = pcall(function()
    return Time.GetRawElapsedTimeSinceStartUp()
  end)
  if not guard(clockOk and now or nil) then
    return
  end
  if s.state ~= "READY" then
    s.ignoredEvents = s.ignoredEvents + 1
    return
  end

  local kind = expectedType()
  local typeOk, eventType, isNull = pcall(function()
    return GameObject.GetTypeIndex(gameObjectId), gameObjectId == GameObject.NULL_ID
  end)
  if not typeOk or kind == nil or not finite(eventType) or eventType % 1 ~= 0 then
    fault("event object type unknown")
    return
  end
  if not finite(gameObjectId) or gameObjectId % 1 ~= 0
    or isNull or eventType ~= kind then
    s.ignoredEvents = s.ignoredEvents + 1
    log("EVENT_REJECTED", "wrong event object type")
    return
  end

  local broken, reason = brokenState()
  if broken == nil then
    fault(reason)
    return
  end
  if not broken then
    s.ignoredEvents = s.ignoredEvents + 1
    log("EVENT_REJECTED", "own board not reported broken")
    return
  end

  s.confirmedBreaks = s.confirmedBreaks + 1
  cycle = {
    serial = s.confirmedBreaks,
    epoch = s.epoch,
    eventObjectId = gameObjectId,
    objectType = eventType,
    locatorHash = u32(locatorHash),
    datasetHash = u32(datasetHash),
    rawUnknown4 = scalar(raw4),
    eventReceivedAt = now,
    brokenConfirmedAt = now,
    downUntil = now + DOWN_SECONDS,
    status = "DOWN_WAIT",
  }
  s.state = "DOWN_WAIT"
  s.reason = "own break event and reported broken state"
  log("BREAK_CONFIRMED", s.reason)
end

function this.Snapshot()
  local out = copy(s)
  out.activeCycle = cycle and copy(cycle) or nil
  out.binding = {
    locator = LOCATOR,
    dataset = DATASET,
    locatorHash = LOCATOR_HASH,
    datasetHash = DATASET_HASH,
    typeSymbol = "TppGameObject.GAME_OBJECT_TYPE_IMPORTANT_BREAKABLE",
  }
  out.policy = {
    minimumDownSeconds = DOWN_SECONDS,
    resetConfirmationSeconds = CLEAR_TIMEOUT,
    resetDispatchSlackSeconds = DISPATCH_SLACK,
  }
  out.nativeAcceptance = "NOT_ESTABLISHED_BY_CONTROLLER"
  return out
end

return this
