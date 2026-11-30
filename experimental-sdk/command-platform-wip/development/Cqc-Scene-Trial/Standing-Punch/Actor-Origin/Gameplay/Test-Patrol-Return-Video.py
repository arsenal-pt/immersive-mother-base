"""Exercise the same passive recorder tail used by the scene.22 native observer."""
import json
import sys
from pathlib import Path

from patrol_return import film_patrol_return, bind_roster, observed_positions


ACTORS = [{"id": n, "identity": f"Command {n}", "role": n % 2} for n in range(1, 5)]


def exercise(*, changes=None, deadline=330.0, constant_tick=False, interruption=False, roster=ACTORS):
    now = [30.0]
    frames, guards = [], []
    def clock():
        return now[0]
    def wait(seconds):
        assert 0 < seconds <= .25
        now[0] += seconds
    def guard():
        guards.append(clock())
        if interruption and len(guards) == 2:
            raise RuntimeError("Recorder exited")
    def snapshot():
        elapsed = clock() - 30.0
        if changes == "read_error":
            raise OSError("A game snapshot is incomplete")
        later = elapsed >= 1.0
        return {"realTime": 8 if constant_tick else 8 + int(elapsed * 4),
                "cqcTraining": {"last": {"epoch": 12 if changes == "foreign_epoch" and later else 11},
                                "active": {"epoch": 12} if changes == "new_session" and later else None}}
    result = film_patrol_return(epoch=11, terminal_time=30.0, observation_deadline=deadline,
                                dispatch_time=8.0, terminal_tick=8, participants=roster,
                                snapshot=snapshot, check_recording=guard,
                                write_sample=frames.append, clock=clock, sleep=wait)
    assert result["freshGameTicks"] == len(frames) and len(guards) == 2
    assert result["observedFootfalls"] is None and result["visualReviewRequired"] is True
    assert result["roster"] == roster
    assert all(a["tick"] < b["tick"] for a,b in zip(frames, frames[1:]))
    return result


def main():
    visible = [{"id": actor["id"], "name": actor["identity"], "nativeStaffId": 100 + actor["id"],
                "real": True, "x": 3, "y": 4, "z": 5} for actor in ACTORS]
    bound = bind_roster(ACTORS, {"actors": visible})
    assert len(observed_positions({"actors": visible}, bound)) == 4
    replacements = [dict(actor) for actor in visible]
    replacements[0]["nativeStaffId"] = 900
    replacements[1]["name"] = "replacement"
    replacements[2]["real"] = False
    replacements[3]["x"] = float("nan")
    assert observed_positions({"actors": replacements}, bound) == []
    assert observed_positions({"actors": visible}, bind_roster(ACTORS, {})) == []
    outcomes = {"identities": "Four matched. An ID reuse, a name change, a non-native actor and a non-finite observation were excluded."}
    for name, options, reason, elapsed in [
        ("normal", {}, "capture_window_complete", 6),
        ("deadline", {"deadline": 31.25}, "observation_deadline", 1.25),
        ("unchanged_tick", {"constant_tick": True}, "capture_window_complete", 6),
        ("missing_snapshot", {"changes": "read_error"}, "capture_window_complete", 6),
        ("new_drill", {"changes": "new_session"}, "new_drill", 1),
        ("foreign_terminal", {"changes": "foreign_epoch"}, "terminal_record_changed", 1),
    ]:
        out=exercise(**options)
        assert out["reason"] == reason
        assert out["tailEndSecondsAfterDispatch"] - out["terminalSecondsAfterDispatch"] == elapsed
        if name in ("unchanged_tick", "missing_snapshot"):
            assert out["freshGameTicks"] == 0
        if name == "normal":
            assert out["freshGameTicks"] == 23
        outcomes[name] = out
    for name, options, error in [
        ("recorder_stopped", {"interruption": True}, RuntimeError),
        ("duplicate_actor", {"roster": [ACTORS[0], *ACTORS[:3]]}, ValueError),
    ]:
        try:
            exercise(**options)
        except error as exc:
            outcomes[name] = str(exc)
        else:
            raise AssertionError(name)
    evidence={"kind": "offline_observer_regression", "nativeRun": False,
              "oldCaptureExtendedOnlyInsideExistingDeadline": True,"cases":outcomes}
    body=(json.dumps(evidence,indent=2)+"\n").encode("utf-8")
    if len(sys.argv) > 1:
        with Path(sys.argv[1]).open("xb") as target:
            target.write(body)
    print("Eight recording cases and the native staff identity checks passed")


if __name__ == "__main__":
    main()
