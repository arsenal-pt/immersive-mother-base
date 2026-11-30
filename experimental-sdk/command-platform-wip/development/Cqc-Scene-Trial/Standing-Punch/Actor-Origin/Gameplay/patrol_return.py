"""Collect the passive end of one recorded Command training session."""
from __future__ import annotations

import math
import time


RETURN_SECONDS = 6.0
SAMPLE_INTERVAL = 0.25


def bind_roster(roles, state):
    """Bind each visible actor to the native staff identity reported during the drill."""
    visible = {a["id"]: a for a in state.get("actors") or []
               if isinstance(a, dict) and "id" in a and a.get("real") is True}
    bound = []
    for role in roles:
        entry = {key: role.get(key) for key in ("id", "identity", "role")}
        actor = visible.get(entry["id"])
        if actor and actor.get("name") == entry["identity"] and actor.get("nativeStaffId") is not None:
            if role.get("staff") is None or role["staff"] == actor["nativeStaffId"]:
                entry["staff"] = actor["nativeStaffId"]
        bound.append(entry)
    return bound


def observed_positions(state, roster):
    """Include only finite game-reported positions belonging to the original staff."""
    known = {row["id"]: row for row in roster if row.get("staff") is not None}
    positions = []
    for actor in state.get("actors") or []:
        if not isinstance(actor, dict) or actor.get("real") is not True:
            continue
        saved = known.get(actor.get("id"))
        if not saved or actor.get("name") != saved["identity"] or actor.get("nativeStaffId") != saved["staff"]:
            continue
        xyz = [actor.get(axis) for axis in ("x", "y", "z")]
        if all(type(v) in (float, int) and math.isfinite(v) for v in xyz):
            positions.append({"id": saved["id"], "staff": saved["staff"], "xyz": xyz})
    return positions


def film_patrol_return(*, epoch, terminal_time, observation_deadline,
                       dispatch_time, terminal_tick, participants, snapshot,
                       check_recording, write_sample, observe_state=None, clock=time.monotonic,
                       sleep=time.sleep):
    """Keep the original recorder running within the drill's existing deadline."""
    start = clock()
    end = min(terminal_time + RETURN_SECONDS, observation_deadline)
    last_tick = terminal_tick
    samples = 0
    reason = "observation_deadline"
    roster = [dict(actor) for actor in participants]
    ids = {actor["id"] for actor in roster}
    if len(roster) != 4 or len(ids) != 4 or None in ids:
        raise ValueError("The filmed drill did not identify four distinct participants")

    check_recording()
    while True:
        now = clock()
        if now >= end:
            if now >= terminal_time + RETURN_SECONDS and end == terminal_time + RETURN_SECONDS:
                reason = "capture_window_complete"
            break
        try:
            state = snapshot()
        except (OSError, ValueError):
            state = None
        if state is not None:
            activity = state["cqcTraining"]
            if activity.get("active"):
                reason = "new_drill"
                break
            if (activity.get("last") or {}).get("epoch") != epoch:
                reason = "terminal_record_changed"
                break
            if observe_state is not None:
                observe_state(state)
            tick = state["realTime"]
            if isinstance(tick, (int, float)) and math.isfinite(tick) and tick != last_tick:
                write_sample({"state": "PATROL_RETURN_VIDEO", "epoch": epoch,
                              "seconds": now - dispatch_time, "tick": tick,
                              "positions": observed_positions(state, roster)})
                last_tick = tick
                samples += 1
        remaining = end - clock()
        if remaining > 0:
            sleep(min(SAMPLE_INTERVAL, remaining))

    check_recording()
    finish = clock()
    return {"reason": reason, "epoch": epoch, "roster": roster,
            "terminalSecondsAfterDispatch": terminal_time - dispatch_time,
            "tailStartSecondsAfterDispatch": start - dispatch_time,
            "tailEndSecondsAfterDispatch": finish - dispatch_time,
            "freshGameTicks": samples, "observedFootfalls": None,
            "visualReviewRequired": True}
