"""Bounded stock-continuation and actual mesh-contact/rig influence check."""
from pathlib import Path
import hashlib,json,runpy,sys
import numpy as np
def main(pair,reader,parent,out):
 meshlib=runpy.run_path(str(parent/"Review-Falling-Leg-Triangles-R2.py"));meshes=meshlib["load_body"](pair,reader)
 lib=runpy.run_path(str(parent/"passive-ankle/Screen-Passive-Ankle.py"))
 world=np.fromfile(parent/"solve-r3/TWO-ROUND-WORLD.f32",dtype="<f4").reshape(2,1933,96,7).astype(float)
 with np.load(parent/"BOOT-TRACKS.npz",allow_pickle=False) as b:sole=b["fall_right"][:,:,1].min(axis=1)
 sections={"right_shin":(18,),"left_shin":(14,),"right_thigh":(17,),"pelvis":(0,),
 "torso":(1,2),"left_hand":(8,*range(21,37)),"right_hand":(12,*range(37,53))}
 records=[];rigproof=[]
 for source in (2390,2404,2411,2412,2417,2425,2430,2434,2440,2451,2459):
  f=source-2251;pose=world[1,f];q=pose[:,3:].copy();q/=np.linalg.norm(q,axis=1,keepdims=True)
  grouped={k:[] for k in sections};foot=[];influences=[]
  for m,mesh in enumerate(meshes):
   ix=mesh["target"];local=mesh["local"];quat=q[ix];t=2*np.cross(quat[...,:3],local)
   pts=((local+quat[...,3:4]*t+np.cross(quat[...,:3],t)+pose[ix,:3])*mesh["w"][...,None]).sum(axis=1)
   for name,bones in sections.items():
    select=(np.isin(ix,bones)*mesh["w"]).sum(axis=1)>=.8
    if select.any():grouped[name].append(pts[select])
   select=(np.isin(ix,(19,20))*mesh["w"]).sum(axis=1)>=.8
   if select.any():
    foot.extend(pts[select]);influences.extend((np.isin(ix[select],(20,))*mesh["w"][select]).sum(axis=1))
  row=dict(source=source,regions={})
  for name,cloud in grouped.items():
   if not cloud:
    row["regions"][name]=dict(vertices=0,minimumY=None,within6mm=None,qualification="No vertices meet the explicit direct-bone weight threshold; helper attribution not inferred.")
    continue
   cloud=np.concatenate(cloud)
   row["regions"][name]=dict(vertices=len(cloud),minimumY=float(cloud[:,1].min()),within6mm=int((cloud[:,1]<=.006).sum()))
  records.append(row)
  foot=np.asarray(foot);influences=np.array(influences);low=int(np.argmin(foot[:,1]))
  fixed=foot[influences==0]
  rigproof.append(dict(source=source,lowestVertexY=float(foot[low,1]),lowestVertexToeWeight=float(influences[low]),
   toeIndependentVertices=len(fixed),toeIndependentMinimumY=float(fixed[:,1].min()) if len(fixed) else None))
 # One finite continuation window from the already decoded scene, with no translations/re-timing.
 keep=np.array([i for i in range(96) if i not in (19,20)])
 choices=[]
 for target in (2417,2434,2451):
  tf=target-2251;reference=world[1,tf,keep,:3]
  valid=[s for s in range(2412,2481) if sole[s-2251]>=-.0025]
  rows=[]
  for source in valid:
   f=source-2251;gap=np.linalg.norm(world[1,f,keep,:3]-reference,axis=-1)
   rows.append(dict(source=source,sole=float(sole[f]),maximumOther94BoneGap=float(gap.max()),rmsOther94BoneGap=float(np.sqrt((gap*gap).mean()))))
  rows.sort(key=lambda x:x["maximumOther94BoneGap"]);choices.append(dict(target=target,candidates=rows[:3]))
 result=dict(status="FINITE_MESH_SUPPORT_AND_STOCK_CONTINUATION_CHECK",meshPotentialContact=records,toeInfluenceProof=rigproof,
  stockContinuationScope=[2412,2480],nearestFloorClearStockAlternatives=choices,
  qualification="Mesh proximity is contact opportunity, not force or weight. No force-track or native load oracle is present.",
  sourcePoseSha256=__import__("hashlib").sha256((parent/"solve-r3/TWO-ROUND-WORLD.f32").read_bytes()).hexdigest())
 with (out/"CONTINUATION-AND-SUPPORT.PRIVATE.json").open("x",encoding="utf8") as f:json.dump(result,f,indent=2)
 print(json.dumps(result))
if __name__=="__main__":main(*(Path(v) for v in sys.argv[1:]))
