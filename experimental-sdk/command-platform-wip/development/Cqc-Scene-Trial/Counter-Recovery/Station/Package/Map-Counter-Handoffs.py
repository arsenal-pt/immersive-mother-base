"""Find exactly where replaying a section at the original navigation mark would be visible."""
from pathlib import Path
import argparse
import hashlib
import json
import math


def read(path, digest):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("Unexpected evidence at " + str(path))
    return json.loads(raw)


def main(coordinates, skeletons, out):
    coordinates_sha = "71b5d1146fba5d4d82c542b94a470b520b0e3d8f6a686ff174eb1397a937f52f"
    skeletons_sha = "b3f19a3b3ae5c22afd62a59f65748663ed6b8db375830354faa1e5816df1893e"
    transforms = read(coordinates, coordinates_sha)
    body = read(skeletons, skeletons_sha)
    rows = {r["name"].removeprefix("ddwalk_"): r for r in transforms["results"]}
    seams = {(r["from"], r["to"]): r for r in body["seams"]}
    timing = (185, 203, 230, 96)
    tracks = {"lead": ("counter", "watch_a", "watch_b", "step_lead"),
              "partner": ("fall", "recover_a", "recover_b", "step_partner")}
    review = []
    for role, clips in tracks.items():
        for phase, (previous, current) in enumerate(zip(clips, clips[1:]), start=1):
            incoming = rows[current]
            if (incoming["role"] != role or incoming["intervals"] != timing[phase]
                or incoming["entryLocalRoot"] != [0, 0, 0]):
                raise ValueError("Unexpected track timing or opening transform")
            p, mark = incoming["actor"], incoming["roleOpening"]
            angle = math.remainder(incoming["actorYawRadians"] - incoming["roleOpeningYaw"], 2 * math.pi)
            frame = sum(timing[:phase])
            review.append({
                "role": role, "from": previous, "to": current, "roundFrame": frame,
                "timeFromFirstActionSeconds": frame / 30,
                "resetToWalkedMarkWouldMoveRootMetres": math.hypot(p[0] - mark[0], p[2] - mark[2]),
                "resetToWalkedHeadingWouldTurnDegrees": abs(math.degrees(angle)),
                "intendedLargestBoneGapMm": seams[(previous, current)]["maxBoneMm"],
            })
    # The counter-watcher is a decisive control even with a narrow field of view.
    watch = next(cut for cut in review if cut["to"] == "watch_a")
    if not (.44 < watch["resetToWalkedMarkWouldMoveRootMetres"] < .46
            and 44 < watch["resetToWalkedHeadingWouldTurnDegrees"] < 46
            and watch["intendedLargestBoneGapMm"] < .01):
        raise ValueError("Independent numerical control failed")
    packet = {
        "scope": "Predicted symptoms of the game reanchoring a new section. No gameplay observed.",
        "sourceCoordinateHash": coordinates_sha, "sourceSkeletonHash": skeletons_sha,
        "cuts": review, "roundFrames": sum(timing), "roundSecondsAt30": sum(timing) / 30,
        "roleSwapMaxBoneMm": body["roleSwapMaxBoneMm"],
        "captureNote": "Compare the very last and first visible poses for the same soldier around each actual animation-end event. The times start at the opening action and exclude walk-in and any callback delay.",
        "nativeVisualContinuity": "UNOBSERVED",
    }
    with out.open("x", encoding="utf8") as f:
        json.dump(packet, f, indent=2)
    for cut in review:
        print(cut["role"], cut["to"], round(cut["timeFromFirstActionSeconds"], 3),
              round(cut["resetToWalkedMarkWouldMoveRootMetres"], 4),
              round(cut["resetToWalkedHeadingWouldTurnDegrees"], 3))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("coordinates", "skeletons", "out"):
        parser.add_argument(name, type=Path)
    main(**vars(parser.parse_args()))
