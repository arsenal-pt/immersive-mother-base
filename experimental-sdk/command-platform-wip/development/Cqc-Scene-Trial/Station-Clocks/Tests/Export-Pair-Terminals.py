"""Preserve actual Lua snapshots without synthesizing native participant evidence."""
from pathlib import Path
import argparse
import hashlib
import json

sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()


def export(aggregate, output_dir):
    aggregate, output_dir = Path(aggregate), Path(output_dir)
    packet = json.loads(aggregate.read_text())
    assert not packet["errors"]
    raw_path = aggregate.with_name(aggregate.stem + "-normal.PRIVATE.json")
    raw = json.loads(raw_path.read_text())
    output_dir.mkdir(parents=True, exist_ok=True)
    results = {}
    for scene in ["punch_counter", "kick_cycle"]:
        entry = next(c for c in raw["classes"] if c["scene"] == scene)
        original = entry["originalActive"]
        terminal = next(t for t in raw["terminals"] if (t["terminal"].get("epoch") or (t["terminal"].get("terminalReadiness") or {}).get("epoch")) == entry["epoch"])
        last = terminal["terminal"]
        assert original["rehearsal"] == scene and last["state"] == "FINISHED" and last["cleanupComplete"]
        assert len(original["pairSessions"]) == len(last["pairSessions"]) == 2
        for child in last["pairSessions"]:
            assert child["last"]["state"] == "FINISHED" and child["last"]["cleanupComplete"]
            assert child["last"]["completedRounds"] >= 4 and child["last"]["completedCycles"] >= 2
        out = {"native": False, "scope": "Actual ordinary Lua fixture snapshot, simulated engine and clock. Inner snapshots copied unmodified.",
               "sourceRaw": str(raw_path), "sourceRawSHA256": sha(raw_path),
               "controllerSHA256": packet["actualSource"]["nlab/NativeCqcTraining.lua"],
               "scene": scene, "originalActive": original, "last": last, "at": terminal["at"]}
        path = output_dir / (scene.upper().replace("_", "-") + "-GROUP.PACKET.PRIVATE.json")
        assert not path.exists(), "preserve existing exports"
        path.write_text(json.dumps(out, indent=2), encoding="utf-8")
        results[scene] = {"path": str(path), "sha256": sha(path), "bytes": path.stat().st_size,
                          "originalKey": "originalActive", "terminalKey": "last",
                          "childKey": "last.pairSessions[0/1].last"}
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("aggregate", type=Path)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(export(args.aggregate, args.out_dir), indent=2))
