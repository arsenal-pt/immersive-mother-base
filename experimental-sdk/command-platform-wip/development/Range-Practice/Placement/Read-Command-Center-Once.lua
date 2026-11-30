-- Opt-in, one-attempt centre read for ordinary Mother Base layout 3.
-- This module registers no callbacks and performs no work when loaded.
local this={}
local consumed=false

local function finite(n)
 return type(n)=="number" and n==n and n~=math.huge and n~=-math.huge
end

function this.SampleOnce(options)
 if type(options)~="table" or options.enableReadOnlyCenterSample~=true then
  return {schema="command-center-readonly-v1",status="NOT_ENABLED",nativeCenterCalls=0}
 end
 if consumed then
  return {schema="command-center-readonly-v1",status="ALREADY_CONSUMED",nativeCenterCalls=0}
 end
 -- Errors consume the opted-in attempt. This module never retries a native call.
 consumed=true
 local out={
  schema="command-center-readonly-v1",
  status="CONTEXT_NOT_ACCEPTED",
  query={cluster="Command",plant="plnt0"},
  nativeCenterCalls=0,
  nativeStateWrites=0,
  worldPlacementResolved=false,
  qualification="Raw centre sample only; not a locator, board or floor observation."
 }
 local contextOk,missionCode,layoutCode=pcall(function()
  return vars.missionCode,vars.mbLayoutCode
 end)
 if not contextOk then
  out.reason="MISSION_LAYOUT_CONTEXT_UNAVAILABLE"
  return out
 end
 if not finite(missionCode) or not finite(layoutCode) then
  out.reason="INVALID_MISSION_LAYOUT_CONTEXT"
  return out
 end
 out.context={missionCode=missionCode,layoutCode=layoutCode}
 if missionCode~=30050 or layoutCode~=3 then
  out.reason="REQUIRES_ORDINARY_30050_LAYOUT_3"
  return out
 end
 local getterOk,getter=pcall(function()
  return mtbs_cluster and mtbs_cluster.GetDemoCenter
 end)
 if not getterOk or type(getter)~="function" then
  out.reason="STOCK_CENTER_HELPER_UNAVAILABLE"
  return out
 end
 -- Exact stock TppGimmick call shape: dot call, Command, plnt0.
 out.nativeCenterCalls=1
 local ok,position,rotation=pcall(function()
  return getter("Command","plnt0")
 end)
 if not ok then
  out.status="CENTER_READ_ERROR"
  out.reason="GET_DEMO_CENTER_FAILED"
  out.error=tostring(position)
  return out
 end
 out.positionType=type(position)
 out.rotationType=type(rotation)
 local typedOk,p,q=pcall(function()
  return {x=position:GetX(),y=position:GetY(),z=position:GetZ()},
   {x=rotation:GetX(),y=rotation:GetY(),z=rotation:GetZ(),w=rotation:GetW()}
 end)
 if not typedOk then
  out.status="CENTER_RESULT_TYPE_ERROR"
  out.reason="VECTOR3_AND_QUAT_GETTERS_REQUIRED"
  out.error=tostring(p)
  return out
 end
 for _,key in ipairs({"x","y","z"})do
  if not finite(p[key])then out.status="CENTER_RESULT_INVALID";out.reason="NONFINITE_POSITION";return out end
 end
 for _,key in ipairs({"x","y","z","w"})do
  if not finite(q[key])then out.status="CENTER_RESULT_INVALID";out.reason="NONFINITE_QUATERNION";return out end
 end
 local n2=q.x*q.x+q.y*q.y+q.z*q.z+q.w*q.w
 if not finite(n2) or n2<=0 then
  out.status="CENTER_RESULT_INVALID";out.reason="INVALID_QUATERNION_NORM";return out
 end
 out.status="RAW_CENTER_CAPTURED_NOT_PLACEMENT_PROOF"
 out.position=p
 out.rotationQuaternion=q
 out.quaternionNormSquared=n2
 out.quaternionNormError=math.abs(math.sqrt(n2)-1)
 out.rawComponentsPreserved=true
 out.quaternionNormalized=false
 return out
end

return this
