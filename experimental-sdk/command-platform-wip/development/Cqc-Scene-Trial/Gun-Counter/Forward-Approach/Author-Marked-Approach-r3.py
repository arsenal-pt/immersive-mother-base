"""Authored96-frame approach from real endpoints. No FK, packing, renderer or game.
The exact full action stays separate and unchanged. These are pending control candidates.
"""
from pathlib import Path
import hashlib
import json
import math
import os
import runpy
import struct
import sys
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS"):
    os.environ[key]="1"
sys.path.insert(0,"G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/python-libs")
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"approach-r2-20261124"))
from read_endpoint_controls import bits,quat,anim_half
CASE=Path(__file__).resolve().parent
N=CASE.parent.parent
R1=CASE.parent/"resume-20261124"
WORLD=(1,9,13,16,19)
FQ=np.array([0.,1.,0.,0.])
SHIFT=np.array([-.12239178456366062,0.,1.760846734046936])

def info(path):
    data=path.read_bytes()
    return {"path":str(path),"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}

def normalize(q):
    return q/np.linalg.norm(q)

def mul(a,b):
    return np.r_[a[3]*b[:3]+b[3]*a[:3]+np.cross(a[:3],b[:3]),a[3]*b[3]-np.dot(a[:3],b[:3])]

def inverse(q):
    q=normalize(q)
    return np.r_[-q[:3],q[3]]

def rotate(q,p):
    q=normalize(q)
    return p+2*np.cross(q[:3],np.cross(q[:3],p)+q[3]*p)

def logq(q):
    q=normalize(q)
    if q[3]<0:q=-q
    s=np.linalg.norm(q[:3])
    return q[:3]*(math.atan2(s,q[3])/s) if s>1e-14 else q[:3]

def expq(v):
    size=np.linalg.norm(v)
    return np.r_[v*(math.sin(size)/size if size>1e-14 else 1.),math.cos(size)]

def hermite(a,b,va,vb,u,duration):
    return (2*u**3-3*u**2+1)*a+(u**3-2*u**2+u)*duration*va+(-2*u**3+3*u**2)*b+(u**3-u**2)*duration*vb

def qbezier(a,b,va,vb,u,duration,slerp):
    p1=normalize(mul(a,expq(va*duration/3)))
    p2=normalize(mul(b,expq(-vb*duration/3)))
    ab=slerp(a,p1,u)
    bc=slerp(p1,p2,u)
    cd=slerp(p2,b,u)
    return normalize(slerp(slerp(ab,bc,u),slerp(bc,cd,u),u))

def first_pairs(data,kinds,metadata):
    rows=[]
    for slot,rotation in enumerate(kinds):
        meta=metadata[slot]
        if meta["IsStatic"] or meta["IsHermite"] or meta["FrameScale"]<=0:
            raise ValueError("Only reached native nonstatic linear first segments are supported")
        table=28+4*slot
        width=data[table]
        at=table+int.from_bytes(data[table+1:table+4],"little")
        if rotation:
            a=quat(data,8*at,width)
            delta=bits(data,8*at+39,8)
            b=quat(data,8*at+47,width)
        else:
            size=3*width//8
            def value(pos):
                return np.array(struct.unpack_from("<3f",data,pos) if width==32 else
                    [anim_half(v) for v in struct.unpack_from("<3H",data,pos)],dtype=float)
            a=value(at)
            delta=data[at+size]
            b=value(at+size+1)
        if not 0<delta<=135:
            raise ValueError("Missing actual first positive key delta")
        tangent=logq(mul(inverse(a),b))/delta if rotation else (b-a)/delta
        rows.append((a,b,delta,tangent))
    return rows

def uniform_previous(data,kinds):
    frame=struct.unpack_from("<I",data)[0]-1
    result=[]
    for slot,rotation in enumerate(kinds):
        table=28+4*slot
        at=table+int.from_bytes(data[table+1:table+4],"little")
        result.append(quat(data,at*8+frame*47,12) if rotation else
            np.array(struct.unpack_from("<3f",data,at+13*frame),dtype=float))
    return result

def transformed(controls):
    result=[a.copy() for a in controls]
    result[0]=normalize(mul(FQ,result[0]))
    for slot in WORLD:result[slot]=SHIFT+rotate(FQ,result[slot])
    return result

def require_endpoint(frames,start,end,kinds):
    for slot,rotation in enumerate(kinds):
        for actual,wanted in ((frames[0][slot],start[slot]),(frames[-1][slot],end[slot])):
            error=np.linalg.norm(logq(mul(inverse(wanted),actual))) if rotation else np.linalg.norm(actual-wanted)
            if error>1e-9:raise ValueError("Actual owned endpoint changed")

def main():
    output=CASE/"MARKED-APPROACH-CONTROLS-R3.PRIVATE.json"
    assert not output.exists()
    packet_path=CASE/"ACTUAL-ENDPOINT-INPUTS.PRIVATE.json"
    packet=json.loads(packet_path.read_bytes())
    kinds=[x=="quaternion" for x in packet["kinds"]]
    author=N/"imb-cqc-return-20261118/Author-Station-Return.py"
    assert info(author)["sha256"]=="99a605d32e7fe7dd6ba6fa47cef2428609fa7c9463b66ecbc518ed737c44aab0"
    lib=runpy.run_path(str(author))
    boot_path=N/"imb-cqc-return-20261118/BOOT-BIND.PRIVATE.json"
    assert info(boot_path)["sha256"]=="d1d37dca912f6befb1cf9b73207111096ebc6b1d06027bd6bb773c60cf1b367a"
    boots=json.loads(boot_path.read_bytes())["feet"]
    # Existing watch's measured model-sole allowance, not a surveyed world-floor offset.
    boots={side:dict(shape,standingAnkleAboveSole=shape["standingAnkleAboveSole"]-.0015) for side,shape in boots.items()}
    rig_path=N/"imb-stock-gun-counter-motion-20261120/inputs/dds3-rig.json"
    rig=json.loads(rig_path.read_bytes())["fmdlBoneHierarchy"]
    metadata=json.loads((N/"imb-stock-gun-counter-motion-20261120/poses/GUN-COUNTER-RIG-READBACK.PRIVATE.json").read_bytes())
    metadata={x["label"].split(".")[0]:x["controls"] for x in metadata["clips"] if x["label"].endswith("on-dds3")}
    pairs={}
    for role,model_name in (("gun_player","player2"),("gun_soldier","soldier2")):
        source=Path(packet["roles"][role]["source"]["path"])
        assert info(source)==packet["roles"][role]["source"]
        pairs[role]=first_pairs(source.read_bytes(),kinds,metadata[model_name])
    matches=[]
    for role,row in packet["roles"].items():
        for slot,golden in row["sourceGoalTangents"].items():
            delta=np.linalg.norm(pairs[role][int(slot)][3]-np.array(golden["incomingSolvedVelocityMetresPerSourceFrame"]))
            matches.append({"role":role,"slot":int(slot),"nativeFirstSegmentVsQuarterFKSlopeMetres":float(delta)})
            if delta>2e-5:raise ValueError("Actual source channel tangent differs from quarter-FK witness")
    cases={}
    trials=[]
    for physical,role,next_role in (("A","gun_player","gun_soldier"),("B","gun_soldier","gun_player")):
        row=packet["roles"][role]
        start=[np.array(x) for x in row["recoveryLastControls"]]
        target_raw=[np.array(x) for x in packet["roles"][next_role]["sourceFirstControls"]]
        end=transformed(target_raw)
        previous=uniform_previous(Path(row["recoveryEnd"]["path"]).read_bytes(),kinds)
        outgoing=[logq(mul(inverse(a),b)) if rotation else b-a for a,b,rotation in zip(previous,start,kinds)]
        incoming=[x[3].copy() for x in pairs[next_role]]
        for slot in WORLD:incoming[slot]=rotate(FQ,incoming[slot])
        # Right support's exact rigid proxy pivot is measured from the source shoe material.
        shoe_path=R1/"bridge-r1"/(next_role+".quarter.soles.f32")
        shoes=np.memmap(shoe_path,dtype="<f4",mode="r",shape=(2369,2,142,3))
        low=shoes[0,1,:,1].min()
        possible=np.flatnonzero(shoes[0,1,:,1]<=low+.01)
        movement=np.linalg.norm(shoes[4,1,possible][:,[0,2]]-shoes[0,1,possible][:,[0,2]],axis=1)
        vertex=int(possible[movement.argmin()])
        pivot=SHIFT+rotate(FQ,np.asarray(shoes[0,1,vertex],dtype=float))
        end_world_q=normalize(mul(end[0],end[21]))
        lever=rotate(inverse(end_world_q),pivot-end[19])
        root_omega=incoming[0]
        foot_omega=incoming[21]
        world_omega=2*rotate(end[0],root_omega)+2*rotate(end_world_q,foot_omega)
        pivot_velocity=incoming[19]+np.cross(world_omega,rotate(end_world_q,lever))
        accepted=[]
        for steps in (4,6):
            for launch in ((8,6,4) if next_role == "gun_soldier" else (0,)):
                try:
                    base=lib["make_role"]({"controls":[x.tolist() for x in start]},
                        {"controls":[x.tolist() for x in target_raw]},SHIFT,rig,steps,"right",boots,
                        {"controls":[x.tolist() for x in start]})
                    frames=[[np.array(x,dtype=float) for x in r["controls"]] for r in base["frames"]]
                    # All control families use real outgoing and incoming first-segment tangents.
                    for slot,rotation in enumerate(kinds):
                        middle=4 if slot in (16,18,19,21,22,23) else 16
                        at=frames[middle][slot].copy()
                        speed=logq(mul(inverse(at),frames[middle+1][slot])) if rotation else frames[middle+1][slot]-at
                        for f in range(1,middle):
                            u=f/middle
                            frames[f][slot]=qbezier(start[slot],at,outgoing[slot],speed,u,middle,lib["slerp"]) if rotation else hermite(start[slot],at,outgoing[slot],speed,u,middle)
                        # Two exact extrapolated native first-segment keys make the actual final
                        # linear vector segment match, rather than only a mathematical curve derivative.
                        pre=normalize(mul(end[slot],expq(-2*incoming[slot]))) if rotation else end[slot]-2*incoming[slot]
                        at=frames[80][slot].copy()
                        speed=logq(mul(inverse(frames[79][slot]),at)) if rotation else at-frames[79][slot]
                        for f in range(81,95):
                            u=(f-80)/14
                            frames[f][slot]=qbezier(at,pre,speed,incoming[slot],u,14,lib["slerp"]) if rotation else hermite(at,pre,speed,incoming[slot],u,14)
                        frames[94][slot]=pre
                        frames[95][slot]=normalize(mul(end[slot],expq(-incoming[slot]))) if rotation else end[slot]-incoming[slot]
                        frames[96][slot]=end[slot].copy()
                    # Source Soldier2 starts mid-left-swing. The last planned support step must
                    # launch into that speed; the original static landing is not reused.
                    if next_role == "gun_soldier":
                        final_start=96-launch
                        weight=np.array([lib["ease"](i/max(1,launch-2)) for i in range(1,launch+1)])
                        preplant=end[16].copy()
                        preplant[[0,2]]-=weight.sum()*incoming[16][[0,2]]
                        preplant[1]=boots["left"]["standingAnkleAboveSole"]
                        prior_landing=96-2*(96//steps)
                        prior_start=prior_landing-96//steps
                        source_p=frames[prior_start][16].copy()
                        lift=min(.105,.035+.14*np.linalg.norm((preplant-source_p)[[0,2]]))
                        for f in range(prior_start,prior_landing+1):
                            u=(f-prior_start)/(prior_landing-prior_start)
                            point=(1-lib["ease"](u))*source_p+lib["ease"](u)*preplant
                            point[1]+=lift*math.sin(math.pi*u)**2
                            frames[f][16]=point
                        for f in range(prior_landing,final_start+1):frames[f][16]=preplant.copy()
                        progress=np.r_[0,np.cumsum(weight)]
                        y_extra=end[16][1]-preplant[1]-progress[-1]*incoming[16][1]
                        for f in range(final_start,97):
                            i=f-final_start
                            point=preplant+progress[i]*incoming[16]
                            point[1]+=y_extra*lib["ease"](i/max(1,launch-2))
                            frames[f][16]=point
                        if min(frames[f][16][1] for f in range(final_start,97))<preplant[1]-1e-7:
                            raise ValueError("Last launch descends below its planted ankle")
                    else:
                        preplant=end[16].copy()
                    # Preserve the right material pivot under its small source rotation, rather
                    # than pinning the ankle and forcing the shoe to rotate around the wrong point.
                    for f in range(80,97):
                        remaining=96-f
                        material=pivot-remaining*pivot_velocity
                        foot_q=normalize(mul(frames[f][0],frames[f][21]))
                        frames[f][19]=material-rotate(foot_q,lever)
                    # Exact last two source-goal points take precedence; their weighted-shoe
                    # pivot still requires the reserved full FK check.
                    for slot in (16,19):
                        frames[94][slot]=end[slot]-2*incoming[slot]
                        frames[95][slot]=end[slot]-incoming[slot]
                        frames[96][slot]=end[slot].copy()
                    require_endpoint(frames,start,end,kinds)
                    max_tangent=0.
                    for slot,rotation in enumerate(kinds):
                        measured=logq(mul(inverse(frames[95][slot]),frames[96][slot])) if rotation else frames[96][slot]-frames[95][slot]
                        max_tangent=max(max_tangent,float(np.linalg.norm(measured-incoming[slot])))
                    if max_tangent>1e-8:raise ValueError("Encoded-key incoming tangent changed")
                    max_root_step=max(np.linalg.norm(frames[f][1]-frames[f-1][1]) for f in range(1,97))
                    min_width=min(rotate(inverse(row[0]),row[16]-row[19])[0] for row in frames)
                    if min_width<.06:raise ValueError("Planned foot lanes cross")
                    if max_root_step>.045:raise ValueError("Root step exceeds finite source-template envelope")
                    planned={"frames":[{"frame":f,"controls":[x.tolist() for x in row]} for f,row in enumerate(frames)],
                        "steps":steps,"lastLaunchIntervals":launch,"lastLeftPreplant":preplant.tolist(),
                        "nativeIncomingControlTangents":[x.tolist() for x in incoming],
                        "rightSourceMaterialVertex":vertex,"rightPivotXYZ":pivot.tolist(),
                        "rightPivotVelocityMetresPerSourceFrame":pivot_velocity.tolist(),
                        "rightPivotIsRigidProxy":True,"maxIncomingControlTangentResidual":max_tangent,
                        "maxRootPerFrameMetres":float(max_root_step),"minimumSignedFootWidthMetres":float(min_width)}
                    accepted.append(planned)
                    trials.append({"physical":physical,"steps":steps,"launch":launch,"controlChecksPassed":True})
                except ValueError as error:
                    trials.append({"physical":physical,"steps":steps,"launch":launch,"controlChecksPassed":False,"reason":str(error)})
        if not accepted:
            raise ValueError("No supported finite control candidate for "+physical+": "+str(trials))
        # Prefer fewer steps only after all actual endpoint, launch, width and key checks.
        chosen=min(accepted,key=lambda x:(x["steps"],x["maxRootPerFrameMetres"],-x["lastLaunchIntervals"]))
        cases["round1_"+physical]={"previousRole":role,"nextRole":next_role,**chosen}
        mirrored=[transformed([np.array(x) for x in frame["controls"]]) for frame in chosen["frames"]]
        cases["round2_"+("B" if physical=="A" else "A")]={
            "previousRole":role,"nextRole":next_role,"constantPlacementApplied":"layout1=Y180+savedXZ",
            "frames":[{"frame":f,"controls":[x.tolist() for x in row]} for f,row in enumerate(mirrored)],
            "independentNativeFK":False}
    # Discriminating tests are on real authored controls, not a synthetic passing endpoint.
    negatives={}
    first_case=cases["round1_A"]
    frames=[[np.array(x) for x in row["controls"]] for row in first_case["frames"]]
    start=[np.array(x) for x in packet["roles"]["gun_player"]["recoveryLastControls"]]
    end=transformed([np.array(x) for x in packet["roles"]["gun_soldier"]["sourceFirstControls"]])
    bad=[[x.copy() for x in row] for row in frames]
    bad[-1][16][0]+=.01
    try:require_endpoint(bad,start,end,kinds)
    except ValueError:negatives["wrong10mmTargetRejected"]=True
    else:raise AssertionError("Wrong endpoint accepted")
    v=np.array(first_case["nativeIncomingControlTangents"][16])
    assert np.linalg.norm(v)>.01
    bad[-1][16]=bad[-2][16].copy()
    negatives["oldSettledFinalFootWouldFail"]=bool(np.linalg.norm(bad[-1][16]-bad[-2][16]-v)>.001)
    maximum=0.
    for case in cases.values():
        for frame in case["frames"]:
            row=[np.array(x) for x in frame["controls"]]
            back=transformed(transformed(row))
            maximum=max(maximum,max(np.linalg.norm(a-b) if len(a)==3 else np.linalg.norm(logq(mul(inverse(a),b))) for a,b in zip(row,back)))
    assert maximum<1e-10
    result={"schema":"authored96-frame-gun-approach-controls-v1",
        "status":"ACTUAL_CONTROL_CANDIDATES_ONLY_RESERVED_FK_AND_FLOOR_QUALIFICATION",
        "input":info(packet_path),"author":info(Path(__file__)),"stationReturnSource":info(author),
        "bootReference":info(boot_path),"rigReference":info(rig_path),"nativeFirstVectorTangentChecks":matches,
        "cases":cases,"trials":trials,"negativeControls":negatives,"doubleLayoutResidual":maximum,
        "nativeClockChange":False,"source135IntervalsChanged":False,"newBodiesEncoded":False,"fullFKRun":False,
        "sourcePlaneClearanceAccepted":False,"nativeGameplay":False,
        "limits":["These97 control rows are not a decoded/skinned animation proof.",
            "All56 first-segment tangents use exact vector slopes and quaternion geodesic slopes; the game slerp/packing derivative still needs the reserved solver.",
            "Right pivot is a rigid proxy for weighted material; full dressed mesh can differ.",
            "Raw source opening shoe offsets remain; no whole-person lift or target-only floor cure.",
            "Root/pelvis/leg reach and full-body collision must be measured by the reserved full FK pass.",
            "No runtime/profile/bank registration or weapon ownership is implied."]}
    with output.open("x",encoding="utf-8") as stream:json.dump(result,stream,indent=2)
    print(json.dumps({"output":info(output),"trials":trials,"negatives":negatives,
        "selected":{k:{x:v for x,v in row.items() if x in ("steps","lastLaunchIntervals","maxIncomingControlTangentResidual","maxRootPerFrameMetres","minimumSignedFootWidthMetres","rightPivotVelocityMetresPerSourceFrame")} for k,row in cases.items()}},indent=2))

if __name__=="__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:main()
    except Exception:
        import traceback
        traceback.print_exc()
        raise SystemExit(1)
