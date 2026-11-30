"""Build forward entry and kicker walkout candidates from pinned Soldier2 source controls."""
import hashlib
import json
import math
from pathlib import Path
import runpy
import sys
import numpy as np


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def main(work, station, stance, rig_path, boots_path):
    assert sha(station) == "99a605d32e7fe7dd6ba6fa47cef2428609fa7c9463b66ecbc518ed737c44aab0"
    assert sha(stance) == "0aa9380bb8826bfe08af5812447546e9cd60806c7e54cd69ee4064629d791c68"
    assert sha(rig_path) == "d4f92e666997e888fa4605fa786c456adc8c884e8b89d9189ec5048725b369b6"
    lib = runpy.run_path(str(station))
    sample = read(work / "SELECTED-STOCK-CONTROLS.PRIVATE.json")
    sources = {role: {r["source"]: r for r in rows} for role, rows in sample["projectedSamples"].items()}
    neutral = read(stance)["actors"]
    boots = read(boots_path)["feet"]
    bones = read(rig_path)["fmdlBoneHierarchy"]
    mul, rotate, conj, unit = (lib[k] for k in ("mul", "rotate", "conj", "unit"))
    vec_slots = lib["WORLD_VECTORS"]
    ready = {}
    for role, ref in (("kick", "check"), ("fall", "feed")):
        original = [np.array(v) for v in neutral[ref]["frames"][0]["controls"]]
        target = [np.array(v) for v in sources[role][2347]["controls"]]
        origin = target[1].copy()
        origin[1] = 0
        delta = mul(target[0], conj(original[0]))
        controls = [v.copy() for v in original]
        controls[0] = target[0]
        for slot in vec_slots:
            controls[slot] = origin + rotate(delta, original[slot] - original[1])
        # Both neutral boot soles land on the calibrated deck, with the source heading retained.
        for side, (eff, rot, toe, *_) in lib["FEET"].items():
            controls[eff][1] = boots[side]["standingAnkleAboveSole"]
            world_foot = mul(controls[0], controls[rot])
            direction = np.array(boots[side]["footprintReferenceDirection"])
            forward = rotate(world_foot, direction)
            yaw = math.atan2(forward[0], forward[2]) - math.atan2(direction[0], direction[2])
            planted = np.array([0, math.sin(yaw/2), 0, math.cos(yaw/2)])
            controls[rot] = unit(mul(conj(controls[0]), planted))
            controls[toe] = np.array([0, 0, 0, 1])
        if role=="fall":
            # Feed stance has a high pelvis after both feet land on the level deck.
            # Lower that authored ready pose by 25 mm; source endpoints stay unchanged.
            shift=rotate(controls[0],np.array([0.,-.025,0.]))
            controls[3][1]-=.025
            for hand in (9,13):controls[hand]+=shift
        ready[role] = {"controls": [v.tolist() for v in controls]}

    def connect(start, end, steps, side, neutral_role):
        # make_role applies a 180-degree endpoint swap. Invert it here for an explicitly specified physical endpoint.
        inverse = lib["swapped"](end, np.zeros(3))
        inverse = {"controls": [v.tolist() for v in inverse]}
        result = lib["make_role"](start, inverse, np.zeros(3), bones, steps, side, boots, ready[neutral_role])
        assert np.max(np.abs(np.concatenate(result["frames"][0]["controls"]) - np.concatenate(start["controls"]))) == 0
        for a, b in zip(result["frames"][-1]["controls"], end["controls"]):
            if len(a)==4:
                assert abs(float(np.dot(unit(np.array(a)),unit(np.array(b)))))>1-1e-12
            else:
                assert np.max(np.abs(np.array(a)-b))<1e-12
        # Preserve the exact source sign representation at the join; q and -q are one orientation.
        result["frames"][-1]["controls"]=end["controls"]
        return result

    actors = {
        "entry_kick": connect(ready["kick"], sources["kick"][2347], 2, "left", "kick"),
        "entry_fall": connect(ready["fall"], sources["fall"][2347], 2, "left", "fall"),
        "kicker_walkout": connect(sources["kick"][2470], ready["kick"], 6, "right", "kick"),
    }
    result = {"scene": "p51_010040_000_final", "controlSlotTypes": sample["controlSlotTypes"],
              "geometryBoneIndices": sample["geometryBoneIndices"], "frameCount": 96, "actors": actors,
              "readyHolds": ready, "sourcePoseSamples": sources, "authoringSourceSha256": sha(station),
              "sourceProjectionSha256": sha(work / "SELECTED-STOCK-CONTROLS.PRIVATE.json"),
              "groundY": 0, "nativeGameplay": False}
    with (work / "FORWARD-LEG-TRANSITIONS.PRIVATE.json").open("x", encoding="utf8") as stream:
        json.dump(result, stream, separators=(",", ":"))
    # Concrete shared contact clock. The two actors separate only after source 2470.
    def ease(t):
        return t*t*t*(6-8*t+3*t*t)
    def clock(f, end):
        if f<10:return 2347+10*ease(f/10)
        if f>end-10:return 2347+end-10*ease((end-f)/10)
        return 2347+f
    clocks = {role:[clock(f,end) for f in range(end+1)] for role,end in (("kick",123),("fall",774))}
    assert all(a<b for values in clocks.values() for a,b in zip(values,values[1:]))
    assert clocks["kick"][39:113] == list(range(2386,2460))
    assert clocks["fall"][39:765] == list(range(2386,3112))
    assert clocks["kick"][:114] == clocks["fall"][:114]
    timing = {
        "sourceFramesPerSecond": None, "authoredIntervalsPerSecond": 30, "sharedSceneStart":2347,
        "entryFrames":96, "contactUnchangedSourceFrames":[2386,2459],
        "independentKickerCut":2470, "excludedKickerDiscontinuity":2471,
        "kickerClock":clocks["kick"], "receiverClock":clocks["fall"],
        "perActorTimeline":{
            "kick":[{"kind":"authored_entry","start":0,"end":96},
                    {"kind":"source","start":96,"end":219,"source":[2347,2470]},
                    {"kind":"authored_walkout","start":219,"end":315},
                    {"kind":"stationary_ready_hold","start":315,"end":870}],
            "fall":[{"kind":"authored_entry","start":0,"end":96},
                    {"kind":"source","start":96,"end":870,"source":[2347,3121]}]},
        "totalFrameIntervals":870, "secondsAt30":29,
        "receiverFinish":"Original rise terminal. Walkout/role swap from this exact pose still needs authoring.",
        "sourceEaseWindows":{"bothFirst":[2347,2357],"kickLast":[2460,2470],"fallLast":[3111,3121]},
        "nativeGameplay":False,
    }
    with (work / "FORWARD-TIME-MAP.PRIVATE.json").open("x",encoding="utf8") as stream:
        json.dump(timing,stream,indent=2)
    print("three transitions,97 samples each,870-interval time map with exact untouched contact clock")


if __name__=="__main__":
    main(*(Path(v) for v in sys.argv[1:]))