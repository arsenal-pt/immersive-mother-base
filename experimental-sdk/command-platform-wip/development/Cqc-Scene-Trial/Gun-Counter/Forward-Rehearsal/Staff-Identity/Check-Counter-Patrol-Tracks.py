"""Exercise patrol tracking against the six-second recorder with modeled ordinary soldiers."""
from pathlib import Path
import runpy
import sys


def exercise(folder):
    collect = runpy.run_path(str(folder / "patrol_return.py"))["film_patrol_return"]
    follow = runpy.run_path(str(folder / "counter_patrol_evidence.py"))["follow_patrol"]
    status = runpy.run_path(str(folder / "Observe-Forward-Counter.py"))["return_status"]
    roster = [{"id": n, "identity": "mb_staff_" + str(8000000000000000 + n),
               "staff": 8000000000000000 + n} for n in range(1, 5)]
    complete = "GAME_TELEMETRY_VERIFIED_VISUAL_REVIEW_PENDING"
    incomplete = "COUNTER_COMPLETE_PATROL_RETURN_INCOMPLETE"
    results = {}
    for case in ("visible", "same_position", "one_absent", "only_first_half", "only_second_half",
                 "different_staff", "same_game_tick", "short_deadline"):
        seconds = 0.0
        frames = []
        def sleep(interval):
            nonlocal seconds
            seconds += interval
        def sample():
            tick = 1 if case == "same_game_tick" else int(seconds * 4) + 1
            actors = []
            for row in roster:
                if row["id"] == 4 and (case == "one_absent" or (case == "only_first_half" and seconds >= 2)
                                       or (case == "only_second_half" and seconds < 4)):
                    continue
                number = row["staff"] + int(case == "different_staff" and row["id"] == 4)
                position = 0 if case == "same_position" else seconds * .5
                actors.append({"real": True, "name": row["identity"], "id": row["id"], "nativeStaffId": number,
                               "x": position, "y": row["id"], "z": 0.0})
            return {"cqcTraining": {"last": {"epoch": 7}}, "actors": actors, "realTime": tick}
        tail = follow(collect, epoch=7,terminal_time=0.0,observation_deadline=4 if case == "short_deadline" else 9,
                      dispatch_time=0.0,terminal_tick=0,participants=roster,snapshot=sample,
                      check_recording=lambda: None,write_sample=frames.append,clock=lambda: seconds,sleep=sleep)
        actual = status(tail)
        expected = complete if case in {"visible", "same_position"} else incomplete
        if actual != expected or not frames or len(frames) != tail["freshGameTicks"]:
            raise ValueError(f"{case} returned {actual} after {len(frames)} fresh samples")
        if case == "visible" and not all(row["largestSampleStepMetres"] == .125 and row["samples"] == 24
                                         for row in tail["positionTracks"].values()):
            raise ValueError("A reported step or track sample count changed")
        if case == "same_position" and any(row["largestSampleStepMetres"] for row in tail["positionTracks"].values()):
            raise ValueError("Stationary coordinates were reported as movement")
        results[case] = {"status": actual, "freshTicks": tail["freshGameTicks"]}
    return results


if __name__ == "__main__":
    import json
    print(json.dumps(exercise(Path(sys.argv[1]))))
