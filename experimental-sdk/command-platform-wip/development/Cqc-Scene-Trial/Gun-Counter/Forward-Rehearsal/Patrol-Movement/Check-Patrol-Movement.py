"""Compare the original and updated scene.25 patrol recorder on the same ordinary-soldier traces."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy


def exercise(legacy, revised):
    old = runpy.run_path(str(legacy/"Observe-Forward-Counter.py"))
    new = runpy.run_path(str(revised))["motion"]
    capture = runpy.run_path(str(legacy/"patrol_return.py"))
    collect = capture["film_patrol_return"]
    positions = capture["observed_positions"]
    prior = runpy.run_path(str(legacy/"counter_patrol_evidence.py"))["follow_patrol"]
    roster = [{"id": i, "identity": f"mb_staff_{8000000000000000+i}", "staff": 8000000000000000+i}
              for i in range(1,5)]
    complete = "GAME_TELEMETRY_VERIFIED_VISUAL_REVIEW_PENDING"
    missing = "COUNTER_COMPLETE_PATROL_RETURN_INCOMPLETE"
    unconfirmed = "COUNTER_COMPLETE_PATROL_MOVEMENT_UNCONFIRMED"
    jump = "COUNTER_COMPLETE_PATROL_POSITION_JUMP_REVIEW"
    expected = {"walking": complete, "late_departure": complete, "stationary": unconfirmed,
                "vertical_only": unconfirmed, "standing_noise": unconfirmed, "one_step_only": unconfirmed,
                "jump_then_walk": jump, "jump_at_release": jump, "early_pair_jump": jump,
                "split_finish": complete, "lost_active_position": unconfirmed, "missed_release": unconfirmed,
                "wrong_staff": missing, "sparse": unconfirmed, "cut_short": missing}
    results = {}
    for case, wanted in expected.items():
        stations = new["StationReturns"]()
        split = case in ("split_finish", "early_pair_jump")
        releases = [1.0, 5.0 if split else 1.0]
        end = max(releases)
        epoch = "gun-class-1"
        elapsed = 0.
        published = []

        def location(row):
            ident = row["id"]
            at = releases[(ident-1)//2]
            age = elapsed-at
            x = max(0., age)*.5
            y = 0.
            if ident == 1:
                if case == "late_departure":
                    x = max(0., age-3.25)*.5
                elif case == "stationary":
                    x = 0.
                elif case == "standing_noise":
                    x = .007 if int(elapsed*4)%2 else -.007
                elif case == "vertical_only":
                    x, y = 0., max(0., age)*.15
                elif case == "one_step_only":
                    x = .30 if age>=1 else 0.
                elif case == "jump_then_walk" and age>=1:
                    x += 2.5
                elif case in ("jump_at_release", "early_pair_jump") and age>=0:
                    x += 2.5
            return x, y, float(ident)

        def snapshot():
            actors = []
            for row in roster:
                x, y, z = location(row)
                number = row["staff"] + int(case == "wrong_staff" and row["id"] == 4 and elapsed>end)
                if case == "lost_active_position" and row["id"] == 1 and elapsed < releases[0]:
                    continue
                if case == "missed_release" and row["id"] == 1 and elapsed == releases[0]:
                    continue
                if case == "sparse" and row["id"] == 1 and 1.5<elapsed-end<5:
                    continue
                actors.append({"id":row["id"], "name":row["identity"], "nativeStaffId":number,
                               "real":True, "x":x, "y":y, "z":z})
            return {"realTime": elapsed+10, "actors":actors, "cqcTraining":{"last":{"epoch":epoch}}}

        def child_group():
            stations_data = []
            for slot, at in enumerate(releases, 1):
                people = [dict(row) for row in roster[2*slot-2:2*slot]]
                child = {"epoch":f"child-{slot}","participants":people,
                         "state":"PLAYING" if elapsed<at else "FINISHED", "cleanupComplete":elapsed>=at}
                stations_data.append({"station":slot, "active" if elapsed<at else "last":child})
            return {"epoch":epoch,"pairSessions":stations_data}

        def advance(delta):
            nonlocal elapsed
            elapsed += delta

        while elapsed<=end:
            snap = snapshot()
            stations.observe(child_group(), epoch, roster, positions(snap, roster), snap["realTime"], elapsed)
            if elapsed==end:
                break
            advance(.25)
        result = new["follow_motion"](prior,collect,stations=stations,epoch=epoch,terminal_time=end,
            observation_deadline=end+(4 if case=="cut_short" else 9),
            dispatch_time=0,terminal_tick=elapsed+10,participants=roster,snapshot=snapshot,
            check_recording=lambda: None,write_sample=published.append,clock=lambda:elapsed,sleep=advance)
        legacy_status = old["return_status"](result)
        actual = new["movement_status"](old["return_status"], result)
        tracks = result["patrolMovement"]["tracks"]
        if actual != wanted:
            raise ValueError(f"{case} returned {actual}, expected {wanted}. {tracks}")
        if case in {"stationary","jump_then_walk","jump_at_release","early_pair_jump"} and legacy_status!=complete:
            raise ValueError("The baseline classification changed")
        if case=="split_finish" and (tracks[1]["releaseSeconds"],tracks[3]["releaseSeconds"])!=tuple(releases):
            raise ValueError("The two stations were assigned the same release")
        if case in ("early_pair_jump","jump_at_release") and not any(x["toSeconds"]==releases[0]
                    for x in tracks[1]["reviewIntervals"]):
            raise ValueError("Missed the change between a soldier's final action and their release")
        results[case] = {"prior":legacy_status,"current":actual,"firstActor":tracks.get(1,{}).get("status"),
                         "freshTailSamples":len(published)}
    return results


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("legacy","revised","output"):
        parser.add_argument(key,type=Path)
    args=parser.parse_args()
    trials=exercise(args.legacy,args.revised)
    result={"cases":trials,"recorderSha256":hashlib.sha256(args.revised.read_bytes()).hexdigest(),
            "moduleSha256":hashlib.sha256(Path(__file__).with_name("counter_patrol_motion.py").read_bytes()).hexdigest(),
            "nativeGameplay":False}
    with args.output.open("x",encoding="utf-8") as out:
        json.dump(result,out,indent=2,allow_nan=False)
        out.write("\n")
    print(json.dumps(trials))
