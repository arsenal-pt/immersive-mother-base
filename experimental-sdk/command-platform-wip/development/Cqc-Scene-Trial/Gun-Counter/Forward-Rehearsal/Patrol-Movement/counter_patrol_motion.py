"""Review reported motion from the last counter update through the ordinary patrol recording."""
import math
from statistics import median


# The installed pair controller accepts an arrival within this radius. Changes inside
# a single arrival area cannot by themselves establish that a soldier walked away.
MARK_RADIUS = .02
APPROACH_LENGTH = .60


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def samples_for(track_id, staff, frames):
    result = []
    for frame in frames:
        positions = [v for v in frame["positions"] if v.get("id") == track_id]
        if len(positions) != 1 or type(positions[0].get("staff")) is not int or positions[0]["staff"] != staff:
            continue
        xyz = positions[0].get("xyz")
        if not isinstance(xyz, (list, tuple)) or len(xyz) != 3 or not all(map(finite, xyz)):
            continue
        tick, seconds = frame["tick"], frame["seconds"]
        if not finite(tick) or not finite(seconds):
            continue
        if result and (tick <= result[-1][0] or seconds <= result[-1][1]):
            continue
        result.append((tick, seconds, xyz))
    return result


def horizontal(first, second):
    return math.hypot(second[0] - first[0], second[2] - first[2])


def evaluate(track, start, end, has_release):
    times = [row[1] for row in track]
    sample_bounds = [min([start, *times]), *times, end]
    biggest_gap = max(b-a for a,b in zip(sample_bounds, sample_bounds[1:]))
    result = {"releaseSample": has_release, "samplesIncludingRelease": len(track),
              "longestUnobservedSeconds": biggest_gap, "advances": 0, "reviewIntervals": []}
    if not track:
        result["status"] = "missing_track"
        return result
    origin = last_mark = next((p for _, t, p in track if t >= start), track[-1][2])
    reach = 0.
    increments = []
    for (_, t0, p0), (_, t1, p1) in zip(track, track[1:]):
        delta = horizontal(p0, p1)
        increments.append((t0, t1, delta, delta/(t1-t0), abs(p1[1]-p0[1])))
        if t0 < start:
            continue
        reach = max(reach, horizontal(origin, p1))
        if horizontal(last_mark, p1) > MARK_RADIUS:
            result["advances"] += 1
            last_mark = p1
    result["farthestFromFirstMetres"] = reach
    result["largestHorizontalStepMetres"] = max((x[2] for x in increments), default=0.)
    for i, (t0, t1, distance, speed, rise) in enumerate(increments):
        # Tag a large isolated change for footage review using this actor's own pace.
        # A long pause followed by ordinary continuous travel is a valid departure.
        other = [x[3] for j,x in enumerate(increments) if j != i and x[2] > MARK_RADIUS]
        reference = median(other) if other else None
        if rise >= APPROACH_LENGTH or (distance >= APPROACH_LENGTH and
                                       (reference is None or speed >= 4*reference)):
            result["reviewIntervals"].append({"fromSeconds": t0, "toSeconds": t1,
                "horizontalMetres": distance, "verticalMetres": rise,
                "metresPerSecond": speed, "otherMovingMedianMetresPerSecond": reference})
    if not has_release:
        status = "release_position_missing"
    elif len(track) < 3 or biggest_gap >= (end-start)/2:
        status = "insufficient_sampling"
    elif result["reviewIntervals"]:
        status = "abrupt_position_change"
    elif reach <= 2*MARK_RADIUS:
        status = "within_standing_area"
    elif result["advances"] < 2:
        status = "single_position_change"
    else:
        status = "movement_sampled"
    result["status"] = status
    return result


class StationReturns:
    """Keep each physical pair's last active update and first six seconds after release."""

    def __init__(self):
        self.pairs = {}
        self.issues = []

    def observe(self, group, epoch, roster, positions, tick, seconds):
        if group.get("epoch") != epoch:
            self.issues.append("different class at release")
            return
        names = {row["id"]: row["identity"] for row in roster or []}
        frame = {"tick": tick, "seconds": seconds, "positions": positions}
        for index, child in enumerate(group.get("pairSessions", []), 1):
            leaf = child.get("active") or child.get("last")
            if not leaf:
                continue
            slot = child.get("station", index)
            members = {row["id"]: row["identity"] for row in leaf.get("participants", [])}
            if slot != index or slot not in (1, 2) or len(members) != 2 or any(names.get(i) != name for i, name in members.items()):
                self.issues.append("unbound station participants")
                continue
            pair = self.pairs.setdefault(slot, {"epoch": leaf.get("epoch"), "members": members,
                                                "before": None, "release": None, "tail": []})
            if not pair["epoch"] or leaf.get("epoch") != pair["epoch"] or pair["members"] != members:
                self.issues.append("station epoch or membership changed")
                continue
            if child.get("active"):
                if pair["release"] is None:
                    pair["before"] = frame
                else:
                    self.issues.append("station reactivated")
            elif leaf.get("state") == "FINISHED" and leaf.get("cleanupComplete") is True:
                if pair["release"] is None:
                    pair["release"] = frame
                else:
                    self.retain(pair, frame)

    @staticmethod
    def retain(pair, frame):
        start = pair["release"]
        if start is None or not 0 < frame["seconds"] - start["seconds"] <= 6.:
            return
        previous = pair["tail"][-1] if pair["tail"] else start
        if frame["tick"] > previous["tick"] and frame["seconds"] > previous["seconds"]:
            pair["tail"].append(frame)

    def append_tail(self, sample):
        for pair in self.pairs.values():
            self.retain(pair, sample)

    def summarize(self, roster):
        tracks = {}
        for person in roster:
            actor, staff = person["id"], person.get("staff")
            if type(staff) is not int or not 0 < staff < 2**53 or person.get("identity") != f"mb_staff_{staff}":
                continue
            slots = [slot for slot, pair in self.pairs.items() if pair["members"].get(actor) == person["identity"]]
            if len(slots) != 1 or not self.pairs[slots[0]]["release"]:
                tracks[actor] = {"status": "station_release_missing", "reviewIntervals": []}
                continue
            pair = self.pairs[slots[0]]
            release = pair["release"]
            active = samples_for(actor, staff, [pair["before"]] if pair["before"] else [])
            first = samples_for(actor, staff, [release])
            frames = [*([pair["before"]] if pair["before"] else []), release, *pair["tail"]]
            track = samples_for(actor, staff, frames)
            start = release["seconds"]
            result = evaluate(track, start, start+6., bool(first))
            if not active and result["status"] == "movement_sampled":
                result["status"] = "last_active_position_missing"
            result.update(station=slots[0], stationEpoch=pair["epoch"], staff=staff, releaseSeconds=start,
                          lastActiveSeconds=active[0][1] if active else None,
                          observations=[{"tick":t, "seconds":sec, "xyz":list(xyz)} for t,sec,xyz in track])
            tracks[actor] = result
        return tracks


def follow_motion(previous, collect, *, stations, **options):
    sink = options["write_sample"]

    def record(item):
        sink(item)
        if item.get("state") == "PATROL_RETURN_VIDEO" and item.get("epoch") == options["epoch"]:
            stations.append_tail(item)

    tail = previous(collect, **{**options, "write_sample": record})
    tracks = stations.summarize(tail["roster"])
    tail["patrolMovement"] = {
        "tracks": tracks, "issues": sorted(set(stations.issues)),
        "allFourMoved": len(tracks) == 4 and not stations.issues and tail.get("allFourTracked") is True and
                        all(track["status"] == "movement_sampled" for track in tracks.values()),
        "scope": "Game-reported positions. Foot planting and continuous visible movement require the paired footage."}
    return tail


def movement_status(previous, tail):
    legacy = previous(tail)
    if legacy != "GAME_TELEMETRY_VERIFIED_VISUAL_REVIEW_PENDING":
        return legacy
    motion = tail["patrolMovement"]
    if any(row["status"] == "abrupt_position_change" for row in motion["tracks"].values()):
        return "COUNTER_COMPLETE_PATROL_POSITION_JUMP_REVIEW"
    if not motion["allFourMoved"]:
        return "COUNTER_COMPLETE_PATROL_MOVEMENT_UNCONFIRMED"
    return legacy

