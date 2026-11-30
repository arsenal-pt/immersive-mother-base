"""Stage the two ordinary training pairs and four optional spectators for a private Command 1 test."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import uuid

VERSION = "1.0.0-scene.14"
ARCHIVE = "master/0/00.dat"
PARENT_MANIFEST = "197b482379dec0b4934a2733d28f387e6398ecf8d796b81d49463e2c47050fcf"
PARENT_SCENE = "1ef51b19274cc96c261747d9de0412da0eb50ba2202f7630fb020ea2c8807be0"
PARENT_ARCHIVE = "03221f9a62b4cff31437c75db6e8fc7d9028c36d6bcbb02433f7e583fcc9050a"
SEATS = "982e4b8b89db6442259f6840afcd3e0a9c8aca1bb0ff019f300d2dbade6a1081"
MOVEMENT = {
    "RECEIVER-QA.PRIVATE.json": "3d967d2776b10dbaa1af31ad92f4d5fcef9bacb0d76ac8c98e084314a75e1150",
    "MUSTER-QA.PRIVATE.json": "e75825c29450bb5753043f710146baef912382a4126691455c00fed408f9aaef",
    "TRAINING-HANDOFF-QA.PRIVATE.json": "b6aaaf82a3f3bc7e61af5e3bf485abbd1001c12b882bfd75a81bd399621b1244",
    "FOOTWORK-QA.PRIVATE.json": "c13d6bf735e11dab898796f6796f82abe34b533d6552769298158387ea64f8b1",
    "PUNCH-QA.PRIVATE.json": "72e03ccf80efa11182882213c207ce86859a9d62deaa5289a72d4129dc58219f",
    "KICK-QA.PRIVATE.json": "b35397c4ecd46a98bfb251cc2e96c0953437b63608e175e07d36d54b4dc0249e",
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(file):
    with file.open("rb") as reader:
        return hashlib.file_digest(reader,"sha256").hexdigest()


def obj(file):
    return json.loads(file.read_bytes())


def write(file, value):
    with file.open("x", encoding="utf-8", newline="\n") as dest:
        json.dump(value,dest,ensure_ascii=False,indent=2)
        dest.write("\n")


def stage(parent, scripts, archive_proof, route_proof, seats, audience_test, station_test, output):
    require(not output.exists(), "The private release already exists")
    require(digest(parent/"installer/package-manifest.json") == PARENT_MANIFEST
            and digest(parent/"SCENE-TRIAL-VERIFIED.json") == PARENT_SCENE, "Expected scene.13")
    before = obj(parent/"SCENE-TRIAL-VERIFIED.json")
    require(before["version"] == "1.0.0-scene.13" and before["archiveSHA256"] == PARENT_ARCHIVE, "Parent release identity")
    archive = obj(archive_proof)
    require(archive["status"] == "PRIVATE_TRAINING_AUDIENCE_ARCHIVE_VERIFIED" and archive["parentSha256"] == PARENT_ARCHIVE
            and archive["unchangedMotionBank"] == "e06ebba6ddc28d6c2d5e0809acb611838d4d962368dce439eec3947fbea0c3e9"
            and archive["routeOrdinal"] == 1610 and archive["membersReopened"] == 1989 and archive["unchangedMembers"] == 1988
            and archive["allMemberOrdinalsExact"] and archive["manifestFlagsPreserved"], "Previously reviewed training clips and physical QAR entries")
    require(archive["routeProofSHA256"] == digest(route_proof) and archive["seatSHA256"] == digest(seats) == SEATS,
            "Saved route and physical marks")
    module_file = scripts/"AUDIENCE-MODULES.PRIVATE.json"
    changes, tests, stations = obj(module_file), obj(audience_test), obj(station_test)
    require(changes["parentManifest"] == PARENT_MANIFEST and changes["seatsSha256"] == tests["routeSeatMapSha256"] == SEATS
            and len(changes["modules"]) == 4 and len(tests["results"]) == 9 and tests["simulatedEngine"], "Tested staff package")
    normal = tests["results"]["ordinary"]
    require(normal["rounds"] == 4 and normal["cycles"] == 2 and normal["audience"]["arrived"] == normal["audience"]["returned"] == 4
            and tests["results"]["unreachable"]["cycles"] == 2
            and stations["passed"] and stations["independentStationRounds"] and stations["releasedCue"], "Ordinary independent drill and spectators")
    require(digest(parent/"installer/install.py") == "5347384bd948068776729210f307b987c226c0e8b63c5859ba01b2a6d0326a12", "Release installer")
    installer = runpy.run_path(str(parent/"installer/install.py"))
    engine = installer["load_engine"](parent/"installer/transaction_engine.py")
    _, manifest, prior = installer["load_release"](engine,parent)
    require(len(prior) == 21 and manifest["localDependencies"][ARCHIVE]["sha256"] == PARENT_ARCHIVE, "Source release")
    archive_file = Path(archive["candidate"])
    with installer["readonly_dependency"](archive_file) as file:
        binding = {"bytes": archive_file.stat().st_size, "sha256": hashlib.file_digest(file,"sha256").hexdigest()}
    require(binding == {"bytes": archive["bytes"], "sha256": archive["candidateSHA256"]} and binding["sha256"] != PARENT_ARCHIVE,
            "Physical training archive")
    building = output.with_name("audience-stage-" + uuid.uuid4().hex)
    (building/"installer").mkdir(parents=True)
    for name in ("installer/install.py", "installer/transaction_engine.py", "LICENSE", *MOVEMENT):
        if name in MOVEMENT:
            require(digest(parent/name) == MOVEMENT[name], "Retained movement evidence " + name)
        shutil.copyfile(parent/name, building/name)
    proofs = {"AUDIENCE-MODULES.PRIVATE.json": module_file, "AUDIENCE-QA.PRIVATE.json": audience_test,
              "AUDIENCE-STATIONS-QA.PRIVATE.json": station_test, "AUDIENCE-SEATS.PRIVATE.json": seats,
              "AUDIENCE-ROUTES.PRIVATE.json": route_proof}
    for name, path in proofs.items():
        shutil.copyfile(path, building/name)
        require(digest(building/name) == digest(path), "Private evidence " + name)
    payload, hashes = {}, {}
    changed = changes["modules"]
    for row in manifest["files"]:
        path, key = row["source"], row["target"]
        raw = (scripts/path).read_bytes()
        hashed = hashlib.sha256(raw).hexdigest()
        if path in changed:
            require(changed[path] == {"before": row["sha256"], "after": hashed} and raw != prior[key]
                    and tests["sourceModules"][Path(path).name] == hashed, "Tested changed module " + path)
        else:
            require(raw == prior[key], "Existing actor and trainer behavior " + path)
        if path.endswith("/NativeCqcTraining.lua"):
            require(stations["controllerSha256"] == hashed, "Independent grounded fixture source")
        destination = building/path
        destination.parent.mkdir(parents=True,exist_ok=True)
        destination.write_bytes(raw)
        payload[key], hashes[key] = raw, hashed
        row.update(size=len(raw),sha256=hashed)
    controller = dict(status="PRIVATE_AUDIENCE_AND_TRAINING_VERIFIED_OFFLINE", luaSHA256=hashes,
                      previousControllerSha256=before["controllerReceipt"], routes=archive["routeSHA256"],
                      audienceChecks=digest(audience_test), independentStationChecks=digest(station_test),
                      occupiedMarks=4, directionsPerMark=2, nativeGameplay=False)
    write(building/"SCENE-REGRESSION.json",controller)
    controller_pin = digest(building/"SCENE-REGRESSION.json")
    manifest["localDependencies"][ARCHIVE] = binding
    write(building/"scene-runtime.json",dict(version=VERSION, parentSha256=PARENT_MANIFEST, controllerProofSha256=controller_pin,
          archiveProofSha256=digest(archive_proof), files=manifest["files"], localDependencies=manifest["localDependencies"],
          nativeAcceptance=False))
    manifest.update(version=VERSION,sourceTreeSha256=digest(building/"scene-runtime.json"))
    write(building/"installer/package-manifest.json",manifest)
    (building/"VERSION").write_text(VERSION+"\n",encoding="utf8")
    (building/"README.md").write_text("# Command 1 training\n\n"
        "Start a two-pair drill with `cqc_grounded_counter`, `cqc_punch_counter` or `cqc_kick_cycle`. "
        "Up to four nearby, off-duty soldiers walk to the viewing marks and turn toward the other station after an exchange. "
        "Muster takes priority. Use `cqc_stop` to stop the drill. Ordinary game observation is pending.\n",encoding="utf8")
    _, loaded_manifest, loaded_payload = installer["load_release"](engine,building)
    require(loaded_manifest == manifest and loaded_payload == payload, "Release installer verification")
    report = dict(before, status="PRIVATE_TRAINING_AUDIENCE_STAGED", version=VERSION,
                  manifestSha256=digest(building/"installer/package-manifest.json"), archiveSHA256=binding["sha256"],
                  archiveBytes=binding["bytes"], archiveFile=archive_file.as_posix(), archiveProofSha256=digest(archive_proof),
                  controllerReceipt=controller_pin, audienceReceipt=digest(audience_test), stationReceipt=digest(station_test),
                  routeReceipt=digest(route_proof), seatReceipt=SEATS, parentManifest=PARENT_MANIFEST,
                  changedLua=4, unchangedLua=17, parentArchivePinRejected=True, installed=False, nativeAccepted=False)
    write(building/"SCENE-TRIAL-VERIFIED.json",report)
    building.rename(output)
    print(VERSION,report["manifestSha256"],controller_pin,binding["sha256"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("parent","scripts","archive_proof","route_proof","seats","audience_test","station_test","output"):
        parser.add_argument(name,type=Path)
    stage(**{name: path.resolve() for name, path in vars(parser.parse_args()).items()})
