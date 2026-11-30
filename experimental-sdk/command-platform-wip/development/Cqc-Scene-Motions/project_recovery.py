"""Retarget the same receiver's recovery while preserving the fall's original contact anchor."""
from pathlib import Path
import ast
import hashlib
import json
import sys
from mathutils import Vector,Quaternion

pair,work=map(Path,sys.argv[sys.argv.index("--")+1:])
inverse=pair/"soldier2-binding"/"inverse-controls"
source=inverse/"project_full_gani2_controls.py"
raw=source.read_bytes()
assert hashlib.sha256(raw).hexdigest()=="1d2ab7efb0e4e57dadc651a2ce71965be05325477014529acf69b4e728264cff"
# Reuse the validated control conversion. Its original CLI also writes the finished two-body job.
tree=ast.parse(raw,filename=str(source))
collect=next(i for i,n in enumerate(tree.body) if isinstance(n,ast.FunctionDef) and n.name=="collect")
shared=ast.Module(body=tree.body[:collect],type_ignores=[])
lib={"__file__":str(source),"__name__":"stock_scene_control_projection"}
exec(compile(shared,str(source),"exec"),lib)
pose=lib["pose"]
baseline=json.loads((inverse/"GANI2-FULL-CONTROLS.PRIVATE.json").read_bytes())
old=baseline["actors"]["fall"]["frames"][-1]
assert old["source"]==2459 and baseline["terminalSourceFrame"]==2459
packets={p["startFrame"]:p for p in pose.p["packets"]}
for name in ["PAIR-CONTINUATION-2459-2999.PRIVATE.json","PAIR-RISE-3000-3149.PRIVATE.json"]:
    part=json.loads((work/name).read_bytes())
    for p in part["packets"]:packets[p["startFrame"]]=p
pose.p={"packets":list(packets.values())}
anchor=Quaternion((0,1,0),-lib["base"]["referenceFrame"]["sourceYaw"])
origin=Vector(lib["base"]["referenceFrame"]["rebasedSourceXYZ"])
role=dict(skel=23,move=25)
rows=[]
for frame in range(2459,3122):
    raw,pts,root,rootq=pose.pose(23,25,frame,"offsets")
    q,p=lib["bone_pose"](raw,pts,role)
    rootq.normalize()
    ctl=lib["controls"](q,p,root,rootq,origin,anchor)
    positions=[list(rootq.conjugated()@(v-root)) for v in p]
    rotations=[lib["as_q"](lib["relative"](rootq,v)) for v in q]
    rows.append(dict(source=frame,controls=ctl,bonePositionsRootCentred=positions,boneQuatsRootCentred=rotations))
assert len(rows)==663 and len(rows[0]["controls"])==56
assert rows[0]==old,"recovery frame zero must equal the fall terminal across every control and source pivot"
out=dict(scene=baseline["scene"],frameCount=662,sourceSampleRangeInclusive=[2459,3121],terminalSourceFrame=3121,
         controlSlotTypes=lib["segments"],unitContract=lib["contract"],actors={"recovery":dict(**role,frames=rows)},
         geometryBoneIndices=lib["indices"],basis=baseline["basis"],sidecars={"motionPoints":None,"events":None},
         fallTerminalEqualsFirstRecovery=True,sharedReference=lib["base"]["referenceFrame"],
         sourcePoseProjectionSha256=hashlib.sha256(source.read_bytes()).hexdigest())
dest=work/"RECOVERY-CONTROLS.PRIVATE.json"
with dest.open("x",encoding="utf8") as f:json.dump(out,f,separators=(",",":"));f.write("\n")
print("EXPORTED",len(rows),len(rows[0]["controls"]),dest.stat().st_size,hashlib.sha256(dest.read_bytes()).hexdigest())
