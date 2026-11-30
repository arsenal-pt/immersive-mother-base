"""Read only the two gun-counter MTP sidecars and their retained shared metadata.

Uses the existing compiled CounterReadback.ReadMtp method; never calls its Main
or any body/rig/IK method. No archive is opened. New files stay in this case.
"""
from pathlib import Path
import hashlib
import json
import os
import re
import struct
import subprocess
import sys

sys.dont_write_bytecode = True
sys.stdout.reconfigure(encoding="utf-8")
D = Path(__file__).resolve().parent
N = D.parent
W = N / "motherbase-scene-asset-identification-20261118/weapon-handoff-check"
OLD = W / "stock-counter-pose-check"
SOURCES = []


def load(path, expected=None):
    assert path.stat().st_size <= 1024 * 1024, ("named input cap", path)
    raw = path.read_bytes()
    h = hashlib.sha256(raw).hexdigest()
    assert expected is None or h == expected, ("pin mismatch", path)
    SOURCES.append({"path": str(path), "bytes": len(raw), "sha256": h})
    return raw


def dump(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(value, f, indent=2, allow_nan=False)
        f.write("\n")


def main():
    trace = json.loads(load(N / "imb-stock-weapon-take-20261120/evidence-r1/GUN-COUNTER-SOURCE-TRACE.PRIVATE.json",
                            "787649d857e825c4b87df37580f372a4f0f647372e61fc5cb553b0ea4232a6e3"))
    prior = json.loads(load(OLD / "COUNTER-INPUTS.PRIVATE.json", "cbdf3b73dad5a3f98de2e8a94e6e109a9cd52c82ffa7d5cacc12e62b34ce3877"))
    load(OLD / "CounterReadback.cs", "b7ee2ece38dabaefdb72140d5521f2edbdde94bb709243b577102dc2b1207696")
    log = load(OLD / "counter-build.log").decode("utf-8-sig")
    paths = [line.split(" -> ", 1)[1].strip() for line in log.splitlines()
             if " -> " in line and line.strip().endswith("CounterReadback.dll")]
    assert len(paths) == 1, ("exact compiled reader locator", paths)
    dll = Path(paths[0]).resolve()
    assert dll.is_relative_to(OLD.resolve()) and dll.name == "CounterReadback.dll"
    load(dll)
    assert not (D / "POINT-INPUTS.PRIVATE.json").exists(), "Use a fresh copied case for a rerun"
    (D / "selected").mkdir()
    selected = []
    for candidate in trace["clips"]:
        role = candidate["role"]
        old_role = "player" if role == "player2" else "soldier"
        old, = [x for x in prior["selected"] if x["role"] == old_role]
        assert candidate["archive"] == old["archive"]
        assert candidate["priorWholeArchiveSHA256"] == old["archiveSha256"]
        part = candidate["parts"]["exchnk"]
        raw = load(Path(part["privateCopy"]), part["sha256"])
        common = load(OLD / old["common"]["file"], old["common"]["sha256"])
        # Read the already-exercised CommonInfo node chain and only its point map.
        at = 0
        mapping = {}
        for _ in range(4):
            kind, size, next_offset, unused = struct.unpack_from("<4I", common, at)
            assert unused == 0 and 0 < size < 8192 and at + 16 + size <= len(common)
            block = common[at + 16:at + 16 + size]
            if kind == 999978884:
                count, = struct.unpack_from("<I", block)
                assert 0 < count <= 64 and 4 + 8 * count <= size
                mapping.update({f"{a:08x}": f"{b:08x}" for a, b in struct.iter_unpack("<2I", block[4:4 + 8 * count])})
            if not next_offset:
                assert at + 16 + size == len(common)
                break
            assert 16 <= next_offset < 8192
            at += next_offset
        else:
            raise ValueError("CommonInfo did not terminate")
        assert mapping == old["availableMtpNameParentMap"]
        units, segments, index, unknown, kind, frames, scale, padding = struct.unpack_from("<iIHBBIB3s", raw)
        assert frames == 135 and 0 < units <= 32 and segments <= 256 and padding == bytes(3)
        offsets = struct.unpack_from(f"<{units}I", raw, 20)
        desc = []
        for pos in offsets:
            name, n, flags, pad = struct.unpack_from("<IBBH", raw, pos)
            assert pad == 0 and 0 < n <= 10 and f"{name:08x}" in mapping
            values = []
            for s in range(n):
                q = pos + 8 + s * 8
                rel, unit_id, tp, bits = struct.unpack_from("<ihBB", raw, q)
                target = q + rel if rel else None
                assert target is not None and 0 <= target < len(raw)
                values.append({"id": unit_id, "type": tp & 15, "nextOffsetCode": tp >> 4,
                               "bits": bits, "dataOffset": target})
            desc.append({"nameHash": f"{name:08x}", "parentHash": mapping[f"{name:08x}"],
                         "flags": flags, "segments": values})
        assert sum(len(x["segments"]) for x in desc) == segments
        copied = D / "selected" / (role + ".exchnk")
        copied.write_bytes(raw)
        selected.append({"role": role, "frameCount": frames, "file": str(copied),
                         "sha256": part["sha256"], "bytes": len(raw), "actualMtpUnits": desc,
                         "storedScale": scale, "availablePointMapCount": len(mapping),
                         "commonSource": str(OLD / old["common"]["file"]),
                         "commonSHA256": old["common"]["sha256"],
                         "headerUninterpreted": {"index": index, "unknown": unknown, "kind": kind}})
    inputs = {"readerDll": str(dll), "selected": selected, "sources": SOURCES,
              "sourcePayloadBytes": sum(x["bytes"] for x in SOURCES if x["path"].endswith((".exchnk", ".trk"))),
              "newArchiveBytesRead": 0, "bodyFKCalls": 0}
    dump(D / "POINT-INPUTS.PRIVATE.json", inputs)
    env = os.environ.copy()
    for key, folder in [("DOTNET_CLI_HOME", ".dotnet-home"), ("NUGET_PACKAGES", ".nuget"), ("TEMP", "tmp"), ("TMP", "tmp")]:
        p = D / folder
        p.mkdir(exist_ok=True)
        env[key] = str(p)
    env["DOTNET_CLI_TELEMETRY_OPTOUT"] = "1"
    env["DOTNET_SKIP_FIRST_TIME_EXPERIENCE"] = "1"
    commands = [
        ["dotnet", "restore", "ReadPoints.csproj", "--configfile", "NuGet.Config", "--ignore-failed-sources"],
        ["dotnet", "build", "ReadPoints.csproj", "--no-restore", "--configuration", "Release", "-m:1", "-p:UseSharedCompilation=false"],
        ["dotnet", str(D / "bin/Release/net10.0/ReadPoints.dll"), str(D / "POINT-INPUTS.PRIVATE.json"), str(D / "DECODED-POINTS.PRIVATE.json")]]
    for i, command in enumerate(commands):
        r = subprocess.run(command, cwd=D, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=45, text=True, encoding="utf-8")
        (D / (f"reader-{i:02}.log")).write_text(r.stdout, encoding="utf-8")
        assert r.returncode == 0, ("metadata-only reader failed", i, r.returncode, r.stdout[-1500:])
    result = json.loads((D / "DECODED-POINTS.PRIVATE.json").read_text(encoding="utf-8"))
    print(json.dumps({"input": str(D / "POINT-INPUTS.PRIVATE.json"), "rows": selected,
                      "decoded": result}, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(type(exc).__name__ + ": " + str(exc), file=sys.stderr)
        raise SystemExit(1)
