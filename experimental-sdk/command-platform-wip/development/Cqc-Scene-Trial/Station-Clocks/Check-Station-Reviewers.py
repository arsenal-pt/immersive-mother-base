"""Exercise the native observation reviewer using unmodified captures from the Lua station trial."""
import copy
import hashlib
import json
from pathlib import Path
import runpy
import sys


def check(reviews, profile, packets, output):
    binder = runpy.run_path(str(reviews/"Review-Independent-Stations.py"))["bind"]
    version = "0.3.0-counter-no-overrides"
    evidence = []
    for packet in packets:
        record = json.loads(packet.read_bytes())
        active, last = record["originalActive"], record["last"]
        scene, epoch = active["rehearsal"], active["epoch"]
        review = binder(version, scene, reviews/"Review-Station-Punch.py", reviews/"Review-Station-Kick.py",
                        json.loads(profile.read_bytes()))
        original = json.loads(json.dumps(review.capture_original(active, epoch)))
        actual = review(last, epoch, original)
        assert actual["roundsPerPair"] == 4 and actual["cyclesPerPair"] == 2 and actual["people"] == 4
        assert actual["distinctEnds"] == (16 if scene == "punch_counter" else 64)
        failures = []
        def rejected(name, change):
            changed = copy.deepcopy(last)
            change(changed)
            try:
                review(changed, epoch, original)
            except (KeyError, TypeError, ValueError) as error:
                failures.append(dict(case=name,error=str(error)))
            else:
                raise AssertionError("Accepted invalid record: "+name)
        rejected("wrong class epoch", lambda v:v.update(epoch="different"))
        rejected("swapped physical stations",lambda v:v["pairSessions"].reverse())
        rejected("station epoch replaced",lambda v:v["pairSessions"][1]["last"].update(epoch="other"))
        rejected("unreleased class", lambda v:v.update(cleanupComplete=False))
        rejected("incomplete pair",lambda v:v["pairSessions"][0]["last"].update(completedCycles=1))
        rejected("substituted participant",lambda v:v["pairSessions"][1]["last"]["participants"][0].update(identity="other"))
        rejected("missing partner completion",lambda v:v["pairSessions"][0]["last"]["rehearsal"]["ends"].pop())
        rejected("reused motion completion",lambda v:v["pairSessions"][0]["last"]["rehearsal"]["ends"][1].update(
            commandId=v["pairSessions"][0]["last"]["rehearsal"]["ends"][0]["commandId"]))
        rejected("displaced role-swap anchor",lambda v:v["pairSessions"][0]["last"]["rehearsal"]["returns"][0]["holdAnchor"].update(x=1e4))
        rejected("contradictory station summary",lambda v:v["sceneEnds"][0].update(station=2))
        evidence.append(dict(scene=scene,source=str(packet),sourceSHA256=hashlib.sha256(packet.read_bytes()).hexdigest(),
                             verified=actual, rejected=failures))
    assert {p["scene"] for p in evidence}=={"punch_counter","kick_cycle"}
    with output.open("x", encoding="utf8") as f:
        json.dump(dict(status="BOTH_NATIVE_REVIEWERS_CHECKED_ON_LUA_TRACES", nativeGameplay=False, drills=evidence),f,indent=2)


if __name__=="__main__":
    root, profile, punch, kick, output = map(Path,sys.argv[1:])
    check(root,profile,[punch,kick],output)
