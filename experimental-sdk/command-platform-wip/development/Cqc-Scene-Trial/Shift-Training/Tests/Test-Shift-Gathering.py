"""Verify that ordinary CQC admission leaves an existing native-life gathering intact."""
from pathlib import Path
import hashlib
import json
import sys

candidate, facing, libraries, output = map(Path,sys.argv[1:])
sys.path.insert(0,str(libraries))
from lupa.lua51 import LuaRuntime

fixture=(facing/"Test-Cqc-Facing.lua").read_bytes()
assert hashlib.sha256(fixture).hexdigest()=="744094559e946754288633f3148b3b110d55a00e8a42d8da984a92945f0fcfdd"
start="api.Start(roster,observations(),4,false,true)"
assert fixture.decode().count(start)==1
prefix=fixture.decode().partition(start)[0]
engine=LuaRuntime(unpack_returned_tuples=True)
def module(name):
    assert Path(name).name==name and name.endswith(".lua")
    return (candidate/"nlab"/name).read_text(encoding="utf-8-sig")
engine.globals().read_module=module
result=engine.execute(prefix+"""
 world.config.autonomousDuties=true
 world.config.nativeMode=true
 Core.Request(world,{kind="gather",actors={1,2},reason="soldiers socializing"},7*3600,now)
 local group=assert(world.group)
 assert(group.kind=="GATHERING" and #group.ids==2)
 assert(api.ArmShiftTrial())
 for i=1,4 do
  now=now+60
  api.Update(roster,observations())
  assert(world.group==group and #group.ids==2)
  assert(world.actors[1].state=="GATHERING" and world.actors[2].state=="GATHERING")
  assert(not api.Snapshot().active and (world.externalActivities or 0)==0)
 end
 assert(api.Snapshot().shiftTraining.mode=="trial" and #records==0)
 return {existingGatherers=#group.ids,checks=4,trainingCommands=#records,completedClasses=api.Snapshot().shiftTraining.completedClasses}
""")
packet=dict(result.items())
packet.update(nativeGameplay=False,controllerSHA256=hashlib.sha256((candidate/"nlab/NativeCqcTraining.lua").read_bytes()).hexdigest())
assert not output.exists()
output.write_text(json.dumps(packet,indent=2),encoding="utf-8")
print(packet)
