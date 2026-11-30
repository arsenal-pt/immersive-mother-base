"""Join the decoded eight bodies on a shared floor. Keep actor identity through two alternating rounds."""
from pathlib import Path
import hashlib
import json
import sys
import numpy as np

PEOPLE=("blue","amber")
PHASES=(("opening",("punch","recoil")),("answer",("stagger","counter")),
        ("return",("return_stagger","return_counter")),("ready",("hold_recoil","hold_punch")))
GROUPS={"pelvis":(0,),"ankles":(15,19),"toes":(16,20),"upperBody":(1,2,3,4,5,6,7,8,9,10,11,12)}

def rotate_half(a):
    out=a.copy()
    out[...,0]=-a[...,0]
    out[...,2]=-a[...,2]
    x,y,z,w=(a[...,i] for i in range(3,7))
    out[...,3]=z
    out[...,4]=w
    out[...,5]=-x
    out[...,6]=-y
    return out

def take(role, half, actor_offset, offset):
    data=role.astype(np.float64,copy=True)
    data[...,:3]+=actor_offset
    if half:
        data=rotate_half(data)
        data[...,:3]+=offset
    return data

def angles(a,b):
    a=a/np.linalg.norm(a,axis=-1,keepdims=True)
    b=b/np.linalg.norm(b,axis=-1,keepdims=True)
    shortest=np.minimum(np.linalg.norm(a-b,axis=-1),np.linalg.norm(a+b,axis=-1))
    return 4*np.degrees(np.arcsin(np.minimum(1,shortest/2)))

def joint_errors(a,b):
    return float(np.linalg.norm(a[...,:3]-b[...,:3],axis=-1).max()),float(angles(a[...,3:],b[...,3:]).max())

def main(path, report, arrays):
    data=json.loads(path.read_bytes())
    zero=np.zeros(3)
    offset=np.asarray(data["recoil"]["roots"][0][:3]);offset[1]=0
    segments=[]
    for turn in range(2):
        for phase,roles in PHASES:
            pieces={}
            for person,name in zip(PEOPLE,roles if not turn else roles[::-1]):
                hold=phase=="ready"
                spot=offset if name=="hold_recoil" else zero
                row=data[name]
                pose=take(np.asarray(row["world"]),bool(turn)^hold,spot if hold else zero,offset)
                root=take(np.asarray(row["roots"]),bool(turn)^hold,spot if hold else zero,offset)
                assert pose.shape==(row["frames"]+1,96,7) and np.isfinite(pose).all()
                pieces[person]=(name,pose,root)
            segments.append((turn+1,phase,pieces))
    seams=[]
    for i,(turn,phase,pieces) in enumerate(segments):
        next_turn,next_phase,nxt=segments[(i+1)%len(segments)]
        for person in PEOPLE:
            name,pose,root=pieces[person];after,seq,next_root=nxt[person]
            gap,angle=joint_errors(pose[-1],seq[0])
            root_gap,root_angle=joint_errors(root[-1],next_root[0])
            dynamics={}
            for group,ids in GROUPS.items():
                ids=list(ids)
                before=pose[-1,ids,:3]-pose[-2,ids,:3]
                later=seq[1,ids,:3]-seq[0,ids,:3]
                dynamics[group]=dict(incomingMmPerFrame=float(np.linalg.norm(before,axis=-1).max()*1000),
                                     outgoingMmPerFrame=float(np.linalg.norm(later,axis=-1).max()*1000),
                                     deltaMmPerFrame=float(np.linalg.norm(later-before,axis=-1).max()*1000))
            seams.append(dict(person=person,round=turn,previous=name,following=after,maximumBoneGapMm=gap*1000,
                              maximumBoneDegrees=angle,rootGapMm=root_gap*1000,rootDegrees=root_angle,velocities=dynamics))
    frames,labels=[],[]
    for turn,phase,pieces in segments:
        joint=np.stack([pieces[p][1] for p in PEOPLE],axis=1)
        frames.append(joint[:-1]);labels.extend([(turn,phase)]*(len(joint)-1))
    all_frames=np.concatenate(frames)
    assert all_frames.shape==(620,2,96,7)
    max_gap=max(row["maximumBoneGapMm"] for row in seams)
    max_angle=max(row["maximumBoneDegrees"] for row in seams)
    max_root=max(row["rootGapMm"] for row in seams)
    peak_hold=max(np.linalg.norm(s[2][p][1][...,:3]-s[2][p][1][0,:,:3],axis=-1).max()
                  for s in segments if s[1]=="ready" for p in PEOPLE)
    result=dict(decodedSHA256=hashlib.sha256(path.read_bytes()).hexdigest(),people=PEOPLE,
                frameIntervals=len(labels),bones=96,boundariesPerPerson=8,measuredSeams=seams,
                maxBoneGapMm=max_gap,maxBoneDegrees=max_angle,maxRootGapMm=max_root,maxHoldSlipMm=float(peak_hold*1000),
                sourceFrames={"opening":[2096,2157],"answer":[2157,2304]},rotatedSecondRoundDegrees=180,
                perRoleSHA256={k:v["sha256"] for k,v in data.items()},gameplay=False,
                scope="Encoded fight, answer, return and stationary role holds, including the second-round wrap. Entry from duty and the final release require separate footage.")
    with report.open("x",encoding="utf8") as f: json.dump(result,f,indent=2)
    assert max_gap<2 and max_angle<.35 and max_root<2 and peak_hold<.000001, (max_gap,max_angle,max_root,peak_hold)
    with arrays.open("xb") as f:
        np.savez_compressed(f,world=all_frames.astype(np.float32),phase=np.array([f"{r}-{s}" for r,s in labels]),marks=np.stack((zero,offset)))
    print(f"{len(seams)} seams, {max_gap:.7f} mm, {max_angle:.7f} degrees, root {max_root:.7f} mm.")

if __name__=="__main__":
    main(*(Path(x).resolve() for x in sys.argv[1:]))
