"""Measure decoded ready-watch motion and fixed weighted footing against the exact-contact loop."""
from pathlib import Path
import hashlib,json,sys
import numpy as np
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def angle(a,b):
 a=a.astype(float);b=b.astype(float)
 a/=np.linalg.norm(a,axis=-1,keepdims=True);b/=np.linalg.norm(b,axis=-1,keepdims=True)
 return np.degrees(2*np.arccos(np.clip(np.abs((a*b).sum(axis=-1)),0,1)))
def main(base,candidate,originalboots,newboots,controls,dest):
 a=np.fromfile(base,dtype="<f4").reshape(2,1933,96,7);b=np.fromfile(candidate,dtype="<f4").reshape(a.shape)
 expected=np.zeros((2,1933),bool);expected[0,316:870]=True;expected[1,1282:1836]=True
 changed=np.any(a!=b,axis=(2,3))
 d=json.loads(controls.read_bytes());recipe=d["authoredWatch"]
 assert recipe["modifiedInteriorFrames"]==list(range(316,870))
 assert list(range(315,871))==json.loads(controls.with_name("FORWARD-WATCH-TIME-MAP.PRIVATE.json").read_bytes())["authoredWatchClock"]
 intervals={}
 with np.load(originalboots,allow_pickle=False) as old,np.load(newboots,allow_pickle=False) as new:
  for person,name,start in ((0,"kick",315),(1,"fall",1281)):
   run=b[person,start:start+556]
   endpoint=run[0]
   bones={}
   for label,index in (("pelvis",0),("neck",3),("head",4),("leftWrist",8),("rightWrist",12)):
    v=run[:,index]
    bones[label]=dict(boneIndex=index,maximumPositionFromReadyMetres=float(np.linalg.norm(v[:,:3]-v[0,:3],axis=-1).max()),
     maximumRotationFromReadyDegrees=float(angle(v[:,3:],v[0,3:]).max()),
     maximumPositionStepMetres=float(np.linalg.norm(np.diff(v[:,:3],axis=0),axis=-1).max()),
     maximumAngularStepDegrees=float(angle(v[1:,3:],v[:-1,3:]).max()))
   feet={}
   for side in ("left","right"):
    key=name+"_"+side;x=old[key][start:start+556].astype(float);y=new[key][start:start+556].astype(float)
    sole=y[0,:,1]<=y[0,:,1].min()+.020
    move=y[:,sole]-y[0,sole]
    feet[side]=dict(minimumSoleMetres=float(y[:,:,1].min()),maximumLowestSoleMetres=float(y[:,:,1].min(axis=1).max()),
     weightedSoleHorizontalDriftMetres=float(np.linalg.norm(move[:,:,[0,2]],axis=-1).max()),
     weightedSoleVerticalDriftMetres=float(np.abs(move[:,:,1]).max()),
     maximumVertexDifferenceFromBaselineMetres=float(np.linalg.norm(y-x,axis=-1).max()),
     maximumNearFloorAddedHorizontalStepMetres=float(np.linalg.norm(np.diff((y-x)[:,sole][:,:,[0,2]],axis=0),axis=-1).max()))
   dif=np.any(run[1:]!=run[:-1],axis=(1,2))
   unique=np.unique(run.reshape(556,-1),axis=0).shape[0]
   intervals[name]=dict(outputRange=[start,start+555],bones=bones,feet=feet,distinctDecodedPoses=int(unique),
      adjacentDistinctPoseCount=int(dif.sum()),adjacentSampleCount=len(dif),
      firstStepMaximumJointMetres=float(np.linalg.norm(run[1,:,:3]-run[0,:,:3],axis=-1).max()),
      lastStepMaximumJointMetres=float(np.linalg.norm(run[-1,:,:3]-run[-2,:,:3],axis=-1).max()))
 fixed_controls=True
 # Confirm the game actor-motion root and every foot channel are the original ready values.
 for role in ("kick","fall"):
  frames=d["cycles"][role]["frames"]
  for first,last in ((315,870),(1281,1836)):
   if (role=="kick")!=(first==315):continue
   for slot in (0,1,16,17,18,19,20,21,22,23):
    fixed_controls &= all(r["controls"][slot]==frames[first]["controls"][slot] for r in frames[first:last+1])
 endpoint_frames=(0,315,870,966,1281,1836,1932)
 endpoints=np.array_equal(a[:,endpoint_frames],b[:,endpoint_frames])
 source_exact=np.array_equal(a[:,135:209],b[:,135:209]) and np.array_equal(a[:,1101:1175],b[:,1101:1175])
 only_watch=not np.any(changed&~expected)
 both_vary=all(v["distinctDecodedPoses"]>500 and v["bones"]["head"]["maximumRotationFromReadyDegrees"]>3
   and v["bones"]["leftWrist"]["maximumPositionFromReadyMetres"]>.005 for v in intervals.values())
 fixed_feet=all(foot["weightedSoleHorizontalDriftMetres"]<.0002 and foot["weightedSoleVerticalDriftMetres"]<.0002
  and foot["minimumSoleMetres"]>=-.005 and foot["maximumLowestSoleMetres"]<=.015 for v in intervals.values() for foot in v["feet"].values())
 r=dict(kind="READY_WATCH_DECODED_COMPARISON",passed=bool(fixed_controls and endpoints and source_exact and only_watch and both_vary and fixed_feet),
  stationMotionRootAndFootControlsConstant=bool(fixed_controls),originalContact96BonesBitExact=bool(source_exact),
  originalEndpoints96BonesBitExact=bool(endpoints),noChangesOutsideWatch=bool(only_watch),
  intervals=intervals,poseSourceSha256=sha(candidate),baselinePoseSha256=sha(base),controlSha256=sha(controls),
  sourceClipReversal=False,independentEyeAnimation=False,nativeGameplay=False,visualAccepted=False,
  note="Bone 0 is the rig pelvis and intentionally shifts a few mm. The separate actor-motion root controls 0/1 remain fixed.")
 with dest.open("x",encoding="utf8") as f:json.dump(r,f,indent=2)
 print(json.dumps(r));assert r["passed"],"Decoded watch invariant or footing failed"
if __name__=="__main__":main(*(Path(v) for v in sys.argv[1:]))
