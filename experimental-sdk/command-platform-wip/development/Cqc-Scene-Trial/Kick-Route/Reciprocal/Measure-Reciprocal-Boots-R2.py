"""Skin retained stock boot vertices to the decoded reciprocal cycle without Blender."""
from pathlib import Path
import ast,hashlib,importlib.util,json,math,struct,sys
import numpy as np


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main(pair,reader,controls,solve,dest):
 assert sha(pair/"dds3_main0_def.fmdl")=="284f02d73a6f8ed4aa51ed28655edbe5e8b1c49f7992dd8bc8d17b3ba2bebcb0"
 raw=pair/"render_dds3_pair_r2.py"
 assert sha(raw)=="acb130a1c22acf109b974dc2e9084a6301894e92706422180a3979cf355c21ea"
 spec=importlib.util.spec_from_file_location("stock_fmdl",reader);fr=importlib.util.module_from_spec(spec);spec.loader.exec_module(fr)
 rig=json.loads((pair/"DDS3-RIG-JOIN.PRIVATE.json").read_bytes())
 bind={b["boneIndex"]:b for b in rig["fmdlBoneHierarchy"]}
 scope={"np":np,"struct":struct,"math":math,"D":pair,"fr":fr,"body_hash":{b["nameHash32"]:i for i,b in bind.items()},
        "stock":np.array([b["modelPosition4f"][:3] for b in bind.values()],dtype=np.float32)}
 tree=ast.parse(raw.read_text())
 fn=next(f for f in tree.body if isinstance(f,ast.FunctionDef) and f.name=="load_skinned")
 exec(compile(ast.Module(body=[fn],type_ignores=[]),str(raw),"exec"),scope)
 body=scope["load_skinned"]("dds3_main0_def.fmdl")
 feet={}
 for side,bones in (("left",(15,16)),("right",(19,20))):
  groups=[]
  for mesh in body["meshes"]:
   select=(np.isin(mesh["target"],bones)*mesh["w"]).sum(axis=1)>=.8
   if select.any():groups.append({k:mesh[k][select] for k in ("local","w","target")})
  assert groups
  feet[side]={k:np.concatenate([g[k] for g in groups]) for k in groups[0]}
 assert all(len(v["target"])==142 for v in feet.values())
 data=json.loads(controls.read_bytes());proof=json.loads((solve/"RECIPROCAL-READBACK.PRIVATE.json").read_bytes())
 raw_poses=np.fromfile(solve/"TWO-ROUND-WORLD.f32",dtype="<f4")
 assert raw_poses.size==2*1933*96*7 and proof["passed"]
 world=raw_poses.reshape(2,1933,96,7)
 q=world[:,:,:,3:].astype(np.float64);q/=np.linalg.norm(q,axis=-1,keepdims=True)
 def skin(person,mesh):
  point=world[person,:,:,:3]
  ix=mesh["target"];rotation=q[person][:,ix,:]
  # Index one actor first to preserve the frame, vertex and weight axes.
  assert rotation.shape==(1933,len(ix),4,4)
  xyz=rotation[...,:3];qw=rotation[...,3:4]
  local=mesh["local"][None,...]
  t=2*np.cross(xyz,local)
  transformed=local+qw*t+np.cross(xyz,t)+point[:,ix]
  return (transformed*mesh["w"][None,:,:,None]).sum(axis=2)
 tracks={role:{side:skin(i,mesh) for side,mesh in feet.items()} for i,role in enumerate(("kick","fall"))}
 rows={}
 for actor,second in (("kick","fall"),("fall","kick")):
  rows[actor]={}
  for index,role in enumerate((actor,second)):
   first=index*966+870
   results=[]
   for row in data["swaps"][role]["supportIntervals"]:
    a,b=first+row["first"],first+row["last"];side=row["support"]
    run=tracks[actor][side][a:b+1]
    low=run[0,:,1]<=run[0,:,1].min()+.020
    diff=run[:,low]-run[0,low]
    results.append(dict(first=a,last=b,support=side,soleVertices=int(low.sum()),
       minimumSoleY=float(run[:,:,1].min()),maximumLowestSoleY=float(run[:,:,1].min(axis=1).max()),
       maxLateralMetres=float(np.linalg.norm(diff[:,:,[0,2]],axis=-1).max()),
       maxVerticalMetres=float(np.abs(diff[:,:,1]).max())))
   rows[actor][str(index+1)]=results
 metrics={actor:dict(minimumFootY=float(min(a[:,:,1].min() for a in legs.values())),
                    readyFootY={side:[float(v[f,:,1].min()) for f in (0,966,1932)] for side,v in legs.items()}) for actor,legs in tracks.items()}
 all_rows=[r for r1 in rows.values() for r2 in r1.values() for r in r2]
 pass_slip=all(r["maxLateralMetres"]<.005 and r["maxVerticalMetres"]<.005 for r in all_rows)
 pass_floor=all(r["minimumSoleY"]>=-.005 and r["maximumLowestSoleY"]<=.015 for r in all_rows)
 result=dict(status="WEIGHTED_BOOT_SUPPORT_MEASURED",supportedIntervals=rows,globalFooting=metrics,
    passedSlip=pass_slip,passedFloor=pass_floor,poseSourceSha256=sha(solve/"TWO-ROUND-WORLD.f32"),
    bodySha256=sha(pair/"dds3_main0_def.fmdl"),fmdlReaderSha256=sha(reader),helperSha256=sha(raw),
    selectedBootVertices={s:len(v["target"]) for s,v in feet.items()},nativeGameplay=False)
 with dest.open("x",encoding="utf8") as f:json.dump(result,f,indent=2)
 np.savez_compressed(dest.with_name("TWO-ROUND-WORLD.npz"),world=world.transpose(1,0,2,3),fps=30,
                     roles=np.array(["kick_then_fall","fall_then_kick"]))
 print(json.dumps(result))
if __name__=="__main__":main(*(Path(v) for v in sys.argv[1:]))