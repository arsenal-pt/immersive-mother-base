"""Check that a timing change preserves the recorded standing-punch poses and station transforms."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
from statistics import median

GEOMETRY = "fbd96c2b75c40c7518f27a2eb0b5fae00774da8d8d8833e2c795b8e131136d28"
SPATIAL = ("actor", "id", "disabled", "path", "position", "startPos", "startRot", "startFrame")

def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def collect(report, body_names):
    by_actor = defaultdict(list)
    by_index = {}
    for i, row in enumerate(report["commands"]):
        name = Path(row.get("path","")).name
        if row["id"] == "SpecialAction" and name in body_names:
            assert not row["disabled"] and row["startFrame"] == 0
            key = row["actor"], len(by_actor[row["actor"]])
            by_index[i] = key
            by_actor[row["actor"]].append((row, body_names[name]))
    assert len(by_actor) == 4 and all(len(calls) == 8 for calls in by_actor.values())
    assert Counter(motion for calls in by_actor.values() for _, motion in calls) == {k:8 for k in body_names.values()}
    return by_actor, by_index

def check(geometry_path, current_path, output):
    assert sha(geometry_path) == GEOMETRY
    geometry = json.loads(geometry_path.read_bytes())
    prior = Path(geometry["inputCommands"]["path"])
    assert sha(prior) == geometry["inputCommands"]["sha256"]
    bodies = {"nlab_p51_010040_dd_"+k+".gani": k for k in geometry["physicalBodies"]}
    before, indices = collect(json.loads(prior.read_bytes()), bodies)
    after, _ = collect(json.loads(current_path.read_bytes()), bodies)
    assert set(before) == set(after)
    for actor, previous in before.items():
        for (old, old_motion), (new, new_motion) in zip(previous, after[actor], strict=True):
            assert new_motion == old_motion and all(new[k] == old[k] for k in SPATIAL), (actor, old_motion)
    seen, stats = set(), defaultdict(list)
    for join in geometry["joins"]:
        actor, a = indices[join["fromCommandRow"]]
        other_actor, b = indices[join["toCommandRow"]]
        assert actor == other_actor == join["actor"] and b == a+1
        seen.add((actor,a,b))
        group = "holdToMotion" if join["from"].startswith("hold") else "motionToNextHold"
        for label, source in (("previous", before), ("candidate", after)):
            (old, old_name), (new, new_name) = source[actor][a:b+1]
            assert (old_name,new_name) == (join["from"],join["to"])
            gap = new["at"] - old["at"] - join["sourceTerminalFrame"]/30
            stats[label+"_"+group].append(gap)
    assert len(seen) == 28
    metrics = {k:{"count":len(v),"min":min(v),"median":median(v),"max":max(v)} for k,v in stats.items()}
    result = {"status":"SAME_STANDING_PUNCH_SPATIAL_COMMANDS","actors":4,"commands":32,"joins":28,
              "fields":list(SPATIAL),"geometrySha256":GEOMETRY,"baselineTraceSha256":sha(prior),
              "candidateTraceSha256":sha(current_path),"nominalEndToNextCommandSeconds":metrics,
              "decodedPoseMaxima":geometry["maxima"],"nativeGameplay":False}
    with output.open("x",encoding="utf-8") as handle:
        json.dump(result, handle, indent=2)
        handle.write("\n")
    print(json.dumps(metrics, sort_keys=True))

if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("geometry_path","current_path","output"):
        parser.add_argument(name,type=Path)
    check(**vars(parser.parse_args()))
