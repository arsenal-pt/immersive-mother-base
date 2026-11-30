"""Accept the measured controller timing change using the independent full-shift trace and source comparison."""
import argparse
import hashlib
import json
import math
from pathlib import Path

ORDER = ["arm_check_cycle", "punch_counter", "kick_cycle", "grounded_counter"]
CASES = ["normal", "late_recruit_and_paces", "reservation_gate"]
TARGET = "mod/nlab/NativeCqcTraining.lua"
PIN = "8e6c775c7a4378c2ba42fbd4b003020743724422b085c24efd8c5c1aa3ca4d8b"

def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def read(path):
    return json.loads(path.read_bytes())

def record(path):
    return {"path":str(path.resolve()),"sha256":sha(path),"bytes":path.stat().st_size}

def accept(work, lua, experiment, closed_digest, timing, timing_digest, output):
    if sha(experiment) != closed_digest or sha(timing) != timing_digest:
        raise ValueError("The supplied standing-punch evidence differs from the reviewed files")
    assert closed_digest == "2334b62524409eddc333a6d8007d7d72cf90621b6a12254a0538e30bd67977f7"
    assert timing_digest == "07f29fee1d3dd41557dcf53f0f8e56a0a4dd6b4b4c207f2a914571cf08f2fcd3"
    assert sha(lua) == PIN
    measured = read(timing)
    assert measured["status"] == "PASS_OFFLINE_ONLY" and measured["native"] is False
    assert measured["otherClassRelativeDurationsUnchanged"]
    assert math.isclose(measured["punchClassSecondsSaved"], 4.25)
    focus = {"normal","punch_callbacks","punch_missing_full","punch_missing_hold","punch_late_processing",
             "punch_walked_recovery","punch_foreign_native","punch_foreign_logical","punch_replaced_staff","punch_muster"}
    assert all(set(measured["tests"][name]) == focus for name in ("baseline","candidate-r3"))
    for label, handoff, motion, final in (("baseline",1.35,.30,.35),("candidate",.35,.05,.10)):
        side = measured[label]
        assert side["acceptedFullCallbackTimestampsMatchFirstActualDelivery"]
        for key,count,expected in (("fullCallbackToNextHold",12,handoff),("holdCallbackToFullRequest",16,motion)):
            metric = side[key]
            assert metric["count"] == count and all(math.isclose(metric[k],expected) for k in ("min","max"))
        assert math.isclose(side["lastRequiredEndToCleanup"],final)
        assert len(side["classSpacingSeconds"]) == 3 and all(math.isclose(v,1200) for v in side["classSpacingSeconds"])
    source_manifest = experiment.parent / "SOURCE-MANIFEST.PRIVATE.json"
    writer_ack = experiment.parent / "WRITER-ACK.PRIVATE.json"
    assert sha(source_manifest) == "10514e2ec063c53d331c1f50c10b906f87e3446f4a5b8ffabde7df60019ede47"
    assert sha(writer_ack) == "d4b916e03ec7e43628398cae07994b93ac0a2783072f78cffd42646c45e2f864"
    closure = read(experiment)
    ack = read(writer_ack)
    assert closure["status"] == "CLOSED_OFFLINE_TIMING_CANDIDATE" and closure["writerClosed"]
    assert closure["native"] is False and closure["production"]["sha256"] == PIN
    assert closure["comparison"]["sha256"] == timing_digest == ack["comparisonSHA256"]
    assert ack["closureSHA256"] == closed_digest and ack["sourceManifestSHA256"] == sha(source_manifest)
    assert ack["productionSHA256"] == PIN and ack["native"] is False
    for dependency in closure["minimalAuthoredAndTemplateDependencies"]:
        assert sha(Path(dependency["path"])) == dependency["sha256"]
    files = [experiment, timing, source_manifest, writer_ack, lua]
    diff_path = work / "ROOT-PAYLOAD-DIFF.PRIVATE.json"
    spatial_path = work / "ROOT-PUNCH-SPATIAL-COMMANDS.PRIVATE.json"
    schedule_path = work / "ROOT-SHIFT-CADENCE.PRIVATE.json"
    files.extend([diff_path,spatial_path,schedule_path,work/"Compare-Punch-Spatial-Commands.py"])
    diff = read(diff_path)
    assert diff["changedTargets"] == [TARGET] and diff["candidateControllerSha256"] == PIN
    assert diff["unchangedLua"] == 20 and diff["payloadChecked"] == 21 and not diff["nativeGameplay"]
    assert len(diff["changes"]) == 3 and all(op["operation"] == "insert" for op in diff["changes"])
    spatial = read(spatial_path)
    assert spatial["status"] == "SAME_STANDING_PUNCH_SPATIAL_COMMANDS" and not spatial["nativeGameplay"]
    assert (spatial["actors"],spatial["commands"],spatial["joins"]) == (4,32,28)
    met = spatial["nominalEndToNextCommandSeconds"]
    for group,count in (("holdToMotion",16),("motionToNextHold",12)):
        baseline, candidate = met["previous_"+group], met["candidate_"+group]
        assert baseline["count"] == candidate["count"] == count
        assert candidate["max"] < baseline["min"]
    scheduled = read(schedule_path)
    assert not scheduled["errors"] and not scheduled["native"] and scheduled["perClassDirectStartCalls"] == 0
    assert set(scheduled["cases"]) == set(CASES)
    for case in CASES:
        file = work / ("ROOT-SHIFT-CADENCE.PRIVATE-"+case+".PRIVATE.json")
        files.append(file)
        result = read(file)
        assert [c["scene"] for c in result["classes"]] == ORDER
        assert all(c["rounds"] == 4 and c["cycles"] == 2 and c["cleanup"] for c in result["classes"])
        assert result["shift"]["completedClasses"] == 4 and not result["prepareActivityCalls"]
        if case == "normal":
            assert sha(file) == spatial["candidateTraceSha256"]
    accepted = {"status":"STANDING_PUNCH_CADENCE_CHECKED","classes":ORDER,"roundsPerPair":4,"cyclesPerPair":2,
                "changedLua":{TARGET:PIN},"ownedMatchedHolds":True,"otherDrillsPreserved":True,
                "sameSpatialCommands":32,"sameDecodedJoins":28,"nominalEndToNextCommandSeconds":met,
                "matchingCallbackToNextHoldSeconds":[1.35,.35],"matchingHoldToMotionSeconds":[.30,.05],
                "classSecondsSaved":measured["punchClassSecondsSaved"],"focusedCases":sorted(focus),
                "nativeGameplay":False,"requiresNativeVisualReview":True,"evidence":[record(p) for p in files]}
    with output.open("x",encoding="utf-8") as handle:
        json.dump(accepted,handle,indent=2)
        handle.write("\n")
    print(sha(output))

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("work","lua","experiment","closed_digest","timing","timing_digest","output"):
        parser.add_argument(name, type=str if name.endswith("digest") else Path)
    accept(**vars(parser.parse_args()))
