"""Validate the matched scene.22 controller and animation archive for the live observer."""
from pathlib import Path
import hashlib
import json


VERSION = "1.0.0-scene.23"
STATUS = "PRIVATE_STANDING_READY_HANDOFF_STAGED"
RECEIPT_SHA256 = "abb24a9f7bb3f9f5e148216be5c8bb33729b8a3d5b1fa236d0e5ab15f28b98f4"
MANIFEST_SHA256 = "766969173b50ede09285b7e6ff1bc256008f590ce7df440dc3c4366c0b7e40f9"
TREE_SHA256 = "32f79655f32cd1a2293107a29349f0d2b8a69194c61d5395b3ea9101b13b7c67"
ARCHIVE_SHA256 = "ac2fab8ed7ebd762af6b2ca3835b0e9056deecb51941962a1e7b6f5c9dde7f87"
ARCHIVE_BYTES = 770767872
RECEIPT_FIELDS = {
    "STANDING-READY-HANDOFF.PRIVATE.json": "standingReadyHandoff",
    "ACTOR-LOCAL-ARCHIVE.PRIVATE.json": "archiveProofSha256",
    "ACTOR-LOCAL-BANK-READBACK.PRIVATE.json": "bankReceipt",
    "ACTOR-LOCAL-BODY-BINDINGS.PRIVATE.json": "actorLocalBodyBindings",
    "ACTOR-LOCAL-CONTROLLER-BINDINGS.PRIVATE.json": "actorLocalControllerBindings",
    "ACTOR-LOCAL-FUNCTIONAL-CHECK.PRIVATE.json": "actorLocalFunctionalCheck",
    "ACTOR-LOCAL-STAGING-INPUTS.PRIVATE.json": "stagingInputsSha256",
    "ARM-BANKS.PRIVATE.json": "armCheckInputs",
    "ARM-CONTROLLER-CHECKS.PRIVATE.json": "armCheckChecks",
    "AUDIENCE-FOCUS-BASELINE.PRIVATE.json": "audienceFocusBaseline",
    "AUDIENCE-FOCUS.PRIVATE.json": "audienceFocusReceipt",
    "AUDIENCE-QA.PRIVATE.json": "audienceReceipt",
    "AUDIENCE-ROUTES.PRIVATE.json": "routeReceipt",
    "AUDIENCE-SEATS.PRIVATE.json": "seatReceipt",
    "AUDIENCE-STATIONS-QA.PRIVATE.json": "stationReceipt",
    "FOOTWORK-QA.PRIVATE.json": "footworkReceipt",
    "KICK-QA.PRIVATE.json": "kickReceipt",
    "MUSTER-QA.PRIVATE.json": "musterReceipt",
    "PREIMPACT-QA.PRIVATE.json": "clearanceReceipt",
    "PUNCH-CADENCE.PRIVATE.json": "punchCadenceReceipt",
    "PUNCH-QA.PRIVATE.json": "punchReceipt",
    "RECEIVER-QA.PRIVATE.json": "receiverReceipt",
    "RETURN-WALK-QA.PRIVATE.json": "exchangeReceipt",
    "SCENE-REGRESSION.json": "controllerReceipt",
    "SHIFT-TRAINING.PRIVATE.json": "shiftTrainingReceipt",
    "STATION-CLOCKS.PRIVATE.json": "stationClockReceipt",
    "TRAINING-EXCHANGE-CHECKS.PRIVATE.json": "drillChecks",
    "TRAINING-HANDOFF-QA.PRIVATE.json": "extraReceipt",
}


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_evidence(path, expected):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Evidence differs at " + str(path))
    return json.loads(raw)


def check_sources(package, lua_root):
    receipt = read_evidence(package / "SCENE-TRIAL-VERIFIED.json", RECEIPT_SHA256)
    manifest = read_evidence(package / "installer/package-manifest.json", MANIFEST_SHA256)
    tree = read_evidence(package / "scene-runtime.json", TREE_SHA256)
    if (receipt["status"] != STATUS or receipt["version"] != VERSION or manifest["version"] != VERSION
            or manifest["sourceTreeSha256"] != TREE_SHA256 or tree["version"] != VERSION
            or receipt["changedLua"] != 1 or receipt["unchangedLua"] != 20
            or receipt["archiveReusedFromParent"] is not True or receipt["parentArchivePinRejected"] is not False
            or receipt["parentSceneProof"] != '2133898d5f136d3e2e9636120270c1cfd921177f464e6957b1520e7500d5022e'):
        raise ValueError("Expected the matched actor-local archive and controller")
    for filename, key in RECEIPT_FIELDS.items():
        if digest(package / filename) != receipt[key]:
            raise ValueError("Package evidence differs at " + filename)
    proof = read_evidence(package / "SCENE-REGRESSION.json", receipt["controllerReceipt"])
    scripts = {item["target"]: item["sha256"] for item in manifest["files"]}
    if len(scripts) != 21 or scripts != proof["luaSHA256"]:
        raise ValueError("The runtime and controller proof disagree")
    for target, expected in scripts.items():
        if digest(lua_root / target) != expected:
            raise ValueError("Runtime Lua differs at " + target)
    archive = manifest["localDependencies"]["master/0/00.dat"]
    if archive != {"bytes": ARCHIVE_BYTES, "sha256": ARCHIVE_SHA256} or (
            receipt["archiveBytes"], receipt["archiveSHA256"]) != (ARCHIVE_BYTES, ARCHIVE_SHA256):
        raise ValueError("Unexpected actor-local animation archive")
    current = read_evidence(package / "STANDING-READY-HANDOFF.PRIVATE.json", receipt["standingReadyHandoff"])
    if (current["candidateSha256"] != scripts["mod/nlab/NativeCqcTraining.lua"] or
            proof["standingReadyHandoff"] != receipt["standingReadyHandoff"]):
        raise ValueError("Standing handoff evidence disagrees with the installed controller")
    return receipt


def check_archive(path):
    if path.stat().st_size != ARCHIVE_BYTES or digest(path) != ARCHIVE_SHA256:
        raise ValueError("The physical animation archive differs")
