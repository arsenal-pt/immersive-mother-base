"""Replace the reviewed receiver motion package in the private training archive and verify all original route entries."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import time


PARENT = "a339d892039135778ac8b838451457fedb7883368f7e3da9c6fa096f0449e21b"
PARENT_REPORT = "eb52a72edf5dbe58b9d97c368c95c4cce4def8d28585ce71e01654ec2287265d"
PREVIOUS_MOTIONS = "e06ebba6ddc28d6c2d5e0809acb611838d4d962368dce439eec3947fbea0c3e9"
ROUTES = "16d3779a26d0244101d8987e5e650ef29352f0fc0a339f355ef893004d130b4b"
CLEARANCE_BODY = "82c4a2294e8653f600c06538060cd04ddfe775764ea9e3f25ea2d6f4a0a510c5"
SOLDIER = "Assets/tpp/pack/soldier/common/Soldier2Common.fpk"
GIB = 1024**3


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def build(project, parent_report, tool_manifest, acceptance, acceptance_sha, case):
    trials = Path("E:/MGSV Modding/Private-Trials").resolve()
    j_trials = Path("J:/MGSV-Animation-Library/_workflow/motherbase-native-repair-20261109").resolve()
    require(case in (trials/"sctoe15-20261119", j_trials/"sctoe15-20261119") and not case.exists(),
            "Choose the fresh private receiver clearance archive directory")
    budget = 0
    started = time.monotonic()

    def sha(path):
        nonlocal budget
        with path.open("rb") as stream:
            hashed = hashlib.sha256()
            for data in iter(lambda: stream.read(2 * 1024**2), b""):
                budget += len(data)
                require(budget < 12 * GIB and time.monotonic() - started < 900, "Private archive read or time limit")
                hashed.update(data)
        return hashed.hexdigest()

    runtime = project / "Cqc-Scene-Trial/Build-Private-Scene-Archive.py"
    manifest_reader = project / "Cqc-Scene-Trial/Standing-Punch/Footwork/Build-Punch-Archive.py"
    require(sha(runtime) == "703d497e796b72c176cf134717b2e1202c9a80ed8154226574725c650ce6c0cd"
            and sha(manifest_reader) == "41b4c0d0ce4def7dfb19ac9a50b1fb73b3ffc595230bf868b912917cb9dc0764",
            "Reviewed resource limits and physical entry-order reader")
    reserve = runpy.run_path(str(runtime))["check_runtime"]
    physical_manifest = runpy.run_path(str(manifest_reader))["physical_manifest"]
    require(sha(parent_report) == PARENT_REPORT and sha(acceptance) == acceptance_sha, "Archive and accepted motion evidence")
    before = json.loads(parent_report.read_bytes())
    review = json.loads(acceptance.read_bytes())
    parent = Path(before["candidate"])
    require(parent.resolve() == (j_trials/"scwatch14-20261119/pack/00.dat").resolve()
            and before["candidateSHA256"] == PARENT and before["routeSHA256"] == ROUTES
            and before["unchangedMotionBank"] == PREVIOUS_MOTIONS, "Actual scene.14 training archive")
    require(review["bodySha256"] == CLEARANCE_BODY and review["parentFpkSha256"] == PREVIOUS_MOTIONS
            and review["allOtherBodiesIdentical"] and review["allOtherPackageEntriesIdentical"]
            and review["packedShoeReviewPassed"], "Packed receiver and full parent-bank review")
    package = Path(review["newFpk"])
    admission = reserve(case, True)
    require(sha(parent) == PARENT and sha(package) == review["newFpkSha256"], "Physical parent archive and replacement")
    require(sha(tool_manifest) == "7e912c81c422e85cf7c3ebe1dd6e6854c2060bde00fcfbc4b54a614a70ef1d56",
            "Original archive tool set")
    def inventory(folder):
        files = [f for f in folder.rglob("*") if f.is_file()]
        require(len(files) == 1989 and sum(f.stat().st_size for f in files) < 2 * GIB, "Unpacked archive extent")
        return {f.relative_to(folder).as_posix(): (f.stat().st_size, sha(f)) for f in files}

    case.mkdir()
    pack, verify, tools, temp = (case / name for name in ("pack", "verify", "tools", "temp"))
    for folder in (pack, verify, tools, temp):
        folder.mkdir()
    for row in json.loads(tool_manifest.read_bytes())["files"]:
        source = Path(row["path"])
        require(sha(source) == row["sha256"], "Archive tool " + source.name)
        shutil.copy2(source, tools / source.name)
        require(sha(tools / source.name) == row["sha256"], "Copied archive tool " + source.name)
    gzs = tools / "GzsTool.exe"
    require(sha(gzs) == "7c36a2b8bae42cea573dd38aa922c9215f1e19f90f08fa943afb6d49af87d809", "GZS binary")

    def convert(path, label):
        reserve(case)
        start = time.monotonic()
        env = dict(os.environ, TEMP=str(temp), TMP=str(temp), DOTNET_PROCESSOR_COUNT="2")
        with (case / (label + ".log")).open("xb") as log:
            with subprocess.Popen([str(gzs), str(path)], cwd=path.parent, env=env, stdin=subprocess.DEVNULL,
                                  stdout=log, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW) as child:
                try:
                    while child.poll() is None:
                        require(time.monotonic() - start < 300 and time.monotonic() - started < 900, "Conversion deadline")
                        reserve(case)
                        try:
                            child.wait(timeout=2)
                        except subprocess.TimeoutExpired:
                            continue
                except BaseException:
                    if child.poll() is None:
                        child.terminate()
                    child.wait(timeout=10)
                    raise
                require(child.returncode == 0, "Conversion failed during " + label)

    archive = pack / "00.dat"
    fresh = verify / "00.dat"
    shutil.copy2(parent, archive)
    require(sha(archive) == PARENT, "Exact private parent copy")
    convert(archive, "open-scene14")
    original = inventory(pack / "00_dat")
    manifest = physical_manifest(archive, original)
    route_name = before["routeMember"]
    require(original[route_name][1] == ROUTES and manifest[2][1610][0] == route_name
            and original[SOLDIER][1] == PREVIOUS_MOTIONS, "Parent spectator routes and physical Soldier2 package")
    shutil.copyfile(package, pack/"00_dat"/SOLDIER)
    convert(Path(str(archive)+".xml"),"build-scene15")
    archive_sha = sha(archive)
    shutil.copy2(archive,fresh)
    require(sha(fresh) == archive_sha, "Independent final archive copy")
    convert(fresh,"reopen-scene15")
    actual = inventory(verify/"00_dat")
    expected = dict(original)
    expected[SOLDIER] = (package.stat().st_size,review["newFpkSha256"])
    require(actual == expected and physical_manifest(fresh,actual) == manifest, "All entry bytes, flags and order")
    require(sha(parent) == PARENT and sha(package) == actual[SOLDIER][1], "Immutable parent and reopened FPK")
    report = dict(status="PRIVATE_RECEIVER_CLEARANCE_ARCHIVE_VERIFIED",parentArchive=str(parent),parentSha256=PARENT,
                  candidate=str(archive),candidateSHA256=archive_sha,bytes=archive.stat().st_size,membersReopened=len(actual),
                  unchangedMembers=1988,allMemberOrdinalsExact=True,manifestFlagsPreserved=True,routeMember=route_name,
                  unchangedRouteBank=ROUTES,previousMotionBank=PREVIOUS_MOTIONS,inputFpkSha256=actual[SOLDIER][1],
                  acceptanceSha256=acceptance_sha,bodySha256=CLEARANCE_BODY,initialResources=admission,readBytes=budget,
                  nativeGameRun=False,installed=False)
    with (case/"ARCHIVE-BUILD.PRIVATE.json").open("x",encoding="utf-8") as dest:
        json.dump(report,dest,indent=2)
    print(archive_sha,archive.stat().st_size,"1,988 other members verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("project","parent_report","tool_manifest","acceptance","acceptance_sha","case"):
        parser.add_argument(name,type=str if name.endswith("_sha") else Path)
    build(**{key: value.resolve() if isinstance(value,Path) else value for key,value in vars(parser.parse_args()).items()})
