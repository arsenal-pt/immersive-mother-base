"""Integrate shift admission with the existing staged four-drill controller. No game installation."""
from pathlib import Path
import hashlib
import sys

root = Path(__file__).resolve().parent
old = Path(sys.argv[1])
out = root / "packed-candidate/core/GameDir/mod"
controller = Path("nlab/NativeCqcTraining.lua")
provider = Path("modules/NpcLife.lua")
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def change(text, before, after, count=1):
    if text.count(before) != count:
        raise ValueError(f"unexpected source anchor ({text.count(before)} vs {count}): {before[:150]}")
    return text.replace(before, after)
def emit(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        assert path.read_bytes() == data, path
    else:
        path.write_bytes(data)

assert sha(old / controller) == "9aeef5e5762a207e22beec23c9e4f6613e7225811dc3f6c13a1a74c6c1b546f7"
lua = (old / controller).read_text(encoding="utf-8")
def edit(before, after, n=1):
    global lua
    lua = change(lua, before, after, n)
shift_module = (root / "CqcShiftTraining.lua").read_text(encoding="utf-8")
edit("local counterChildKey={}", "local counterChildKey={}\nlocal shiftStartKey={}\nlocal shiftTrainingPolicy=(function()\n" + shift_module + "end)()")
edit(" local scheduleReady=not aliasTrial and", ''' local shiftPolicy=not counterChild and roleCalibration and shiftTrainingPolicy
 local sceneScheduleReady=shiftPolicy and shiftPolicy.Accepted(proof) or false
 local shift
 local scheduleReady=sceneScheduleReady or not aliasTrial and''')
edit("function api.Start(roster,observations,limit,validation,manual,scene)","function api.Start(roster,observations,limit,validation,manual,scene,origin)\n  local scheduled=origin and origin.key==shiftStartKey")
edit("and limit==(counterChild and 2 or 4) and manual==true and validation~=true","and limit==(counterChild and 2 or 4) and (manual==true or scheduled) and validation~=true")
edit("scene rehearsal requires the manual calibrated four","scene rehearsal requires a calibrated four-person class")
edit("  local selected,reason=selectCohort(roster,observations,limit,prepare,validation)",'''  local selected,reason
  if scheduled and not counterChild then selected=origin.cohort
  else selected,reason=selectCohort(roster,observations,limit,prepare,validation) end''')
edit("  api.nextAutomatic=raw()+1200;ending=false;return last.cleanupComplete",'''  api.nextAutomatic=raw()+1200
  ending=false
  if shift then shift.Closed(last) end
  return last.cleanupComplete''')
edit("  elseif api.automatic and api.ready and",'''  elseif shift and shift.Enabled() then
   shift.Update(roster,observations)
  elseif api.automatic and api.ready and''')
edit("   api.Start=function(roster,observations,limit,validation,manual,scene)",'''   api.Start=function(roster,observations,limit,validation,manual,scene,origin)
    local scheduled=origin and origin.key==shiftStartKey''')
edit("return normalStart(roster,observations,limit,validation,manual,scene)end","return normalStart(roster,observations,limit,validation,manual,scene,origin)end")
edit('limit==4 and manual==true and validation~=true and api.automatic==false,"manual four-person counter diagnostic only"','limit==4 and validation~=true and (scheduled or (manual==true and not api.automatic)),"four-person calibrated counter class required"')
edit("    local cohort,reason=selectCohort(roster,observations,4,true,false);assert(cohort,reason)",'''    local cohort,reason
    if scheduled then cohort=origin.cohort
    else cohort,reason=selectCohort(roster,observations,4,true,false) end
    assert(cohort,reason)''')
edit("before the single manual preparation.","before either pair acquires a soldier.")
edit("""     local orders=core.PrepareActivity(world,cohort,world.realNow)
     for _,order in ipairs(orders)do soldiers.ApplyLifeAction(order,world.realNow)end""","""     if manual then
      local orders=core.PrepareActivity(world,cohort,world.realNow)
      for _,order in ipairs(orders)do soldiers.ApplyLifeAction(order,world.realNow)end
     end""")
edit("},observations,2,false,true,scene)","},observations,2,false,manual,scene,origin)")
edit("    return counterLast.cleanupComplete","    if shift then shift.Closed(counterLast) end\n    return counterLast.cleanupComplete")
edit('elseif state.state=="FINISHED"then counterLast=state;group=nil end','elseif state.state=="FINISHED"then\n      counterLast=state;group=nil\n      if shift then shift.Closed(state) end\n     end',2)
edit("    return snapshot\n   end",'''    if shift then snapshot.shiftTraining=shift.Snapshot() end
    return snapshot
   end
   if shiftPolicy then
    shift=shiftPolicy.Create(api,world,sceneScheduleReady,{
     now=raw, safe=safe, busy=function() return run~=nil or group~=nil end,
     onShift=function()
      local clock=world.clock
      return type(clock)=="number" and clock>=6*3600 and clock<18*3600
     end,
     select=function(roster,observations)
      return selectCohort(roster,observations,4,false,false)
     end,
     start=function(roster,observations,scene,cohort)
      return api.Start(roster,observations,4,false,false,scene,{key=shiftStartKey,cohort=cohort})
     end
    })
    api.ArmShiftTrial=shift.Arm
    local stopClass=api.Stop
    api.Stop=function(reason,returnOrders)
     if reason=="manual cancellation" or reason=="game context left" or reason=="allocation"
       or type(reason)=="string" and reason:sub(1,15)=="manual routine:" then
      shift.Disarm(reason)
     end
     return stopClass(reason,returnOrders)
    end
   end''')
adapter=(old/provider).read_text(encoding="utf-8")
adapter=change(adapter,' if command=="cqc"or command=="cqc_verify"', ''' if command=="cqc_shift_trial" then
  assert(cqcTraining and cqcTraining.ArmShiftTrial,"shift trial requires the four-drill Command profile")
  cqcTraining.ArmShiftTrial()
  nextPublish=0
  return
 end
 if command=="cqc"or command=="cqc_verify"''')
for path in sorted(old.rglob("*")):
    if path.is_file() and path.relative_to(old) not in (controller,provider):
        emit(out/path.relative_to(old),path.read_bytes())
emit(out/controller,lua.encode("utf-8"))
emit(out/provider,adapter.encode("utf-8"))
for rel in [controller,provider]:
    print(rel.as_posix(),sha(out/rel))
