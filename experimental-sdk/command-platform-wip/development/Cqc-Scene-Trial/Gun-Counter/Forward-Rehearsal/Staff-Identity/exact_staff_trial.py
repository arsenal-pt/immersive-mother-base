"""Check the exact staff writer, the original motion package and the files MGSV will load."""
import hashlib
import json
from pathlib import Path
import runpy


VERSION = "1.0.0-scene.25"
BASE_BINDER = "77eedc5e5c20ef1cc0c8b15db747fdd2cb9e09c84551e3e95e2e9314e1235c8f"
BASE_PACKAGE = Path("__FORWARD_COUNTER_PARENT__")
RECEIPT_SHA256 = "__EXACT_STAFF_RECEIPT__"
ARCHIVE_SHA256 = "f3a822546905654975493cfd7840dc8b1ca59d04f7efd62cc853d85b94c65e7a"
ARCHIVE_BYTES = 771237888
TARGET = "mod/modules/NpcLife.lua"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_sources(package, lua_root):
    parent_tool = BASE_PACKAGE.parent / "forward_counter_trial.py"
    if digest(parent_tool) != BASE_BINDER:
        raise ValueError("The parent rehearsal verifier changed")
    base = runpy.run_path(str(parent_tool))
    parent = base["check_sources"](BASE_PACKAGE, BASE_PACKAGE / "core/GameDir")
    read = base["evidence"]
    current = read(package / "SCENE-TRIAL-VERIFIED.json", RECEIPT_SHA256)
    manifest = read(package / "installer/package-manifest.json", current["manifestSha256"])
    previous = read(BASE_PACKAGE / "installer/package-manifest.json", parent["manifestSha256"])
    tree = read(package / "scene-runtime.json", current["treeSha256"])
    regression = read(package / "SCENE-REGRESSION.json", current["controllerReceipt"])
    qa = read(package / "COUNTER-STAFF-IDENTITY-VERIFIED.PRIVATE.json", current["staffIdentityChecks"])
    unchanged_links = ("command", "commands", "archiveSHA256", "archiveBytes", "archiveFile",
                       "forwardCounterArchive", "forwardCounterStage", "forwardCounterPairs", "forwardCounterClass")
    if (any(current[key] != parent[key] for key in unchanged_links)
            or current["parentSceneProof"] != base["RECEIPT_SHA256"] or current["parentManifest"] != parent["manifestSha256"]
            or current["status"] != "PRIVATE_EXACT_STAFF_COUNTER_TRIAL_STAGED" or current["changedLua"] != 1
            or current["nativeAccepted"] or manifest["nativeAcceptance"] or tree["nativeAccepted"]
            or {current["version"], tree["version"], manifest["version"]} != {VERSION}
            or manifest["sourceTreeSha256"] != current["treeSha256"] or tree["files"] != manifest["files"]
            or not tree["localDependencies"] == manifest["localDependencies"] == previous["localDependencies"]):
        raise ValueError("The staff writer and forward rehearsal package disagree")
    for filename, key in base["FIELDS"].items():
        if filename.startswith("FORWARD-COUNTER-"):
            read(package / filename, parent[key])
    original = {item["target"]: item for item in previous["files"]}
    current_files = {item["target"]: item for item in manifest["files"]}
    if (len(current_files) != len(manifest["files"]) or len(current_files) != 21 or set(current_files) != set(original)
            or {key for key in original if original[key] != current_files[key]} != {TARGET}
            or original[TARGET]["sha256"] != qa["parentSource"] or current_files[TARGET]["sha256"] != qa["source"]
            or not qa["passed"] or qa["nativeGameplay"] or qa["exactCounterStaffFields"] != 164
            or qa["counter"]["ownedEnds"] != 80 or qa["counter"]["cyclesPerPair"] != 2
            or {name: row["sha256"] for name, row in current_files.items()} != regression["luaSHA256"]):
        raise ValueError("The exercised staff writer or the inherited motion scripts differ")
    for name, row in current_files.items():
        source = lua_root / name
        if source.stat().st_size != row["size"] or digest(source) != row["sha256"]:
            raise ValueError("Runtime script differs at " + name)
    return current


def check_archive(path):
    if path.stat().st_size != ARCHIVE_BYTES or digest(path) != ARCHIVE_SHA256:
        raise ValueError("The physical counter animation archive differs")
