"""Bind the reopened Soldier2 and Command route banks to their independent motion and setup-hold checks."""
from pathlib import Path
import argparse
import hashlib
import json

SOURCE = "17eb172c92c52ad6241aa1163629a0feb1c9343bdba23371c503c42d9b4517d8"
BUILD = "b9bbf91b6dd244e6e700b9cd3dd34df5d6dd11ce6e661d952a4cc559ca694038"
HOLDS = "82ec3bd1f0848051ea5e9baa5e845c9a92aaa4914755c71a2b6dfdfbe506921a"
ROUTES = "9b1ef41fc8f640d1ac5d78a89f5d7ce3c79b82b422a19592623a91dd97a9aad6"
OLD_MOTIONS = "76365c46234e48d1bff5d747839fd5cc471a642a3af421e004213056679b1d4f"
ORDER = "bd051e9dfb597a266a8e9b768bf56a635895ca449c10fdb07062346192530ce8"
WRITER = "8dca8f9c8161984487564a751a71f97462787d8ba367f98a9381bcc222aac44c"
EXPECTED = {(side, rnd) for side in "ab" for rnd in (1, 2)}

def need(condition, message):
    if not condition:
        raise ValueError(message)

def checked_json(path, expected_hash):
    data = path.read_bytes()
    need(hashlib.sha256(data).hexdigest() == expected_hash, "Different evidence: "+path.name)
    return json.loads(data)

def verify_file(row):
    path = Path(row["path"])
    h = hashlib.sha256()
    with path.open("rb") as source:
        for section in iter(lambda:source.read(1024**2), b""):
            h.update(section)
    need(path.stat().st_size == row["bytes"] and h.hexdigest() == row["sha256"], "Different physical file: "+path.name)

def strings(value):
    if isinstance(value, dict):
        for item in value.values():
            yield from strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)
    elif isinstance(value, str):
        yield value

def accept(root, final_path, final_sha, output):
    final = checked_json(final_path, final_sha)
    build = checked_json(root/"imbarms17/b/ARM-BANK-BUILD.PRIVATE.json", BUILD)
    holds = checked_json(root/"imb-arm-setup-hold-review-20261119/INDEPENDENT-HOLD-REVIEW.PRIVATE.json", HOLDS)
    source = checked_json(root/"imb-010060-arm-reset-r2-20261119/R2-CLOSED.PRIVATE.json", SOURCE)
    route = checked_json(root/"imb-arm-check-approaches-20261119/CLOSED-ARM-CHECK-ROUTES.PRIVATE.json", ROUTES)
    route_details = checked_json(Path(route["verification"]["path"]), route["verification"]["sha256"])
    need({BUILD,HOLDS}.issubset(set(strings(final))) and final["candidateFPK"] == build["candidateFPK"],
         "Final bank evidence must bind both the physical build and independent hold acceptance")
    need(build["parentFpkSha256"] == OLD_MOTIONS and build["sourceEntries"] == 1403 and
         build["finalEntries"] == 1411 and build["otherFpkMembers"] == 9 and build["appendedCount"] == 8,
         "Four existing physical roles and four entry holds must augment the correct bank")
    order = checked_json(root/"imbarms17/ARM-BANK-ORDER.PRIVATE.json", ORDER)
    ack = checked_json(root/"imbarms17/ARM-BANK-WRITER-ACK.PRIVATE.json", WRITER)
    need(final["status"] == "CLOSED_PRIVATE_ARM_BANK_PHYSICAL_AND_INDEPENDENT_POSE_ACCEPTED" and
         ack["acceptedReceipt"]["sha256"] == final_sha and ack["candidateFPK"] == final["candidateFPK"] and
         ack["allThisCaseWritersClosed"] and ack["closesPrivateAssetFilesOnly"] and final["finalAcceptanceWriterClosed"] and
         final["independentHoldReview"]["sha256"] == HOLDS and final["orderQualification"]["sha256"] == ORDER,
         "Closed physical bank and writer evidence")
    need(order["sourceBuildReceiptSHA256"] == BUILD and final["originalRelativeMtarKeyOrderExact"] and
         all(order[k] for k in ("parentUnsignedKeySorted","candidateUnsignedKeySorted","originalRelativeKeyOrderExact",
                                "sameOriginalKeySet","exactlyEightNewKeys","physicalFpkMemberOrderAndReferencesExact")),
         "Original registrations in preserved relative order")
    need(order["first1403CandidateKeysEqualAllOriginals"] is False and
         build["originalMtarTableOrderExact"] is False and order["changedOriginalOrdinalCount"] == 1297 and
         order["unchangedOriginalOrdinalCount"] == 106 and order["maximumOriginalOrdinalIncrease"] == 8 and
         order["originalNegativeOrdinalShifts"] == 0 and len(order["newRegistrations"]) == 8,
         "Physical ordering must agree with the eight sorted insertions")
    for key in ("allOriginal1403MotionsAndSidecarsByteExact", "originalRegistrationKeysExact",
                "otherFpkMembersExact", "fpkMemberOrderAndReferencesExact","physicalMtarReopened",
                "physicalFpkReopened", "legacyArmOneShotsRetained", "standingPunchKickGroundedRetained","bankWorkerClosed"):
        need(build[key] is True, "Bank check failed: "+key)
    need(holds["closedR2SHA256"] == SOURCE and build["sourceBodyPacket"]["sha256"] == SOURCE and
         holds["allActualPackedKeysMatchWithoutRequantization"] and holds["noHorizontalRebasing"], "Exact first keys")
    tests = {(row["physicalFrame"],row["round"]):row for row in holds["checks"]}
    need(set(tests)==EXPECTED and len(holds["rawChecks"])==4, "Independent checks for every physical actor and round")
    for row in holds["rawChecks"]:
        need(row["rawAll56ControlsAll7KeysExact"] and row["keyComparisons"]==392, "Seven actual packed poses")
    paths = set()
    for kind, evidence, frames in (("fullRound","full",290),("setupHold","hold",6)):
        rows = [row for row in build["appendedNames"] if row["kind"] == kind]
        need({(row["physicalFrame"],row["round"]) for row in rows}==EXPECTED, "Missing registered "+kind)
        for row in rows:
            check = tests[(row["physicalFrame"],row["round"])]
            need(row["frames"]==frames and row["sha256"]==check[evidence]["sha256"] and check["passed"] and
                 check["nativeSamples"]==7 and check["quarterFrameSamplesChecked"]==25, "Reopened pose "+row["name"])
            for key in ("all96MaximumDifferenceFromR2FirstMm","all96MaximumRotationDifferenceDegrees",
                        "all96StationaryPositionDriftMm","dressed142PerShoeMaximumDifferenceFromR2FirstMm","rootPositionDriftMm"):
                need(check[key]==0, "Pose mismatch: "+row["name"]+" "+key)
            paths.add(row["path"])
    need(len(paths)==8 and source["roundIntervals"]==290, "Eight distinct registered motion paths")
    need(route["writerClosed"] and route_details["sourceRoutes"]==740 and route_details["candidateRoutes"]==744
         and route_details["sourceNodes"]==1495 and route_details["candidateNodes"]==1503
         and route_details["original740RoutesAndSpectatorsByteExact"] and route_details["originalOrdinalsAndDerivedParametersExact"]
         and route_details["physicalFPKReopened"] and route_details["removalInverseExact"], "Reopened physical station approaches")
    verify_file(build["candidateFPK"])
    verify_file(route["candidateFPK"])
    result = {"status":"ACCEPTED_ARM_CHECK_BANKS","installed":False,"nativeGameplay":False,
              "oldEntries":1403,"newEntries":1411,"previousMotionsSHA256":OLD_MOTIONS,
              "motionFPK":build["candidateFPK"],"routeFPK":route["candidateFPK"],
              "motionReceiptSHA256":final_sha,"motionReceipt":str(final_path),"physicalMotionBuildSHA256":BUILD,
              "bodyClosureSHA256":SOURCE,"holdReviewSHA256":HOLDS,"routeClosureSHA256":ROUTES,
              "priorMotionsAndSidecarsExact":True,"otherMotionPackageMembersExact":True,
              "priorMtarContiguousPrefixEqual":build["originalMtarTableOrderExact"],
              "orderQualificationSHA256":ORDER,"bankWriterAckSHA256":WRITER,"priorRelativeMtarKeyOrderExact":True,
              "originalOrdinalsShifted":order["changedOriginalOrdinalCount"],
              "originalOrdinalsStable":order["unchangedOriginalOrdinalCount"],
              "maximumOrdinalIncrease":order["maximumOriginalOrdinalIncrease"],
              "fourHoldsMatchReopenedBodyEntries":True,"registeredPaths":sorted(paths),
              "routeCount":744,"prior740RoutesExact":True}
    data=(json.dumps(result,indent=2,allow_nan=False)+"\n").encode()
    if output.exists():
        need(output.read_bytes()==data,"Different input acceptance already exists")
    else:
        with output.open("xb") as dest:
            dest.write(data)
    print(output.name,hashlib.sha256(data).hexdigest())

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("final",type=Path)
    parser.add_argument("final_sha256")
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    accept(args.root,args.final,args.final_sha256,args.output)
