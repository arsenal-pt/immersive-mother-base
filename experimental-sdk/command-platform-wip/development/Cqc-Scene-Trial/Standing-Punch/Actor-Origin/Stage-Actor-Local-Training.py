"""Stage the matched actor-local receiver/controller as private scene.22; never install it."""
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import runpy
import re
import shutil
from uuid import uuid4

VERSION = "1.0.0-scene.22"
HOME = Path(__file__).resolve().parent
PARENT = HOME.parent / "imb-training-crowd-focus-20261120/scene.21"
PARENT_MANIFEST = "59bab68cbb98d724ba069036b24958c05680bd92318ffd058de939088f70341e"
PARENT_PROOF = "87c493b4f6b7854fed0d42a2453b687dd2923886d6498c91ad0bc8e2df6d077b"
INSTALLER = "5347384bd948068776729210f307b987c226c0e8b63c5859ba01b2a6d0326a12"
ENGINE = "4b6c9ce3ee50e41c82f3df6f6f1f4461454ecc16ba8fd1c0ae50304ea85a9b5b"
CONTROLLER = "mod/nlab/NativeCqcTraining.lua"
ARCHIVE = "master/0/00.dat"
STAFF_NAMES = "mod/nlab/native-staff-names.lua"


def need(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def save(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


def is_sha(value):
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def pinned(document, key):
    row = document[key]
    need(isinstance(row, dict) and is_sha(row.get("sha256")), f"Invalid {key} input pin")
    path = Path(row["path"])
    need(path.is_file() and digest(path) == row["sha256"], f"Changed {key} input")
    return path, read(path)


def fixture_scripts(root, declared, rows):
    """Accept only concrete path namespaces already present in this release."""
    need(isinstance(declared, dict) and len(declared) == 21, "Complete fixture script hashes")
    aliases = {}
    for row in rows:
        for alias in (row["target"], row["source"], row["target"].removeprefix("mod/")):
            aliases.setdefault(alias, set()).add(row["target"])
    result = {}
    root = root.resolve()
    for relative, expected in declared.items():
        relative = relative.replace("\\", "/")
        parts = PurePosixPath(relative)
        need(not parts.is_absolute() and ".." not in parts.parts and ":" not in relative, "Relative fixture script path")
        targets = aliases.get(relative, set())
        need(len(targets) == 1 and is_sha(expected), f"Unknown or ambiguous fixture path {relative}")
        target = next(iter(targets))
        need(target not in result, "Duplicate fixture target")
        source = (root / Path(*parts.parts)).resolve()
        need(source.is_relative_to(root) and source.is_file(), "Fixture source remains in the supplied root")
        data = source.read_bytes()
        need(hashlib.sha256(data).hexdigest() == expected, f"Changed fixture source {relative}")
        result[target] = data
    need(set(result) == {row["target"] for row in rows}, "Exact fixture target set")
    return result


def check_functional(check, fixture, bindings_sha, actual_hashes, rows, bindings):
    need(check.get("status") == "PASSED_PRIVATE_ACTOR_LOCAL_TWO_MODEL_ORDINARY_REGRESSION",
         "Completed actual two-model regression")
    need(check.get("controllerSHA256") == fixture["controllerSha256"], "Functional check controller binding")
    binding = check.get("decodedBindingReceipt", {})
    need(binding.get("sha256") == bindings_sha and digest(Path(binding["path"])) == bindings_sha,
         "Functional check actual decoded-body binding")
    need(check.get("writer") == "CLOSED" and check.get("candidateLuaBeforeAndAfterIdentical") is True,
         "Closed functional result and immutable candidate Lua")
    need(check["rolesBefore"] == bindings["before"] and check["rolesAfter"] == bindings["after"],
         "Actual old/new decoded-role dictionaries match the body-binding receipt")
    declared = check.get("candidate21LuaSHA256")
    need(isinstance(declared, dict) and len(declared) == 21, "Functional check all21 actual scripts")
    normalized = {}
    for row in rows:
        aliases = (row["target"], row["source"], row["target"].removeprefix("mod/"))
        matches = [declared[key] for key in aliases if key in declared]
        need(len(matches) == 1, "Functional script path resolves once")
        normalized[row["target"]] = matches[0]
    need(normalized == actual_hashes, "Functional check matches all21 staged fixture files")
    models = check.get("models")
    need(isinstance(models, dict) and set(models) == {"common_origin", "encoded_endpoint"},
         "Both actual position-reporting models")
    required = {"stations", "routeLegs", "callbacks", "ordinaryDutyReturns",
                "maximumRequestedPunchHorizontalCorrectionMm", "explicitWarpSetPositionSetRotationCommands"}
    for label, model in models.items():
        need(isinstance(model, dict) and required <= model.keys(), "Complete model result: " + label)
        stations = model["stations"]
        need(isinstance(stations, list) and len(stations) == 2 and {s["station"] for s in stations} == {1, 2},
             "Two distinct stations in " + label)
        need(all(s["rounds"] == 4 and s["cycles"] == 2 and s["cleanup"] is True for s in stations),
             "Both stations complete four rounds/two cycles and cleanup")
        legs = model["routeLegs"]
        need(isinstance(legs, list) and len(legs) == 2, "Two actual walked recoveries")
        need(all(leg["providerRouteCommands"] == 1 and math.isfinite(leg["settledSeconds"]) and
                 leg["settledSeconds"] >= 0.2499 and math.isfinite(leg["walkDistanceMm"]) and
                 0 < leg["walkDistanceMm"] <= 125 for leg in legs), "Single-order settled 12cm walks")
        need(model["callbacks"] == {"full": 16, "allPunch": 32, "uniqueCommands": 32}, "Exact real callback counts")
        returns = model["ordinaryDutyReturns"]
        need(isinstance(returns, list) and len(returns) == 4 and {r["actor"] for r in returns} == {1, 2, 3, 4},
             "All four original actors return to duty")
        need(all(isinstance(r["ordinaryDutyOrder"], dict) and isinstance(r["nativePatrolCommand"], dict) and
                 isinstance(r["lastPunchCallback"], (int, float)) and math.isfinite(r["lastPunchCallback"]) for r in returns),
             "Recorded duty orders follow real punch callbacks")
        need(model["explicitWarpSetPositionSetRotationCommands"] == 0 and
             model["maximumRequestedPunchHorizontalCorrectionMm"] == 0.0, "No warp or encoded-origin correction")


def stage(inputs_path, expected_sha):
    need(is_sha(expected_sha) and digest(inputs_path) == expected_sha, "Pinned staging input document")
    inputs = read(inputs_path)
    need(inputs.get("schema") == "actor-local-stage-v1", "Actor-local staging input schema")
    output = HOME / "scene.22"
    need(not output.exists(), "Fresh private scene.22 output")
    need(digest(PARENT / "installer/package-manifest.json") == PARENT_MANIFEST, "Exact scene.21 manifest")
    need(digest(PARENT / "SCENE-TRIAL-VERIFIED.json") == PARENT_PROOF, "Exact scene.21 proof")
    need(digest(PARENT / "installer/install.py") == INSTALLER, "Reviewed installer")
    need(digest(PARENT / "installer/transaction_engine.py") == ENGINE, "Reviewed transaction engine")
    previous = read(PARENT / "SCENE-TRIAL-VERIFIED.json")
    need(previous["version"] == "1.0.0-scene.21" and previous["manifestSha256"] == PARENT_MANIFEST, "Scene.21 identity")
    driver = runpy.run_path(str(PARENT / "installer/install.py"))
    engine = driver["load_engine"](PARENT / "installer/transaction_engine.py")
    _, parent_manifest, original = driver["load_release"](engine, PARENT)
    need(len(original) == 21 and digest(PARENT / "scene-runtime.json") == parent_manifest["sourceTreeSha256"], "Parent source tree")
    manifest = copy.deepcopy(parent_manifest)
    fixture_path, fixture = pinned(inputs, "controllerBindings")
    functional_path, functional = pinned(inputs, "functionalCheck")
    archive_path, archive = pinned(inputs, "archiveProof")
    bindings_path, bindings = pinned(inputs, "bodyBindings")
    bindings_sha = inputs["bodyBindings"]["sha256"]
    need(fixture["parentManifest"] == PARENT_MANIFEST and fixture["parentController"] == previous["controllerSha256"], "Fixture parent pair")
    need(fixture["bindingsSha256"] == bindings_sha and fixture.get("installed") is False and fixture.get("gameLaunched") is False, "Fixture body binding and offline scope")
    payload = fixture_scripts(Path(inputs["fixtureRoot"]), fixture["sha256"], manifest["files"])
    actual_hashes = {key: hashlib.sha256(data).hexdigest() for key, data in payload.items()}
    need(actual_hashes[CONTROLLER] == fixture["controllerSha256"] != previous["controllerSha256"], "New controller file")
    native_versions = set(re.findall(rb"\b(?:VERSION|version)\s*=\s*[\"\'](0\.[^\"\']+)[\"\']", payload[CONTROLLER]))
    need(len(native_versions) == 1, "Native controller version from actual source")
    native_version = next(iter(native_versions)).decode("ascii")
    need({key for key in original if original[key] != payload[key]} == {CONTROLLER}, "Only the controller changed")
    check_functional(functional, fixture, bindings_sha, actual_hashes, manifest["files"], bindings)
    need(archive.get("status") == "PRIVATE_ACTOR_LOCAL_ARCHIVE_VERIFIED", "Completed physical archive proof")
    need(archive["parentSha256"] == manifest["localDependencies"][ARCHIVE]["sha256"], "Parent archive identity")
    need(archive["bindingReceiptSha256"] == bindings_sha, "Archive/controller share real body bindings")
    need(archive["changedMember"] == "Assets/tpp/pack/soldier/common/Soldier2Common.fpk", "Only the motion-bank member changed")
    need(archive["membersReopened"] == 1989 and archive["unchangedMembers"] == 1988 and
         archive["allMemberOrdinalsExact"] is True and archive["manifestFlagsPreserved"] is True, "Physical archive conservation")
    need(archive.get("nativeGameRun") is False and archive.get("installed") is False, "Archive remains private")
    for key in ("candidateSHA256", "previousMotionBank", "inputFpkSha256", "unchangedRouteBank", "bankReadbackSha256"):
        need(is_sha(archive.get(key)), f"Actual archive field {key}")
    need(archive["previousMotionBank"] != archive["inputFpkSha256"], "New actual bank")
    inherited_archive_path = PARENT / "ARM-ARCHIVE.PRIVATE.json"
    need(digest(inherited_archive_path) == previous["archiveProofSha256"], "Parent physical archive receipt")
    inherited_archive = read(inherited_archive_path)
    need(archive["unchangedRouteBank"] == inherited_archive["routeSHA256"] and
         archive["previousMotionBank"] == inherited_archive["inputFpkSha256"], "Actual parent motion and unchanged route banks")
    if "bankReadback" in inputs:
        bank_path, _ = pinned(inputs, "bankReadback")
        need(inputs["bankReadback"]["sha256"] == archive["bankReadbackSha256"], "Actual bank readback binding")
    else:
        bank_path = None
    private_archive = Path(archive["candidate"])
    required = dict(bytes=archive["bytes"], sha256=archive["candidateSHA256"])
    need(type(required["bytes"]) is int and required["bytes"] > 0, "Actual archive size")
    # Match the established stage recipe: one deny-write read, not another member audit.
    with driver["readonly_dependency"](private_archive) as stream:
        observed = dict(bytes=private_archive.stat().st_size, sha256=hashlib.file_digest(stream, "sha256").hexdigest())
    need(observed == required and required != manifest["localDependencies"][ARCHIVE], "New archive dependency; reject parent bytes")
    building = HOME / ("stage-scene22-" + uuid4().hex)
    need(building.resolve().is_relative_to(HOME) and output.resolve().is_relative_to(HOME), "Private stage/rename containment")
    shutil.copytree(PARENT, building)
    lineage = building / "lineage/scene.21"
    lineage.mkdir(parents=True)
    for name in ("SCENE-TRIAL-VERIFIED.json", "SCENE-REGRESSION.json", "scene-runtime.json"):
        shutil.copyfile(PARENT / name, lineage / name)
    for row in manifest["files"]:
        data = payload[row["target"]]
        row.update(size=len(data), sha256=actual_hashes[row["target"]])
        (building / row["source"]).write_bytes(data)
    evidence = {
        "ACTOR-LOCAL-CONTROLLER-BINDINGS.PRIVATE.json": fixture_path,
        "ACTOR-LOCAL-FUNCTIONAL-CHECK.PRIVATE.json": functional_path,
        "ACTOR-LOCAL-ARCHIVE.PRIVATE.json": archive_path,
        "ACTOR-LOCAL-BODY-BINDINGS.PRIVATE.json": bindings_path,
        "ACTOR-LOCAL-STAGING-INPUTS.PRIVATE.json": inputs_path,
    }
    if bank_path is not None:
        evidence["ACTOR-LOCAL-BANK-READBACK.PRIVATE.json"] = bank_path
    for name, source in evidence.items():
        shutil.copyfile(source, building / name)
        need(digest(source) == digest(building / name), "Exact evidence copy")
    manifest["localDependencies"][ARCHIVE] = required
    need(manifest["localDependencies"][STAFF_NAMES] == parent_manifest["localDependencies"][STAFF_NAMES], "Staff names preserved")
    summary = dict(read(PARENT / "SCENE-REGRESSION.json"), version=VERSION, parentControllerReceipt=previous["controllerReceipt"],
                   actorLocalControllerBindingsSha256=inputs["controllerBindings"]["sha256"],
                   actorLocalFunctionalCheckSha256=inputs["functionalCheck"]["sha256"], actorLocalBodyBindingsSha256=bindings_sha,
                   archiveProofSha256=inputs["archiveProof"]["sha256"], luaSHA256=actual_hashes, nativeGameplay=False,
                   inheritedFeatureProofManifest=PARENT_MANIFEST)
    save(building / "SCENE-REGRESSION.json", summary)
    runtime = dict(read(PARENT / "scene-runtime.json"), version=VERSION, parentManifest=PARENT_MANIFEST,
                   controllerProofSha256=digest(building / "SCENE-REGRESSION.json"), archiveProof=inputs["archiveProof"]["sha256"],
                   files=manifest["files"], localDependencies=manifest["localDependencies"], nativeAccepted=False,
                   actorLocalFunctionalCheck=inputs["functionalCheck"]["sha256"], actorLocalBodyBindings=bindings_sha,
                   actorLocalControllerBindings=inputs["controllerBindings"]["sha256"],
                   actorLocalBankReadback=archive["bankReadbackSha256"], stagingScriptSha256=digest(Path(__file__)),
                   parentEvidenceScope="lineage/scene.21")
    save(building / "scene-runtime.json", runtime)
    manifest.update(version=VERSION, sourceTreeSha256=digest(building / "scene-runtime.json"), nativeAcceptance=False)
    save(building / "installer/package-manifest.json", manifest)
    (building / "VERSION").write_text(VERSION + "\n", encoding="utf-8")
    with (building / "README.md").open("a", encoding="utf-8") as doc:
        doc.write("\nThe standing-punch receiver uses its own opening mark as its horizontal motion origin. The paired controller and motion bank are staged together. The forward motion, marks, other drills, schedules and audience behavior are retained. Offline position-reporting checks are separate from in-game visual acceptance.\n")
    _, verified, reopened = driver["load_release"](engine, building)
    need(verified == manifest and reopened == payload, "Actual installer reopens all 21 current scripts")
    need({key for key in original if original[key] != reopened[key]} == {CONTROLLER}, "Twenty original scripts exact")
    need(set(manifest["localDependencies"]) == set(parent_manifest["localDependencies"]) and
         manifest["localDependencies"][STAFF_NAMES] == parent_manifest["localDependencies"][STAFF_NAMES], "Other dependencies exact")
    for name in ("install.py", "transaction_engine.py"):
        need(digest(PARENT / "installer" / name) == digest(building / "installer" / name), "Installer preserved")
    for path in PARENT.glob("*.PRIVATE.json"):
        need(digest(path) == digest(building / path.name), "Inherited feature evidence exact")
    result = dict(previous, status="PRIVATE_ACTOR_LOCAL_RECEIVER_STAGED", version=VERSION,
                  parentManifest=PARENT_MANIFEST, manifestSha256=digest(building / "installer/package-manifest.json"),
                  archiveFile=private_archive.as_posix(), archiveSHA256=required["sha256"], archiveBytes=required["bytes"],
                  archiveProofSha256=inputs["archiveProof"]["sha256"], archiveReusedFromParent=False,
                  previousBankReceipt=previous["bankReceipt"], bankReceipt=archive["bankReadbackSha256"],
                  bankReceiptKind="ACTOR_LOCAL_PHYSICAL_BANK_READBACK",
                  controllerReceipt=digest(building / "SCENE-REGRESSION.json"), controllerSha256=fixture["controllerSha256"],
                  nativeControllerVersion=native_version, stagingScriptSha256=digest(Path(__file__)),
                  actorLocalFunctionalCheck=inputs["functionalCheck"]["sha256"], actorLocalBodyBindings=bindings_sha,
                  actorLocalControllerBindings=inputs["controllerBindings"]["sha256"], stagingInputsSha256=expected_sha,
                  changedLua=1, unchangedLua=20, installed=False, nativeAccepted=False,
                  parentEvidenceScope="lineage/scene.21", parentArchivePinRejected=True)
    save(building / "SCENE-TRIAL-VERIFIED.json", result)
    # No deletion or overwrite: both resolved paths are within this fresh private case.
    building.rename(output)
    save(HOME / "STAGE-CLOSED.PRIVATE.json", dict(version=VERSION, stage=output.as_posix(),
         manifestSha256=result["manifestSha256"], reportSha256=digest(output / "SCENE-TRIAL-VERIFIED.json"),
         inputsSha256=expected_sha, stagingScriptSha256=digest(Path(__file__)), installerLoadReleaseUsed=True, archiveReadPasses=1,
         changedLua=1, unchangedLua=20, installed=False, nativeGame=False))
    print(json.dumps(dict(stage=output.as_posix(), manifestSha256=result["manifestSha256"],
          reportSha256=digest(output / "SCENE-TRIAL-VERIFIED.json"), archiveSHA256=required["sha256"])))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args()
    stage(args.inputs, args.sha256)
