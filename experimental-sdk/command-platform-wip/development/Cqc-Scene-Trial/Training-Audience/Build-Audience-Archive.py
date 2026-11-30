"""Repack the private Command route bank and verify the complete ordered game archive."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import time


PARENT = "03221f9a62b4cff31437c75db6e8fc7d9028c36d6bcbb02433f7e583fcc9050a"
PARENT_REPORT = "a57f7bc0a59c38da70d0a81a7d723d496040b0dee572a5092fc75124deb2f218"
PREVIOUS_ROUTES = "b4214a4e8361b5f43b992ac2fe752d853f32fb72d12bc5f69df050ca7b1414cf"
SEATS = "982e4b8b89db6442259f6840afcd3e0a9c8aca1bb0ff019f300d2dbade6a1081"
SOLDIER = "Assets/tpp/pack/soldier/common/Soldier2Common.fpk"
GIB = 1024**3


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def build(project, parent_report, package, seats, route_report, route_report_sha, route_fpk_sha, case):
    trials = Path("E:/MGSV Modding/Private-Trials").resolve()
    j_trials = Path("J:/MGSV-Animation-Library/_workflow/motherbase-native-repair-20261109").resolve()
    require(case in (trials/"scwatch14-20261119", j_trials/"scwatch14-20261119") and not case.exists(),
            "Choose the fresh private audience archive directory")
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
    require(sha(parent_report) == PARENT_REPORT and sha(seats) == SEATS, "Original archive and four actual marks")
    before = json.loads(parent_report.read_bytes())
    parent = Path(before["candidate"])
    require(parent.resolve() == (trials / "screturn13-20261119/pack/00.dat").resolve()
            and before["candidateSHA256"] == PARENT and before["unchangedRouteBank"] == PREVIOUS_ROUTES
            and before["membersReopened"] == 1989 and before["allMemberOrdinalsExact"] and before["manifestFlagsPreserved"],
            "Reviewed scene.13 archive")
    require(sha(route_report) == route_report_sha and sha(package) == route_fpk_sha and route_fpk_sha != PREVIOUS_ROUTES,
            "Selected route proof and physical replacement")
    with route_report.open(encoding="utf-8-sig") as stream:
        route_review = json.load(stream)
    require(route_report_sha == "f7241e472928e9c19d66072e3300db7cd631759133bd1023b980904a5f727b88" and route_fpk_sha == "16d3779a26d0244101d8987e5e650ef29352f0fc0a339f355ef893004d130b4b"
            and route_review["candidateFPK"]["sha256"] == route_fpk_sha and route_review["seats"]["sha256"] == SEATS
            and route_review["sourceRoutes"] == 732 and route_review["candidateRoutes"] == 740
            and route_review["all740RoutesIndependentlyReopened"] and route_review["allEightNewRecordsIndependentlyVerified"]
            and route_review["existingOrdinalsAndFloatBitsExact"] and route_review["existingEventsAndRawTimingExact"]
            and route_review["sourceFPKControlExact"] and route_review["physicalFPKReopened"], "Reopened original and new routes")
    admission = reserve(case, True)
    require(sha(parent) == PARENT and package.stat().st_size < 256 * 1024, "Physical parent or route bank differs")
    pins = Path(before["archiveToolManifest"])
    require(sha(pins) == before["archiveToolManifestSha256"] == "7e912c81c422e85cf7c3ebe1dd6e6854c2060bde00fcfbc4b54a614a70ef1d56",
            "Archive tool dependencies")

    def inventory(folder):
        files = [f for f in folder.rglob("*") if f.is_file()]
        require(len(files) == 1989 and sum(f.stat().st_size for f in files) < 2 * GIB, "Unpacked archive extent")
        return {f.relative_to(folder).as_posix(): (f.stat().st_size, sha(f)) for f in files}

    case.mkdir()
    pack, verify, tools, temp = (case / name for name in ("pack", "verify", "tools", "temp"))
    for folder in (pack, verify, tools, temp):
        folder.mkdir()
    for row in json.loads(pins.read_bytes())["files"]:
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
    convert(archive, "open-scene13")
    original = inventory(pack / "00_dat")
    manifest = physical_manifest(archive, original)
    names = [name for name, (_, digest) in original.items() if digest == PREVIOUS_ROUTES]
    require(len(names) == 1 and names[0] == "3f5b15890f88e.fpk", "Original training route bank")
    route_name = names[0]
    require(manifest[2][1610][0] == route_name and dict(manifest[2][1610][1])["Hash"] == route_review["sourceQarIdentity"]["hash"]
            and original[SOLDIER][1] == before["inputFpkSha256"],
            "Physical route ordinal and complete motion archive")
    shutil.copyfile(package, pack / "00_dat" / route_name)
    convert(Path(str(archive) + ".xml"), "build-scene14")
    final = sha(archive)
    shutil.copy2(archive, fresh)
    require(sha(fresh) == final, "Independent final archive copy")
    convert(fresh, "reopen-scene14")
    actual = inventory(verify / "00_dat")
    expected = dict(original)
    expected[route_name] = (package.stat().st_size, route_fpk_sha)
    require(actual == expected and physical_manifest(fresh, actual) == manifest, "Physical members, flags and order")
    require(actual[SOLDIER] == original[SOLDIER] and sha(parent) == PARENT and sha(package) == route_fpk_sha,
            "Preserved .13 fighter motions and immutable sources")
    report = dict(status="PRIVATE_TRAINING_AUDIENCE_ARCHIVE_VERIFIED", parentArchive=str(parent), parentSha256=PARENT,
                  candidate=str(archive), candidateSHA256=final, bytes=archive.stat().st_size, routeOrdinal=1610,
                  routeMember=route_name, virtualRoutePath=route_review["sourceQarIdentity"]["namedPath"], previousRouteSHA256=PREVIOUS_ROUTES, routeSHA256=route_fpk_sha,
                  seatSHA256=SEATS, routeProofSHA256=route_report_sha, unchangedMotionBank=actual[SOLDIER][1],
                  membersReopened=len(actual), unchangedMembers=1988, allMemberOrdinalsExact=True,
                  manifestFlagsPreserved=True, initialResources=admission, readBytes=budget, nativeGameRun=False, installed=False)
    (case / "ARCHIVE-BUILD.PRIVATE.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(final, archive.stat().st_size, "1,988 other members verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("project", "parent_report", "package", "seats", "route_report", "route_report_sha", "route_fpk_sha", "case"):
        parser.add_argument(name, type=str if name.endswith("_sha") else Path)
    build(**{key: value.resolve() if isinstance(value, Path) else value for key, value in vars(parser.parse_args()).items()})
