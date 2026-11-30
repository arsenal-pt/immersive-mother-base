"""Read the four Command counter routes through FoxLib and reopen their private route FPK."""
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import struct
import subprocess
import xml.etree.ElementTree as ET


MEMBER = Path("Assets/tpp/level/mission2/nlab/nlab_routes.frt")
COMPILER = Path("C:/Windows/Microsoft.NET/Framework64/v4.0.30319/csc.exe")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def known(path, expected):
    check(sha(path) == expected, f"Unexpected input: {path}")
    return path


def invoke(argv, cwd, name):
    result = subprocess.run([str(arg) for arg in argv], cwd=cwd, input=b"\n", capture_output=True, timeout=70)
    (cwd / (name + ".stdout")).write_bytes(result.stdout)
    (cwd / (name + ".stderr")).write_bytes(result.stderr)
    check(result.returncode == 0 and not result.stderr, f"{name} failed. See {cwd}")


def verify(pack_source, station_data, verifier, output):
    baseline = known(pack_source / "original-builder/nlab_routes.frt",
                     "8167477bb43d1cedaf829a0d63b4bd986b8ad4d6c65901cad00fd0a28cf26e92")
    old_pack = known(pack_source / "verified/candidate/nlab_training.fpk",
                     "1d1dee98fb9de8bca4bb8754e44267cc2114f0c3d492880aa46f8c66b7fdcf2b")
    index = known(old_pack.with_suffix(".fpk.xml"),
                  "32a6bd03241e3d7eae742bdd7691df62cfecd70d282321b698356ff6a157f16a")
    manifest = known(pack_source / "SOURCE-INPUTS.PRIVATE.json",
                     "6499f79bc8f8fbe874273847cb0162163c16b688a476f88926e735287b68c4a4")
    tools = {}
    for row in json.loads(manifest.read_bytes())["tools"]:
        path = Path(row["path"])
        tools[path.name] = known(path, row["sha256"])
    plan = json.loads(known(station_data / "COUNTER-APPROACHES.PRIVATE.json",
                           "cf7fb71cacc733db20183f623cb2d8b53971b180f30037f1ef85b69d48b0cc5d").read_bytes())
    new_route = known(station_data / "nlab_routes.frt", plan["newRouteHash"])
    check(plan["sourceRouteHash"] == sha(baseline), "Wrong route parent")
    xml = ET.fromstring(index.read_bytes())
    check([e.attrib for e in xml.findall("./Entries/Entry")] == [{"FilePath": "/" + MEMBER.as_posix()}] and
          len(xml.find("References")) == 0, "One reviewed member and no external references required")
    output.mkdir()
    build = output / "reader"
    build.mkdir()
    exe = build / "VerifyCounterApproaches.exe"
    arguments = [COMPILER, "/nologo", "/out:" + str(exe), "/reference:System.Web.Extensions.dll"]
    for name in ["FoxLib.dll", "FSharp.Core.dll"]:
        dll = build / name
        shutil.copyfile(tools[name], dll)
        arguments.append("/reference:" + str(dll))
    invoke(arguments + [verifier], build, "compile")
    converter = tools["GzsTool.exe"]
    for name, body in [("control", baseline), ("candidate", new_route)]:
        directory = output / name
        member = directory / "nlab_training_fpk" / MEMBER
        member.parent.mkdir(parents=True)
        shutil.copyfile(body, member)
        local_index = directory / index.name
        shutil.copyfile(index, local_index)
        invoke([converter, local_index], directory, "pack")
    check((output / "control/nlab_training.fpk").read_bytes() == old_pack.read_bytes(), "Control must reproduce parent FPK")
    candidate = output / "candidate/nlab_training.fpk"
    unpacked = output / "reopen"
    unpacked.mkdir()
    pack_copy = unpacked / candidate.name
    shutil.copyfile(candidate, pack_copy)
    invoke([converter, pack_copy], unpacked, "unpack")
    tree = unpacked / "nlab_training_fpk"
    reopened = tree / MEMBER
    check([p.relative_to(tree) for p in tree.rglob("*") if p.is_file()] == [MEMBER], "Reopened member list")
    check((unpacked / index.name).read_bytes() == index.read_bytes(), "Stable archive member and reference metadata")
    check(reopened.read_bytes() == new_route.read_bytes(), "Exact candidate route round trip")
    typed = build / "typed-routes.json"
    invoke([exe, baseline, reopened, typed], build, "check-routes")
    result = json.loads(typed.read_bytes())
    marks = {row["hash"]: row for s in plan["stations"] for row in s["marks"]}
    check(len(marks) == 4 and {r["hash"] for r in result["additions"]} == set(marks), "All four physical station marks")
    for row in result["additions"]:
        mark = marks[row["hash"]]
        nodes = row["nodes"]
        point = list(struct.unpack("<3I", struct.pack("<3f", *mark["xyz"])))
        check(len(nodes) == 2 and all(n["xyzBits"] == point for n in nodes), "Walk to the exact standing mark")
        check(all(n["edge"]["type"] == 591731182 for n in nodes) and not nodes[0]["events"] and
              len(nodes[1]["events"]) == 1, "Walk and stand event sequence")
        event = nodes[1]["events"][0]
        yaw_word = round(mark["routeYawDegrees"] * 65535 / 360)
        check(event["type"] == 561913624 and event["p1"] == 1 and event["p2"] >> 16 == yaw_word and
              event["p2"] & 65535 == 65535, "Terminal standing direction and event flags")
    receipt = dict(status="PRIVATE_COUNTER_APPROACH_FPK_REOPENED",
                   previousRoutes=result["previousRoutes"], previousNodes=result["previousNodes"],
                   totalRoutes=len(marks) + result["previousRoutes"], totalNodes=result["allNodes"],
                   typedPreviousRoutesUnchanged=True, physicalInverseVerified=plan["allPriorRoutesExact"],
                   oldPack=old_pack.as_posix(), oldPackHash=sha(old_pack), controlFpkExact=True,
                   packageFile=candidate.as_posix(), packageHash=sha(candidate), packageBytes=candidate.stat().st_size,
                   routeHash=sha(reopened), readerReceipt=typed.as_posix(), readerHash=sha(typed),
                   mountMember="/" + MEMBER.as_posix(), outerSlot="3f5b15890f88e.fpk", references=[],
                   stations=plan["stations"], nativeWalkObserved=False, nativeInstalled=False)
    with (output / "COUNTER-ROUTES.PRIVATE.json").open("x", encoding="utf8") as f:
        json.dump(receipt, f, indent=2)
    print(receipt["status"], receipt["packageHash"], receipt["totalRoutes"], receipt["totalNodes"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("pack_source", "station_data", "verifier", "output"):
        parser.add_argument(arg, type=Path)
    verify(**vars(parser.parse_args()))
