"""Saved-buffer proposal for both alternating cuts. No new FK, pack or runtime."""
from pathlib import Path
import hashlib
import importlib.util
import json
import math
import sys
CASE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("measurement", CASE / "Measure-Forward-Recovery-r2.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
np, N = m.np, m.N

def as_vector(value, keys):
    return np.array([value[k] for k in keys],dtype=float)

def signed_angle(degrees):
    return (degrees+180)%360-180

def main():
    output=CASE/"NEXT-FORWARD-APPROACH.PRIVATE.json"
    assert not output.exists()
    directory=CASE/"bridge-r1"
    cfg=json.loads((CASE/"BRIDGE-INPUTS.PRIVATE.json").read_bytes())
    source={r["id"]:r for r in cfg["clips"]}
    body, root=[], {}
    for role in ("gun_player","gun_soldier"):
        path=directory/(role+".cycle.world.f32")
        body.append(np.fromfile(path,dtype="<f4").reshape(593,96,7).astype(float))
        data=json.loads((directory/(role+".LANDMARKS.PRIVATE.json")).read_bytes())
        root[role]=[(as_vector(data[i]["rootP"],"XYZ"),as_vector(data[i]["rootQ"],"XYZW")) for i in (0,-1)]
    bodies=dict(zip(("gun_player","gun_soldier"),body))
    q=np.array([0.,1.,0.,0.])
    shift=np.array([-.12239178456366062,0,1.760846734046936])
    weights_path=N/"imb-cqc-soldier-counter-20261118/counter-ground/SOLE-WEIGHTS.PRIVATE.json"
    weights=json.loads(weights_path.read_bytes())
    edges=[]
    for cut in ("round1_to_round2","round2_to_round3"):
        for physical,first_role,other in (("A","gun_player","gun_soldier"),("B","gun_soldier","gun_player")):
            if cut=="round1_to_round2":
                role,next_role=first_role,other
                end=bodies[role][-1]
                entry=m.moved(bodies[next_role][0],q,shift)
                after=m.moved(bodies[next_role][1],q,shift)
                end_root_p,end_root_q=root[role][-1]
                next_root_p=m.screen.rotate(q,root[next_role][0][0])+shift
                next_root_q=m.qmul(q,root[next_role][0][1])
            else:
                role,next_role=other,first_role
                end=m.moved(bodies[role][-1],q,shift)
                entry=bodies[next_role][0]
                after=bodies[next_role][1]
                end_root_p=m.screen.rotate(q,root[role][-1][0])+shift
                end_root_q=m.qmul(q,root[role][-1][1])
                next_root_p,next_root_q=root[next_role][0]
            final_shoe=m.screen.soles(end[None],weights)[0]
            entry_shoe=m.screen.soles(entry[None],weights)[0]
            after_shoe=m.screen.soles(after[None],weights)[0]
            goal_delta=next_root_p-end_root_p
            edges.append({
                "cut":cut,"physicalActor":physical,"previousRole":role,"nextRole":next_role,
                "ownedStart":{"body":m.record(directory/(role+".recovery_b.gani.body")),"bodyFrame":230,
                    "cycleFrame":592,"rootXYZ":end_root_p.tolist(),"rootQuaternionXYZW":end_root_q.tolist(),
                    "pelvisXYZ":end[0,:3].tolist(),"handDense8_12":end[[8,12]].tolist(),"ankleDense15_19":end[[15,19]].tolist()},
                "ownedTarget":{"body":source[next_role],"bodyFrame":0,"rootXYZ":next_root_p.tolist(),
                    "rootQuaternionXYZW":next_root_q.tolist(),"pelvisXYZ":entry[0,:3].tolist(),
                    "handDense8_12":entry[[8,12]].tolist(),"ankleDense15_19":entry[[15,19]].tolist()},
                "rootDeltaXYZ":goal_delta.tolist(),"rootHorizontalDistanceMetres":float(np.linalg.norm(goal_delta[[0,2]])),
                "rootTurnDegrees":signed_angle(float(m.yaw(next_root_q)-m.yaw(end_root_q))),
                "pelvisHeightChangeMm":float((entry[0,1]-end[0,1])*1000),
                "leftRightAnkleDisplacementMm":(np.linalg.norm(entry[[15,19],:3]-end[[15,19],:3],axis=1)*1000).tolist(),
                "leftRightHandDisplacementMm":(np.linalg.norm(entry[[8,12],:3]-end[[8,12],:3],axis=1)*1000).tolist(),
                "startMinSoleMm":(final_shoe[:,:,1].min(axis=1)*1000).tolist(),
                "targetMinSoleMm":(entry_shoe[:,:,1].min(axis=1)*1000).tolist(),
                "nextOpening0to1":{"wholeMaterialHorizontalMaximumMm":(np.linalg.norm(after_shoe[:,:,[0,2]]-entry_shoe[:,:,[0,2]],axis=-1).max(axis=1)*1000).tolist(),
                    "leastMovingMaterialHorizontalMm":(np.linalg.norm(after_shoe[:,:,[0,2]]-entry_shoe[:,:,[0,2]],axis=-1).min(axis=1)*1000).tolist(),
                    "frame1MinSoleMm":(after_shoe[:,:,1].min(axis=1)*1000).tolist()},
                "directJoin":m.difference(end,entry),
                "oneFixedBasisAcrossCut":True,
                "placementDescription":"Layout0 is original saved source pair. Layout1 is one constant Y half-turn plus saved translation, applied to both actors for the entire second performance.",
                "navPositionAndActualWorldFloorUnknown":True})
    steps=N/"imb-cqc-soldier-counter-20261118/role-steps"
    proposal={"schema":"forward-gun-approach-proposal-v1","status":"MEASURED_ENDPOINTS_ONLY_NOT_AUTHORED_OR_QUALIFIED",
        "edges":edges,"templates":[m.record(steps/x) for x in ("Author-Counter-Role-Steps.py","STEP-CONTROLS.PRIVATE.json","CounterRoleSteps.cs")],
        "scope":{"sourceActionRemainsComplete":"All original135 intervals and contacts retained.",
            "transition":"New clearly authored forward4-or6-step control trajectory, using existing owned step generator and actual96-bone rig.",
            "hands":"Carry actual hand goals and guard rotations from the owned R1 final pose into exact opposite-role entry; a route walk alone cannot close these shape gaps.",
            "feet":"One support goal stays stationary while the other follows the existing positive-lift step envelope. Select4vs6 using actual reach/width/control drift, not a guessed animation alias.",
            "wholePersonVerticalTranslation":False,
            "rootY":"0 at both ends; pelvis height difference must come from actual local posture/leg solve."},
        "proposedFiniteBudget":{"transitionIntervals":96,"secondsAtPreview30FPS":3.2,"deadlineSecondsUnchanged":12,
            "roundIntervals":688,"twoAlternatingRoundIntervals":1376,"newWorkerLimitSeconds":180,"newRendering":False,
            "oneCPU":True,"outputCapBytes":67108864,"newArchiveReads":0,
            "bothRoleDirectionsAndFrame1":True,"workerNotStarted":True},
        "acceptance":["Exact96-bone entry/exit and positive per-key timing",
            "Quarter-frame dressed shoes, actual planted material drift, leg reach and bend, no new inter-actor intersections",
            "Preserve source action bytes and timing; no reversed pose clock",
            "Track pose and velocity through the first source frame after re-entry under the same pair basis",
            "Do not call gameplay-ready while source shoe fitting/prop ownership/native placement remain open"],
        "knownBlockers":["Raw source opening shoes already differ from fitted watch neutral: Player2 about−7.45/−6.57mm, Soldier2+21.53/−15.34mm at source y0. This is not unknown native floor height.",
            "A source-entry foot correction, if attempted, must propagate continuously into the complete source action; a target-only fitted pose would create a new jump.",
            "R1 bridge is pose-continuous but has adjacent-secant wrist velocity changes up to118mm/s; no claim of velocity-continuous joins.",
            "Motion point/filename do not establish weapon ownership or original paired controller timing."],
        "nativeGame":False}
    with output.open("x",encoding="utf-8") as stream:
        json.dump(proposal,stream,indent=2)
    print(json.dumps({"proposal":m.record(output),"edges":[{k:e[k] for k in ("cut","physicalActor","rootDeltaXYZ","rootHorizontalDistanceMetres","rootTurnDegrees","pelvisHeightChangeMm","targetMinSoleMm","nextOpening0to1")} for e in edges]},indent=2))
if __name__=="__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        raise SystemExit(1)
