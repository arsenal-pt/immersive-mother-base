"""Build the private game archive for the receiver's lifted step and compare its complete member list."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import time


PARENT = "4f5e8ed2c1b2a20b602b8886ec5877a3c5606270219700ab75b3faf2a36d24cd"
PARENT_REPORT = "124484df6edec0d6d026c9a19aa62677ca3382fced212e3820dbac400b7829c6"
STEP_PROOF = "3d967d2776b10dbaa1af31ad92f4d5fcef9bacb0d76ac8c98e084314a75e1150"
SOLDIER = "Assets/tpp/pack/soldier/common/Soldier2Common.fpk"
GIB = 1024**3


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def build(project, parent_report, bank_report, evidence, case):
    trials = Path("E:/MGSV Modding/Private-Trials").resolve()
    require(case.parent == trials and not case.exists(), "Choose an unused private archive directory")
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
    require(sha(parent_report) == PARENT_REPORT and sha(evidence) == STEP_PROOF, "Parent archive and motion proof")
    before = json.loads(parent_report.read_bytes())
    bank = json.loads(bank_report.read_bytes())
    parent, package = Path(before["candidate"]), Path(bank["fpkPath"])
    require(parent.resolve() == (trials / "sckick12-20261119/pack/00.dat").resolve() and before["candidateSHA256"] == PARENT
            and before["allMemberOrdinalsExact"] and before["manifestFlagsPreserved"], "Cumulative scene.12 game archive")
    require(bank["status"] == "PRIVATE_RECEIVER_STEP_BANK_VERIFIED" and bank["pairedQaSha256"] == STEP_PROOF
            and bank["parentFpkSha256"] == before["inputFpkSha256"] and bank["unchangedMotionBodies"] == 1402
            and len(bank["retainedPriorMotions"]) == 6 and bank["allSidecarsAndOffsetsExact"], "Reviewed receiver step and six earlier fixes")
    admission = reserve(case, True)
    require(sha(parent) == PARENT and sha(package) == bank["fpkSha256"] and package.stat().st_size == bank["fpkBytes"],
            "Physical parent or replacement differs")
    pins = Path(bank["archiveToolManifest"])
    require(sha(pins) == bank["archiveToolManifestSha256"] == "7e912c81c422e85cf7c3ebe1dd6e6854c2060bde00fcfbc4b54a614a70ef1d56",
            "Archive inspection dependencies")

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
    convert(archive, "open-scene12")
    original = inventory(pack / "00_dat")
    manifest = physical_manifest(archive, original)
    require(original[SOLDIER][1] == bank["parentFpkSha256"], "Original mounted Soldier2")
    shutil.copyfile(package, pack / "00_dat" / SOLDIER)
    convert(Path(str(archive) + ".xml"), "build-scene13")
    final = sha(archive)
    shutil.copy2(archive, fresh)
    require(sha(fresh) == final, "Independent final archive copy")
    convert(fresh, "reopen-scene13")
    actual = inventory(verify / "00_dat")
    expected = dict(original)
    expected[SOLDIER] = (package.stat().st_size, bank["fpkSha256"])
    require(actual == expected and physical_manifest(fresh, actual) == manifest, "Physical members, flags and order")
    route_sha = before["unchangedRouteBank"]
    require(sum(d == route_sha for _, d in actual.values()) == 1, "Reviewed Command route bank")
    require(sha(parent) == PARENT and sha(package) == bank["fpkSha256"], "Unchanged input packages")
    report = dict(status="PRIVATE_RECEIVER_STEP_ARCHIVE_VERIFIED", parentArchive=str(parent), parentSha256=PARENT,
                  candidate=str(archive), candidateSHA256=final, bytes=archive.stat().st_size, inputFpkSha256=bank["fpkSha256"],
                  bankReceiptSha256=sha(bank_report), pairedQaSha256=STEP_PROOF, membersReopened=len(actual),
                  unchangedMembers=1988, allMemberOrdinalsExact=True, manifestFlagsPreserved=True, unchangedRouteBank=route_sha,
                  retainedPriorMotions=bank["retainedPriorMotions"], archiveToolManifest=str(pins),
                  archiveToolManifestSha256=bank["archiveToolManifestSha256"], initialResources=admission,
                  readBytes=budget, nativeGameRun=False, installed=False)
    (case / "ARCHIVE-BUILD.PRIVATE.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(final, archive.stat().st_size, "1,988 other members verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("project", "parent_report", "bank_report", "evidence", "case"):
        parser.add_argument(name, type=Path)
    build(**{name: path.resolve() for name, path in vars(parser.parse_args()).items()})
