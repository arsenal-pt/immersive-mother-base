"""Export actual decoded point keys with native cumulative times; no FK/interpolation."""
from pathlib import Path
import csv
import hashlib
import json
import math

D = Path(__file__).resolve().parent


def pin(path):
    raw = path.read_bytes()
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    inputs = json.loads((D / "POINT-INPUTS.PRIVATE.json").read_text(encoding="utf-8"))
    decoded = json.loads((D / "DECODED-POINTS.PRIVATE.json").read_text(encoding="utf-8"))
    table = []
    rows = []
    own_names = {"player2": set(), "soldier2": set()}
    for role in decoded:
        key = role["role"]
        result = role["decoded"]
        assert result["unitCount"] == 2 and result["segmentCount"] == 4 and result["rawFrameCount"] == 135
        for segment in result["decoded"]:
            own_names[key].add(segment["nameHash"])
            assert len(segment["deltas"]) == len(segment["values"]) > 0
            time = 0
            times = []
            for delta, value in zip(segment["deltas"], segment["values"], strict=True):
                assert delta >= 0 and all(math.isfinite(x) for x in value)
                time += delta
                times.append(time)
                rows.append([key, segment["nameHash"], segment["parentHash"], segment["segmentType"], time, *value])
            assert times[0] == 0 and times[-1] == segment["rawFrames"]
            table.append({"role": key, "nameHash": segment["nameHash"], "parentHash": segment["parentHash"],
                          "segmentType": segment["segmentType"], "bits": segment["bits"], "unitFlags": segment["flags"],
                          "keyCount": len(times), "keyTimes": times,
                          "firstKey": {"rawFrame": times[0], "value": segment["values"][0]},
                          "lastKey": {"rawFrame": times[-1], "value": segment["values"][-1]},
                          "rawFrames": segment["rawFrames"], "keyExtentSHA256": segment["keyExtentSha256"]})
    with (D / "POINT-KEYS.PRIVATE.csv").open("x", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["role", "pointNameHash", "parentHash", "type", "rawFrame", "x", "y", "z", "w_if_quaternion"])
        writer.writerows(rows)
    summary = {
        "status": "ACTUAL_TWO_SIDECAR_POINT_KEYS_DECODED", "writer": "CLOSED",
        "inputs": [pin(D / "POINT-INPUTS.PRIVATE.json"), pin(D / "DECODED-POINTS.PRIVATE.json")],
        "keyCSV": pin(D / "POINT-KEYS.PRIVATE.csv"), "channels": table,
        "sharedActivePointNameHashes": sorted(own_names["player2"] & own_names["soldier2"]),
        "sharedActiveParentHashes": ["5c72aec8"],
        "coordinateConvention": "Raw reader Vector3 x/y/z and quaternion x/y/z/w. No world/actor transform, scale conversion or interpolation applied. Native frame labels only; no FPS inferred.",
        "parentQualification": {"38b1433c": "Own Soldier2 right-hand parent from prior exact DDS3 rig/FCNP joins.",
                                "36c5b26b": "Own Player2 waist parent from prior exact stock model join.",
                                "5c72aec8": "Unresolved parent in this reached metadata; not named as root, partner or weapon."},
        "ordinaryActorLocalVsPair": "These are per-role clip channels and parent bindings. No named partner origin, explicit actor reference, equipment ID, or measured actor-to-actor transform is recovered. Opaque consumers may give them additional meaning.",
        "numericLead": "Soldier ae572766 has identity quaternion and all its Vector3 key Y values equal zero. Its planar trajectory is a useful independently comparable source witness, not a derived placement offset.",
        "twoActorPlacementVerified": False, "visibleWeaponOrOwnershipVerified": False,
        "newArchiveBytesRead": 0, "motionPayloadBytesRead": inputs["sourcePayloadBytes"], "bodyFKCalls": 0,
        "method": "Only the retained CounterReadback.ReadMtp was invoked by reflection; no old Main, body solver, rig or model load.",
        "decoderSource": "Existing project MgsvModBldr.Tools.Anim/AnimBitReader method, not a new FoxLib format implementation.",
        "metadataProvenance": inputs["sources"]}
    for role in decoded:
        if role["role"] == "soldier2":
            for s in role["decoded"]["decoded"]:
                if s["nameHash"] == "ae572766":
                    if s["segmentType"] == "Vector3":
                        assert all(v[1] == 0 for v in s["values"])
                    else:
                        assert all(v == [0, 0, 0, 1] for v in s["values"])
    path = D / "POINT-STAGING-EVIDENCE.PRIVATE.json"
    with path.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(summary, f, indent=2, allow_nan=False)
        f.write("\n")
    print(json.dumps({"report": pin(path), "decoded": pin(D / "DECODED-POINTS.PRIVATE.json"),
                      "csv": pin(D / "POINT-KEYS.PRIVATE.csv"),
                      "channels": [{k: v for k, v in x.items() if k != "keyTimes"} for x in table]}, indent=2))


if __name__ == "__main__":
    main()
