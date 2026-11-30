-- range.2 deliberately has no active placement admission.
-- The closed pack is physically verified; its LBA remains quest-local.
local overlay = {
  status = "INERT_PENDING_WORLD_PLACEMENT_AND_QAR",
  optInRequested = false,
  safeAnchorVerified = false,
  packedWorldPlacementVerified = false,
  qarRegistrationVerified = false,
  physicalTripletVerifiedAtBuild = true,
  packSourceReceiptSha256 = "3331e230f58a4d404df7deb18259c2b7e22632ce4ed845b56baa66128e4233d7",
  registrationFpkPath = "/Assets/tpp/pack/mission2/nlab/nlab_range_board01.fpk",
  companions = {
    "/Assets/tpp/pack/mission2/nlab/nlab_range_board01.fpkd",
    "/Assets/tpp/pack/mission2/nlab/nlab_range_board01.pftxs",
  },
  placementStatus = "QUEST_LOCAL_ONLY_WORLD_UNKNOWN",
  hookCalls = 0,
  appendCount = 0,
}
local boardSnapshot = this.Snapshot

-- InfMain.AddMissionPacks supplies only a proposed mission code and mutable list.
-- Current vars/gvars/quest readings are diagnostic observations, not a verified
-- future Command anchor or a packed world placement. This hook never appends.
function this.AddMissionPacks(missionCode, packPaths)
  overlay.hookCalls = overlay.hookCalls + 1
  overlay.lastMissionCode = scalar(missionCode)
  overlay.existingFpkCount = 0

  if type(packPaths) ~= "table" or getmetatable(packPaths) ~= nil then
    overlay.lastReason = "pack list unavailable"
    return false
  end
  for _, path in ipairs(packPaths) do
    if path == overlay.registrationFpkPath then
      overlay.existingFpkCount = overlay.existingFpkCount + 1
    end
  end
  if missionCode ~= 30050 then
    overlay.lastReason = "not Mother Base mission"
    return false
  end

  local ok, reason = pcall(function()
    if gvars.usingNormalMissionSlot ~= true then
      return "normal offline slot not reported"
    end
    if type(TppQuest.GetCurrentQuestName) ~= "function" then
      return "quest query unavailable"
    end
    if TppQuest.GetCurrentQuestName() ~= nil then
      return "current quest present"
    end
    return nil
  end)
  if not ok then
    overlay.lastReason = "pack-selection context unknown"
  elseif reason then
    overlay.lastReason = reason
  else
    overlay.lastReason = "safe world anchor and packed placement not verified"
  end
  return false
end

-- Keep the complete accepted body controller as the immutable source prefix,
-- but do not run its query/reset lifecycle in this unqualified integration.
function this.Update(checks, now)
  return false
end

function this.OnMessage(sender, messageId, arg0, arg1, arg2, arg3)
  return false
end

function this.Snapshot()
  local out = boardSnapshot()
  out.integration = copy(overlay)
  out.ownedBoardEffectsEnabled = false
  out.missionRegistrationEnabled = false
  return out
end
