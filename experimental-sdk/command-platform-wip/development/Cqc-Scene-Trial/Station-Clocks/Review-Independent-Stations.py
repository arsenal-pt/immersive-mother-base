"""Bind two independently timed MGSV training sessions to the four soldiers originally observed."""
from pathlib import Path
import runpy

SCENES = {"punch_counter": "walked-standing-punch", "kick_cycle": "walked-kick"}


def require(value, message):
    if not value:
        raise ValueError(message)


def members(rows):
    identities = [(p["id"], p["identity"]) for p in rows]
    require(len({i for i, _ in identities}) == len(identities)
            and len({n for _, n in identities}) == len(identities), "A staff identity occurs twice")
    return [list(person) for person in sorted(identities)]


def capture_original(active, epoch):
    scene = active["rehearsal"]
    require(scene in SCENES and epoch and active["epoch"] == epoch
            and active.get("stationClock") == "independent-pairs-v1"
            and active.get("motionProfile") == SCENES[scene], "The observed class changed")
    children = active["pairSessions"]
    require(len(children) == 2, "Expected both original training stations")
    stations = []
    for station, child in enumerate(children, 1):
        record = child["active"]
        identities = members(record["participants"])
        require(child["station"] == record["station"] == station and len(identities) == 2
                and record["epoch"] and record["rehearsal"] == scene, "Missing an original station or partner")
        stations.append(dict(station=station, epoch=record["epoch"], people=identities))
    require(len({s["epoch"] for s in stations} | {epoch}) == 3, "Reused class or station epoch")
    union = sorted(p for s in stations for p in s["people"])
    require(len(union) == 4 and members(active["participants"]) == union, "The class roster differs from its stations")
    return dict(epoch=epoch, scene=scene, stations=stations)


def projected(row, station):
    copy = dict(row, station=station)
    if "slot" in row:
        require(row["slot"] == 1, "Unexpected local station slot")
        copy.update(slot=station, localSlot=row["slot"])
    return copy


def review(last, epoch, original, controller, punch_review, kick_review, profile=None):
    scene = original["scene"]
    require(scene in SCENES and epoch == original["epoch"] == last["epoch"]
            and last["rehearsal"] == scene and last.get("stationClock") == "independent-pairs-v1"
            and last.get("motionProfile") == SCENES[scene], "The terminal class differs from the observed class")
    require(last["state"] == "FINISHED" and last["cleanupComplete"] is True and not last.get("cleanupErrors")
            and (last["completedRounds"], last["completedCycles"]) == (4, 2)
            and len(last["pairSessions"]) == len(original["stations"]) == 2, "Both station releases are required")
    starts_key = "continuousStarts" if scene == "punch_counter" else "actionStarts"
    totals = {starts_key: [], "sceneEnds": [], "sceneReturns": [], "participants": []}
    all_commands, all_staff, reviews = set(), set(), []
    for station, child in enumerate(last["pairSessions"], 1):
        original_station = original["stations"][station-1]
        local = child["last"]
        sid = original_station["epoch"]
        require(not child.get("active") and child["station"] == local["station"] == original_station["station"] == station
                and local["epoch"] == sid and sid != epoch, "A child remained active or changed station or epoch")
        require(members(local["participants"]) == original_station["people"], "A soldier was substituted during the class")
        score = local["rehearsal"]
        starts, ends, holds = score[starts_key], score["ends"], score["returns"]
        expected_people = {tuple(person) for person in original_station["people"]}
        identity_by_id = {}
        for row in [*starts, *ends]:
            require(row["epoch"] == sid, "A motion belongs to a different station epoch")
        # The emitted hold has a command ID. Both leaf reviewers match it to the next owned start.
        for row in [*starts, *ends, *holds]:
            require(("epoch" not in row or row["epoch"] == sid) and row["slot"] == 1
                    and (row["id"], row["identity"]) in expected_people,
                    "Actor, slot or epoch differs from the original station")
            prior = identity_by_id.setdefault(row["id"], row["staff"])
            require(prior == row["staff"], "A participant changed staff ID")
        staff = set(identity_by_id.values())
        require(len(staff) == 2 and staff.isdisjoint(all_staff), "The two stations share staff")
        cmd = {r["commandId"] for r in starts} | {r["commandId"] for r in holds}
        if scene == "punch_counter":
            cmd.update(r["holdCommandId"] for r in starts)
            evidence = punch_review(local, scene, sid, controller, local_pair=True)
        else:
            cmd.update(r["fromCommand"] for r in starts)
            evidence = kick_review(local, sid, profile, local_pair=True)
        require(cmd.isdisjoint(all_commands), "A motion command occurred at both stations")
        all_commands.update(cmd)
        all_staff.update(staff)
        for key, rows in [(starts_key, starts), ("sceneEnds", ends), ("sceneReturns", holds),
                          ("participants", local["participants"])]:
            totals[key].extend(projected(row, station) for row in rows)
        reviews.append(dict(station=station, epoch=sid, evidence=evidence))
    for key, rows in totals.items():
        require(rows == last[key], "The class and its two stations disagree on " + key)
    unused = "actionStarts" if scene == "punch_counter" else "continuousStarts"
    require(not last.get(unused), "Unexpected motion class in the terminal record")
    return dict(scene=scene, epoch=epoch, people=4, stations=2, roundsPerPair=4, cyclesPerPair=2,
                distinctEnds=len(totals["sceneEnds"]), roleSwapHolds=len(totals["sceneReturns"]),
                stationReviews=reviews, visualReview="pending")


def bind(controller, technique, punch_module, kick_module, profile):
    require(technique in SCENES and controller == "0.3.0-counter-no-overrides", "Unknown paired drill")
    punch = runpy.run_path(str(Path(punch_module)))["terminal_evidence"]
    kick = runpy.run_path(str(Path(kick_module)))["review"]
    def check(last, epoch, original):
        require(original and original["scene"] == technique, "Original observed station roster is missing")
        return review(last, epoch, original, controller, punch, kick, profile)
    check.capture_original = capture_original
    return check
