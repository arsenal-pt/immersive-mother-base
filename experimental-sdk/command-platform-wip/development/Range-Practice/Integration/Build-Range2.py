"""Build only the private 23-Lua bundle and a loose, inert three-file overlay."""
from pathlib import Path
from types import ModuleType
import hashlib
import importlib.util
import json

CASE = Path(__file__).resolve().parent
N = CASE.parent
BASE = N / "imb-command-range-observation-20261120/range.1"
BODY = N / "imb-owned-range-board-controller-20261120/NlabOwnedRangeBoard.lua"
PACK_RECEIPT = N / "imb-command-range-board-pack-r2-20261120/CLOSED-BOARD-PACK.PRIVATE.json"
OUT = CASE / "range.2"
VERSION = "1.0.0-range.2"
NEW_TARGET = "mod/modules/NlabOwnedRangeBoard.lua"

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")

def wrapper(path):
    module = ModuleType("private_range_installer")
    module.__file__ = str(path)
    exec(compile(path.read_bytes(), str(path), "exec"), module.__dict__)
    return module

def main():
    assert sha(BASE / "installer/package-manifest.json") == "8f950b54f9c638b02f6851336b3c3112485852caa27c997a70b22827a38ac6d7"
    assert sha(BASE / "installer/install.py") == "3d1127b60fb9ba89848242da71d2843e31697239bf48c70a68e50b0c3962bc16"
    assert sha(BODY) == "ddeb356cda757009579d81a12c6c65e3d22efb75e24d1fd58b278a4b23a73243"
    assert sha(PACK_RECEIPT) == "3331e230f58a4d404df7deb18259c2b7e22632ce4ed845b56baa66128e4233d7"
    base_installer = wrapper(BASE / "installer/install.py")
    base_engine = base_installer.load_engine(BASE / "installer/transaction_engine.py")
    _, manifest, payload = base_installer.load_release(base_engine, BASE)
    assert len(payload) == 22

    OUT.mkdir(exist_ok=False)
    (OUT / "installer").mkdir()
    for name in ["install.py", "transaction_engine.py"]:
        (OUT / "installer" / name).write_bytes((BASE / "installer" / name).read_bytes())
    (OUT / "LICENSE").write_bytes((BASE / "LICENSE").read_bytes())
    for entry in manifest["files"]:
        target = OUT / entry["source"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload[entry["target"]])

    body = BODY.read_bytes()
    addition = (CASE / "Inert-Range-Overlay.lua").read_bytes()
    eol = b"\r\n" if b"\r\nreturn this\r\n" in body else b"\n"
    anchor = eol + b"return this" + eol
    assert body.count(anchor) == 1
    candidate = body.replace(anchor, eol + addition + anchor)
    # Exact inverse: the accepted source remains intact, rather than reauthored.
    assert candidate.replace(eol + addition + anchor, anchor) == body
    own_source = "core/GameDir/" + NEW_TARGET
    own_path = OUT / own_source
    own_path.write_bytes(candidate)
    rows = list(manifest["files"]) + [{
        "target": NEW_TARGET, "source": own_source,
        "sha256": sha(own_path), "size": len(candidate),
    }]
    rows.sort(key=lambda row: row["target"])

    pack = json.loads(PACK_RECEIPT.read_text(encoding="utf-8-sig"))
    loose = []
    for key, extension in [("candidateFPK", "fpk"), ("candidateFPKD", "fpkd"), ("candidatePFTXS", "pftxs")]:
        item = pack[key]
        source = Path(item["path"])
        assert source.suffix == "." + extension
        assert source.stat().st_size == item["bytes"] and sha(source) == item["sha256"]
        game_path = pack["virtualStem"] + "." + extension
        destination = OUT / "private-asset-overlay" / game_path.lstrip("/")
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(source.read_bytes())
        assert sha(destination) == item["sha256"]
        loose.append({"gamePath": game_path, "source": str(source), "path": str(destination),
                      "bytes": item["bytes"], "sha256": item["sha256"]})

    runtime = {
        "version": VERSION, "parentManifestSha256": sha(BASE / "installer/package-manifest.json"),
        "files": rows, "localDependencies": manifest["localDependencies"],
        "ownedBoardSourceSha256": sha(BODY), "packAuthorshipReceipt": str(PACK_RECEIPT),
        "packAuthorshipReceiptSha256": sha(PACK_RECEIPT), "looseOverlay": loose,
        "worldPlacementStatus": "QUEST_LOCAL_ONLY_WORLD_UNKNOWN",
        "missionPackRegistrationEnabled": False, "ownedBoardEffectsEnabled": False,
        "qarChanged": False, "nativeAccepted": False,
    }
    write_json(OUT / "scene-runtime.json", runtime)
    revised = dict(manifest)
    revised.update(version=VERSION, files=rows, sourceTreeSha256=sha(OUT / "scene-runtime.json"))
    write_json(OUT / "installer/package-manifest.json", revised)
    (OUT / "VERSION").write_text(VERSION + "\n", encoding="utf-8")
    (OUT / "README.md").write_text(
        "Private range.2: all22 parent scripts preserved plus one inert owned-board module.\n"
        "The loose three-file asset overlay is not in 00.dat or installer targets.\n"
        "World/floor/anchor and QAR admission remain open. No installation/native proof.\n", encoding="utf-8")

    # A real public-loader RED: the inherited 22-target wrapper refuses23 payloads.
    red = {"expectedRejected": False}
    try:
        copied = wrapper(OUT / "installer/install.py")
        copied.load_release(copied.load_engine(OUT / "installer/transaction_engine.py"), OUT)
    except Exception as error:
        red = {"expectedRejected": True, "errorType": type(error).__name__, "error": str(error)}
    assert red["expectedRejected"]
    write_json(CASE / "INSTALLER-22-TARGET-RED.PRIVATE.json", red)

    install_path = OUT / "installer/install.py"
    original = install_path.read_bytes()
    needle = b'"NpcCivilians", "NpcIHStaff", "NpcLife", "NpcRangePractice", "NpcSoldiers", "NpcTraining")'
    replacement = b'"NlabOwnedRangeBoard", "NpcCivilians", "NpcIHStaff", "NpcLife", "NpcRangePractice", "NpcSoldiers", "NpcTraining")'
    assert original.count(needle) == 1
    revised_installer = original.replace(needle, replacement)
    assert revised_installer.replace(replacement, needle) == original
    install_path.write_bytes(revised_installer)
    real_installer = wrapper(install_path)
    engine = real_installer.load_engine(OUT / "installer/transaction_engine.py")
    _, checked_manifest, checked = real_installer.load_release(engine, OUT)
    assert len(checked) == 23 and set(checked) == set(payload) | {NEW_TARGET}
    assert all(checked[name] == value for name, value in payload.items())
    assert all(sha(BASE / entry["source"]) == entry["sha256"] for entry in manifest["files"])
    assert sha(BODY) == runtime["ownedBoardSourceSha256"]
    assert sha(PACK_RECEIPT) == runtime["packAuthorshipReceiptSha256"]
    result = {
        "status": "PASS_PRIVATE23_SCRIPTS_INERT_OVERLAY", "version": VERSION,
        "verifiedScripts": 23, "preservedParentScripts": 22,
        "parentManifestSha256": runtime["parentManifestSha256"],
        "manifestSha256": sha(OUT / "installer/package-manifest.json"),
        "sourceTreeSha256": sha(OUT / "scene-runtime.json"),
        "controllerInputSha256": sha(BODY), "controllerCandidateSha256": sha(own_path),
        "controllerPrefixInverseExact": True,
        "installerWrapperSha256": sha(install_path),
        "transactionEngineByteExact": sha(OUT / "installer/transaction_engine.py") == sha(BASE / "installer/transaction_engine.py"),
        "actualInstallerLoadReleaseCalled": True, "localDependencyPinsInheritedOnly": checked_manifest["localDependencies"],
        "looseOverlay": loose, "packSourceReceiptSha256": sha(PACK_RECEIPT),
        "archiveReadOrWritten": False, "installed": False, "nativeAccepted": False,
        "missionPackRegistrationEnabled": False, "ownedBoardEffectsEnabled": False,
    }
    write_json(CASE / "RANGE2-BUILD-READBACK.PRIVATE.json", result)
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
