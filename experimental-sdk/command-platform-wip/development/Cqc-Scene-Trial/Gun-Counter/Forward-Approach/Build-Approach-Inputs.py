"""Export real endpoint controls and measured source tangents, without running FK."""
from pathlib import Path
import hashlib
import json
import os
import sys
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS"):
    os.environ[key]="1"
sys.path.insert(0,"G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/python-libs")
import numpy as np
from read_endpoint_controls import endpoint
CASE=Path(__file__).resolve().parent
R1=CASE.parent/"resume-20261124"
N=CASE.parent.parent
sys.path.insert(0,str(N/"imb-cqc-return-20261118"))
import runpy
lib=runpy.run_path(str(N/"imb-cqc-return-20261118/Author-Station-Return.py"))

def info(path):
    data=path.read_bytes()
    return {"path":str(path),"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}

def vector(value,keys):
    return np.array([value[k] for k in keys],dtype=float)

def angle(a,b):
    a,b=lib["unit"](a),lib["unit"](b)
    return float(np.degrees(2*np.arccos(np.clip(abs(np.dot(a,b)),0,1))))

def main():
    output=CASE/"ACTUAL-ENDPOINT-INPUTS.PRIVATE.json"
    assert not output.exists()
    closed=json.loads((R1/"CLOSED-FORWARD-RECOVERY.PRIVATE.json").read_bytes())
    config=json.loads((R1/"BRIDGE-INPUTS.PRIVATE.json").read_bytes())
    original={row["id"]:row for row in config["clips"]}
    sample=(R1/"bridge-r1/gun_player.authored_bridge.gani.body").read_bytes()
    kinds=[sample[28+4*slot]==12 for slot in range(56)]
    assert all(sample[28+4*slot] in (12,32) for slot in range(56))
    records={}
    checks=[]
    for role in ("gun_player","gun_soldier"):
        source=Path(original[role]["path"])
        assert info(source)["sha256"]==original[role]["sha256"]
        final=R1/"bridge-r1"/(role+".recovery_b.gani.body")
        reference=next(row for row in closed["newPrivateBodies"] if Path(row["path"])==final)
        assert info(final)==reference
        first=endpoint(source.read_bytes(),kinds)
        last=endpoint(final.read_bytes(),kinds,230,uniform=True)
        rows=json.loads((R1/"bridge-r1"/(role+".LANDMARKS.PRIVATE.json")).read_bytes())
        for name,control,row in (("first",first,rows[0]),("last",last,rows[-1])):
            root_error=float(np.linalg.norm(control[1]-vector(row["rootP"],"XYZ")))
            rotation_error=angle(control[0],vector(row["rootQ"],"XYZW"))
            assert root_error<1e-7 and rotation_error<.0002,(role,name,root_error,rotation_error)
            checks.append({"role":role,"endpoint":name,"rootErrorMetres":root_error,"rootAngleDegrees":rotation_error})
        source_rows=rows[:5]
        def bone(row,dense):
            return next(x for x in row["bones"] if x["dense"]==dense)
        goals={}
        for slot,dense in ((9,8),(13,12),(16,15),(19,19)):
            p0=vector(bone(source_rows[0],dense)["p"],"XYZ")
            p1=vector(bone(source_rows[1],dense)["p"],"XYZ")
            error=float(np.linalg.norm(first[slot]-p0))
            # The control itself is authoritative. The posed tangent remains qualified separately.
            goals[str(slot)]={"denseBone":dense,"actualControlPosition":first[slot].tolist(),
                "solvedBone0":p0.tolist(),"controlVsSolvedPositionMetres":error,
                "incomingSolvedVelocityMetresPerSourceFrame":((p1-p0)/.25).tolist(),
                "velocityScope":"Actual quarter-frame FK secant; not yet an independent native-channel derivative"}
        rotations={}
        for slot,dense in ((18,15),(21,19)):
            q0=vector(bone(source_rows[0],dense)["q"],"XYZW")
            q1=vector(bone(source_rows[1],dense)["q"],"XYZW")
            actual=lib["unit"](lib["mul"](first[0],first[slot]))
            rotations[str(slot)]={"denseBone":dense,"firstWorldQuaternion":actual.tolist(),
                "solvedQuarterQuaternion":q1.tolist(),"nativeControlVsSolvedAngleDegrees":angle(actual,q0),
                "derivativeFrameStep":.25}
        records[role]={"source":info(source),"recoveryEnd":info(final),
            "sourceFirstControls":[x.tolist() for x in first],"recoveryLastControls":[x.tolist() for x in last],
            "sourceGoalTangents":goals,"sourceFootRotations":rotations}
    negatives={}
    for name,data,width in (("truncated",sample[:40],56),("wrong_slot_count",sample,55)):
        try:
            endpoint(data,kinds[:width])
        except ValueError:
            negatives[name]=True
        else:
            raise AssertionError(name)
    result={"schema":"real-gun-approach-endpoints-v1","status":"ENDPOINT_KEYS_AND_MEASURED_POSE_TANGENTS_EXPORTED",
        "roles":records,"rootChecks":checks,"negativeControls":negatives,
        "kinds":["quaternion" if x else "vector" for x in kinds],
        "reader":info(CASE/"read_endpoint_controls.py"),
        "primaryMath":"Retained AnimBitReader.cs42–65 and FoxVectormath.cs188–208; exact12-bit family only.",
        "noFKRun":True,"noNewBodiesOrRuntime":True,
        "limits":["Native goal velocities/orientation tangents still need packed evaluator/FK qualification.",
            "The source's low-sole offset is preserved, not a native deck measurement."]}
    with output.open("x",encoding="utf-8") as stream:
        json.dump(result,stream,indent=2)
    print(json.dumps({"output":info(output),"rootChecks":checks,"goalOffsets":{r:{s:x["controlVsSolvedPositionMetres"] for s,x in d["sourceGoalTangents"].items()} for r,d in records.items()}},indent=2))
if __name__=="__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        raise SystemExit(1)
