"""Package the actor-local standing drill in a private Command 1 archive and verify every entry."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import time


TRIALS = Path("J:/MGSV-Animation-Library/_workflow/motherbase-native-repair-20261109")
PARENT = "151b3fb86debe5a4e49ea7aa9e1033ed83078fe787928be08c9f893a5d7bf67f"
PARENT_FPK = "e7bfd534818efda5476ec55e254069d7cb1e2c9cac0e2f66099878fae4534f8d"
RECEIVER = "7b7b03d12823b734fc9031ccac7326284551368af1e00935c59bb4ee2d880837"
ROUTE_HASH = "ba6be74e5aa70609441b708860910ab4ce8b0a94374c22adf708dc61fd28300f"
SOLDIER = "Assets/tpp/pack/soldier/common/Soldier2Common.fpk"
ROUTE = "3f5b15890f88e.fpk"
GIB = 1024**3


def expect(condition, description):
    if not condition:
        raise ValueError(description)


def build(project, scene, bank, bind, bind_sha, tool_manifest, out):
    expect(out.parent == TRIALS.resolve() and out.name.startswith("scorigin22-") and not out.exists(),
           "Expected a fresh private actor-local archive directory")
    began = time.monotonic()
    consumed = 0

    def sha(path):
        nonlocal consumed
        result = hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(2*1024**2), b""):
                consumed += len(block)
                expect(consumed < 12*GIB and time.monotonic()-began < 900, "Private archive read or time budget")
                result.update(block)
        return result.hexdigest()

    limits = project/"Cqc-Scene-Trial/Build-Private-Scene-Archive.py"
    manifest_source = project/"Cqc-Scene-Trial/Standing-Punch/Footwork/Build-Punch-Archive.py"
    expect(sha(limits) == "703d497e796b72c176cf134717b2e1202c9a80ed8154226574725c650ce6c0cd"
           and sha(manifest_source) == "41b4c0d0ce4def7dfb19ac9a50b1fb73b3ffc595230bf868b912917cb9dc0764",
           "Reviewed private archive limits and physical entry list reader")
    reserve = runpy.run_path(str(limits))["check_runtime"]
    physical_manifest = runpy.run_path(str(manifest_source))["physical_manifest"]
    expect(sha(scene) == "87c493b4f6b7854fed0d42a2453b687dd2923886d6498c91ad0bc8e2df6d077b"
           and sha(bind) == bind_sha, "Standing-punch release and coordinate evidence")
    base = json.loads(scene.read_bytes())
    pairing = json.loads(bind.read_bytes())
    bank_sha = sha(bank)
    b = json.loads(bank.read_bytes())
    motion = b["candidateFPK"]
    fpk = Path(motion["path"])
    parent = Path(base["archiveFile"])
    expect(base["version"] == "1.0.0-scene.21" and parent.resolve() == (TRIALS/"scarm17-20261119/pack/00.dat").resolve()
           and base["archiveSHA256"] == PARENT and parent.stat().st_size == base["archiveBytes"] == 770767872,
           "Physical base archive")
    expect(b["physicallyReopened"] and b["registeredMotions"] == 1411 and b["unchangedMotions"] == 1410
           and b["sourceFPK"] == PARENT_FPK and b["physicalFpkMembers"] == 10
           and b["originalRegistrationOrderAndOffsetsPreserved"]
           and b["physicalRoles"]["drill_partner"]["afterSha"] == RECEIVER
           and pairing["bankReadbackSha256"] == bank_sha and pairing["physicallyReopened"]
           and pairing["worldPoseAndBootComparisonPassed"] and pairing["after"]["drill_partner"]["sha256"] == RECEIVER,
           "One verified actor-local motion and its four physically decoded roles")
    expect(sha(tool_manifest) == "7e912c81c422e85cf7c3ebe1dd6e6854c2060bde00fcfbc4b54a614a70ef1d56",
           "Original GZS tools and dictionaries")
    admission = reserve(out, True)
    expect(sha(parent) == PARENT and sha(fpk) == motion["sha256"] and fpk.stat().st_size == motion["bytes"]
           and motion["sha256"] != PARENT_FPK, "Parent and replacement package")
    out.mkdir()
    pack, verification, tools, temporary = (out/name for name in ("pack","verify","tools","temp"))
    for directory in (pack, verification, tools, temporary):
        directory.mkdir()
    for item in json.loads(tool_manifest.read_bytes())["files"]:
        src = Path(item["path"])
        expect(sha(src) == item["sha256"], "Pinned tool " + src.name)
        shutil.copy2(src, tools/src.name)
        expect(sha(tools/src.name) == item["sha256"], "Tool copy " + src.name)
    gzs = tools/"GzsTool.exe"
    expect(sha(gzs) == "7c36a2b8bae42cea573dd38aa922c9215f1e19f90f08fa943afb6d49af87d809", "GZS executable")

    def convert(path, label):
        reserve(out)
        start = time.monotonic()
        env = dict(os.environ, TEMP=str(temporary), TMP=str(temporary), DOTNET_PROCESSOR_COUNT="2")
        with (out/(label+".log")).open("xb") as log:
            with subprocess.Popen([str(gzs), str(path)], cwd=path.parent, env=env, stdin=subprocess.DEVNULL,
                                  stdout=log, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW) as child:
                try:
                    while child.poll() is None:
                        expect(time.monotonic()-start < 300 and time.monotonic()-began < 900, "GZS deadline")
                        reserve(out)
                        try:
                            child.wait(timeout=2)
                        except subprocess.TimeoutExpired:
                            continue
                except BaseException:
                    if child.poll() is None:
                        child.terminate()
                    child.wait(timeout=10)
                    raise
                expect(child.returncode == 0, "GZS failed during " + label)

    def inventory(root):
        members = [p for p in root.rglob("*") if p.is_file()]
        expect(len(members) == 1989 and sum(p.stat().st_size for p in members) < 2*GIB, "Archive member count and size")
        return {p.relative_to(root).as_posix(): (p.stat().st_size, sha(p)) for p in members}

    output, reopened = pack/"00.dat", verification/"00.dat"
    shutil.copy2(parent, output)
    expect(sha(output) == PARENT, "Private input copy")
    convert(output, "01-open-scene21")
    previous = inventory(pack/"00_dat")
    order = physical_manifest(output, previous)
    expect(previous[SOLDIER][1] == PARENT_FPK and previous[ROUTE][1] == ROUTE_HASH and order[2][1610][0] == ROUTE,
           "Original Soldier2 package and Command 1 routes")
    shutil.copyfile(fpk, pack/"00_dat"/SOLDIER)
    convert(Path(str(output)+".xml"), "02-build-scene22")
    expect(output.stat().st_size < parent.stat().st_size+64*1024**2, "Private archive size bound")
    fingerprint = sha(output)
    expect(fingerprint != PARENT, "Actor-local training archive must differ")
    shutil.copy2(output, reopened)
    expect(sha(reopened) == fingerprint, "Independent final archive copy")
    convert(reopened, "03-reopen-scene22")
    actual = inventory(verification/"00_dat")
    expected = dict(previous)
    expected[SOLDIER] = (motion["bytes"], motion["sha256"])
    expect(actual == expected and physical_manifest(reopened, actual) == order, "All entries, their flags and order")
    expect(sha(parent) == PARENT and sha(fpk) == actual[SOLDIER][1], "Immutable parent and replacement")
    proof = dict(status="PRIVATE_ACTOR_LOCAL_ARCHIVE_VERIFIED", candidate=str(output), candidateSHA256=fingerprint,
                 bytes=output.stat().st_size, parentArchive=str(parent), parentSha256=PARENT, changedMember=SOLDIER,
                 previousMotionBank=PARENT_FPK, inputFpkSha256=motion["sha256"], unchangedRouteBank=ROUTE_HASH,
                 membersReopened=len(actual), unchangedMembers=len(actual)-1, allMemberOrdinalsExact=True,
                 manifestFlagsPreserved=True, bankReadbackSha256=bank_sha, bindingReceiptSha256=bind_sha,
                 initialResources=admission, readBytes=consumed, nativeGameRun=False, installed=False)
    with (out/"ARCHIVE-BUILD.PRIVATE.json").open("x",encoding="utf-8") as dest:
        json.dump(proof, dest, indent=2)
        dest.write("\n")
    print(fingerprint, output.stat().st_size, "1,988 other archive entries verified")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for key in ("project","scene","bank","bind","bind_sha","tool_manifest","out"):
        cli.add_argument(key, type=str if key == "bind_sha" else Path)
    build(**{k: v.resolve() if isinstance(v, Path) else v for k,v in vars(cli.parse_args()).items()})
