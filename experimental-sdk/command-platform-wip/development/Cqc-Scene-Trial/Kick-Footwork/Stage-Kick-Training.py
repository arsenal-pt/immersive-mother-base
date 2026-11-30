"""Stage the corrected kick, standing punch and grounded counter on the existing Command 1 controller."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import uuid


PARENT_MANIFEST = "33fc65c3d5bb6b10f1ec6ae5afec7d28bd4777555f273a8c5b24afa066b7be31"
PARENT_RECEIPT = "473f4d4dba8e342d7f0b1bc7baf6a3eae2f8eae5808fff4c04120ed20c37aef2"
PARENT_FPK = "07d7000131de636f35d2b4a91c85dc5dae23d2b81b7e9c9eada09d730ea22ded"
KICK_PROOF = "b35397c4ecd46a98bfb251cc2e96c0953437b63608e175e07d36d54b4dc0249e"
PUNCH_PROOF = "72e03ccf80efa11182882213c207ce86859a9d62deaa5289a72d4129dc58219f"
FOOTWORK_PROOF = "c13d6bf735e11dab898796f6796f82abe34b533d6552769298158387ea64f8b1"
CONTROLLER = "dfff5cab927795b2072de6ba5e24727accc96ad2c19b3a2c1c3e8271abd0547a"
VERSION = "1.0.0-scene.12"
ARCHIVE = "master/0/00.dat"


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def sha(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def write(path, data):
    with path.open("x", encoding="utf-8", newline="\n") as file:
        file.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def stage(parent, archive_report, bank_report, kick_report, output):
    require(not output.exists(), "Private training destination already exists")
    manifest_path = Path("installer/package-manifest.json")
    installer = Path("installer/install.py")
    engine_path = Path("installer/transaction_engine.py")
    require(sha(parent / manifest_path) == PARENT_MANIFEST and sha(parent / "SCENE-TRIAL-VERIFIED.json") == PARENT_RECEIPT,
            "Expected the reviewed standing-punch package")
    require(sha(parent / installer) == "5347384bd948068776729210f307b987c226c0e8b63c5859ba01b2a6d0326a12", "Installer identity")
    loader = runpy.run_path(str(parent / installer))
    engine = loader["load_engine"](parent / engine_path)
    _, manifest, original = loader["load_release"](engine, parent)
    require(manifest["version"] == "1.0.0-scene.11" and sha(parent / "scene-runtime.json") == manifest["sourceTreeSha256"],
            "Predecessor runtime")
    proofs = {"SCENE-REGRESSION.json": CONTROLLER, "FOOTWORK-QA.PRIVATE.json": FOOTWORK_PROOF,
              "PUNCH-QA.PRIVATE.json": PUNCH_PROOF}
    for name, pin in proofs.items():
        require(sha(parent / name) == pin, "Previous controller or animation review " + name)
    controller = read(parent / "SCENE-REGRESSION.json")
    expected = controller["luaSHA256"]
    require(len(expected) == 21 and set(expected) == set(original)
            and all(hashlib.sha256(data).hexdigest() == expected[name] for name, data in original.items()), "All 21 Lua scripts")
    bank, archive = read(bank_report), read(archive_report)
    bank_pin = sha(bank_report)
    require(sha(kick_report) == bank["pairedQaSha256"] == archive["pairedQaSha256"] == KICK_PROOF
            and bank["status"] == "PRIVATE_KICK_SOLDIER_BANK_VERIFIED" and bank["parentFpkSha256"] == PARENT_FPK
            and bank["unchangedMotionBodies"] == 1402 and len(bank["retainedPriorMotions"]) == 5, "Kick and prior motion results")
    require(archive["status"] == "PRIVATE_KICK_ARCHIVE_VERIFIED" and archive["bankReceiptSha256"] == bank_pin
            and archive["inputFpkSha256"] == bank["fpkSha256"] and archive["membersReopened"] == 1989
            and archive["unchangedMembers"] == 1988 and archive["allMemberOrdinalsExact"] and archive["manifestFlagsPreserved"]
            and archive["unchangedRouteBank"] == controller["routePackageSha256"], "Reopened archive contents")
    previous = manifest["localDependencies"][ARCHIVE]
    require(previous["sha256"] == archive["parentSha256"], "Previous game archive")
    required = dict(bytes=archive["bytes"], sha256=archive["candidateSHA256"])
    file = Path(archive["candidate"])
    with loader["readonly_dependency"](file) as source:
        observed = dict(bytes=file.stat().st_size, sha256=hashlib.file_digest(source, "sha256").hexdigest())
    require(observed == required and observed != previous, "Corrected game archive dependency")
    building = output.with_name("scene-12-stage-" + uuid.uuid4().hex)
    building.mkdir()
    for row in manifest["files"]:
        require(expected[row["target"]] == row["sha256"], "Staged source " + row["target"])
        target = building / row["source"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(original[row["target"]])
    (building / "installer").mkdir(exist_ok=True)
    for name in (installer, engine_path, "LICENSE", *proofs):
        shutil.copyfile(parent / name, building / name)
        require(sha(parent / name) == sha(building / name), "Copied source " + str(name))
    shutil.copyfile(kick_report, building / "KICK-QA.PRIVATE.json")
    require(sha(building / "KICK-QA.PRIVATE.json") == KICK_PROOF, "Copied kick evidence")
    manifest["localDependencies"][ARCHIVE] = required
    tree = dict(version=VERSION, parentSha256=PARENT_MANIFEST, archiveProofSha256=sha(archive_report),
                bankProofSha256=bank_pin, kickProofSha256=KICK_PROOF, punchProofSha256=PUNCH_PROOF,
                footworkProofSha256=FOOTWORK_PROOF, controllerProofSha256=CONTROLLER,
                files=manifest["files"], localDependencies=manifest["localDependencies"], nativeAcceptance=False)
    write(building / "scene-runtime.json", tree)
    manifest.update(version=VERSION, sourceTreeSha256=sha(building / "scene-runtime.json"))
    write(building / manifest_path, manifest)
    (building / "VERSION").write_text(VERSION + "\n", encoding="utf-8")
    (building / "README.md").write_text(
        "# Command 1 training\n\n"
        "Four Diamond Dogs soldiers train in two pairs. Use `cqc_kick_cycle`, `cqc_punch_counter` or "
        "`cqc_grounded_counter` at Command Platform 1. Each pair walks back to its marks and takes turns leading. "
        "Use `cqc_stop` to end the current drill. This private build includes revised foot plants in the kick and "
        "punch and a forward get-up in the grounded counter. In-game observation is pending.\n", encoding="utf-8")
    _, loaded, payload = loader["load_release"](engine, building)
    require(loaded == manifest and payload == original, "Final installer and all Lua payloads")
    report = dict(status="PRIVATE_KICK_DIAGNOSTIC_STAGED", version=VERSION, command="cqc_kick_cycle",
                  commands=["cqc_kick_cycle", "cqc_punch_counter", "cqc_grounded_counter"],
                  manifestSha256=sha(building / manifest_path), archiveSHA256=required["sha256"], archiveBytes=required["bytes"],
                  archiveFile=file.as_posix(), archiveProofSha256=sha(archive_report), bankReceipt=bank_pin,
                  kickReceipt=KICK_PROOF, punchReceipt=PUNCH_PROOF, footworkReceipt=FOOTWORK_PROOF,
                  controllerReceipt=CONTROLLER, parentManifest=PARENT_MANIFEST, unchangedLua=21,
                  parentArchivePinRejected=True, installed=False, nativeAccepted=False)
    write(building / "SCENE-TRIAL-VERIFIED.json", report)
    building.rename(output)
    print(VERSION, report["manifestSha256"], required["sha256"], "21 Lua files verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("parent", "archive_report", "bank_report", "kick_report", "output"):
        parser.add_argument(name, type=Path)
    stage(**{name: path.resolve() for name, path in vars(parser.parse_args()).items()})
