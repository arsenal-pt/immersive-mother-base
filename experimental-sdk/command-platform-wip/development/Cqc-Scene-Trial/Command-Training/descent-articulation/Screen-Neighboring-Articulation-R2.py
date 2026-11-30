"""Finite anatomical screen and one smooth passive-foot candidate; no archive/game operations."""
from pathlib import Path
import hashlib,json,math,runpy,sys
import numpy as np
KNOTS=[(2411,0,0),(2419,5,2),(2424,4,0),(2434,8,2),(2444,7,3),(2456,5,2),(2468,2,0),(2480,0,0)]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main(pair,reader,parent,out):
 lib=runpy.run_path(str(parent/"passive-ankle/Screen-Passive-Ankle.py"))
 helper=runpy.run_path(str(parent/"Review-Falling-Leg-Triangles-R2.py"))
 meshes=helper["load_body"](pair,reader);rot,mul,axis=(lib[k] for k in ("rot","mul","axis"))
 original=np.fromfile(parent/"solve-r3/TWO-ROUND-WORLD.f32",dtype="<f4").reshape(2,1933,96,7).astype(float)
 def changed(pose,pitch,toe):
  row=lib["changed"](pose,pitch,0);row[20,3:]=mul(row[20,3:],axis((1,0,0),toe));return row
 def sample(source):
  if source<=2411 or source>=2480:return 0.,0.
  a,b=next((a,b) for a,b in zip(KNOTS,KNOTS[1:]) if a[0]<=source<=b[0])
  t=(source-a[0])/(b[0]-a[0]);t=t*t*t*(10+t*(-15+6*t))
  return a[1]+(b[1]-a[1])*t,a[2]+(b[2]-a[2])*t
 rows=[];grid=[];candidate=original.copy();changed_rows=[]
 for source in range(2411,2481):
  f=source-2251;pose=original[1,f].copy();pose[:,3:]/=np.linalg.norm(pose[:,3:],axis=1,keepdims=True)
  cloud=lib["feet"](meshes,pose);before=float(cloud[:,1].min())
  choices=[]
  for pitch in range(0,11):
   for toe in range(-8,9,2):
    trial=changed(pose,pitch,toe);foot=lib["feet"](meshes,trial)
    choices.append(dict(pitch=pitch,toe=toe,sole=float(foot[:,1].min()),
       horizontal=float(np.linalg.norm((foot-cloud)[:,[0,2]],axis=-1).max())))
  feasible=[r for r in choices if r["sole"]>=-.0025 and r["horizontal"]<=.035]
  feasible.sort(key=lambda r:r["pitch"]**2+.5*r["toe"]**2)
  grid.append(dict(source=source,originalSole=before,feasibleCount=len(feasible),smallestFeasible=feasible[:3],bestSole=max(choices,key=lambda r:r["sole"])))
  pitch,toe=sample(source);pose2=changed(pose,pitch,toe);after=lib["feet"](meshes,pose2)
  if pitch or toe:
   candidate[1,f,19:21]=pose2[19:21]
   # Reciprocal second round changes the other physical actor on the same local sample.
   other=original[0,966+f].copy()
   other[:,3:]/=np.linalg.norm(other[:,3:],axis=1,keepdims=True)
   candidate[0,966+f,19:21]=changed(other,pitch,toe)[19:21]
   changed_rows.append(dict(source=source,outputFrame=f,pitch=pitch,toe=toe))
  rows.append(dict(source=source,pitch=pitch,toe=toe,beforeSole=before,afterSole=float(after[:,1].min()),
     horizontalVertexMotion=float(np.linalg.norm((after-cloud)[:,[0,2]],axis=-1).max())))
 fixed=np.array([i for i in range(96) if i not in (19,20)])
 assert np.array_equal(original[:,:,fixed],candidate[:,:,fixed])
 assert np.array_equal(original[:,:,19,:3],candidate[:,:,19,:3])
 assert np.array_equal(original[:,:161],candidate[:,:161])
 with (out/"ANATOMICAL-GRID.PRIVATE.json").open("x",encoding="utf8") as f:
  json.dump(dict(scope="Finite fixed-shin/pivot right-foot X pitch and toe X articulation only",sampledSource=[2411,2480],
   pitchBounds=[0,10,1],toeBounds=[-8,8,2],roll=0,totalTrials=len(grid)*99,rows=grid,
   note="Per-frame feasibility is only a geometry bound, not a temporally qualified motion or load proof."),f,indent=2)
 candidate.astype("<f4").tofile(out/"SMOOTH-CANDIDATE-WORLD.f32")
 report=dict(kind="UNPACKED_SMOOTH_PASSIVE_ARTICULATION_PROTOTYPE",knots=KNOTS,interpolation="quintic positive forward-time keyposes",
   changed=changed_rows,rows=rows,fixedOther94Bones=True,fixedShinAndAnklePivot=True,attackerAndOriginalThrough2411Exact=True,
   prototypeMinimumSole=min(r["afterSole"] for r in rows),
   unclearedSamples=[r for r in rows if r["afterSole"]<-.0025],
   warning="Analytic rig-pose candidate only; not packed/game-ready. No foot forces or visible support acceptance.",
   originalPoseSha256=sha(parent/"solve-r3/TWO-ROUND-WORLD.f32"))
 with (out/"SMOOTH-CANDIDATE.PRIVATE.json").open("x",encoding="utf8") as f:json.dump(report,f,indent=2)
 print(json.dumps({k:v for k,v in report.items() if k not in ("rows","changed")}))
 print("selected grid",json.dumps([r for r in grid if r["source"] in (2412,2417,2434,2440,2451,2459,2470)]))
if __name__=="__main__":main(*(Path(v) for v in sys.argv[1:]))
