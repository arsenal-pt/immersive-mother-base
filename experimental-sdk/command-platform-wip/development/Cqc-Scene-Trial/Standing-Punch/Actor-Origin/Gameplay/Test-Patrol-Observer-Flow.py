"""Drive the staged observer against saved controller records and modeled window I/O."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import patch


def opening_frame(raw):
    """Recover both original pairs from round-one starts and their earlier route ownership."""
    packet = next(row for row in raw["terminals"] if row["terminal"]["rehearsal"] == "punch_counter")
    terminal = packet["terminal"]
    groups = []
    roster = []
    for slot in (1, 2):
        first = {}
        for start in sorted(terminal["continuousStarts"], key=lambda row: row["sentAt"]):
            if start["station"] == slot and start["round"] == 1:
                first.setdefault(start["id"], start)
        epochs = {row["epoch"] for row in first.values()}
        assert len(first) == 2 and len(epochs) == 1
        station_epoch = epochs.pop()
        members = []
        for row in first.values():
            assert any(event["kind"] == "move" and event["actor"] == row["id"]
                       and event["activityOwner"] == station_epoch and event["at"] <= row["sentAt"]
                       for event in raw["providerEvents"])
            members.append({key: row[key] for key in ("id", "identity", "staff", "role")})
        roster.extend(members)
        groups.append({"station": slot, "active": {"station": slot, "epoch": station_epoch,
                       "state": "STRIKING", "round": 1, "completedRounds": 0,
                       "rehearsal": "punch_counter", "participants": members}})
    epoch = packet["correlationEpoch"]
    active = {"epoch": epoch, "state": "STRIKING", "completedRounds": 0, "completedCycles": 0,
              "rehearsal": "punch_counter", "stationClock": terminal["stationClock"],
              "motionProfile": terminal["motionProfile"], "participants": roster, "pairSessions": groups}
    return active, terminal


def exercise(case, package, handoff, facing, raw, interrupt):
    case.mkdir()
    env = runpy.run_path(str(handoff / "Observe-Training.py"))
    glob = env["observe"].__globals__
    version = "1.0.0-scene.22"
    glob["PACKAGES"][version] = dict(glob["PACKAGES"][version], case=case)
    proof = json.loads((package / "SCENE-TRIAL-VERIFIED.json").read_bytes())
    glob["check_installed"] = lambda *_: proof
    live_open, last = opening_frame(raw)
    if interrupt:
        last = dict(last, state="INTERRUPTED_FOR_OFFLINE_RECORDER_TEST")
    actors = [{"id": r["id"], "name": r["identity"], "nativeStaffId": r["staff"], "real": True,
               "x": 0, "y": 0, "z": 0} for r in live_open["participants"]]
    owner = {"ProcessId": 1234, "CreationDate": "2000-01-01T00:00:00Z", "fixtureOnly": True}
    for name, value in (("owned-game.json", owner), ("LAUNCH-RESULT.json", {"game": owner})):
        (case/name).write_text(json.dumps(value), encoding="utf-8")
    now = [100.0]
    clock = SimpleNamespace(monotonic=lambda: now[0], sleep=lambda duration: now.__setitem__(0, now[0] + duration))
    flags = {"dispatched": False, "returnedActive": False, "stopped": False, "captures": 0}

    def snapshot(_):
        cqc = {"version": env["VERSION"], "manualFourReadiness": {"ready": True}}
        if flags["dispatched"]:
            if not flags["returnedActive"]:
                cqc["active"] = live_open
                flags["returnedActive"] = True
            else:
                cqc["last"] = last
        return {"realTime": int(now[0] * 4), "cqcTraining": cqc, "actors": actors}

    def invoke(source, *_):
        if 'NpcLife.Command("cqc_punch_counter")' in source:
            flags["dispatched"] = True
        return {"modeled": True}

    class FixtureRecorder:
        def __init__(self, **kw):
            self.folder = Path(kw["out"]).parent
            self.video = SimpleNamespace(poll=lambda: None)
        def start(self):
            flags["captures"] += 1
        def stop(self):
            flags["stopped"] = True
            file = self.folder / "MODELED-RECORDER.fixture"
            file.write_text("Offline recorder stand-in. Contains no game image or footage.\n", encoding="utf-8")
            return {"video": str(file), "modeled": True}

    ob = SimpleNamespace(invoke=invoke, pending_bridges=lambda *_: False, load_owned=lambda *_: owner,
                         guard_owned=lambda *_: None)
    base = SimpleNamespace(CONTEXT="", snapshot=snapshot, free_memory=lambda: 8*1024**3,
                           read=lambda path: path.read_bytes(), digest=lambda data: hashlib.sha256(data).hexdigest())
    old_run = runpy.run_path
    glob["runpy"] = SimpleNamespace(run_path=lambda path: {"base": base, "ob": ob}
                                    if Path(path).name == "Observe-Cqc-Facing.py" else old_run(path))
    glob["time"] = clock
    film = glob["patrol"]["film_patrol_return"]
    glob["patrol"]["film_patrol_return"] = lambda **kw: film(**kw, clock=clock.monotonic, sleep=clock.sleep)
    u = ModuleType("um")
    surface = ModuleType("um.win")
    surface.Recorder = FixtureRecorder
    u.win = surface
    caught = None
    with patch.dict(sys.modules, {"um": u, "um.win": surface}), patch.dict(os.environ), patch.object(sys, "path", sys.path[:]):
        try:
            env["observe"](case, package, facing, technique="punch_counter")
        except (RuntimeError, ValueError, AssertionError) as error:
            caught = str(error)
    results = list(case.glob("scene-observation-*/RESULT.json"))
    assert len(results) == 1, "Expected one modeled observation"
    result = json.loads(results[0].read_bytes())
    if (caught is not None) != interrupt:
        raise AssertionError(str(result.get("error", "Expected failed terminal review")))
    assert result["cameraControlled"] is False and result["padControlled"] is False
    assert result["recording"]["modeled"] and flags["captures"] == 1 and flags["stopped"]
    tail = result["patrolReturn"]
    assert tail["reason"] == "capture_window_complete" and tail["freshGameTicks"] > 0
    assert tail["tailEndSecondsAfterDispatch"] - tail["terminalSecondsAfterDispatch"] == 6
    assert len(tail["roster"]) == 4 and tail["observedFootfalls"] is None
    frames = [json.loads(line) for line in (results[0].parent/"phases.jsonl").read_text().splitlines()]
    assert all(len(x["positions"]) == 4 for x in frames if x["state"] == "PATROL_RETURN_VIDEO")
    if interrupt:
        assert result["status"] == "HELD" and "evidence" not in result
    else:
        assert result["status"] == "GAME_TELEMETRY_VERIFIED_VISUAL_REVIEW_PENDING"
        assert result["evidence"]["roundsPerPair"] == 4 and result["evidence"]["cyclesPerPair"] == 2
    return {"observerStatusInFixture": result["status"], "reviewError": caught,
            "secondsAfterTerminal": 6, "freshModeledTicks": tail["freshGameTicks"], "staff": len(tail["roster"])}


def main():
    package, handoff, facing, models, output = map(Path, sys.argv[1:])
    output.mkdir()
    rows = {}
    for model in ("common_origin", "encoded_endpoint"):
        path = models / (model+"-RAW.PRIVATE.json")
        raw = json.loads(path.read_bytes())
        for interrupt in (False, True):
            name = model + ("-interrupted" if interrupt else "-completed")
            rows[name] = exercise(output/name, package, handoff, facing, raw, interrupt)
    record = {"offlineOnly": True, "gameInput": False, "videoFrames": 0,
              "source": "scene.22 saved modeled controller events, reconstructed opening roster, modeled recorder",
              "cases": rows}
    with (output / "OBSERVER-FLOW.PRIVATE.json").open("x", encoding="utf-8") as file:
        json.dump(record, file, indent=2)
    print("Both position models preserved the completed and interrupted patrol returns")


if __name__ == "__main__":
    main()
