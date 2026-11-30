-- Ordinary Command training uses one four-person class at a time. The same
-- selection and session code handles the operator's rehearsal and accepted shifts.
local Training = {}
local classes = {"arm_check_cycle", "punch_counter", "kick_cycle", "grounded_counter"}
local restSeconds = 1200
local retrySeconds = 60

function Training.Accepted(proof)
 if proof.fixedStationSessionVerified ~= true or proof.rumbleVerifiedAbsent ~= true then return false end
 local accepted = proof.scheduledSceneDrills
 if type(accepted) ~= "table" then return false end
 for _, scene in ipairs(classes) do
  if accepted[scene] ~= true then return false end
 end
 return true
end

function Training.Create(api, world, accepted, port)
 local trial = false
 local activeScene, lastReason
 local index, completed = 1, 0
 local training = {}

 local function mode()
  if trial then return "trial" end
  if accepted and api.automatic then return "automatic" end
  return "off"
 end

 function training.Arm()
  if trial then return true end
  assert(api.ready and not api.automatic and not port.busy(), "finish current training before arming a shift trial")
  assert(port.safe(), "shift training requires ordinary offline Command")
  trial, index, completed = true, 1, 0
  lastReason = nil
  api.nextAutomatic = port.now()
  return true
 end

 function training.Disarm(reason)
  if trial then trial = false; lastReason = reason end
 end

 function training.Enabled()
  return mode() ~= "off"
 end

 function training.Snapshot()
  return {mode=mode(), nextScene=classes[index], activeScene=activeScene,
   completedClasses=completed, lastReason=lastReason, nativeScheduleAccepted=accepted}
 end

 local function failed(reason)
  trial = false
  if accepted then api.automatic = false end
  lastReason = reason
 end

 function training.Closed(result)
  if not activeScene then return end
  local scene = activeScene
  activeScene = nil
  api.nextAutomatic = port.now() + restSeconds
  local identity = type(result.rehearsal) == "table" and result.rehearsal.technique or result.rehearsal
  if identity == scene and result.state == "FINISHED" and result.cleanupComplete == true
    and (result.completedRounds or 0) >= 4 and (result.completedCycles or 0) >= 2 then
   completed = completed + 1
   index = index % #classes + 1
   lastReason = "complete"
   if trial and completed >= #classes then trial = false end
  elseif result.reason == "scheduled muster" and result.cleanupComplete == true then
   lastReason = result.reason
  else
   failed(result.reason or "training ended before both pairs completed their cycles and returned to duty")
  end
 end

 function training.Update(roster, observations)
  if not training.Enabled() or activeScene or not roster or not observations then return end
  local now = port.now()
  if now < api.nextAutomatic or not world.config.autonomousDuties then return end
  if not port.onShift() or not port.safe() or world.group or world.assemblyReservation
    or (world.externalActivities or 0) ~= 0 then return end
  api.nextAutomatic = now + retrySeconds
  local cohort, reason = port.select(roster, observations)
  if not cohort or #cohort ~= 4 then lastReason = reason or "four eligible soldiers required"; return end
  activeScene = classes[index]
  local ok, err = pcall(port.start, roster, observations, activeScene, cohort)
  if not ok then
   activeScene = nil
   failed(tostring(err))
  end
 end
 return training
end
return Training
