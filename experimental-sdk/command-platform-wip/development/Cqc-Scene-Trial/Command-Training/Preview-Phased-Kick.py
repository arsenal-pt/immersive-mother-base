"""Render changed decoded frames with the original fixed camera and reuse only exactly equal frames."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys

import numpy as np


def sha(path):
    with path.open("rb") as stream:return hashlib.file_digest(stream,"sha256").hexdigest()


def main(blender, pair, skin, renderer, old, phase, out):
    assert sha(renderer)=="a2a940ed9a5d18fa629c30e4aa2db9b18dc9fc83720795236c01dd0b2100284d"
    assert sha(old/"preview/FRAMING.PRIVATE.json")=="7153e27fa415f57adc2135c9e28c1da217564856cb92497d2af121cd98510fec"
    receipt=phase/"ACTION-PHASES-CLOSED.PRIVATE.json"
    assert sha(receipt)=="21c0afee8f774e4530dde061c7fb259358cdeabcb81cef7b5e902dd1571cdd49"
    src=json.loads(receipt.read_bytes())
    record=next(r for r in src["files"] if Path(r["path"]).name=="TWO-ROUND-WORLD.npz")
    exact=Path(record["path"])
    assert sha(exact)==record["sha256"]
    with np.load(old/"DISPLAY-POSES.npz",allow_pickle=False) as f:
        before=f["world"];labels=f["phase"];marks=f["marks"]
    with np.load(exact,allow_pickle=False) as f:new=f["world"]
    assert before.shape==new.shape==(1933,2,96,7) and before.dtype==new.dtype
    same=np.all(before==new,axis=(1,2,3));out.mkdir()
    with (out/"poses.npz").open("xb") as f:np.savez_compressed(f,world=new,phase=labels,marks=marks)
    subset=out/"changed-frames.json"
    subset.write_text(json.dumps(np.flatnonzero(~same).tolist()),encoding="utf8")
    source=renderer.read_text()
    key="    for frame in range(len(world)):\n        for actor,parts in enumerate(actors):\n            for obj,vertices"
    assert source.count(key)==1
    loop="""    original_framing=json.loads((Path(os.environ["PREVIOUS_KICK_PREVIEW"])/"FRAMING.PRIVATE.json").read_bytes())
    assert original_framing["cameraLocation"]==location and abs(original_framing["orthographicWidthMeters"]-width)<1e-7
    assert original_framing["stockMeshHashes"]==receipt["stockMeshHashes"]
    for frame in json.loads((out/"changed-frames.json").read_bytes()):
        for actor,parts in enumerate(actors):
            for obj,vertices"""
    worker=out/"render-changed.py";worker.write_text(source.replace(key,loop),encoding="utf8")
    env=dict(os.environ,PREVIOUS_KICK_PREVIEW=str(old/"preview"),OMP_NUM_THREADS="2",OPENBLAS_NUM_THREADS="2",
             MKL_NUM_THREADS="2",PYTHONDONTWRITEBYTECODE="1")
    cmd=[str(blender),"--background","--factory-startup","-t","2","--python-exit-code","2","--python",str(worker),
         "--",str(pair),str(skin),str(out/"poses.npz"),str(out),"kick"]
    with (out/"render.log").open("xb") as log:
        r=subprocess.run(cmd,cwd=pair,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=1200)
    if r.returncode:raise RuntimeError((out/"render.log").read_text(errors="replace")[-1700:])
    for i in np.flatnonzero(same):
        name=f"{i:04d}.png"
        os.link(old/"preview/frames"/name,out/"frames"/name)
    assert len(list((out/"frames").glob("*.png")))==1933
    runpy.run_path(str(renderer))["encode"](out,"kick")
    meta=dict(original=sha(old/"DISPLAY-POSES.npz"),phasedData=sha(exact),fixedCamera=sha(out/"FRAMING.PRIVATE.json"),
              reusedExactlyEqualPoseFrames=int(sum(same)),rendered=int(sum(~same)),firstFrame=0,lastFrame=1932,ordinaryGame=False)
    (out/"PHASED-PREVIEW.PRIVATE.json").write_text(json.dumps(meta,indent=2),encoding="utf8")
    print(meta)


if __name__=="__main__":
    main(*(Path(v).resolve() for v in sys.argv[1:]))
