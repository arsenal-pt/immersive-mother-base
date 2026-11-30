"""Follow each original Command soldier in the existing six-second patrol recording."""
import math


def original_staff(row):
    staff = row.get("staff")
    if type(staff) is int and 0 < staff < 2**53 and row.get("identity") == f"mb_staff_{staff}":
        return staff
    return None


def follow_patrol(collect, **options):
    tracks = {}
    for row in options["participants"]:
        staff = original_staff(row)
        if staff is not None:
            tracks[row["id"]] = {"staff": staff, "samples": 0, "largestSampleStepMetres": 0.0}
    previous_sink = options["write_sample"]

    def record(sample):
        previous_sink(sample)
        if sample.get("state") != "PATROL_RETURN_VIDEO" or sample.get("epoch") != options["epoch"]:
            return
        tick = sample["tick"]
        seconds = sample["seconds"]
        for position in sample["positions"]:
            track = tracks.get(position["id"])
            xyz = position["xyz"]
            if (track is None or type(position["staff"]) is not int or track["staff"] != position["staff"]
                    or len(xyz) != 3 or not all(type(v) in (float, int) and math.isfinite(v) for v in xyz)):
                continue
            if track["samples"]:
                if tick <= track["lastTick"] or seconds <= track["lastSeconds"]:
                    continue
                step = math.dist(xyz, track["lastXYZ"])
                if step > track["largestSampleStepMetres"]:
                    track.update(largestSampleStepMetres=step, largestStepSeconds=seconds - track["lastSeconds"])
            else:
                track.update(firstXYZ=list(xyz), firstTick=tick, firstSeconds=seconds)
            track.update(samples=track["samples"] + 1, lastXYZ=list(xyz), lastTick=tick, lastSeconds=seconds)

    tail = collect(**{**options, "write_sample": record})
    tail["positionTracks"] = tracks
    middle = (tail["terminalSecondsAfterDispatch"] + tail["tailEndSecondsAfterDispatch"]) / 2
    tail["allFourTracked"] = (len(tracks) == 4 and len({track["staff"] for track in tracks.values()}) == 4
                              and all(track["samples"] >= 2 and track["firstSeconds"] < middle <= track["lastSeconds"]
                                      for track in tracks.values()))
    return tail
