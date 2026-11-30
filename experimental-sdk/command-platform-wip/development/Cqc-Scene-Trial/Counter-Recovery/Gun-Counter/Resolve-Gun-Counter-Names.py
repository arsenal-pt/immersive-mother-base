"""Resolve only the new gun-counter tags and non-audio event operands.

The input is a previously retained, pinned FoxTool dictionary, not guessed names.
An exact dictionary hash match does not establish the native event consumer.
"""
from pathlib import Path
import hashlib
import importlib.util
import json
import sys

sys.dont_write_bytecode = True
sys.stdout.reconfigure(encoding="utf-8")
D = Path(__file__).resolve().parent
N = D.parent


def load(path, pin=None):
    assert path.stat().st_size <= 8 * 1024 * 1024, "Named text input cap"
    raw = path.read_bytes()
    h = hashlib.sha256(raw).hexdigest()
    assert pin is None or h == pin, str(path)
    return raw, {"path": str(path), "bytes": len(raw), "sha256": h}


def main():
    raw, trace = load(D / "evidence-r1/GUN-COUNTER-SOURCE-TRACE.PRIVATE.json")
    data = json.loads(raw)
    hp = Path("E:/MGSV Modding/Tools/fox_engine_mtar_tools_blender/py_utilities/util_hashing_cityhash.py")
    _, helper = load(hp, "35374e649bfdc65da7728dd9de61a8328dacc1a18560425b4b5aef2f1b7ed2b2")
    spec = importlib.util.spec_from_file_location("verified_strcode", hp)
    h = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(h)

    def hash48(s):
        return h.city_hash_64_with_seeds(h._encode(s + "\0"), h._K2, (ord(s[0]) << 16) | len(s)) & ((1 << 48) - 1)

    assert hash48("ExecCommand") & 0xffffffff == 595181585
    assert hash48("VisibleModel") & 0xffffffff == 1040836537
    wanted48 = {int(v, 16) for pair in data["sharedRawStateTagPairs"] for v in pair}
    wanted32 = set()
    for clip in data["clips"]:
        for group in clip.get("eventGroups", []):
            if group["category"] not in ("Normal", "ag", "cc", "fx"):
                continue
            for record in group["records"]:
                wanted32.add(record["nameHash"])
                wanted48.update(int(s["storedHash"], 16) for s in record["strings"])
    dictionary = N / "motherbase-scene-asset-identification-20261118/weapon-handoff-check/player2-rig-index-check/fox/fox_dictionary.txt"
    raw, source = load(dictionary, "ae64294ca7eb7ff2ae173c04d3a81f7ba3f891eb255353dc3c64b484eee8a434")
    matches = []
    checked = 0
    for lineno, line in enumerate(raw.decode("utf-8-sig").splitlines(), 1):
        name = line.strip().split("\t")[-1]
        if not name.isascii() or not 0 < len(name) <= 255:
            continue
        checked += 1
        value = hash48(name)
        if value in wanted48 or value & 0xffffffff in wanted32:
            matches.append({"line": lineno, "name": name, "hash48": hex(value), "hash32": hex(value & 0xffffffff),
                            "exact48Match": value in wanted48, "event32Match": value & 0xffffffff in wanted32})
    output = {"status": "BOUNDED_RETAINED_DICTIONARY_RESOLUTION", "inputs": [trace, helper, source],
              "asciiNamesChecked": checked, "wanted48": [hex(x) for x in sorted(wanted48)],
              "wantedEvent32": [hex(x) for x in sorted(wanted32)], "matches": matches,
              "limits": "Exact stored name/hash associations only. No native consumer, shared clock, visibility or ownership inferred."}
    path = D / "GUN-COUNTER-NAME-RESOLUTION.PRIVATE.json"
    with path.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(output, f, indent=2)
        f.write("\n")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(type(exc).__name__ + ": " + str(exc), file=sys.stderr)
        raise SystemExit(1)
