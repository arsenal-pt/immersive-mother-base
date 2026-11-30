"""Close the private spectator handoff against the completed physical readbacks."""
import copy
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    require(path.is_file() and path.stat().st_size < 8 * 1024 * 1024, "Unexpected handoff artifact extent")
    return path.read_bytes()


def info(path):
    body = read(path)
    return {"path": str(path), "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}


def check(row):
    require(info(Path(row["path"])) == row, "Physical artifact changed after its readback")


def write(path, value):
    with path.open("x", encoding="utf-8") as output:
        json.dump(value, output, indent=2)
        output.write("\n")


def main():
    verified_path = ROOT / "SPECTATOR-ROUTES-VERIFIED.PRIVATE.json"
    report = json.loads(read(verified_path))
    require(report["status"] == "PRIVATE_EIGHT_SPECTATOR_ROUTES_VERIFIED_NATIVE_OPEN", "Completed route verification is required")
    for key in (
        "existingOrdinalsAndFloatBitsExact", "existingEventsAndRawTimingExact", "oldRawSectionPrefixesExact",
        "bothEarlierFighterWalkGroupsPreserved", "independentRawSerializerSourceInverseExact",
        "independentRemovalReconstructsSource", "all740RoutesIndependentlyReopened", "allEightNewRecordsIndependentlyVerified",
        "completeDerivedTypedParametersEqual", "sourceFPKControlExact", "physicalFPKReopened",
        "previousCoordinateCorruptionRejected", "changedWaitWordRejected",
    ):
        require(report[key] is True, "Required route verification is incomplete: " + key)
    require((report["sourceRoutes"], report["candidateRoutes"], report["sourceNodes"], report["candidateNodes"])
            == (732, 740, 1479, 1495), "Unexpected route or node count")
    manifest_path = ROOT / "SOURCE-AND-BUILD-MANIFEST.PRIVATE.json"
    manifest = json.loads(read(manifest_path))
    for group in ("artifacts", "tools", "inputs"):
        for row in manifest[group]:
            check(row)
    check(manifest["output"])
    check(manifest["luaDataReader"])
    check(manifest["failedWriters"])
    for key in ("sourceFPK", "sourceFRT", "seats", "candidateFRT", "candidateFPK", "reopenedFRT"):
        check(report[key])

    seats = json.loads(read(Path(report["seats"]["path"])))
    final = copy.deepcopy(seats)
    require([seat["id"] for seat in seats["seats"]] ==
            ["rear-left", "rear-right", "left-flank", "right-flank"], "Required spectator order changed")
    verified_routes = {route["name"]: route for route in report["routes"]}
    all_hashes = []
    for seat in final["seats"]:
        require([direction["station"] for direction in seat["routes"]] == [1, 2], "Required station direction order changed")
        for direction in seat["routes"]:
            actual = verified_routes[direction["name"]]
            require(direction["hash"] == actual["hash"], "Direction name/hash binding differs")
            require(all(seat[axis] == actual[axis] for axis in ("x", "y", "z")), "Directions no longer share the spectator endpoint")
            dx = direction["targetCenter"]["x"] - seat["x"]
            dz = direction["targetCenter"]["z"] - seat["z"]
            radians = math.atan2(dx, dz) % (2 * math.pi)
            require(abs(radians - direction["yawRadians"]) < 1e-12 and
                    abs(math.degrees(radians) - direction["yawDegrees"]) < 1e-10,
                    "Bearing does not face the actual returned station center")
            direction["encodedYawDegrees"] = actual["decodedYawDegrees"]
            direction["angularErrorDegrees"] = actual["angularErrorDegrees"]
            all_hashes.append(direction["hash"])
    require(len(set(all_hashes)) == 8 and min(all_hashes) > 4294957805, "Sorted appended hash qualification differs")
    final.update(
        status="PRIVATE_SPECTATOR_FRT_AND_FPK_VERIFIED_NATIVE_OPEN",
        offlineVerified=True,
        candidateFPK=report["candidateFPK"],
        candidateFRT=report["candidateFRT"],
        verification=info(verified_path),
        sourceAndBuildManifest=info(manifest_path),
        constructorQualification=report["originalConstructorAppend"],
        failedWriterEvidence=manifest["failedWriters"],
        originalSeats=report["seats"],
        maximumFacingQuantizationErrorDegrees=max(route["angularErrorDegrees"] for route in report["routes"]),
    )
    final_path = ROOT / "SPECTATOR-SEATS-VERIFIED.PRIVATE.json"
    write(final_path, final)
    handoff = dict(
        status=final["status"],
        seats=info(final_path),
        candidateFPK=report["candidateFPK"],
        verification=info(verified_path),
        buildManifest=info(manifest_path),
        closingCode=info(Path(__file__)),
        physicalArtifactsRechecked=True,
        maximumFacingQuantizationErrorDegrees=final["maximumFacingQuantizationErrorDegrees"],
        minimumFighterMarkClearanceMetres=min(seat["fighterMarkClearanceMetres"] for seat in final["seats"]),
        nativeGameplay=False,
        installed=False,
    )
    write(ROOT / "CLOSED-SPECTATOR-HANDOFF.PRIVATE.json", handoff)
    print(json.dumps(handoff, indent=2))


if __name__ == "__main__":
    main()

