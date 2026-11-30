"""Append planted reciprocal role changes and form two forward kick/recovery rounds."""
from pathlib import Path
import hashlib,json,runpy,sys
import numpy as np


PINS={
 "FORWARD-PAIR-ROUTE-CONTROLS.PRIVATE.json":"b36f585f93825e2555f0434bf5d12db76803fc3c17ebc9907ea7c1d9b9b3a300",
 "FORWARD-LEG-TRANSITIONS.PRIVATE.json":"d2f1476d238266fb99a921a9199a195bf10bb44ae4b0e316c2c4eb663bf620e8",
 "Author-Station-Return.py":"99a605d32e7fe7dd6ba6fa47cef2428609fa7c9463b66ecbc518ed737c44aab0",
 "DDS3-RIG-JOIN.PRIVATE.json":"d4f92e666997e888fa4605fa786c456adc8c884e8b89d9189ec5048725b369b6",
 "BOOT-BIND.PRIVATE.json":"d1d37dca912f6befb1cf9b73207111096ebc6b1d06027bd6bb773c60cf1b367a",
}
def read(p):
 b=p.read_bytes()
 assert hashlib.sha256(b).hexdigest()==PINS[p.name],p
 return json.loads(b)


def main(parent,station,rig,boots,out):
 route=read(parent/"FORWARD-PAIR-ROUTE-CONTROLS.PRIVATE.json")
 previous=read(parent/"candidate-r4/FORWARD-LEG-TRANSITIONS.PRIVATE.json")
 assert hashlib.sha256(station.read_bytes()).hexdigest()==PINS[station.name],station
 bone_table=read(rig)["fmdlBoneHierarchy"];foot_geometry=read(boots)["feet"]
 lib=runpy.run_path(str(station))
 ready=previous["readyHolds"]
 center=np.array(ready["kick"]["controls"][1])+np.array(ready["fall"]["controls"][1]);center[1]=0
 def flip(row):
  return {"controls":[v.tolist() for v in lib["swapped"](row,center)]}
 targets={"kick":flip(ready["fall"]),"fall":flip(ready["kick"])}
 swap={}
 for role,steps,first in (("kick",6,"right"),("fall",6,"left")):
  start=route["actors"][role]["frames"][-1]
  # The verified author applies the same physical half-turn used by the next role.
  step=lib["make_role"](start,ready["fall" if role=="kick" else "kick"],center,bone_table,
                        steps,first,foot_geometry,ready["fall" if role=="kick" else "kick"])
  assert step["frames"][0]["controls"]==start["controls"]
  for a,b in zip(step["frames"][-1]["controls"],targets[role]["controls"]):
   assert np.max(np.abs(np.array(a)-b))<1e-12
  swap[role]=step

 rounds={}
 for role in ("kick","fall"):
  rounds[role]=route["actors"][role]["frames"]+swap[role]["frames"][1:]
  assert len(rounds[role])==967 and rounds[role][-1]["controls"]==targets[role]["controls"]
  rounds[role]=[{"frame":i,"controls":row["controls"]} for i,row in enumerate(rounds[role])]
 cycles={}
 for first,second in (("kick","fall"),("fall","kick")):
  next_rows=[flip(row) for row in rounds[second]]
  end=rounds[first][-1]["controls"];start=next_rows[0]["controls"]
  assert end==start
  combined=rounds[first]+next_rows[1:]
  assert len(combined)==1933
  # Two half turns return to the original station. Normalize the final representation only.
  for a,b in zip(combined[-1]["controls"],combined[0]["controls"]):
   if len(a)==4:
    assert abs(float(np.dot(lib["unit"](np.array(a)),lib["unit"](np.array(b)))))>1-1e-12
   else: assert np.max(np.abs(np.array(a)-b))<1e-12
  combined[-1]={"controls":combined[0]["controls"]}
  cycles[first]=[{"frame":i,"controls":r["controls"]} for i,r in enumerate(combined)]
 out.mkdir()
 inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in (
  parent/"FORWARD-PAIR-ROUTE-CONTROLS.PRIVATE.json",parent/"candidate-r4/FORWARD-LEG-TRANSITIONS.PRIVATE.json",
  station,rig,boots)}
 result={"scene":route["scene"],"controlSlotTypes":route["controlSlotTypes"],"geometryBoneIndices":route["geometryBoneIndices"],
         "roundFrames":966,"cycleFrames":1932,"swapFrames":96,"swapPhysicalCenter":center.tolist(),
         "inputs":inputs,"swaps":swap,
         "actors":{k:{"frames":v} for k,v in rounds.items()},
         "cycles":{k:{"frames":v} for k,v in cycles.items()},
         "sourceContactFrames":[2386,2459],"sourceFramesForward":True,"nativeGameplay":False,
         "originalContactBodies":{role:str(rig.parent/"soldier2-binding/inverse-controls/forward-oracle"/("010040-"+role+".gani.body")) for role in ("kick","fall")}}
 with (out/"RECIPROCAL-KICK-CONTROLS.PRIVATE.json").open("x",encoding="utf8") as f:json.dump(result,f,separators=(",",":"))
 timeline={"oneRoundFrames":966,"twoRoundFrames":1932,"selectedFramesPerSecond":30,"nativeFramesPerSecond":None,
           "roundDurationSeconds":32.2,"cycleDurationSeconds":64.4,
           "joins":[96,219,315,870,966,1062,1185,1281,1836,1932],
           "contacts":[{"round":1,"output":[135,208],"source":[2386,2459]},
                       {"round":2,"output":[1101,1174],"source":[2386,2459]}],
           "swaps":[[870,966],[1836,1932]],"rootCenterForHalfTurn":center.tolist(),
           "firstBodyRoles":["kick","fall"],"secondBodyRoles":["fall","kick"],
           "physicalMarkXYZ":{k:ready[k]["controls"][1] for k in ready},
           "retainedReceiverRiseTerminal":3121,"lastKickerSourceFrame":2470}
 with (out/"RECIPROCAL-TIME-MAP.PRIVATE.json").open("x",encoding="utf8") as f:json.dump(timeline,f,indent=2)
 print("967 controls per role,1933 samples per cycle,planted reciprocal turns",flush=True)


if __name__=="__main__":main(*(Path(v) for v in sys.argv[1:]))