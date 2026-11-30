"""Check measured phase endpoints, quieting, weighted boots and a constant per-role localization."""
from pathlib import Path
import hashlib,json,math,sys
import numpy as np
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def angles(a,b):
 a=a.astype(float);b=b.astype(float);a/=np.linalg.norm(a,axis=-1,keepdims=True);b/=np.linalg.norm(b,axis=-1,keepdims=True)
 return np.degrees(2*np.arccos(np.clip(np.abs((a*b).sum(axis=-1)),0,1)))
def main(source,p,oldboots):
 data=json.loads((p/"candidate/PHASE-CONTROLS.PRIVATE.json").read_bytes())
 a=np.fromfile(source,dtype="<f4").reshape(2,1933,96,7).astype(float)
 b=np.fromfile(p/"solve/TWO-ROUND-WORLD.f32",dtype="<f4").reshape(a.shape).astype(float)
 proof=json.loads((p/"solve/PHASE-READBACK.PRIVATE.json").read_bytes());assert proof["passed"]
 def speed(world,person,f):
  v=world[person,f-1:f+2]
  return dict(beforeJointStepMm=float(np.linalg.norm(v[1,:,:3]-v[0,:,:3],axis=-1).max()*1000),
    afterJointStepMm=float(np.linalg.norm(v[2,:,:3]-v[1,:,:3],axis=-1).max()*1000),
    beforeAngularStepDegrees=float(angles(v[1,:,3:],v[0,:,3:]).max()),
    afterAngularStepDegrees=float(angles(v[2,:,3:],v[1,:,3:]).max()))
 rows=[]
 with np.load(oldboots,allow_pickle=False) as old,np.load(p/"review/BOOT-TRACKS.npz",allow_pickle=False) as new:
  for f in (318,574,719):
   row=dict(outputFrame=f,receiverSourceFrame=2251+f,roles={})
   for person,role in enumerate(("kick","fall")):
    feet={}
    for side in ("left","right"):
     key=role+"_"+side;x=old[key][f-4:f+5].astype(float);y=new[key][f-4:f+5].astype(float)
     near=np.minimum(x[:,:,1],y[:,:,1])<=.012
     near=near[1:]&near[:-1]
     dx=np.linalg.norm(np.diff(x[:,:,[0,2]],axis=0),axis=-1)
     dy=np.linalg.norm(np.diff(y[:,:,[0,2]],axis=0),axis=-1)
     feet[side]=dict(atBoundarySoleMetres=float(y[4,:,1].min()),
      originalNearFloorStepMetres=float(dx[near].max()) if near.any() else None,
      easedNearFloorStepMetres=float(dy[near].max()) if near.any() else None,
      originalWindowMinSoleMetres=float(x[:,:,1].min()),easedWindowMinSoleMetres=float(y[:,:,1].min()))
    row["roles"][role]=dict(original=speed(a,person,f),eased=speed(b,person,f),feet=feet,
     all96BoundaryTransformsBitExact=np.array_equal(a[person,f],b[person,f]))
   rows.append(row)
 roots={};H=.83;A=np.array([7.4,3.8,-12.5]);s,c=math.sin(H),math.cos(H)
 R=np.array([[c,0,s],[0,1,0],[-s,0,c]]);maxerror=0
 for role in ("kick","fall"):
  O=np.array(data["actors"][role]["frames"][0]["controls"][1]);O[1]=0;mark=A+R@O
  sections=[]
  for phase in data["phases"]:
   frames=phase["actors"][role]["frames"];first=np.array(frames[0]["controls"][1]);last=np.array(frames[-1]["controls"][1])
   sections.append(dict(index=phase["index"],first=phase["first"],last=phase["last"],
    commonStartRoot=first.tolist(),commonEndRoot=last.tolist(),
    localizedStartRoot=(first-O).tolist(),localizedEndRoot=(last-O).tolist()))
   for frame in frames:
    for slot in (1,9,13,16,19):
     v=np.array(frame["controls"][slot]);maxerror=max(maxerror,float(np.linalg.norm((A+R@v)-(mark+R@(v-O)))))
  roots[role]=dict(horizontalOffset=O.tolist(),sections=sections)
 assert maxerror<1e-12
 assert all(r["roles"][role]["all96BoundaryTransformsBitExact"] for r in rows for role in ("kick","fall"))
 assert all(max(r["roles"][role]["eased"]["beforeJointStepMm"],r["roles"][role]["eased"]["afterJointStepMm"])<.5 for r in rows for role in ("kick","fall"))
 result=dict(status="PHASE_ENDPOINT_FOOTING_AND_LOCALIZATION_CHECKED",passed=True,joinMeasurements=rows,
  roleRootVectors=roots,localization=dict(slots=[1,9,13,16,19],oncePerRole=True,perPhaseRebase=False,
   rotationsUnchanged=True,equation="v_local=v_common-O_role; M_role=A+R(H)*O_role; M_role+R(H)*v_local=A+R(H)*v_common",
   algebraFixtureOnly=True,fixtureAnchor=A.tolist(),fixtureHeadingRadians=H,maximumFixtureErrorMetres=maxerror,
   nativeMarkCoordinatesSupplied=False,round2CommonBasis="A2=A+R(H)*C; H2=H+pi; swap roles; C=O_kick+O_fall",
   C=data["swapPhysicalCenter"]),
  selectedRate30Nominal=True,deadlineUnchanged=12,minimumNominalMarginSeconds=1.4,
  limitation="Actual native callback gaps and visual naturalness require review; floor metrics preserve the existing source rather than establish new native support.",
  controlSha256=sha(p/"candidate/PHASE-CONTROLS.PRIVATE.json"),nativeGameplay=False,visualAccepted=False)
 with (p/"review/PHASE-QUALITY.PRIVATE.json").open("x",encoding="utf8") as f:json.dump(result,f,indent=2)
 print(json.dumps(result))
if __name__=="__main__":main(Path(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[3]))
