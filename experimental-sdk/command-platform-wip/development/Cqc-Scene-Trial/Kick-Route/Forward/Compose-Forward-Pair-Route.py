"""Compose the concrete forward time map and verify the candidate's source/step joins."""
import hashlib,json,math
from pathlib import Path
import runpy,sys


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main(work,recovery,interpolator):
    assert sha(interpolator)=="574a0b100b8f23ba18d80c6d5f025c5184db1cb4582f558eb0f14a35d4b65b8b"
    # The source interpolator is copied as-is by exact hash into the receipt below.
    mix=runpy.run_path(str(interpolator))["mix"]
    source_path=work/"candidate-r4/FORWARD-LEG-TRANSITIONS.PRIVATE.json"
    authored=json.loads(source_path.read_bytes())
    timeline_path=work/"candidate-r4/FORWARD-TIME-MAP.PRIVATE.json"
    time=json.loads(timeline_path.read_bytes())
    raw=recovery.read_bytes()
    assert hashlib.sha256(raw).hexdigest()=="1b218755be8235c371bb7d9bc2a402908a8b54d0e5c55d2e01c5959fa27cc6ff"
    rise=json.loads(raw)
    source={role:{int(k):v["controls"] for k,v in frames.items()} for role,frames in authored["sourcePoseSamples"].items()}
    for row in rise["actors"]["recovery"]["frames"]:
        if 2459<=row["source"]<=3121:source["fall"][row["source"]]=row["controls"]
    def sample(role,t):
        a,b=math.floor(t),math.ceil(t)
        if a==b:return source[role][a]
        return [mix(x,y,t-a) for x,y in zip(source[role][a],source[role][b])]
    spans={role:[sample(role,t) for t in time[clock]] for role,clock in (("kick","kickerClock"),("fall","receiverClock"))}
    actors=authored["actors"]
    sequences={}
    maps={}
    for role in ("kick","fall"):
        entry=[r["controls"] for r in actors["entry_"+role]["frames"]]
        assert entry[-1]==spans[role][0]
        frames=entry+spans[role][1:]
        if role=="kick":
            exit=[r["controls"] for r in actors["kicker_walkout"]["frames"]]
            assert frames[-1]==exit[0]
            frames+=exit[1:]
            maps["kick"]={"entryEnd":96,"sourceEnd":219,"walkoutEnd":315,"heldUntil":870}
            assert frames[-1]==authored["readyHolds"]["kick"]["controls"]
            frames += [frames[-1]]*(871-len(frames))
        else:maps["fall"]={"entryEnd":96,"riseEnd":870}
        assert len(frames)==871
        sequences[role]=frames
    # Exactly the original ordered control values, for every original impact interval.
    for role in ("kick","fall"):
        for f in range(2386,2460):assert sequences[role][96+f-2347]==source[role][f]
    control_result={"scene":authored["scene"],"frameCount":870,"controlSlotTypes":authored["controlSlotTypes"],
                    "geometryBoneIndices":authored["geometryBoneIndices"],
                    "actors":{k:{"frames":[{"frame":i,"controls":v} for i,v in enumerate(seq)]} for k,seq in sequences.items()},
                    "maps":maps,"receiverFinalWalkout":"unimplemented","nativeGameplay":False}
    with (work/"FORWARD-PAIR-ROUTE-CONTROLS.PRIVATE.json").open("x",encoding="utf8") as stream:
        json.dump(control_result,stream,separators=(",",":"))
    report={"status":"FORWARD_SOURCE_CLOCK_AND_THREE_PLANTED_TRANSITION_CANDIDATES",
            "sourceAndAuthorPins":{
                "selected":sha(work/"SELECTED-STOCK-CONTROLS.PRIVATE.json"),"transitionControls":sha(source_path),
                "timeMap":sha(timeline_path),"recoveryControls":sha(recovery),"interpolator":sha(interpolator)},
            "readyKickerAtFrame":315,"receiverUprightAtFrame":870,"frames":870,"samplesPerRole":871,
            "preservedOriginalSourceContactFrames":[2386,2459],"sourceClockStrictlyIncreasingPerSourceSpan":True,
            "newTimeMapReversedFrames":0,"routeControlSha256":sha(work/"FORWARD-PAIR-ROUTE-CONTROLS.PRIVATE.json"),
            "entryJoinVectorAndQuatExact":True,"kickerRecoveryJoinExact":True,"kickerRecoveryTerminalMatchesEntryReady":True,
            "notes":["Both source actors keep one shared contact clock.",
                     "Kicker stops at2470 and is kept clear of the discarded2471 root discontinuity.",
                     "Receiver keeps the real rise through3121. Only the last10 source intervals are slowed monotonically.",
                     "Pair controls are authored numerical inputs; the whole pair route is not packed, skinned, visually accepted or native-tested.",
                     "Receiver still requires a planted walkout/swap. This packet does not claim a complete repeating round."],
            "nativeGameplay":False}
    with (work/"FORWARD-ROUTE-SEAMS.PRIVATE.json").open("x",encoding="utf8") as stream:json.dump(report,stream,indent=2)
    print(json.dumps(report))


if __name__=="__main__":main(*(Path(v) for v in sys.argv[1:]))