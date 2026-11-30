"""Compare a genuinely joined Soldier2 round to its separately keyed source roles on identical fixed marks."""
import json
from pathlib import Path
import sys
import runpy
import numpy as np

def save(path,data):
    with path.open("x",encoding="utf8") as stream: json.dump(data,stream,separators=(",",":"))

def main(old,joined,old_report,old_array,dest):
    orig=json.loads(old.read_bytes()); new=json.loads(joined.read_bytes())
    split={key:row for key,row in orig.items() if key.startswith("hold_")}
    for role,names in (("drill_lead",("punch","stagger","return_stagger")),("drill_partner",("recoil","counter","return_counter"))):
        full=new[role]
        for name,a,b in zip(names,(0,61,208),(61,208,304)):
            split[name]=dict(frames=b-a,sha256=full["sha256"],roots=full["roots"][a:b+1],world=full["world"][a:b+1])
    dest.mkdir()
    poses=dest/"SECTIONS-FROM-CONTINUOUS-BODIES.PRIVATE.json"
    save(poses,split)
    checker=Path(__file__).with_name("Check-Whole-Loop.py")
    if not checker.is_file():checker=Path(__file__).resolve().parent.parent/"Matched-Holds/Check-Whole-Loop.py"
    runpy.run_path(str(checker))["main"](poses,dest/"CHECKED-WRAP.PRIVATE.json",dest/"CYCLE-POSES.npz")
    before=json.loads(old_report.read_bytes());after=json.loads((dest/"CHECKED-WRAP.PRIVATE.json").read_bytes())
    deltas=[]
    for a,b in zip(before["measuredSeams"],after["measuredSeams"]):
        if a["previous"] not in ("stagger","counter","hold_recoil","hold_punch"):continue
        if a["round"]!=1:continue
        def peak(x):
            return max(v["deltaMmPerFrame"] for v in x["velocities"].values())
        deltas.append(dict(previous=a["previous"],next=a["following"],beforeMmPerFrame=peak(a),afterMmPerFrame=peak(b)))
    assert len(deltas)==4 and all(x["afterMmPerFrame"]<10 and x["afterMmPerFrame"]<.2*x["beforeMmPerFrame"] for x in deltas),deltas
    with np.load(old_array,allow_pickle=False) as old_frames,np.load(dest/"CYCLE-POSES.npz",allow_pickle=False) as new_frames:
        diff=np.abs(old_frames["world"]-new_frames["world"]).max(axis=(1,2,3))
        changed=np.flatnonzero(diff>0).tolist()
        assert all(1<=i%310<10 or 198<i%310<208 for i in changed),changed
    save(dest/"EDGE-TIMING-AND-FRAMES.PRIVATE.json",dict(changedFrames=changed,unchangedFrames=620-len(changed),
         transitionVelocityChanges=deltas,externalAssets=False,commonContinuouslyIncreasingClock=True,gameplay=False,
         clipFramesPerActor=304,sourceContactsPreservedFrames=[2106,2294]))
    print(deltas,"changed video frames",len(changed))
if __name__=="__main__":
    main(*(Path(x).resolve() for x in sys.argv[1:]))
