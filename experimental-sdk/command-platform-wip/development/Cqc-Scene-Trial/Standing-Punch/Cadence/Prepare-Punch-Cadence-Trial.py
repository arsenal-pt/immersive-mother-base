"""Bind the private installer and gameplay observer to the accepted standing-punch trial."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy

PARENT_VERSION = "1.0.0-scene.18"
VERSION = "1.0.0-scene.19"
PARENT_MANIFEST = "8a3005374cf8bb332e3dd5c9617b52ddc6285d2ee75a1fe5cbcfa9ab828503ca"
PARENT_REPORT = "ca20c086dcbab050c1a1fb3ca0856cb97226e19857d90d98d6b3833f761cefb2"
PARENT_DRIVER = "92f00230769858965edd3466b65566676cb3271470487d5e2b1ef4723e8c3049"
PARENT_OBSERVER = "3f55b6b2aaac68321f508ede2871b285205f63b3f3495842c014f2a8faa78367"
PARENT_STATUS = "PRIVATE_FOUR_DRILL_SHIFT_STAGED"
STATUS = "PRIVATE_COMMAND_PUNCH_CADENCE_STAGED"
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

def prepare(parent, package, destination):
    baseline = parent.parent / "scene.18"
    assert sha(baseline / "installer/package-manifest.json") == PARENT_MANIFEST
    assert sha(baseline / "SCENE-TRIAL-VERIFIED.json") == PARENT_REPORT
    assert sha(parent / "Trial-Command-Shift.py") == PARENT_DRIVER
    assert sha(parent / "Observe-Training.py") == PARENT_OBSERVER
    proof_file = package / "SCENE-TRIAL-VERIFIED.json"
    proof = json.loads(proof_file.read_bytes())
    manifest_sha = sha(package / "installer/package-manifest.json")
    assert proof["status"] == STATUS and proof["version"] == VERSION
    assert proof["manifestSha256"] == manifest_sha and proof["parentManifest"] == PARENT_MANIFEST
    assert proof["punchCadenceReceipt"] == sha(package / "PUNCH-CADENCE.PRIVATE.json")
    assert sha(package / "SHIFT-TRAINING.PRIVATE.json") == proof["shiftTrainingReceipt"]
    assert (proof["changedLua"], proof["unchangedLua"], proof["archiveReusedFromParent"]) == (1, 20, True)
    destination.mkdir(parents=True, exist_ok=True)
    driver = (parent / "Trial-Command-Shift.py").read_text(encoding="utf-8")
    for before, after in [
        ("sc18shiftplay-20261119", "sc19punchplay-20261119"),
        ("PACKAGE = Path("+repr(baseline.resolve().as_posix())+")", "PACKAGE = Path("+repr(package.resolve().as_posix())+")"),
        (PARENT_MANIFEST, manifest_sha), (PARENT_REPORT, sha(proof_file)),
        (PARENT_STATUS, STATUS), (PARENT_VERSION, VERSION),
        ('report["unchangedLua"] == 19 and report["changedLua"] == 2',
         'report["unchangedLua"] == 20 and report["changedLua"] == 1'),
        ('    read(PACKAGE / "SHIFT-TRAINING.PRIVATE.json",report["shiftTrainingReceipt"])',
         '    read(PACKAGE / "PUNCH-CADENCE.PRIVATE.json",report["punchCadenceReceipt"])\n'
         '    read(PACKAGE / "SHIFT-TRAINING.PRIVATE.json",report["shiftTrainingReceipt"])'),
    ]:
        driver = replace_once(driver, before, after)
    driver_file = destination / "Trial-Command-Punch-Cadence.py"
    compile(driver, str(driver_file), "exec")
    emit(driver_file, driver.encode("utf-8"))

    observer = (parent / "Observe-Training.py").read_text(encoding="utf-8")
    parent_profile = runpy.run_path(str(parent / "Observe-Training.py"))["PACKAGES"][PARENT_VERSION]
    profile = dict(parent_profile, case=Path("E:/MGSV Modding/Private-Trials/sc19punchplay-20261119"),
                   status=STATUS, manifest=manifest_sha, controller=proof["controllerReceipt"],
                   proof=sha(proof_file), punchCadenceReceipt=proof["punchCadenceReceipt"])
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
    observer = replace_once(observer, 'if version == "'+PARENT_VERSION+'":',
                            'if version in ("'+PARENT_VERSION+'","'+VERSION+'"):')
    anchor = "    controller = json.loads(proof_file.read_bytes())"
    observer = replace_once(observer, anchor,
        '    if manifest["version"] == "'+VERSION+'":\n'
        '        if sha(package/"PUNCH-CADENCE.PRIVATE.json") != profile["punchCadenceReceipt"] or receipt["punchCadenceReceipt"] != profile["punchCadenceReceipt"]:\n'
        '            raise ValueError("Standing-punch timing receipt differs")\n'+anchor)
    source = destination / "Observe-Training.py"
    compile(observer, str(source), "exec")
    for name in SUPPORT:
        emit(destination/name, (parent/name).read_bytes())
    emit(source, observer.encode("utf-8"))
    checked = runpy.run_path(str(source))
    assert checked["check_payload"](package, package/"core/GameDir", Path(proof["archiveFile"])) == proof
    for scene in ("arm_check_cycle","punch_counter","kick_cycle","grounded_counter"):
        assert callable(checked["terminal_reviewer"](scene, proof["nativeControllerVersion"], destination/SUPPORT[-1]))
    packet = {"version":VERSION, "manifestSha256":manifest_sha, "stagedProofSha256":sha(proof_file),
              "driverSha256":sha(driver_file), "observerSha256":sha(source), "stagedPayloadChecked":True,
              "liveInstallChecked":False, "nativeGameplay":False, "support":{name:sha(destination/name) for name in SUPPORT}}
    emit(destination/"OBSERVER-READY.PRIVATE.json", json.dumps(packet, indent=2).encode())
    print(VERSION, "staged payload and four terminal reviewers verified")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("parent", "package", "destination"):
        parser.add_argument(name, type=Path)
    prepare(**vars(parser.parse_args()))
