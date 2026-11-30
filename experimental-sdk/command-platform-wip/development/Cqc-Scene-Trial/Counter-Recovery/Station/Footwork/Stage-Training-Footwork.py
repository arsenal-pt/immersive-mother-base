"""Stage the private planted-foot drill using its reviewed counter controller and motion archive."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import uuid

PARENT = "a41bc8d976d77ec8b062e5d0d98261d2c3c207ccbd0c35faa6ac5b6ab54fb380"
CONTROLLER = "dfff5cab927795b2072de6ba5e24727accc96ad2c19b3a2c1c3e8271abd0547a"
QA = "c13d6bf735e11dab898796f6796f82abe34b533d6552769298158387ea64f8b1"
BANK = "7f1cb990c7001b52152ecee36903aa0b67605e4ee454abd628155bc16703a429"
VERSION = "1.0.0-scene.10"
ARCHIVE_TARGET = "master/0/00.dat"


def file_hash(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def need(ok, detail):
    if not ok:
        raise ValueError(detail)


def read(path):
    return json.loads(path.read_bytes())


def write_new(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as output:
        output.write(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def check_dependency(required, observed):
    need(observed == required, "Private archive differs from the staged dependency")


def stage(parent, archive_path, bank_path, ground_path, out):
    need(not out.exists(), "Choose a new private trial destination")
    manifest_path = Path("installer/package-manifest.json")
    installer_path = Path("installer/install.py")
    engine_path = Path("installer/transaction_engine.py")
    need(file_hash(parent/manifest_path) == PARENT, "Reviewed parent package")
    need(file_hash(parent/installer_path) == "5347384bd948068776729210f307b987c226c0e8b63c5859ba01b2a6d0326a12", "Reviewed installer")
    loader = runpy.run_path(str(parent/installer_path))
    engine = loader["load_engine"](parent/engine_path)
    _, manifest, original = loader["load_release"](engine, parent)
    need(manifest["version"] == "1.0.0-scene.9" and len(original) == 21, "Parent runtime")
    need(file_hash(parent/"scene-runtime.json") == manifest["sourceTreeSha256"], "Parent source tree receipt")
    need(file_hash(parent/"SCENE-REGRESSION.json") == CONTROLLER, "Counter controller receipt")
    controller = read(parent/"SCENE-REGRESSION.json")
    need(file_hash(ground_path) == QA and file_hash(bank_path) == BANK, "Reviewed packed footwork")
    ground, bank, archive = read(ground_path), read(bank_path), read(archive_path)
    need(ground["status"] == "QUALIFIED_PRIVATE_FOOTWORK" and not ground["failureReasons"], "Shoe contact result")
    need(bank["status"] == "PRIVATE_FOOTWORK_SOLDIER_BANK_VERIFIED" and bank["groundQaSha256"] == QA
         and bank["verifiedEntries"] == 1403 and bank["unchangedMotionBodies"] == 1400, "Mount and motion contents")
    need(archive["status"] == "PRIVATE_FOOTWORK_ARCHIVE_VERIFIED" and archive["bankReceiptSha256"] == BANK
         and archive["footworkQaSha256"] == QA and archive["inputFpkSha256"] == bank["fpkSha256"]
         and archive["membersReopened"] == 1989 and archive["unchangedMembers"] == 1988
         and archive["allMemberOrdinalsExact"] and archive["manifestFlagsPreserved"], "Physical archive conservation")
    need(controller["routePackageSha256"] == archive["unchangedRouteBank"]
         and controller["soldierPackageSha256"] == bank["parentFpkSha256"], "Parent motion and route baseline")
    previous = manifest["localDependencies"][ARCHIVE_TARGET]
    need(previous["sha256"] == archive["parentSha256"], "Predecessor archive dependency")
    required = dict(bytes=archive["bytes"], sha256=archive["candidateSHA256"])
    private_archive = Path(archive["candidate"])
    with loader["readonly_dependency"](private_archive) as stream:
        observed = dict(bytes=private_archive.stat().st_size, sha256=hashlib.file_digest(stream, "sha256").hexdigest())
        check_dependency(required, observed)
        try:
            check_dependency(previous, observed)
        except ValueError:
            wrong_archive_rejected = True
        else:
            raise ValueError("The parent archive pin admitted the corrected motion set")
    building = out.with_name("scene-10-stage-" + uuid.uuid4().hex)
    building.mkdir()
    content_hashes = controller["luaSHA256"]
    need(set(content_hashes) == set(original), "Complete 21-file controller evidence")
    for row in manifest["files"]:
        data = original[row["target"]]
        need(hashlib.sha256(data).hexdigest() == content_hashes[row["target"]] == row["sha256"], row["target"])
        target = building/row["source"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    (building/"installer").mkdir(exist_ok=True)
    for name in (installer_path, engine_path, "LICENSE", "SCENE-REGRESSION.json"):
        shutil.copyfile(parent/name, building/name)
        need(file_hash(parent/name) == file_hash(building/name), "Copied " + str(name))
    shutil.copyfile(ground_path, building/"FOOTWORK-QA.PRIVATE.json")
    manifest["localDependencies"][ARCHIVE_TARGET] = required
    tree = dict(version=VERSION, parentSha256=PARENT, archiveProofSha256=file_hash(archive_path),
                bankProofSha256=BANK, footworkProofSha256=QA, controllerProofSha256=CONTROLLER,
                files=manifest["files"], localDependencies=manifest["localDependencies"], nativeAcceptance=False)
    write_new(building/"scene-runtime.json", tree)
    manifest.update(version=VERSION, sourceTreeSha256=file_hash(building/"scene-runtime.json"))
    write_new(building/manifest_path, manifest)
    (building/"VERSION").write_text(VERSION + "\n", encoding="utf-8")
    (building/"README.md").write_text(
        "# Command 1 counter training\n\n"
        "This private trial pairs four ordinary soldiers on the Command 1 training marks. "
        "Use \u0060cqc_grounded_counter\u0060 to start the drill and \u0060cqc_stop\u0060 to end it. "
        "Each pair has its own timing and trades roles by walking. The previous controller and routes accompany three revised soldier motions.\n\n"
        "The fitted boot contacts and four forward rounds were checked on the decoded soldier rigs. "
        "The remaining check is to watch both pairs at Command 1 through their swaps, recovery and return to duty on the current save.\n",
        encoding="utf-8")
    _, loaded, payload = loader["load_release"](engine, building)
    need(loaded == manifest and payload == original and len(payload) == 21, "Installer reopens the reviewed data")
    report = dict(status="PRIVATE_FOOTWORK_DIAGNOSTIC_STAGED", version=VERSION, command="cqc_grounded_counter",
                  manifestSha256=file_hash(building/manifest_path), archiveSHA256=required["sha256"], archiveBytes=required["bytes"],
                  archiveFile=private_archive.as_posix(), archiveProofSha256=file_hash(archive_path), bankReceipt=BANK,
                  footworkReceipt=QA, controllerReceipt=CONTROLLER, parentManifest=PARENT, unchangedLua=21,
                  parentArchivePinRejected=wrong_archive_rejected, nativeAccepted=False, installed=False)
    write_new(building/"SCENE-TRIAL-VERIFIED.json", report)
    building.rename(out)
    print(VERSION, report["manifestSha256"], report["archiveSHA256"], "21 Lua scripts matched")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("parent", "archive_path", "bank_path", "ground_path", "out"):
        parser.add_argument(name, type=Path)
    stage(**vars(parser.parse_args()))
