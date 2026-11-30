"""Read the contact candidate on the original DDS3 meshes across the entire candidate."""
from pathlib import Path
import hashlib
import json
import os
import runpy
import subprocess
import sys


def check(pair,returns,work,out):
    import numpy as np
    skin=runpy.run_path(str(returns/"Render-Station-Return.py"))
    model=skin["loader"](pair)
    shoe=skin["boot_meshes"](model.load_skinned(skin["BODY"]))
    report=json.loads((work/"FORWARD-CONTACT-READBACK.PRIVATE.json").read_bytes())
    metrics={}
    for name,r in report["outputs"].items():
        raw=np.fromfile(work/(name+"-ground.world.f32"),dtype="<f4").reshape(r["authoredIntervals"]+1,96,7)
        minima=np.full((len(raw),2),np.inf)
        for i,pose in enumerate(raw):
            rot,pos=skin["transforms"](pose)
            for j,side in enumerate(("left","right")):
                minima[i,j]=model.skinned(shoe[side],rot,pos)[:,1].min()
        metrics[name]=dict(integerFloorMm=(1000*minima.min(axis=0)).tolist(),
                           endpointHeightsMm=(1000*minima[[0,-1]]).tolist())
        # The C# receipt includes the same integer samples among all its quarter samples.
        if np.any(minima.min(axis=0) < np.array(r["floorAfter"]) - .00001):
            raise ValueError("Independent weighted mesh and game-format solve disagree")
    saved=work.parent.parent/"COUNTER-BODY-AND-RISE.PRIVATE.json"
    prior=json.loads(saved.read_bytes())["weightedBootReview"]
    for name,old in (("counter","new-dd-counter"),("fall","stock-dd-counterpart")):
        expected=[prior[old][s]["minimumMm"] for s in ("left","right")]
        actual=1000*np.asarray(report["outputs"][name]["integerReferenceLow"])
        if np.max(np.abs(expected-actual))>.015:raise ValueError((old,expected,actual.tolist()))
    with (out/"INDEPENDENT-SOLE-READBACK.PRIVATE.json").open("x",encoding="utf8") as st:
        json.dump(dict(roles=metrics,weightedVerticesPerFoot=142,independentMeshSource=skin["PINS"][skin["BODY"]]),st,indent=2)
    print(metrics)


def main(blender,pair,returns,work,out):
    out.mkdir()
    env=dict(os.environ,OMP_NUM_THREADS="2",MKL_NUM_THREADS="2",OPENBLAS_NUM_THREADS="2",PYTHONDONTWRITEBYTECODE="1")
    with (out/"check.log").open("xb") as stream:
        result=subprocess.run([str(blender),"--background","--factory-startup","-t","2","--python-exit-code","2","--python",str(Path(__file__).resolve()),"--",*map(str,(pair,returns,work,out))],cwd=out,env=env,stdout=stream,stderr=subprocess.STDOUT,timeout=120)
    if result.returncode:raise RuntimeError((out/"check.log").read_text(errors="replace")[-1800:])
    print((out/"INDEPENDENT-SOLE-READBACK.PRIVATE.json").read_text()[:760])


if __name__=="__main__":
    if "--" in sys.argv:check(*(Path(x).resolve() for x in sys.argv[sys.argv.index("--")+1:]))
    else:main(*(Path(x).resolve() for x in sys.argv[1:]))
