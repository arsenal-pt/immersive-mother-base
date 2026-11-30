#!/usr/bin/env python3
"""Bind the recorded Command trial to the reviewed crowd package without starting the game."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import runpy
import shutil


BASE_VERSION = "1.0.0-scene.20"
VERSION = "1.0.0-scene.21"
BASE_CASE = "E:/MGSV Modding/Private-Trials/sc20stations-20261120"
CASE = "E:/MGSV Modding/Private-Trials/sc21crowd-20261120"
BASE_PROOF = "0547df5c0f64414c62759803dad5c3644e34de0deac0d1a53b6687929353def0"
PROOF = "87c493b4f6b7854fed0d42a2453b687dd2923886d6498c91ad0bc8e2df6d077b"
BASE_MANIFEST = "c71e0b8e86fa7d13f4c5a812f1dad0e4b1e66ef164d60612e5e4ef0c7724059c"
BOUND_FILES = {
    "AUDIENCE-FOCUS.PRIVATE.json": "audienceFocusReceipt",
    "AUDIENCE-FOCUS-BASELINE.PRIVATE.json": "audienceFocusBaseline",
}
HELPERS = {
    "KICK-HANDOFF-MARKS.PRIVATE.json": "0883277d35b693a400437b826c4dbdde1e537ce6da70c3da70edf0a8879c1c43",
    "Review-Arm-Cycle-Session.py": "e85754785f8b6608317043dfd37ee2efbec87518144d922ad4aab99f3bb8c68b",
    "Review-Counter-Session.py": "391514641de829e116182574106f0ee48afdb233b4bce4888e28b5a643481e8e",
    "Review-Independent-Stations.py": "cb70ff26763f1d46eecdf631ef9f6950571413bcdeeaaed3d7c714a26f4cfe42",
    "Review-Kick-Session.py": "61170ea1713efc0a151c8935a03aaa8d75b72ca3cf4044172a6aa16b8bfe8bcb",
    "Review-Station-Kick.py": "b29598c03bfddd28f50026cfeb9a683e7d92d44f50aabcb434dcf1b610bee3c8",
    "Review-Station-Punch.py": "95bccf0f98ad9f26795710b27c0cd27ba08ea7e3a1d754c79ded2dbdf9867884",
    "Review-Walked-Punch-Session.py": "37539a6588fbe181a895bd9b4e05513615d4fe83d3c9dc1c9b4c106dffc2537a",
}


def checked(path, digest):
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"Reviewed input changed: {path}")
    return data


def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError("Source anchor differs: " + old[:90])
    return source.replace(old, new)


def launcher_text(folder, package, receipt):
    source = checked(folder / "Trial-Station-Clocks.py",
                     "bf326e19ba496e2e966cc354098ab78fd0c2e36a8724854dee050eeed11175e1").decode()
    source = source.replace(BASE_VERSION, VERSION)
    for before, after in (
        (BASE_CASE, CASE), (BASE_PROOF, PROOF), (BASE_MANIFEST, receipt["manifestSha256"]),
        ("PRIVATE_COMMAND_STATION_CLOCKS_STAGED", receipt["status"]),
        ('report["unchangedLua"] == 20 and report["changedLua"] == 1',
         'report["unchangedLua"] == 19 and report["changedLua"] == 2'),
    ):
        source = once(source, before, after)
    old_package = next(line for line in source.splitlines() if line.startswith("PACKAGE = Path("))
    source = once(source, old_package, "PACKAGE = Path(" + repr(package.as_posix()) + ")")
    anchor = '    read(PACKAGE / "STATION-CLOCKS.PRIVATE.json",report["stationClockReceipt"])'
    reads = [f"    read(PACKAGE / {name!r}, report[{field!r}])" for name, field in BOUND_FILES.items()]
    return once(source, anchor, "\n".join([anchor, *reads]))


def observer_text(folder, receipt):
    source = checked(folder / "Observe-Training.py",
                     "671bcc6d99c4595f7c62c40f987f95dda703692cfc27fcbcff6f0c8f39f8561b").decode()
    previous_versions = '"1.0.0-scene.20")'
    if source.count(previous_versions) != 15:
        raise ValueError("Unexpected previous observer version checks")
    source = source.replace(previous_versions, '"1.0.0-scene.20","1.0.0-scene.21")')
    source = once(source,'if manifest["version"] == "1.0.0-scene.20":',
                  'if manifest["version"] in ("1.0.0-scene.20", "1.0.0-scene.21"):')
    source = once(source, "package_version == '1.0.0-scene.20'",
                  "package_version in ('1.0.0-scene.20', '1.0.0-scene.21')")
    profile = dict(status=receipt["status"], manifest=receipt["manifestSha256"],
                   controller=receipt["controllerReceipt"], proof=PROOF)
    profile.update({field: receipt[field] for field in BOUND_FILES.values()})
    new_profile = f'PACKAGES[{VERSION!r}] = dict(PACKAGES[{BASE_VERSION!r}], case=Path({CASE!r}), **{profile!r})'
    source = once(source, "def check_payload(", new_profile + "\n\n\ndef check_payload(")
    anchor = "    controller = json.loads(proof_file.read_bytes())"
    validation = (f'    if manifest["version"] == {VERSION!r}:\n'
                  f'        for filename, key in {BOUND_FILES!r}.items():\n'
                  '            if sha(package / filename) != profile[key] or receipt[key] != profile[key]:\n'
                  '                raise ValueError("Crowd evidence differs at " + filename)\n')
    source = once(source, anchor, validation + anchor)
    return once(source, 'frame["stations"] = [dict(station=x["station"],',
                'frame["stations"] = [dict(station=x["station"], active=bool(x.get("active")),')


def prepare(source, package, output):
    receipt = json.loads(checked(package / "SCENE-TRIAL-VERIFIED.json", PROOF))
    if receipt["version"] != VERSION or receipt["parentManifest"] != BASE_MANIFEST:
        raise ValueError("Unexpected package lineage")
    launcher = launcher_text(source, package, receipt)
    observer = observer_text(source, receipt)
    compile(launcher, "Trial-Training-Crowd.py", "exec")
    compile(observer, "Observe-Training.py", "exec")
    for name, digest in HELPERS.items():
        checked(source / name, digest)
    output.mkdir(parents=True, exist_ok=False)
    for name in HELPERS:
        shutil.copyfile(source / name, output / name)
    trial = output / "Trial-Training-Crowd.py"
    obs = output / "Observe-Training.py"
    trial.write_bytes(launcher.encode())
    obs.write_bytes(observer.encode())
    _, _, _, _, manifest, originals, _ = runpy.run_path(str(trial))["load"]()
    monitor = runpy.run_path(str(obs))
    verified = monitor["check_payload"](package, package / "core/GameDir", Path(receipt["archiveFile"]))
    assert verified == receipt and manifest["version"] == VERSION and len(originals) == 21
    for technique in ("punch_counter", "kick_cycle"):
        reviewer = monitor["terminal_reviewer"](technique, monitor["VERSION"], package_version=VERSION)
        if not callable(reviewer):
            raise ValueError("Missing paired-station reviewer")
    result = dict(version=VERSION, packageProof=PROOF, manifest=receipt["manifestSha256"],
                  scripts=len(originals), archive=receipt["archiveSHA256"], case=CASE,
                  launcher=sha256(trial.read_bytes()).hexdigest(), observer=sha256(obs.read_bytes()).hexdigest(),
                  sharedHelpers=HELPERS, stage="private payload and observation tools validated",
                  recordedFields=["station.active", "station.round", "audience.member.station", "audience.member.observedPosition"],
                  installed=False, nativeFootage=False)
    (output / "HANDOFF-VERIFIED.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("source", "package", "output"):
        parser.add_argument("--" + option, required=True, type=Path)
    args = parser.parse_args()
    print(prepare(args.source.resolve(), args.package.resolve(), args.output.resolve())["stage"])
