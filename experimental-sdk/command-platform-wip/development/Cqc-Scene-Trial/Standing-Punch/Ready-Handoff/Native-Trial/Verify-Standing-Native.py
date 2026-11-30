"""Record the proof for the installed standing-punch trial and the preceding world telemetry."""
from pathlib import Path
import hashlib
import json
import sys

root = Path(__file__).resolve().parent
previous = Path("E:/MGSV Modding/Private-Trials/sccqcface1-20261118")
current = Path("E:/MGSV Modding/Private-Trials/sc23ready-20261120")
game = Path("E:/SteamLibrary/steamapps/common/MGS_TPP")
payload = Path("J:/MGSV-Animation-Library/_workflow/motherbase-native-repair-20261109/native-trial-payloads") / current.name


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    raw = path.read_bytes()
    return json.loads(raw), {"path": path.as_posix(), "bytes": len(raw), "sha256": sha(raw)}


def main():
    restore, old_ref = read(previous / "RESTORE-VERIFIED.json")
    assert restore["samePhysicalArchive"] and restore["luaTargets"] == 21 and restore["savesRewound"] is False
    prior, prev_event = read(previous / "transaction-events/006.json")
    assert prior["status"] == "ORIGINAL_PHYSICAL_RESTORED"
    before, old_world = read(root / "prior-facing/nlab_life_status.json")
    copies, copies_ref = read(root / "prior-facing/READBACK.json")
    assert copies["nlab_life_status.json"]["sha256"] == old_world["sha256"]
    old_tech = before["cqcTraining"]
    assert old_tech["history"] == [] and old_tech["automatic"] is False
    assert before["group"]["kind"] == "GATHERING" and len(before["group"]["ids"]) == 4
    facility = [event for event in before["events"] if event.get("actor") == 1289
                and event["event"] in ("FACILITY_QUEUE", "FACILITY_USE", "SERVICE_STARTED")]
    assert [ev["event"] for ev in facility][-3:] == ["FACILITY_QUEUE", "FACILITY_USE", "SERVICE_STARTED"]
    assert "toilet" in before["facilities"] and before["facilities"]["toilet"]["binding"] == "legacy_prototype"
    stage, stage_ref = read(current / "Stage-Receipt.json")
    installed, installed_ref = read(current / "INSTALL-VERIFIED.json")
    live, journal_ref = read(sorted((current / "transaction-events").glob("*.json"))[-1])
    files, files_ref = read(Path(installed["receipt"]["path"]))
    sources, source_ref = read(root / "SPLIT-STAGING-SOURCES.json")
    assert files_ref["sha256"] == installed["receipt"]["sha256"]
    assert files["state"] == "installed" and len(files["files"]) == 21
    assert stage["status"] == "STAGED_VERIFIED" and installed["status"] == "CQC_TRAINING_RUNTIME_INSTALLED"
    assert live["status"] == "CANARY_ACTIVE" and live["stage"] == stage
    assert stage["storageAdapterSHA256"] == sources["storageSHA256"]
    assert stage["previousFacingRestore"]["sha256"] == old_ref["sha256"]
    assert Path(stage["candidate"]) == payload / "pack/00.dat"
    assert Path(stage["parentBackup"]) == payload / "parent/00.dat"
    assert stage["parentIdentity"] == prior["restoredIdentity"]
    assert stage["candidateSHA"] == "ac2fab8ed7ebd762af6b2ca3835b0e9056deecb51941962a1e7b6f5c9dde7f87"
    assert stage["storageAdmission"]["minimumFreeBytes"]["J:/"] >= 10 * 1024**3
    assert stage["storageAdmission"]["minimumFreeBytes"]["E:/"] > 10 * 1024**3
    assert live["canaryIdentity"] == installed["archiveIdentity"]
    active_archive = (game / "master/0/00.dat").stat()
    assert installed["archiveIdentity"]["fileId"] == active_archive.st_ino and active_archive.st_size == 770767872
    for row in files["files"]:
        path = game / row["target"]
        digest = sha(path.read_bytes())
        if digest != row["installedSha256"]:
            raise AssertionError(f"Installed bytes differ for {row['target']}")
    result = {
        "package": "1.0.0-scene.23", "priorRestore": old_ref, "priorJournal": prev_event,
        "priorNativeReadback": copies_ref, "priorWorld": old_world,
        "previousGatheringStaff": before["group"]["ids"], "previousToiletEvents": facility[-3:],
        "previousCqcHistoryCount": 0, "priorToiletBinding": "legacy_prototype",
        "stage": stage_ref, "installation": installed_ref, "nativeJournal": journal_ref,
        "luaInstallation": files_ref, "splitSource": source_ref, "verifiedLuaTargets": len(files["files"]),
        "candidateSHA": stage["candidateSHA"], "nodePositions": "tested original marks",
        "humanSaveRestored": False, "gameplayVerifiedByInstallation": False,
    }
    data = (json.dumps(result, indent=2) + "\n").encode()
    dest = root / "NATIVE-INSTALL-VERIFICATION.json"
    if not dest.exists():
        with dest.open("xb") as out:
            out.write(data)
    assert dest.read_bytes() == data
    print("Verified the original restore, 21 installed scripts, current physical archive, and source telemetry.")


if __name__ == "__main__":
    main()

