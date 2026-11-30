"""Build forward footwork from the completed counter and get-up into exchanged starting roles."""
from pathlib import Path
import hashlib
import json
import runpy
import sys

import numpy as np


def checked(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"Unexpected motion input {path}")
    return json.loads(data)


def metrics(motion, library):
    poses = motion["frames"]
    sole_drift = []
    swing_distance = []
    swing_lift = []
    for step in motion["supportIntervals"]:
        foot = library["FEET"][step["support"]][0]
        swing = library["FEET"][step["swing"]][0]
        interval = poses[step["first"]:step["last"] + 1]
        support = np.array([p["controls"][foot] for p in interval])
        moving = np.array([p["controls"][swing] for p in interval])
        sole_drift.append(float(np.linalg.norm(support - support[0], axis=1).max()))
        swing_distance.append(float(np.linalg.norm((moving[-1] - moving[0])[[0,2]])))
        swing_lift.append(float(moving[:,1].max() - min(moving[0,1], moving[-1,1])))
    control = [library["arrays"](row) for row in poses]
    widths = [float(library["rotate"](library["conj"](r[0]), r[16]-r[19])[0]) for r in control]
    root = np.asarray([r[1] for r in control])
    return dict(maxSupportControlDriftM=max(sole_drift), horizontalSwingM=swing_distance,
                verticalSwingM=swing_lift, minSignedFootWidthM=min(widths),
                netRootOffsetM=float(np.linalg.norm(root[-1]-root[0])),
                largestRootStepM=float(np.linalg.norm(np.diff(root,axis=0),axis=1).max()))


def main(work, returns, pair, out):
    author = returns/"Author-Station-Return.py"
    if hashlib.sha256(author.read_bytes()).hexdigest() != "99a605d32e7fe7dd6ba6fa47cef2428609fa7c9463b66ecbc518ed737c44aab0":
        raise ValueError("Unexpected step author")
    lib = runpy.run_path(str(author))
    src = checked(work/"forward-rise/STOCK-RECOVERY-CONTROLS.PRIVATE.json",
                  "fb9e6bf2591f698330cf503f9d77780b17d97d6a62ac4abc24e5a76c836dd85b")["poses"]
    rig = checked(pair/"DDS3-RIG-JOIN.PRIVATE.json","d4f92e666997e888fa4605fa786c456adc8c884e8b89d9189ec5048725b369b6")["fmdlBoneHierarchy"]
    boots = checked(returns/"BOOT-BIND.PRIVATE.json","d1d37dca912f6befb1cf9b73207111096ebc6b1d06027bd6bb773c60cf1b367a")["feet"]
    holds = checked(returns/"kick-forward-route/candidate-r4/FORWARD-LEG-TRANSITIONS.PRIVATE.json",
                    "d2f1476d238266fb99a921a9199a195bf10bb44ae4b0e316c2c4eb663bf620e8")["readyHolds"]
    end = json.loads((out/"RISE-END.PRIVATE.json").read_bytes())
    if end["sha256"] != "b23788ebd0962824f37498272545d406b35301a7a2de6fd91637aa782f8a3341" or end["frame"] != 229:
        raise ValueError("Stock get-up final pose")
    center = np.array(src["player"][0][1])+np.array(src["soldier"][0][1])
    center[1] = 0
    cases = (("counter",src["player"][-1],src["soldier"][0],holds["fall"]),
             ("risen",end["controls"],src["player"][0],holds["kick"]))
    result = {}
    for role, start, other_open, guard in cases:
        target = {"controls":other_open}
        trials = []
        choices = []
        for count in (4,6):
            for first in ("left","right"):
                motion = lib["make_role"]({"controls":start},target,center,rig,count,first,boots,guard)
                stat = metrics(motion,lib)
                if stat["maxSupportControlDriftM"] > .000001:
                    raise ValueError("A supporting effector slides")
                trials.append(dict(steps=count,firstFoot=first,**stat))
                choices.append((motion,stat))
        # The two soldiers can use different first feet. Prefer open hips and uncrossed feet,
        # then keep swing distance near the two shortest clean four- or six-step options.
        def rank(choice):
            motion,stat=choice
            width_penalty=max(0.,.15-stat["minSignedFootWidthM"])
            long_step=max(0.,max(stat["horizontalSwingM"])-.38)
            return (width_penalty+long_step, motion["steps"], -stat["minSignedFootWidthM"])
        motion,stat=min(choices,key=rank)
        if motion["frames"][0]["controls"]!=start:
            raise ValueError("Wrong entry to the stepping action")
        expected=lib["swapped"](target,center)
        for row,vec in zip(motion["frames"][-1]["controls"],expected):
            if not np.allclose(vec,row,atol=1e-9,rtol=0):raise ValueError("Wrong exit mark")
        result[role]=dict(**motion,metrics=stat,alternatives=trials)
    bodies=np.asarray([[row["controls"][1] for row in result[role]["frames"]] for role in ("counter","risen")])
    clear=np.linalg.norm((bodies[0]-bodies[1])[:,[0,2]],axis=1)
    payload=dict(frameCount=96,mirroredStationTranslation=center.tolist(),actors=result,
                 nearestHorizontalRootSpacingM=float(clear.min()),nativeGameplay=False)
    with (out/"STEP-CONTROLS.PRIVATE.json").open("x",encoding="utf8") as stream:
        json.dump(payload,stream,separators=(",",":"),allow_nan=False)
    for role,actor in result.items():
        print(role,actor["steps"],actor["firstSwing"],actor["metrics"])
    print("nearest horizontal pair spacing (m)",min(clear))


if __name__=="__main__":
    main(*(Path(arg).resolve() for arg in sys.argv[1:]))
