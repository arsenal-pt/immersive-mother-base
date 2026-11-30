"""Bind the private installer and gameplay observer to the independent-station trial."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy

PARENT_VERSION = "1.0.0-scene.19"
VERSION = "1.0.0-scene.20"
PARENT_MANIFEST = "db5f39b29e2505eb0e45eaab15b46dce2af8c06407069657a9fa21ff40c48b99"
PARENT_REPORT = "90641d75fe7ef69f794984e075a5e140d2f403209c8669ea7bb1ef0e4950337a"
PARENT_DRIVER = "9ec756ba917dc3f2a337e9e5733178692e516f168f5859d0f1a6d719827f1dd5"
PARENT_OBSERVER = "530e898aa1ff56f469af95a7dec92988619c3d3ee234f02258b9440f43c4d81d"
PARENT_STATUS = "PRIVATE_COMMAND_PUNCH_CADENCE_STAGED"
STATUS = "PRIVATE_COMMAND_STATION_CLOCKS_STAGED"
SUPPORT = ("Review-Arm-Cycle-Session.py", "Review-Counter-Session.py", "Review-Kick-Session.py",
           "Review-Walked-Punch-Session.py", "KICK-HANDOFF-MARKS.PRIVATE.json")

def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def replace_once(source, before, after):
    if source.count(before) != 1:
        raise ValueError("Unexpected parent source near " + before)
    return source.replace(before, after)

def emit(path, data):
    if path.exists():
        if path.read_bytes() != data:
            raise FileExistsError(path)
        return
    with path.open("xb") as f:
        f.write(data)

def prepare(parent, package, reviews, destination):
    baseline = parent.parent / "scene.19"
    assert sha(baseline / "installer/package-manifest.json") == PARENT_MANIFEST
    assert sha(baseline / "SCENE-TRIAL-VERIFIED.json") == PARENT_REPORT
    assert sha(parent / "Trial-Command-Punch-Cadence.py") == PARENT_DRIVER
    assert sha(parent / "Observe-Training.py") == PARENT_OBSERVER
    proof_file = package / "SCENE-TRIAL-VERIFIED.json"
    proof = json.loads(proof_file.read_bytes())
    manifest_sha = sha(package / "installer/package-manifest.json")
    assert proof["status"] == STATUS and proof["version"] == VERSION
    assert proof["manifestSha256"] == manifest_sha and proof["parentManifest"] == PARENT_MANIFEST
    acceptance = json.loads((package / "STATION-CLOCKS.PRIVATE.json").read_bytes())
    assert proof["stationClockReceipt"] == sha(package / "STATION-CLOCKS.PRIVATE.json")
    assert proof["punchCadenceReceipt"] == sha(package / "PUNCH-CADENCE.PRIVATE.json")
    assert sha(package / "SHIFT-TRAINING.PRIVATE.json") == proof["shiftTrainingReceipt"]
    assert (proof["changedLua"], proof["unchangedLua"], proof["archiveReusedFromParent"]) == (1, 20, True)
    destination.mkdir(parents=True, exist_ok=True)
    driver = (parent / "Trial-Command-Punch-Cadence.py").read_text(encoding="utf-8")
    for before, after in [
        ("sc19punchplay-20261119", "sc20stations-20261120"),
        ("PACKAGE = Path("+repr(baseline.resolve().as_posix())+")", "PACKAGE = Path("+repr(package.resolve().as_posix())+")"),
        (PARENT_MANIFEST, manifest_sha), (PARENT_REPORT, sha(proof_file)),
        (PARENT_STATUS, STATUS), (PARENT_VERSION, VERSION),
        ('    read(PACKAGE / "PUNCH-CADENCE.PRIVATE.json",report["punchCadenceReceipt"])',
         '    read(PACKAGE / "STATION-CLOCKS.PRIVATE.json",report["stationClockReceipt"])\n'
         '    read(PACKAGE / "PUNCH-CADENCE.PRIVATE.json",report["punchCadenceReceipt"])'),
    ]:
        driver = replace_once(driver, before, after)
    driver_file = destination / "Trial-Station-Clocks.py"
    compile(driver, str(driver_file), "exec")
    emit(driver_file, driver.encode("utf-8"))

    observer = (parent / "Observe-Training.py").read_text(encoding="utf-8")
    parent_profile = runpy.run_path(str(parent / "Observe-Training.py"))["PACKAGES"][PARENT_VERSION]
    profile = dict(parent_profile, case=Path("E:/MGSV Modding/Private-Trials/sc20stations-20261120"),
                   status=STATUS, manifest=manifest_sha, controller=proof["controllerReceipt"],
                   proof=sha(proof_file), stationClockReceipt=proof["stationClockReceipt"])
    lines = [f'    "{VERSION}": {{']
    for key, value in profile.items():
        literal = f"Path({value.as_posix()!r})" if key == "case" else repr(value)
        lines.append(f"        {key!r}: {literal},")
    lines.append("    },")
    observer = replace_once(observer, "PACKAGES = {", "PACKAGES = {\n"+"\n".join(lines))
    previous_end = '"'+PARENT_VERSION+'")'
    assert observer.count(previous_end) >= 10
    observer = observer.replace(previous_end, '"'+PARENT_VERSION+'","'+VERSION+'")')
    observer = replace_once(observer, 'if manifest["version"] == "'+PARENT_VERSION+'":',
                            'if manifest["version"] in ("'+PARENT_VERSION+'","'+VERSION+'"):')
    # The public observer already admits rehearsal classes by its version list.
    anchor = "    controller = json.loads(proof_file.read_bytes())"
    observer = replace_once(observer, anchor,
        '    if manifest["version"] == "'+VERSION+'":\n'
        '        if sha(package/"STATION-CLOCKS.PRIVATE.json") != profile["stationClockReceipt"] or receipt["stationClockReceipt"] != profile["stationClockReceipt"]:\n'
        '            raise ValueError("Independent station receipt differs")\n'+anchor)
    review_files = ("Review-Independent-Stations.py", "Review-Station-Punch.py", "Review-Station-Kick.py")
    review_hashes = {n: sha(reviews/n) for n in review_files}
    assert review_hashes == acceptance["reviewerSHA256"]
    observer = replace_once(observer,
        'def terminal_reviewer(technique, controller, kick_profile=None):',
        'def terminal_reviewer(technique, controller, kick_profile=None, package_version=None):')
    marker = '    if technique == "arm_check_cycle":\n        source = '
    group_binding = (
        f'    if package_version == {VERSION!r} and technique in ("punch_counter","kick_cycle"):\n'
        '        folder = Path(__file__).resolve().parent\n'
        f'        hashes = {review_hashes!r}\n'
        '        if any(sha(folder/name) != digest for name,digest in hashes.items()):\n'
        '            raise ValueError("Independent station reviewer differs")\n'
        '        marks = Path(kick_profile) if kick_profile else folder/"KICK-HANDOFF-MARKS.PRIVATE.json"\n'
        '        if sha(marks) != "0883277d35b693a400437b826c4dbdde1e537ce6da70c3da70edf0a8879c1c43":\n'
        '            raise ValueError("Kick station profile differs")\n'
        '        bind = runpy.run_path(str(folder/"Review-Independent-Stations.py"))["bind"]\n'
        '        return bind(controller, technique, folder/"Review-Station-Punch.py",\n'
        '                    folder/"Review-Station-Kick.py", json.loads(marks.read_bytes()))\n'
    )
    observer = replace_once(observer, marker, group_binding+marker)
    observer = replace_once(observer,'review = terminal_reviewer(technique, controller, kick_profile)',
                             'review = terminal_reviewer(technique, controller, kick_profile, version)')
    observer = replace_once(observer,'if technique == "arm_check_cycle" and arm_original is None:',
                             'if hasattr(review,"capture_original") and arm_original is None:')
    observer = replace_once(observer,'result["originalArmParticipants"] = arm_original',
                             'result["originalArmParticipants" if technique=="arm_check_cycle" else "originalStationParticipants"] = arm_original')
    observer = replace_once(observer,'review(last, epoch, arm_original) if technique == "arm_check_cycle" else review(last, epoch)',
                             'review(last, epoch, arm_original) if hasattr(review,"capture_original") else review(last, epoch)')
    observer = replace_once(observer, '                    stream.write(json.dumps(frame)+"\\n")',
        '                    if a.get("stationClock") == "independent-pairs-v1":\n'
        '                        frame["stations"] = [dict(station=x["station"], **{k:(x.get("active") or x["last"]).get(k) for k in ("epoch","state","round","completedRounds")}) for x in a["pairSessions"]]\n'
        '                    stream.write(json.dumps(frame)+"\\n")')
    for name in review_files:
        emit(destination/name, (reviews/name).read_bytes())
    source = destination / "Observe-Training.py"
    compile(observer, str(source), "exec")
    for name in SUPPORT:
        emit(destination/name, (parent/name).read_bytes())
    emit(source, observer.encode("utf-8"))
    checked = runpy.run_path(str(source))
    assert checked["check_payload"](package, package/"core/GameDir", Path(proof["archiveFile"])) == proof
    for scene in ("arm_check_cycle","punch_counter","kick_cycle","grounded_counter"):
        assert callable(checked["terminal_reviewer"](scene, proof["nativeControllerVersion"], destination/SUPPORT[-1], VERSION))
    packet = {"version":VERSION, "manifestSha256":manifest_sha, "stagedProofSha256":sha(proof_file),
              "driverSha256":sha(driver_file), "observerSha256":sha(source), "stagedPayloadChecked":True,
              "liveInstallChecked":False, "nativeGameplay":False, "support":{name:sha(destination/name) for name in (*SUPPORT,*review_files)}}
    emit(destination/"OBSERVER-READY.PRIVATE.json", json.dumps(packet, indent=2).encode())
    print(VERSION, "staged payload and four terminal reviewers verified")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("parent", "package", "reviews", "destination"):
        parser.add_argument(name, type=Path)
    prepare(**vars(parser.parse_args()))
