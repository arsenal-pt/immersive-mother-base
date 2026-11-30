"""Verify station-clock, placement and reviewer evidence before the private Command 1 package is staged."""
from pathlib import Path
import hashlib
import json
import sys

ORDER = ["arm_check_cycle","punch_counter","kick_cycle","grounded_counter"]
CONTROLLER = "43e50a66034b5646aaa7a2fe2f27d937ca0d5a6af829428e50f572ac8626019e"
TARGET = "mod/nlab/NativeCqcTraining.lua"

def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def read(p):
    return json.loads(p.read_bytes())

def make(suite, clock, before, author_tests):
    root = Path(__file__).resolve().parent
    checks = read(suite)
    measured = read(clock)
    owner = read(clock.parent/"CLOSED-PAIR-INDEPENDENCE.PRIVATE.json")
    ack = read(clock.parent/"WRITER-ACK.PRIVATE.json")
    assert owner["writerClosed"] and ack["state"]=="CLOSED" and not owner["native"]
    assert ack["candidateControllerSHA256"]==owner["candidateControllerSHA256"]==CONTROLLER
    assert sha(clock)==owner["measured"]["sha256"]==ack["measuredSHA256"]
    assert sha(clock.parent/"CLOSED-PAIR-INDEPENDENCE.PRIVATE.json")==ack["closureSHA256"]
    assert sha(clock.parent/"SOURCE-MANIFEST.PRIVATE.json")==ack["sourceManifestSHA256"]
    assert sha(suite)==owner["fullSuite"]["aggregateSHA256"]
    assert ack["fullSuiteCases"]==28 and ack["diagnosticReplayCases"]==3 and owner["baselineApplicableCases"]==26
    assert measured["regression"]["allExpectedOutcomesPassed"] and measured["normalSpatialComparison"]["allActorOrderedSpatialRequestsExact"]
    assert owner["diagnosticDelta"]["preReturnControlFlowByteExact"]
    independent, shared = measured["candidate"], measured["baseline"]
    assert read(before)["expected"]=="shared" and sha(before)=="8673491e07a6b8ca0b344d9eb25006bba339a62b02bf7f6ead283a0572b27f8d"
    wanted = {"normal","punch_slow_1","punch_slow_2","kick_slow_1","kick_slow_2","punch_walked_1","punch_walked_2",
              "kick_walked_1","kick_walked_2","punch_missing_1","punch_missing_2","kick_missing_1","kick_missing_2",
              "punch_callbacks","kick_callbacks","punch_foreignnative","kick_foreignlogical",
              "punch_replaced","kick_replaced","punch_muster","kick_muster","punch_released_2","kick_released_2",
              "punch_owned_1","kick_owned_1","kick_latedrift_1","kick_latedrift_2"}
    assert not checks["errors"] and wanted <= set(checks["cases"]) and "punch_directhold_1" in checks["cases"] and len(checks["cases"]) >= 28
    assert checks["actualSource"]["nlab/NativeCqcTraining.lua"] == CONTROLLER
    assert checks["sourceUnchangedDuringRun"] and checks["perClassDirectStartCalls"] == 0
    assert independent["status"] == shared["status"] == "PASS_OFFLINE_ONLY"
    assert independent["expected"] == "independent" and shared["expected"] == "shared"
    keys = {"punch_slow_1","punch_slow_2","kick_slow_1","kick_slow_2"}
    assert set(independent["cases"]) == set(shared["cases"]) == keys
    for packet in (independent,shared):
        agg=Path(packet["aggregate"])
        if not agg.is_absolute():
            agg=clock.parent/agg
        assert sha(agg)==packet["aggregateSHA256"]
        for row in packet["cases"].values():
            assert row["delaySeconds"] == .8 and sha(agg.parent/row["raw"]) == row["sha256"]
            assert row["eachStationFourRoundsTwoCycles"] is True
            if packet is independent:
                assert row["fastWaitedForSlowCallback"] is False and row["fastNextMinusSlowCallback"] < 0
            else:
                assert row["fastWaitedForSlowCallback"] is True and row["fastNextMinusSlowCallback"] >= -1e-7
        if packet is independent:
            assert read(agg)["actualSource"]["nlab/NativeCqcTraining.lua"] == CONTROLLER
    own = root/"ROOT-SHIFT-R3.PRIVATE.json"
    schedule = read(own)
    assert not schedule["errors"] and schedule["actualSource"]["nlab/NativeCqcTraining.lua"] == CONTROLLER
    assert set(schedule["cases"]) == {"normal","reservation_gate","late_recruit_and_paces"}
    for case in schedule["cases"].values():
        assert [c["scene"] for c in case["classes"]] == ORDER
        assert all(c["state"]=="FINISHED" and c["cleanup"] and c["rounds"]==4 and c["cycles"]==2 for c in case["classes"])
    placement = root/"STATION-PLACEMENTS-R3.PRIVATE.json"
    places=read(placement)
    assert places["status"]=="BOTH_STATIONS_RETAIN_REVIEWED_SPATIAL_COMMANDS" and places["requests"]=={"punch_counter":32,"kick_cycle":80}
    normal = root/"ROOT-SHIFT-R3.PRIVATE-normal.PRIVATE.json"
    assert sha(normal)==places["candidateTrace"] and places["decodedPunchJoins"]==28
    review_file=root/"REVIEWER-CONTROLS-R3-TRACE.PRIVATE.json"
    reviewed=read(review_file)
    assert reviewed["status"]=="BOTH_NATIVE_REVIEWERS_CHECKED_ON_LUA_TRACES" and reviewed["nativeGameplay"] is False
    assert sorted(d["verified"]["distinctEnds"] for d in reviewed["drills"])==[16,64]
    assert all(len(d["rejected"])==10 and sha(Path(d["source"]))==d["sourceSHA256"] for d in reviewed["drills"])
    controller=root/"candidate-r3/core/GameDir"/TARGET
    assert sha(controller)==CONTROLLER
    reviews=root/"review-r2"
    names=["Review-Independent-Stations.py","Review-Station-Punch.py","Review-Station-Kick.py"]
    files=[controller,own,normal,placement,review_file,clock,before,suite,*author_tests,
           *(Path(d["source"]) for d in reviewed["drills"]),*(reviews/n for n in names)]
    evidence=[dict(path=str(p),sha256=sha(p),bytes=p.stat().st_size) for p in dict.fromkeys(files)]
    receipt=dict(status="INDEPENDENT_STATIONS_CHECKED", changedLua={TARGET:CONTROLLER}, classes=ORDER,
        roundsPerPair=4,cyclesPerPair=2,independent=["punch_counter","kick_cycle"],otherDrillsPreserved=True,
        rejectedEarlyHandoffs=True,stationPlacementChecks={"punch":32,"kick":80},
        offlineCases=len(checks["cases"]),fastNextMinusSlowCallbackSeconds={k:v["fastNextMinusSlowCallback"] for k,v in independent["cases"].items()},rootScheduleCases=list(schedule["cases"]),
        reviewerSHA256={n:sha(reviews/n) for n in names},evidence=evidence,
        nativeGameplay=False,requiresNativeVisualReview=True,
        currentGameAcceptance="Continuous Command 1 footage of both stations, feet, impact, recovery, role exchange and duty return is pending.")
    with (root/"STATION-CLOCK-ACCEPTANCE.PRIVATE.json").open("x",encoding="utf8") as f:
        json.dump(receipt,f,indent=2)
    return receipt

if __name__=="__main__":
    suite, clock, before, *tests = map(Path,sys.argv[1:])
    print(make(suite,clock,before,tests)["offlineCases"])
