#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Run the private Command 1 kick, punch and grounded-counter trial and restore the original archive and Lua files."""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import runpy
import subprocess

WORK = Path(__file__).resolve().parent
CASE = Path("E:/MGSV Modding/Private-Trials/sc16walk-20261119")
GAME = Path("E:/SteamLibrary/steamapps/common/MGS_TPP")
ARCHIVE = GAME / "master/0/00.dat"
PACKAGE = WORK.parent / "scene.16"
REPORT = PACKAGE / "SCENE-TRIAL-VERIFIED.json"
SEED = Path(r"J:/MGSV-Animation-Library/_workflow/private-v1-recruitment-r75") 
SHOW = SEED.parent / "private-v1-showcase-r76"
TRANSACTION = SEED / "archive/CanaryArchiveTransaction.py"
NATIVE = SEED.parent / "cqrv60-live/session/session_rapid.ROOT.py"
SHARED_GUARD = Path(r"C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e/mod-offline-heavy.guard.json")
PARENT_SHA = "eab24e0667fcaf3f3874f589bd7a3482da5ddcd82546a9eb5c2ef36c3ad9636c"
PRIOR_FACING_CANDIDATE = "0c7a64e13ad2709bb7f9e5aaae6e60cc362298ce3d0893acf087bd75d66fae75"
PRIOR_FACING_STAGE = "8255efad9e0a6e0c1f1893cc2671f301f693e7dee00a42c4c6346c4c566dccbf"
CANDIDATE_SHA = "508bad4a173c0bde0a10b53ca6246758a80e199877a1f80b6fde0264d7fc415d"
PROOF_SHA = "e00f82e32b185d2d7b47fca6624ed4e73fe5db07b6fc0f3499571e2947352f6d"
TRANSACTION_SHA = "c3ecc88f63911778113d163ca245148db1cb36b067e0dd7c481e1a1e8819091c"
NATIVE_SHA = "1423aa311e8e04982e8007c634916123bf3d37cb856507ae8b5f4e87622caf08"
PREVIOUS_RESTORE_SHA = "b011dbc7f24e47b92731265270a772fd37862bbd46817fa2e16e3a11db338d29"
TEMPLATE_SHA = "476dd117ce90f7b9020946604cc1d062cc0b66f99dfb05a8de645d09c9eb581b"
INSTALLER_SHA = "5347384bd948068776729210f307b987c226c0e8b63c5859ba01b2a6d0326a12"
MANIFEST_SHA = "c5ba5643795efdee0d78464fa0b9b9a3bccab9356ea1de50c7a5c9debf3e5444"
STAGE = CASE / "Stage-Receipt.json"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def now():
    return datetime.now(timezone.utc)


def read(path, expected=None, size=None):
    path = Path(path)
    with path.open("rb") as stream:
        data = stream.read(512 * 1024 + 1)
    require(len(data) <= 512 * 1024, "Receipt or source exceeds its read limit.")
    if size is not None:
        require(len(data) == size, "Receipt size differs.")
    if expected is not None:
        require(hashlib.sha256(data).hexdigest() == expected, f"Digest differs: {path.name}")
    return data


def get(path, expected=None, size=None):
    return json.loads(read(path, expected, size))


def get_ref(row):
    return get(row["path"], row["sha256"], row["bytes"])


def ref(path):
    path = Path(path)
    data = read(path)
    return {"path": path.as_posix(), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def put(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def module(name, path, expected):
    read(path, expected)
    spec = importlib.util.spec_from_file_location(name, path)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


def load():
    report = get(REPORT, PROOF_SHA)
    require(report["status"] == "PRIVATE_TRAINING_WALKED_EXCHANGE_STAGED"
            and report["archiveSHA256"] == CANDIDATE_SHA and report["manifestSha256"] == MANIFEST_SHA
            and report["unchangedLua"] == 20 and report["changedLua"] == 1 and report["archiveReusedFromParent"] is True,
            "The reviewed footwork package is required.")
    read(PACKAGE / "RETURN-WALK-QA.PRIVATE.json", report["exchangeReceipt"])
    read(PACKAGE / "TRAINING-EXCHANGE-CHECKS.PRIVATE.json", report["drillChecks"])
    read(PACKAGE / "PREIMPACT-QA.PRIVATE.json", report["clearanceReceipt"])
    read(PACKAGE / "AUDIENCE-QA.PRIVATE.json", report["audienceReceipt"])
    read(PACKAGE / "AUDIENCE-STATIONS-QA.PRIVATE.json", report["stationReceipt"])
    read(PACKAGE / "AUDIENCE-SEATS.PRIVATE.json", report["seatReceipt"])
    read(PACKAGE / "AUDIENCE-ROUTES.PRIVATE.json", report["routeReceipt"])
    read(PACKAGE / "RECEIVER-QA.PRIVATE.json", report["receiverReceipt"])
    read(PACKAGE / "MUSTER-QA.PRIVATE.json", report["musterReceipt"])
    read(PACKAGE / "TRAINING-HANDOFF-QA.PRIVATE.json", report["extraReceipt"])
    read(PACKAGE / "KICK-QA.PRIVATE.json", report["kickReceipt"])
    read(PACKAGE / "PUNCH-QA.PRIVATE.json", report["punchReceipt"])
    read(PACKAGE / "FOOTWORK-QA.PRIVATE.json", report["footworkReceipt"])
    read(PACKAGE / "SCENE-REGRESSION.json", report["controllerReceipt"])
    base = module("audience_archive_transaction", TRANSACTION, TRANSACTION_SHA)
    base.LOOSE = {}
    native = module("audience_native_identity", NATIVE, NATIVE_SHA)
    installer = PACKAGE / "installer/install.py"
    read(installer, INSTALLER_SHA)
    read(PACKAGE / "installer/package-manifest.json", MANIFEST_SHA)
    driver = runpy.run_path(str(installer))
    engine = driver["load_engine"](PACKAGE / "installer/transaction_engine.py")
    _, manifest, payload = driver["load_release"](engine, PACKAGE)
    require(manifest["version"] == "1.0.0-scene.16" and len(payload) == 21,
            "Exact Command 1 trial package required.")
    old = get(SHOW / "RC1-NATIVE-RESTORE-VERIFIED.json", PREVIOUS_RESTORE_SHA)
    require(old["status"] == "ORIGINAL_21_LUA_AND_PHYSICAL_ARCHIVE_VERIFIED"
            and old["gameClosed"] and not old["savesRewound"], "Prior restore evidence differs.")
    recent_case = Path("E:/MGSV Modding/Private-Trials/scmusterc1r2-20261111")
    recent = get(recent_case / "RESTORE-VERIFIED.json", "584463b4f94cac2fb3cef9bf08968a8ee677bcf92c0485bddddb3adcce69aec1")
    require(recent["samePhysicalArchive"] and recent["originalArchiveSha256"] == PARENT_SHA
            and recent["luaTargets"] == 21 and not recent["savesRewound"], "Latest same-archive restore differs.")
    archived = get_ref(old["archive"])
    old_lua = get_ref(old["packageUninstallReceipt"])
    original = {row["target"]: row["beforeSha256"] for row in old_lua["files"]}
    require(archived["status"] == "ORIGINAL_PHYSICAL_RESTORED"
            and archived["stage"]["parentSHA"] == PARENT_SHA
            and set(original) == set(payload), "Prior restored archive or Lua ownership differs.")
    return base, native, driver, engine, manifest, original, archived["restoredIdentity"]


def archive_ops(base, action):
    require(not os.path.lexists(SHARED_GUARD), "Shared asset guard is occupied.")
    template = get(SHOW / "ARCHIVE-TEMPLATE.json", TEMPLATE_SHA)
    authority = {
        "helperSHA256": TRANSACTION_SHA,
        "rootReviewed": True,
        "assetWorkHeld": True,
        "case": str(CASE),
        "saveRoots": template["saveRoots"],
        "blockedAssetProcessTokens": template["blockedAssetProcessTokens"],
        "actions": [action],
        "expiresUtc": (now() + timedelta(minutes=15)).isoformat(),
    }
    stamp = now().strftime("%Y%m%dT%H%M%S%fZ")
    out = WORK / f"cqc-audience-{action}-{stamp}-authority.json"
    put(out, authority)
    return base.RealOps(CASE, out, ref(out)["sha256"])


def before_lua(engine, original):
    for target, expected in original.items():
        engine.guard_hash(GAME, target, expected)


def verify_stage(ops, base, original, identity):
    stage_receipt = get(STAGE)
    require(stage_receipt["status"] == "STAGED_VERIFIED"
            and stage_receipt["parentSHA"] == PARENT_SHA and stage_receipt["candidateSHA"] == CANDIDATE_SHA
            and base.same_physical(stage_receipt["parentIdentity"], identity)
            and stage_receipt["luaBefore"] == original and stage_receipt["runtimeProofSha256"] == PROOF_SHA
            and stage_receipt["manifestSha256"] == MANIFEST_SHA
            and Path(stage_receipt["candidate"]) == CASE / "pack/00.dat"
            and Path(stage_receipt["parentBackup"]) == CASE / "parent/00.dat",
            "Staged archive and runtime bindings differ.")
    require(get_ref(stage_receipt["previousFacingRestore"])["samePhysicalArchive"] is True, "Previous restore receipt changed.")
    require(ops.owns(stage_receipt["candidate"]), "Stage path is outside the private case.")
    return stage_receipt


def check_restored_parent(status, journal, stage, expected_parent, expected_candidate, original, identity, same_physical):
    require(status.get("status") == "ORIGINAL_21_LUA_AND_PHYSICAL_ARCHIVE_VERIFIED"
            and status.get("luaTargets") == len(original) and status.get("samePhysicalArchive") is True
            and status.get("originalArchiveSha256") == expected_parent and status.get("savesRewound") is False,
            "The preceding trial must finish its normal physical archive and Lua restore.")
    require(journal.get("status") == "ORIGINAL_PHYSICAL_RESTORED" and journal.get("stage") == stage
            and stage.get("parentSHA") == expected_parent and stage.get("candidateSHA") == expected_candidate
            and stage.get("luaBefore") == original
            and same_physical(journal["restoredIdentity"], identity)
            and same_physical(stage["parentIdentity"], identity),
            "The preceding trial's archive journal or original identity differs.")


def previous_facing_restore(base, original, identity):
    previous = Path("E:/MGSV Modding/Private-Trials/sccqcface1-20261118")
    recorded = get(previous / "RESTORE-VERIFIED.json")
    stage = get(previous / "Stage-Receipt.json", PRIOR_FACING_STAGE)
    journal = sorted((previous / "transaction-events").glob("*.json"))
    require(0 < len(journal) <= 12, "Unexpected previous trial archive journal.")
    check_restored_parent(recorded, get(journal[-1]), stage, PARENT_SHA, PRIOR_FACING_CANDIDATE,
                          original, identity, base.same_physical)
    return ref(previous / "RESTORE-VERIFIED.json")


def prepare():
    base, native, _, engine, manifest, original, identity = load()
    require(not os.path.lexists(CASE), "Trial case already exists.")
    native.game_closed()
    previous = previous_facing_restore(base, original, identity)
    resources = native.resources()
    game, _ = engine.validate_game(GAME)
    require(game == GAME and engine.active_receipt(GAME)[0] is None, "Another runtime install is active.")
    before_lua(engine, original)
    staff = manifest["localDependencies"]["mod/nlab/native-staff-names.lua"]
    read(GAME / "mod/nlab/native-staff-names.lua", staff["sha256"], staff["bytes"])
    ops = archive_ops(base, "stage")
    ops.guard("stage")
    live = ops.identity(ARCHIVE)
    require(base.same_physical(live, identity) and ops.sha(ARCHIVE) == PARENT_SHA
            and base.same_physical(ops.identity(ARCHIVE), live), "The restored physical archive differs.")
    protected = ops.protected_snapshot()
    CASE.mkdir()
    backup = CASE / "parent/00.dat"
    candidate = CASE / "pack/00.dat"
    ops.copy(ARCHIVE, backup)
    ops.copy(Path(get(REPORT, PROOF_SHA)["archiveFile"]), candidate)
    require(ops.sha(backup) == PARENT_SHA and ops.sha(candidate) == CANDIDATE_SHA,
            "Exact parent or candidate copy failed.")
    ops.guard("stage")
    require(base.same_physical(ops.identity(ARCHIVE), live), "The installed archive changed while copying.")
    ops.protected_equal(protected)
    staged = {
        "status": "STAGED_VERIFIED", "scope": "command-1-training-spectators-and-muster", "previousFacingRestore": previous,
        "parentSHA": PARENT_SHA, "parentIdentity": live, "parentBackup": str(backup),
        "candidateSHA": CANDIDATE_SHA, "candidate": str(candidate),
        "protected": protected, "luaBefore": original,
        "manifestSha256": MANIFEST_SHA, "runtimeProofSha256": PROOF_SHA,
        "resourceAdmission": resources, "nativeProof": False, "looseTargets": [],
        "stagedUtc": now().isoformat(),
    }
    put(STAGE, staged)
    print(json.dumps({"status": staged["status"], "stage": ref(STAGE), "gameFilesChanged": False}))


def last_event():
    folder = CASE / "transaction-events"
    paths = sorted(folder.glob("*.json"))
    require(len(paths) <= 12, "Unexpected archive transaction event count.")
    return get(paths[-1]) if paths else None


def installed_receipt(engine, manifest, original):
    path, row, _ = engine.active_receipt(GAME)
    require(path is not None and row["version"] == manifest["version"]
            and row["sourceTreeSha256"] == manifest["sourceTreeSha256"], "Active Lua journal belongs to another runtime.")
    expect = {entry["target"]: entry["sha256"] for entry in manifest["files"]}
    require({entry["target"]: entry["installedSha256"] for entry in row["files"]} == expect
            and {entry["target"]: entry["beforeSha256"] for entry in row["files"]} == original,
            "Active Lua journal does not match the exact current candidate.")
    return path, row, expect


def activate():
    base, native, driver, engine, manifest, original, identity = load()
    native.game_closed()
    native.resources()
    require(last_event() is None and engine.active_receipt(GAME)[0] is None,
            "A prior install or restore already owns this case.")
    before_lua(engine, original)
    ops = archive_ops(base, "install")
    stage_receipt = verify_stage(ops, base, original, identity)
    try:
        active = base.install(ops, stage_receipt)
        require(active["status"] == "CANARY_ACTIVE", "Archive activation did not finish.")
        path = driver["install"](GAME, PACKAGE)
        actual, installed, expected = installed_receipt(engine, manifest, original)
        require(actual == path and installed["state"] == "installed", "Owned Lua install did not finish.")
        for target, sha in expected.items():
            engine.guard_hash(GAME, target, sha)
        put(CASE / "INSTALL-VERIFIED.json", {
            "status": "CQC_TRAINING_RUNTIME_INSTALLED", "receipt": ref(path),
            "archiveIdentity": active["canaryIdentity"], "utc": now().isoformat(),
        })
        print("CQC_TRAINING_RUNTIME_INSTALLED")
    except BaseException:
        if last_event() is not None:
            restore()
        raise


def launch():
    base, native, _, engine, manifest, original, _ = load()
    native.game_closed()
    resources = native.resources()
    require(not os.path.lexists(SHARED_GUARD), "Shared asset guard is occupied.")
    active = last_event()
    saved = get(CASE / "INSTALL-VERIFIED.json")
    path, installed, expected = installed_receipt(engine, manifest, original)
    require(active["status"] == "CANARY_ACTIVE" and installed["state"] == "installed"
            and saved["receipt"] == ref(path) and base.same_physical(native.physical(ARCHIVE), saved["archiveIdentity"]),
            "Launch inputs differ from the exact installed candidate.")
    for target, sha in expected.items():
        engine.guard_hash(GAME, target, sha)
    put(CASE / "LAUNCH-ADMISSION.json", {"status": "NORMAL_TITLE_ONLY", "resources": resources,
                                        "install": ref(CASE / "INSTALL-VERIFIED.json"), "utc": now().isoformat()})
    startup = subprocess.STARTUPINFO()
    startup.dwFlags = subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = 4
    with (CASE / "GAME-STDOUT.log").open("xb") as out, (CASE / "GAME-STDERR.log").open("xb") as err:
        proc = subprocess.Popen([str(GAME / "mgsvtpp.exe")], cwd=GAME, startupinfo=startup,
                                stdin=subprocess.DEVNULL, stdout=out, stderr=err)
        owned = native.capture_created(proc, CASE)
    native.identity_module().guard_owned(owned)
    put(CASE / "LAUNCH-RESULT.json", {"status": "NORMAL_TITLE_LAUNCHED", "game": owned, "utc": now().isoformat()})
    print(json.dumps({"status": "NORMAL_TITLE_LAUNCHED", "pid": owned["ProcessId"]}))


def restore():
    base, native, _, engine, manifest, original, identity = load()
    rows = native.game_rows()
    if rows:
        owned_path = CASE / "owned-game.json"
        owned = native.identity_module().load_owned(owned_path, ref(owned_path)["sha256"])
        native.wm_close(owned)
    native.game_closed()
    ops = archive_ops(base, "restore")
    active = last_event()
    require(active is not None and active["status"] in (
        "CANARY_ACTIVE", "INSTALLING", "INSTALL_HOLD_RESTORE_REQUIRED", "RESTORING"
    ), "No owned archive install to restore.")
    staged = verify_stage(ops, base, original, identity)
    require(active["stage"] == staged, "Archive journal belongs to another stage.")
    if active["status"] == "INSTALLING":
        active = dict(active, status="INSTALL_HOLD_RESTORE_REQUIRED", interruptedInstall=True)
    path, _, _ = engine.active_receipt(GAME)
    if path is not None:
        path, row, _ = installed_receipt(engine, manifest, original)
        if row["state"] == "installed":
            engine.uninstall(GAME, receipt_path=path)
        else:
            engine.recover(GAME, path)
    before_lua(engine, original)
    require(engine.active_receipt(GAME)[0] is None, "Lua rollback still owns a journal.")
    result = base.restore(ops, active)
    require(result["status"] == "ORIGINAL_PHYSICAL_RESTORED"
            and base.same_physical(result["restoredIdentity"], identity), "Physical archive rollback differs.")
    before_lua(engine, original)
    put(CASE / "RESTORE-VERIFIED.json", {
        "status": "ORIGINAL_21_LUA_AND_PHYSICAL_ARCHIVE_VERIFIED",
        "luaTargets": len(original), "originalArchiveSha256": PARENT_SHA,
        "samePhysicalArchive": True, "savesRewound": False, "utc": now().isoformat(),
    })
    print("CQC_TRAINING_ORIGINALS_RESTORED")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("verify-package", "prepare", "activate", "launch", "restore"))
    action = parser.parse_args().action
    if action == "verify-package":
        _, _, _, _, manifest, original, _ = load()
        print(json.dumps({"version": manifest["version"], "baselineLuaTargets": len(original), "privatePackageVerified": True, "gameFilesTouched": False}))
    else:
        {"prepare": prepare, "activate": activate, "launch": launch, "restore": restore}[action]()
