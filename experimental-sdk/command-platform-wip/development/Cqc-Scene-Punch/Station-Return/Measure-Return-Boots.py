"""Read an independent solve and the exact character boot geometry at each landing, with no game process."""
from pathlib import Path
import hashlib
import importlib.util
import json
import sys
import numpy as np

def main(pair,controls,poses_file,dest):
    spec=importlib.util.spec_from_file_location("draw",Path(__file__).with_name("Render-Station-Return.py"))
    draw=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(draw)
    m=draw.loader(pair)
    ctl=json.loads(controls.read_bytes())
    poses=json.loads(poses_file.read_bytes())
    feet=draw.boot_meshes(m.load_skinned(draw.BODY))
    results={name:draw.support_check(m,np.asarray(poses[name],dtype=np.float32),feet,ctl["actors"][name]["supportIntervals"]) for name in draw.ROLE}
    result=dict(controlsSha256=hashlib.sha256(controls.read_bytes()).hexdigest(),posesSha256=hashlib.sha256(poses_file.read_bytes()).hexdigest(),
                bodySha256=draw.PINS[draw.BODY],roles=results)
    with dest.open("x",encoding="utf8") as f:json.dump(result,f,indent=2)
    for name,r in results.items():
        print(name,[(i["first"],i["support"],round(i["heightAtLanding"],4)) for i in r["intervals"]],r["sourceFloorAtFirstLast"])
if __name__=="__main__":
    main(*(Path(p).resolve() for p in sys.argv[sys.argv.index("--")+1:]))
