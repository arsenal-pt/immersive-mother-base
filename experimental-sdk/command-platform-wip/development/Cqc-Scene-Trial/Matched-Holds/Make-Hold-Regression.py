"""Extend the independent three-beat Lua fixture with role-hold, route-arrival and no-snap checks."""
from pathlib import Path
import hashlib
import sys

def change(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)

def main(previous,controller,out):
    out.mkdir()
    py=(previous/"Test-Punch-Counter-Return.py").read_text(encoding="utf8")
    lua=(previous/"Test-Punch-Counter-Return.lua").read_text(encoding="utf8")
    py=change(py,'CONTROLLER_SHA="77e734bd12d465ba7e0f54e37043328a4e94bc7b1bf2311d9d456e9d08911f08"',
              'CONTROLLER_SHA="'+hashlib.sha256(controller.read_bytes()).hexdigest()+'"')
    py=change(py,'"ownership_during_return", "cancel_during_return",','"ownership_during_return", "cancel_during_return",\n    "translated_arrival", "incompatible_spacing",')
    py=change(py,"OFFLINE_LUA51_THREE_BEAT_COUNTER","OFFLINE_LUA51_MATCHED_HOLD_COUNTER")
    lua=change(lua,'  if motion then\n   local roleInfo','  if motion and motions[motion] then\n   local roleInfo')
    lua=change(lua,'assert(at(prep,site[role]) and yaw(prep.angle,site[role.."Yaw"]),"wrong preparation station")',
               'assert(at(prep,site[role]) and yaw(prep.angle,site.yaw),"wrong held role anchor or heading")\n    assert(prep.motion==(role=="initiator" and "hold_punch" or "hold_recoil"),"wrong held role")')
    lua=change(lua,'prep.blend==(round==1 and 0 or 8)','prep.blend==(round==1 and 6 or 0)')
    lua=change(lua,'   p.angle,p.blend=cmd.startRot,cmd.interpFrame',
        """   assert(motion=="hold_punch" or motion=="hold_recoil","generic idle entered the counter rehearsal")
   assert(cmd.startFrame==0 and cmd.autoFinish==false and cmd.override and cmd.enableMessage)
   p.motion,p.angle,p.blend=motion,cmd.startRot,cmd.interpFrame""")
    lua=change(lua,' return oldMove(action,...)',""" local result=oldMove(action,...)
 if action.kind=="move" then
  local a=actors[action.actor]
  if scenario=="translated_arrival" then a.x=a.x+.18;a.z=a.z-.12 end
  if scenario=="incompatible_spacing" then
   for i=1,2 do
    local site=points[1][i]
    if at(a,site.initiator) or at(a,site.receiver) then
     a.x=a.x+.50*(a.x-(site.initiator.x+site.receiver.x)/2)
     a.z=a.z+.50*(a.z-(site.initiator.z+site.receiver.z)/2)
     break
    end
   end
  end
 end
 return result""")
    lua=change(lua,'life.Command("cqc_punch_counter",now)',"""if scenario=="translated_arrival" then
 for round=1,4 do for slot=1,2 do for _,v in pairs(points[round][slot]) do
  if type(v)=="table" and v.x then v.x=v.x+.18;v.z=v.z-.12 end
 end end end
end
life.Command("cqc_punch_counter",now)""")
    lua=change(lua,"local good={animated_root=true","local good={translated_arrival=true,animated_root=true")
    marker="elseif fullDelay then\n assert(last.state"
    lua=change(lua,marker,"""elseif scenario=="incompatible_spacing" then
 assert(last.state=="INTERRUPTED" and last.completedRounds==0 and last.reason=="phase deadline",last.reason)
 assert(not next(preps) and not next(trace),"stationary soldiers were snapped across a wrong approach gap")
 assert(last.cleanupComplete)
elseif fullDelay then
 assert(last.state""")
    py=change(py,'Path(__file__).with_name("Test-Punch-Counter-Return.lua")','Path(__file__).with_name("Test-Matched-Holds.lua")')
    for name,code in (("Test-Matched-Holds.py",py),("Test-Matched-Holds.lua",lua)):
        (out/name).write_bytes(code.encode())
if __name__=="__main__":
    main(*(Path(v).resolve() for v in sys.argv[1:]))
