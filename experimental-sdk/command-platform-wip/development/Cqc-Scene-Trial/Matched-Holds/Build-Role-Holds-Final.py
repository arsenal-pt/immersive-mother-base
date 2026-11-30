"""Author and check two private frame-2096 Soldier2 role holds."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess


UPSTREAM = "e889474b7aa80a2dacc08e2cca6a997baad2f013"
OPENING_CONTROLS = "2f08e4ec666522073013752c793446bc7d71055d8388261cb7ab6a7bf47a9cf5"
BASE_HARNESS = "8ad716aaef69d7c1a0b73a8c83b89c5e7eb318f00ae2ace8cf32ba54594c5407"
SLOTS = (1, 9, 13, 16, 19)
FRAMES = 6


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_pinned(path, digest):
    data = path.read_bytes()
    if sha(data) != digest:
        raise ValueError(f"Unexpected source {path}")
    return data


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Unexpected original harness text at {old}")
    return text.replace(old, new)


def generate(pair, source, opening, output):
    base = pair / "soldier2-binding/inverse-controls/forward-oracle"
    source_bytes = read_pinned(source, OPENING_CONTROLS)
    original = json.loads(source_bytes)
    if original["sourceSampleRangeInclusive"] != [2096, 2157] or original["frameCount"] != 61:
        raise ValueError("Unexpected opening source frame range")
    if set(original["actors"]) != {"punch", "recoil"}:
        raise ValueError("Unexpected opening roles")

    actors = {}
    for role, entry in original["actors"].items():
        channels = entry["frames"][0]["controls"]
        if len(channels) != 56 or any(len(channels[slot]) != 3 for slot in SLOTS):
            raise ValueError(f"Unexpected ordered Soldier2 controls for {role}")
        x, _, z = channels[1]
        localized = [
            [value[0] - x, value[1], value[2] - z] if i in SLOTS else list(value)
            for i, value in enumerate(channels)
        ]
        actors["hold_" + role] = {
            "horizontalSourceRoot": [x, 0, z],
            "frames": [{"frame": i, "controls": localized} for i in range(FRAMES + 1)],
        }

    authored = {
        **{key: value for key, value in original.items() if key != "actors"},
        "sourceSampleRangeInclusive": [2096, 2096],
        "source": {"path": str(source), "sha256": OPENING_CONTROLS, "scene": "p51_010040_000_final", "sample": 2096},
        "frameCount": FRAMES, "sampleRangeInclusive": [0, FRAMES],
        "controlSlotTypes": original["controlSlotTypes"],
        "localizedCommonVectorSlots": list(SLOTS),
        "actors": actors,
    }
    output.mkdir()
    authored_path = output / "ROLE-HOLD-CONTROLS.PRIVATE.json"
    authored_bytes = (json.dumps(authored, indent=2) + "\n").encode()
    authored_path.write_bytes(authored_bytes)

    manifest_path = base / "UPSTREAM-SOURCES.json"
    manifest = json.loads(manifest_path.read_bytes())
    if manifest["ref"] != UPSTREAM or len(manifest["files"]) != 12:
        raise ValueError("Unexpected upstream revision")
    for row in manifest["files"]:
        name = str(row["name"])
        if Path(name).name != name or not name.endswith(".cs"):
            raise ValueError("Unsafe source file identity")
        data = (base / name).read_bytes()
        oid = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        if oid != row["sha"]:
            raise ValueError(f"Upstream blob mismatch: {name}")
        (output / name).write_bytes(data)
    for name in ("PairCheck.csproj", "NuGet.Config", "UPSTREAM-SOURCES.json"):
        shutil.copyfile(base / name, output / name)

    harness = read_pinned(base / "PairCheck.cs", BASE_HARNESS).decode()
    head, sep, _ = harness.partition("        var passByRole=new Dictionary<string,object>();")
    if not sep:
        raise ValueError("Missing verification harness boundary")
    for old, new in (
        ("static class PairCheck", "static partial class PairCheck"),
        ("static int Main()", "static int Main(string[] args)"),
        ("frames.Length==74", "frames.Length==7"),
        ('"../GANI2-FULL-CONTROLS.PRIVATE.json"', "args[0]"),
        ("390441b7f814365a22d475fbe34fb7993e832bef116e9038161cc0920d2e89e0", sha(authored_bytes)),
        ("../../../DDS3-RIG-JOIN.PRIVATE.json", (pair / "DDS3-RIG-JOIN.PRIVATE.json").as_posix()),
        ("../../SOLDIER2-BINDING-COMPARISON.PRIVATE.json", (pair / "soldier2-binding/SOLDIER2-BINDING-COMPARISON.PRIVATE.json").as_posix()),
    ):
        head = replace_once(head, old, new)
    tail = """        return CheckHolds(args,ctl,segTypes,checkedBones,
            body => GaniFile.DecodeV2Gani(body,header!,layout,skel),
            (ani,frame) => {
                AnimSkinner.BuildPalette(model,ani,frame,drives,ikJobs:joints,frig:frig);
                return AnimSkinner.LastAnimWorld!.ToArray();
            });
    }
}
"""
    (output / "PairCheck.cs").write_text(head + tail, encoding="utf8", newline="\n")
    shutil.copyfile(Path(__file__).with_name("RoleHoldChecks.cs"), output / "RoleHoldChecks.cs")
    temp = output / "temp"
    temp.mkdir()
    env = dict(os.environ, TEMP=str(temp), TMP=str(temp), DOTNET_CLI_HOME=str(output / "dotnet-home"),
               DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1", DOTNET_CLI_TELEMETRY_OPTOUT="1",
               DOTNET_NOLOGO="1", DOTNET_SKIP_FIRST_TIME_EXPERIENCE="1", MSBUILDDISABLENODEREUSE="1",
               DOTNET_PROCESSOR_COUNT="2")
    for stage, command in (
        ("compile", ["dotnet", "build", "PairCheck.csproj", "-c", "Release", "--configfile", "NuGet.Config",
                     "--disable-build-servers", "--nologo", "-v", "quiet", "-p:UseSharedCompilation=false", "-m:1"]),
        ("solve", ["dotnet", "bin/Release/net10.0/PairCheck.dll", str(authored_path), str(opening), str(source)]),
    ):
        log = subprocess.run(command, cwd=output, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=150)
        (output / (stage + ".log")).write_bytes(log.stdout)
        print(stage, log.returncode, log.stdout.decode(errors="replace")[-3800:])
        if log.returncode:
            raise SystemExit(log.returncode)

    check_encoded_timeline(output)


def check_encoded_timeline(output):
    # Interpret headers and raw delta bytes independently of the C# decoded samples.
    report = json.loads((output / "ROLE-HOLD-READBACK.PRIVATE.json").read_bytes())
    controls_bytes = (output / "ROLE-HOLD-CONTROLS.PRIVATE.json").read_bytes()
    controls = json.loads(controls_bytes)["actors"]
    checks = {}
    for role, row in report["roles"].items():
        shapes = [len(channel) for channel in controls[role]["frames"][0]["controls"]]
        if len(shapes) != 56 or set(shapes) != {3, 4} or any(shapes[slot] != 3 for slot in SLOTS):
            raise ValueError(f"Unexpected reference control shapes for {role}")
        body = (output / row["output"]).read_bytes()
        if len(body) != row["bytes"] or sha(body) != row["sha256"]:
            raise ValueError(f"Unexpected reopened {role} body")
        if int.from_bytes(body[:4], "little") != FRAMES or any(body[4:28]):
            raise ValueError(f"Unexpected {role} header")
        extent = 28 + 4 * 56
        rotations = vectors = 0
        for slot in range(56):
            descriptor = 28 + 4 * slot
            width = body[descriptor]
            encodes_vector = shapes[slot] == 3
            if width != (32 if encodes_vector else 12):
                raise ValueError(f"Unexpected curve width for {role} slot {slot}")
            start = descriptor + int.from_bytes(body[descriptor + 1:descriptor + 4], "little")
            if start != extent:
                raise ValueError(f"Noncontiguous body curve for {role} slot {slot}")
            if encodes_vector:
                payload_bytes = ((12 + FRAMES * 13 + 1) // 2) * 2
                deltas = [body[start + 12 + i * 13] for i in range(FRAMES)]
                vectors += 1
            else:
                turn_bits = 3 * width + 3
                payload_bytes = ((turn_bits + FRAMES * (8 + turn_bits) + 15) // 16) * 2
                payload = int.from_bytes(body[start:start + payload_bytes], "little")
                deltas = [(payload >> (turn_bits + i * (8 + turn_bits))) & 0xff for i in range(FRAMES)]
                rotations += 1
            if deltas != [1] * FRAMES:
                raise ValueError(f"Non-forward authored keys for {role} slot {slot}")
            extent += payload_bytes
        if len(body) - extent != (-extent % 16) or any(body[extent:]):
            raise ValueError(f"Unexpected terminal body padding for {role}")
        checks[role] = {"rotationSlots": rotations, "vectorSlots": vectors,
                        "absoluteKeyFramesEverySlot": list(range(FRAMES + 1)),
                        "reopenedBodySha256": row["sha256"], "bytes": row["bytes"]}
    timeline = {"sourceFrame": 2096, "frameCount": FRAMES, "roles": checks,
                "authoredControlsSha256": sha(controls_bytes), "nativeTimingVerified": False}
    with (output / "ROLE-HOLD-TIMELINE.PRIVATE.json").open("x", encoding="utf8") as stream:
        json.dump(timeline, stream, indent=2)
    print(json.dumps(timeline))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("pair", "source", "opening", "output"):
        parser.add_argument(name, type=lambda value: Path(value).resolve())
    generate(**vars(parser.parse_args()))