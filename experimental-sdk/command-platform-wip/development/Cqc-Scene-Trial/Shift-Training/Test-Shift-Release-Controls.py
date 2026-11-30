"""Exercise the uninstalled release controls with the actual shift policy in Lua 5.1."""
from pathlib import Path
import hashlib
import json
import sys

case=Path(__file__).resolve().parent
sys.path.insert(0,str(Path(sys.argv[1])))
from lupa.lua51 import LuaRuntime

lua=LuaRuntime(unpack_returned_tuples=True)
module=(case/"CqcShiftTraining.lua").read_bytes()
lua.globals().policy=lua.execute(module.decode())
values=lua.execute("""
 local order={"arm_check_cycle","punch_counter","kick_cycle","grounded_counter"}
 local evidence={fixedStationSessionVerified=true,rumbleVerifiedAbsent=true,scheduledSceneDrills={}}
 assert(not policy.Accepted(evidence))
 for i=1,3 do evidence.scheduledSceneDrills[order[i]]=true end
 assert(not policy.Accepted(evidence))
 evidence.scheduledSceneDrills[order[4]]=true
 assert(policy.Accepted(evidence))
 evidence.rumbleVerifiedAbsent=false
 assert(not policy.Accepted(evidence))
 local api={ready=true,automatic=true,nextAutomatic=0}
 local world={config={autonomousDuties=true},externalActivities=0}
 local now,safe,onShift,available=0,true,true,4
 local starts={}
 local port={now=function() return now end, safe=function() return safe end,
   busy=function() return false end, onShift=function() return onShift end,
   select=function()
    if available==4 then return {1,2,3,4} else return nil,"insufficient staff" end
   end,
   start=function(r,o,scene,cohort) assert(#cohort==4); starts[#starts+1]=scene end}
 local ctl=policy.Create(api,world,true,port)
 assert(ctl.Snapshot().mode=="automatic" and not pcall(ctl.Arm))
 local function update() ctl.Update({},{}) end
 onShift=false;update();onShift=true;safe=false;update();safe=true
 world.externalActivities=1;update();world.externalActivities=0
 world.config.autonomousDuties=false;update();world.config.autonomousDuties=true
 available=3;update();available=4;now=59.999;update()
 assert(#starts==0 and ctl.Snapshot().lastReason=="insufficient staff")
 now=60;update();assert(#starts==1 and ctl.Snapshot().activeScene==order[1])
 ctl.Closed({state="INTERRUPTED",reason="scheduled muster",rehearsal=order[1],cleanupComplete=true})
 assert(ctl.Snapshot().completedClasses==0 and ctl.Snapshot().mode=="automatic")
 now=1259.999;update();assert(#starts==1)
 for i=1,5 do
  now=now+1200;update();local scene=order[(i-1)%4+1]
  assert(starts[#starts]==scene and ctl.Snapshot().activeScene==scene)
  ctl.Closed({state="FINISHED",rehearsal={technique=scene},cleanupComplete=true,completedRounds=4,completedCycles=2})
  assert(ctl.Snapshot().completedClasses==i)
 end
 assert(ctl.Snapshot().mode=="automatic")
 now=now+1200;update()
 ctl.Closed({state="FINISHED",rehearsal=order[2],completedRounds=4,completedCycles=2,cleanupComplete=false})
 assert(ctl.Snapshot().completedClasses==5 and ctl.Snapshot().mode=="off")
 assert(ctl.Arm() and ctl.Snapshot().mode=="trial")
 update();assert(ctl.Snapshot().activeScene==order[1])
 assert(ctl.Arm() and ctl.Snapshot().activeScene==order[1])
 ctl.Disarm("manual cancellation");ctl.Closed({state="INTERRUPTED",reason="manual cancellation"})
 now=now+1200;update()
 assert(ctl.Snapshot().mode=="off" and ctl.Snapshot().activeScene==nil)
 return {checked=true,productionClassesCompleted=5,simulatedMusterResumptions=1}
""")
result=dict(values.items())
result.update(policySHA256=hashlib.sha256(module).hexdigest(), syntheticProofOnly=True, nativeGameplay=False)
out=Path(sys.argv[2]);assert not out.exists()
out.write_text(json.dumps(result,indent=2),encoding="utf-8")
print(result)
