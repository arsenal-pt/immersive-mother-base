"""Bind the root-sealed marked recovery pair to a distinct lightweight approach fixture."""
from pathlib import Path
import copy
import hashlib
import json
import math
import os
import struct
import subprocess
import sys

CASE=Path(__file__).resolve().parent
N=CASE.parent.parent
OLD=CASE.parent/"approach-r2-20261124"
sys.path.insert(0,"G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/python-libs")
sys.path.insert(0,str(OLD))
import numpy as np
from read_endpoint_controls import endpoint
import runpy
lib=runpy.run_path(str(N/"imb-cqc-return-20261118/Author-Station-Return.py"))

def info(path):
    data=path.read_bytes()
    return {"path":str(path),"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}

def save(path,value):
    with path.open("x",encoding="utf-8") as stream:
        json.dump(value,stream,indent=2)

def main():
    manifest=N/"imb-forward-handoff-live-20261124/tangent-bridge/recovery-pair/PAIR-MANIFEST.PRIVATE.json"
    assert info(manifest)["sha256"]=="de799cfc28ec54d8ecc8f03fe187b8752476a1510bbdd9c75948fbfaad4170f2"
    pair=json.loads(manifest.read_bytes())
    fit_path=manifest.parent.parent/"INTERMEDIATE-MARK-FIT.json"
    assert info(fit_path)["sha256"]=="287648df0cfe954e7214325ec90f8b93a289a158271c9806798604f1a891e484"
    fit=json.loads(fit_path.read_bytes())
    review=Path(pair["acceptance"]["landingReview"])
    assert info(review)["sha256"]==pair["acceptance"]["landingReviewSha256"]
    original_path=OLD/"ACTUAL-ENDPOINT-INPUTS.PRIVATE.json"
    assert info(original_path)["sha256"]=="e69a51ade7daf33391334ec3596adbc3fe33febba11cd978d20d1dd4d4c8f322"
    packet=json.loads(original_path.read_bytes())
    kinds=[x=="quaternion" for x in packet["kinds"]]
    payloads=[]
    for role,phases in pair["roles"].items():
        for phase in phases:
            path=Path(phase["existingPrivateBody"]) if "existingPrivateBody" in phase else manifest.parent/phase["file"]
            item=info(path)
            assert item["sha256"]==phase["sha256"]
            if "bytes" in phase:assert item["bytes"]==phase["bytes"]
            payloads.append({"role":role,"phase":phase["phase"],**item})
    checks=[]
    for role in ("gun_player","gun_soldier"):
        item=next(x for x in payloads if x["role"]==role and x["phase"]=="recovery_b")
        path=Path(item["path"])
        data=path.read_bytes()
        n=struct.unpack_from("<I",data)[0]
        assert n==230
        controls=endpoint(data,kinds,n,uniform=True)
        previous=[np.array(x) for x in packet["roles"][role]["recoveryLastControls"]]
        if role=="gun_player":
            assert path.read_bytes()==Path(packet["roles"][role]["recoveryEnd"]["path"]).read_bytes()
            vector_error=max(np.linalg.norm(a-b) for a,b in zip(controls,previous))
            assert vector_error==0
            check={"role":role,"standingEndBodyAndAll56DecodedControlsExact":True}
        else:
            theta=math.radians(fit["yawDegrees"])
            turn=np.array([0.,math.sin(theta/2),0.,math.cos(theta/2)])
            shift=np.array([fit["deltaWorldXZ"][0],0.,fit["deltaWorldXZ"][1]])
            expected=[a.copy() for a in previous]
            expected[0]=lib["unit"](lib["mul"](turn,expected[0]))
            for slot in (1,9,13,16,19):
                expected[slot]=lib["rotate"](turn,expected[slot])+shift
            errors=[]
            for slot,(actual,wanted) in enumerate(zip(controls,expected)):
                error=np.linalg.norm(lib["rotate"](actual,np.array([1.,0.,0.]))-lib["rotate"](wanted,np.array([1.,0.,0.]))) if kinds[slot] else np.linalg.norm(actual-wanted)
                errors.append(float(error))
            root_position_error=float(np.linalg.norm(controls[1]-expected[1]))
            root_angle=2*math.degrees(math.acos(min(1.,abs(float(np.dot(lib["unit"](controls[0]),lib["unit"](expected[0])))))))
            assert root_position_error<1e-6 and root_angle<.06
            check={"role":role,"actualPackedMarkedBody":True,"controlTransformResiduals":errors,
                "rootPositionResidualMetres":root_position_error,"rootAngleResidualDegrees":root_angle,
                "newRootXYZ":controls[1].tolist(),"newRootQuaternionXYZW":controls[0].tolist(),
                "full96BoneFK":"Root sealed pair's proof reused; no independent FK rerun here"}
        packet["roles"][role]["recoveryEnd"]={k:item[k] for k in ("path","bytes","sha256")}
        packet["roles"][role]["recoveryLastControls"]=[x.tolist() for x in controls]
        checks.append(check)
    packet["variant"]="root-selected marked landed.b; original standing end exact"
    packet["markedPairManifest"]=info(manifest)
    packet["markFit"]=info(fit_path)
    packet["landingReview"]=info(review)
    packet["comparisonInput"]=info(original_path)
    packet["markedEndpointChecks"]=checks
    packet["originalRootChecksScope"]="Inherited rootChecks are historical R1 first/end controls. markedEndpointChecks govern this variant's changed endpoint."
    packet["sourceAction135Unchanged"]=True
    packet["noFKRun"]=True
    save(CASE/"ACTUAL-ENDPOINT-INPUTS.PRIVATE.json",packet)
    save(CASE/"MARKED-ENDPOINT-READBACK.PRIVATE.json",{
        "input":info(CASE/"ACTUAL-ENDPOINT-INPUTS.PRIVATE.json"),"checks":checks,
        "eightPairPayloadsVerified":payloads,"originalSource":info(original_path),"sourceBodiesChanged":False})
    source=OLD/"Author-Gun-Approach-r2.py"
    text=source.read_text(encoding="utf-8")
    text=text.replace('import numpy as np\nfrom read_endpoint_controls','import numpy as np\nsys.path.insert(0,str(Path(__file__).resolve().parent.parent/"approach-r2-20261124"))\nfrom read_endpoint_controls',1)
    text=text.replace('output=CASE/"APPROACH-CONTROLS-R2.PRIVATE.json"','output=CASE/"MARKED-APPROACH-CONTROLS-R3.PRIVATE.json"',1)
    with (CASE/"Author-Marked-Approach-r3.py").open("x",encoding="utf-8") as stream:
        stream.write(text)
    result=subprocess.run([sys.executable,"-B",str(CASE/"Author-Marked-Approach-r3.py")],
        cwd=CASE,capture_output=True,timeout=30)
    (CASE/"AUTHOR.stdout.txt").write_bytes(result.stdout)
    (CASE/"AUTHOR.stderr.txt").write_bytes(result.stderr)
    save(CASE/"AUTHOR-COMMAND.PRIVATE.json",{
        "exitCode":result.returncode,"source":info(CASE/"Author-Marked-Approach-r3.py"),
        "stdout":info(CASE/"AUTHOR.stdout.txt"),"stderr":info(CASE/"AUTHOR.stderr.txt"),
        "fullFKRun":False,"encoded":False})
    print(result.stdout.decode("utf-8","replace"),result.stderr.decode("utf-8","replace"),flush=True)
    if result.returncode:raise SystemExit(result.returncode)
    print(json.dumps({"markedInput":info(CASE/"ACTUAL-ENDPOINT-INPUTS.PRIVATE.json"),
        "fixture":info(CASE/"MARKED-ENDPOINT-READBACK.PRIVATE.json")},indent=2))

if __name__=="__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:main()
    except Exception:
        import traceback
        traceback.print_exc()
        raise SystemExit(1)
