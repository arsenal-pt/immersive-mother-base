"""Fit one fixed horizontal station transform to an existing forward rise and measure the join."""
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np

LANDMARKS = [0,2,3,4,6,7,8,10,11,12,13,14,15,16,17,18,19,20]
SUPPORT = [0,3,7,8,11,12,14,15,16,18,19,20]


def read(path, pin=None):
    raw = path.read_bytes()
    if pin and hashlib.sha256(raw).hexdigest()!=pin:
        raise ValueError(f"Source identity changed: {path}")
    return json.loads(raw)


def floats(path):
    return np.fromfile(path,dtype="<f4")


def load_pose(folder, record):
    return floats(folder/record["file"]).reshape(record["frames"],record["bones"],7).astype(np.float64)


def angle_deg(a,b):
    a = a / np.linalg.norm(a,axis=-1,keepdims=True)
    b = b / np.linalg.norm(b,axis=-1,keepdims=True)
    d = np.minimum(np.linalg.norm(a-b,axis=-1),np.linalg.norm(a+b,axis=-1))
    return np.rad2deg(4*np.arcsin(np.minimum(1,d/2)))


def fit(start, target):
    # Fit a *single* station placement in the deck plane. Keep vertical positions untouched.
    p = start[LANDMARKS,:3]; t = target[LANDMARKS,:3]
    x = p[:,0]+1j*p[:,2]; y = t[:,0]+1j*t[:,2]
    cs = np.vdot(x-x.mean(),y-y.mean())
    if abs(cs)<1e-8:
        raise ValueError("Cannot identify a horizontal heading")
    z = cs/abs(cs)
    shift = y.mean()-z*x.mean()
    transformed = (start[:,0]+1j*start[:,2])*z+shift
    pos = np.column_stack((transformed.real,start[:,1],transformed.imag))
    delta = np.linalg.norm(pos-target[:,:3],axis=1)
    board = float(np.angle(z))
    # complex x+i*z rotation maps to a negative yaw in right-handed +Y-up game coordinates
    s,c = np.sin(-board/2),np.cos(-board/2)
    xq,yq,zq,wq = start[:,3:].T
    orient = np.column_stack((c*xq+s*zq,c*yq+s*wq,c*zq-s*xq,c*wq-s*yq))
    angles = angle_deg(orient,target[:,3:])
    return dict(rmsMetres=float(np.sqrt((delta[LANDMARKS]**2).mean())),maximumLandmarkMetres=float(delta[LANDMARKS].max()),
                maximumSupportCandidateMetres=float(delta[SUPPORT].max()),perLandmarkMillimetres=np.round(delta[LANDMARKS]*1000,2).tolist(),
                medianLandmarkAngleDegrees=float(np.median(angles[LANDMARKS])),worstLandmarkAngleDegrees=float(angles[LANDMARKS].max()),
                floorHeightOffsetMetres=0,headingDegrees=float(-np.rad2deg(board)),
                constantOffsetXZMetres=[float(shift.real),float(shift.imag)])


def report_steps(raw):
    waist = raw[:,0,:3]
    movement = np.linalg.norm(np.diff(waist,axis=0),axis=1)
    return dict(firstWaistY=float(waist[0,1]),lastWaistY=float(waist[-1,1]),
                immediateLoopWaistJumpMetres=float(np.linalg.norm(waist[-1]-waist[0])),
                immediateLoopVerticalJumpMetres=float(waist[0,1]-waist[-1,1]),
                peakWaistStepMetres=float(movement.max()),peakWaistStepEndsAt=int(movement.argmax()+1))


def main(work, pair, source, phase):
    own = work/"actor-helpers"; base=work/"body-check"; rise=work/"forward-rise"
    meta = read(own/"BODY-TRANSFER.PRIVATE.json")
    baseline = read(base/"BODY-TRANSFER.PRIVATE.json")
    clips = {r["label"]:load_pose(own,r) for r in meta["clips"]}
    details = {}
    for rec in meta["clips"][1:]:
        role = rec["label"]
        before = load_pose(base,next(s for s in baseline["clips"] if s["label"]==role))
        new = clips[role]
        dp = np.linalg.norm(new[:,:,:3]-before[:,:,:3],axis=2)
        dr = angle_deg(new[:,:,3:],before[:,:,3:])
        details[role] = dict(actorHelperOperators=rec["helpers"],
                affectedBones=int(((dp.max(axis=0)>1e-5)|(dr.max(axis=0)>.1)).sum()),
                peakDifferenceMetres=float(dp.max()),peakAngularDifferenceDegrees=float(dr.max()),**report_steps(new))
    srcRig = read(source/"player2-rig-index-check/PLAYER2-STOCK-RIG-BINDING.PRIVATE.json")
    ddRig = read(pair/"DDS3-RIG-JOIN.PRIVATE.json")
    names=lambda d:[b["nameHash64"] for b in d["fmdlBoneHierarchy"]]
    ns,nd=names(srcRig),names(ddRig)
    dst=meta["clips"][1]["driven"]
    src=[ns.index(nd[i]) for i in dst]
    a,b=clips["new-dd-counter"][:,dst],clips["stock-player"][:,src]
    dp=np.linalg.norm(a[:,:,:3]-b[:,:,:3],axis=2);dr=angle_deg(a[:,:,3:],b[:,:,3:])
    recovery=read(rise/"STOCK-RECOVERY-INPUT.PRIVATE.json")
    std=load_pose(rise,recovery["result"])
    proof=read(phase/"ACTION-PHASES-CLOSED.PRIVATE.json","21c0afee8f774e4530dde061c7fb259358cdeabcb81cef7b5e902dd1571cdd49")
    asset=next(x for x in proof["files"] if Path(x["path"]).name=="TWO-ROUND-WORLD.npz")
    data=Path(asset["path"])
    if hashlib.sha256(data.read_bytes()).hexdigest()!=asset["sha256"]:
        raise ValueError("Scene recovery poses changed")
    with np.load(data,allow_pickle=False) as npz:
        scene=npz["world"][:720,1].astype(np.float64)
    target=clips["stock-dd-counterpart"][-1]
    candidates={}
    for name,path,indices in (("stock-forward-getup",std,range(len(std)-1)),
                              ("low-morale-recovery",scene,range(318,len(scene)-1))):
        candidates[name] = {}
        rows=[]
        for i in indices:
            if path[i,0,1]>.38 or path[-1,0,1]-.2 < path[i,0,1]:continue
            # A stopped pose on the floor needs a forward recovery, not a falling entry.
            if path[min(i+10,len(path)-1),0,1] < path[i,0,1]-.04:continue
            row=fit(path[i],target)
            row.update(sample=i,finalWaistHeight=float(path[-1,0,1]))
            rows.append(row)
        if rows:
            candidates[name]=dict(considered=len(rows),best=min(rows,key=lambda r:r["rmsMetres"]),first=rows[0])
    results=dict(ddBody=details,drivenBoneTransfer=dict(common=len(dst),samples=len(a),
        maximumPositionDifferenceMetres=float(dp.max()),maximumAngularDifferenceDegrees=float(dr.max())),
        contactScreen=candidates,landmarkBoneOrder=LANDMARKS,supportCandidateBoneOrder=SUPPORT,
        candidateSource=recovery["name"],candidateSha256=recovery["sha"],
        separatetimelines=True,stockSynchronizedClock=False,stockPropHandoff=False,ordinaryGameplay=False)
    with (work/"RECOVERY-SCREEN.PRIVATE.json").open("x",encoding="utf8") as f:
        json.dump(results,f,indent=2,allow_nan=False)
    print(details,results["drivenBoneTransfer"])
    for n,row in candidates.items():
        print(n,[(k,v) for k,v in row.get("best",{}).items() if k!="perLandmarkMillimetres"])


if __name__=="__main__":
    main(*(Path(v).resolve() for v in sys.argv[1:]))
