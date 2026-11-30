"""Preserve the fall and the hands-supported rise; give the upright partner's shifting boots real steps."""
import json
from pathlib import Path
import runpy
import sys

import numpy as np


# Only these measured upright ranges have planted-foot choreography.
# All transforms at and outside their endpoints must retain the previous packed bytes.
STAGES = {
    "ddwalk_fall": (0, 91, {
        "left": [(0,9,.113), (19,35,.079), (61,70,.068), (84,91,.044)],
        "right": [(9,19,.111), (35,51,.103), (52,61,.069), (74,84,.073)],
    }),
    "ddwalk_recover_b": (92, 230, {
        "left": [(96,114,.090),(151,165,.055)],
        "right": [(114,130,.077),(165,182,.065)],
    }),
}


def main(packed, standing_recipe, out):
    library = runpy.run_path(str(Path(__file__).with_name("Plan-Standing-Footwork.py")))
    measurements = json.loads((packed/"PACKED-SHOE-SAMPLES.PRIVATE.json").read_bytes())
    actions = {"ddwalk_counter": json.loads(standing_recipe.read_bytes())}
    for name,(first,last,swings) in STAGES.items():
        row = next(r for r in measurements["records"] if r["name"] == name)
        path = packed/(name+".soles.f32")
        if library["hashlib"].sha256(path.read_bytes()).hexdigest()!=row["sampleSha256"]:
            raise ValueError(f"Physical shoe source changed for {name}")
        samples=np.fromfile(path,dtype="<f4").reshape(row["samples"],2,142,3)[::4].astype(float)
        local={side:[(a-first,b-first,h) for a,b,h in steps] for side,steps in swings.items()}
        roles=library["build_roles"](samples[first:last+1],local)
        for side in ("left","right"):
            role=roles[side]
            role["targets"]=[None]*first + role["targets"] + [None]*(row["frames"]-last)
            for part in role["planted"] + role["swing"]:
                part["first"] += first
                part["last"] += first
        actions[name]=dict(sourceBody=row["sourceSha256"],originalSoles=row["sampleSha256"],frames=row["frames"],
                           first=first,last=last,sides=roles)
    with out.open("x",encoding="utf8") as f:
        json.dump(dict(actions=actions),f,separators=(",",":"),allow_nan=False)


if __name__ == "__main__":
    main(*(Path(s).resolve() for s in sys.argv[1:]))
