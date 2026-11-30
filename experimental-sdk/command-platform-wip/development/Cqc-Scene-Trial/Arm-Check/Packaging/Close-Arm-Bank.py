"""Bind the physically reopened arm bank to the independent hold review.
Offline private asset acceptance only; no DAT, game, controller or canonical access.
"""
from pathlib import Path
import hashlib
import json

HERE = Path(__file__).resolve().parent
PRIVATE = HERE.parent
BUILD_SHA = "b9bbf91b6dd244e6e700b9cd3dd34df5d6dd11ce6e661d952a4cc559ca694038"
REVIEW_SHA = "82ec3bd1f0848051ea5e9baa5e845c9a92aaa4914755c71a2b6dfdfbe506921a"
REVIEW_ACK_SHA = "98d3faeb1d53c8caa86cc7281cf9195fb00dc86609f538e1fc3d894577da66be"
FPK_SHA = "e7bfd534818efda5476ec55e254069d7cb1e2c9cac0e2f66099878fae4534f8d"

def require(condition, message):
    if not condition:
        raise ValueError(message)

def file_info(path, limit=32 * 1024 * 1024):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), "Named regular file required: " + str(path))
    size = path.stat().st_size
    require(size <= limit, "Named file read bound: " + str(path))
    with path.open("rb") as stream:
        sha = hashlib.file_digest(stream, "sha256").hexdigest()
    return dict(path=str(path), bytes=size, sha256=sha)

def read_pinned(path, pin):
    path = Path(path)
    data = path.read_bytes()
    require(len(data) <= 1024 * 1024 and hashlib.sha256(data).hexdigest() == pin,
            "Receipt pin: " + str(path))
    return json.loads(data), dict(path=str(path), bytes=len(data), sha256=pin)

def write_new(path, value):
    with Path(path).open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(value, indent=2) + "\n")

def main():
    final_path = HERE / "CLOSED-ARM-BANK.PRIVATE.json"
    ack_path = HERE / "ARM-BANK-WRITER-ACK.PRIVATE.json"
    require(not final_path.exists() and not ack_path.exists(), "One separate closing record only")
    bank, bank_pin = read_pinned(HERE / "b/ARM-BANK-BUILD.PRIVATE.json", BUILD_SHA)
    order, order_pin = read_pinned(HERE / "ARM-BANK-ORDER.PRIVATE.json",
        "bd051e9dfb597a266a8e9b768bf56a635895ca449c10fdb07062346192530ce8")
    require(order["sourceBuildReceiptSHA256"] == BUILD_SHA
            and order["parentUnsignedKeySorted"] and order["candidateUnsignedKeySorted"]
            and order["originalRelativeKeyOrderExact"] and order["exactlyEightNewKeys"]
            and order["sameOriginalKeySet"], "Actual sorted key merge and original relative order")
    review_path = PRIVATE / "imb-arm-setup-hold-review-20261119/INDEPENDENT-HOLD-REVIEW.PRIVATE.json"
    review, review_pin = read_pinned(review_path, REVIEW_SHA)
    ack_candidates = [path for path in review_path.parent.iterdir()
                      if path.is_file() and "ACK" in path.name.upper()]
    require(len(ack_candidates) <= 4, "Bounded review ACK names")
    matching = []
    for path in ack_candidates:
        item = file_info(path, 1024 * 1024)
        if item["sha256"] == REVIEW_ACK_SHA:
            matching.append(item)
    require(len(matching) == 1, "Exact closed independent review ACK")
    review_ack, review_ack_pin = read_pinned(matching[0]["path"], REVIEW_ACK_SHA)
    require(bank["status"] == "PHYSICAL_BANK_REOPENED_INDEPENDENT_HOLD_ACCEPTANCE_PENDING"
            and bank["bankWorkerClosed"] and bank["sourceEntries"] == 1403
            and bank["finalEntries"] == 1411 and bank["appendedCount"] == 8,
            "Completed physical source build")
    preserved = (
        "allOriginal1403MotionsAndSidecarsByteExact", "originalRegistrationKeysExact",
        "sharedControlsExceptCountAndRelocationExact", "otherFpkMembersExact",
        "fpkMemberOrderAndReferencesExact", "physicalMtarReopened",
        "physicalFpkReopened", "legacyArmOneShotsRetained", "standingPunchKickGroundedRetained")
    require(all(bank[key] for key in preserved), "Physical preservation checks")
    require(review["status"] == "PASS_CLOSED_INDEPENDENT_OFFLINE_HOLD_REVIEW"
            and review["originalSourcesUnchanged"] and review["noHorizontalRebasing"]
            and review["allActualPackedKeysMatchWithoutRequantization"]
            and not review["nativeGameplay"] and len(review["checks"]) == 4
            and len(review["rawChecks"]) == 4,
            "Closed independent offline hold check")
    additions = {row["path"]: row for row in bank["appendedNames"]}
    require(len(additions) == 8, "Eight unique actual registrations")
    metrics = (
        "all96MaximumDifferenceFromR2FirstMm", "all96MaximumRotationDifferenceDegrees",
        "all96StationaryPositionDriftMm", "dressed142PerShoeMaximumDifferenceFromR2FirstMm",
        "rootPositionDriftMm")
    hold_summary = []
    for check in review["checks"]:
        raw = next(row for row in review["rawChecks"] if row["name"] == check["name"])
        require(check["passed"] and check["nativeIntervals"] == 6
                and check["nativeSamples"] == 7 and check["quarterFrameSamplesChecked"] == 25
                and all(check[key] == 0 for key in metrics)
                and raw["rawAll56ControlsAll7KeysExact"]
                and raw["positiveFrameDeltas"] == 336 and raw["keyComparisons"] == 392,
                "Exact static decoded hold: " + check["name"])
        for alias, evidence in ((raw["fullAlias"], check["full"]),
                                (raw["holdAlias"], check["hold"])):
            row = additions[alias]
            require(row["sha256"] == evidence["sha256"] and row["bytes"] == evidence["bytes"],
                    "Independent review bound to actual registration")
            reopened = file_info(row["actualReopenedBody"]["path"], 1024 * 1024)
            require(reopened == row["actualReopenedBody"]
                    and reopened["sha256"] == evidence["sha256"],
                    "Actual reopened body retains independently reviewed input")
        hold_summary.append(dict(name=check["name"], round=check["round"],
                                 physicalFrame=check["physicalFrame"],
                                 samples=25, bones=96, controls=56, keysPerControl=7,
                                 maximumJointDifferenceMm=0, maximumRotationDifferenceDegrees=0,
                                 maximumDressedSoleDifferenceMm=0, stationaryDriftMm=0,
                                 lowestDressedSoleMm=check["lowestDressedSoleMm"]))
    candidate = file_info(bank["candidateFPK"]["path"])
    require(candidate == bank["candidateFPK"] and candidate["sha256"] == FPK_SHA,
            "Fresh final candidate FPK identity")
    require(bank["sourceFPK"]["sha256"] == bank["parentFpkSha256"]
            == "76365c46234e48d1bff5d747839fd5cc471a642a3af421e004213056679b1d4f",
            "Exact scene.16/15 parent FPK")
    rows = [{key: row[key] for key in (
        "path", "key", "name", "round", "physicalFrame", "kind", "bytes",
        "frames", "sha256", "registeredInCandidate", "actualReopenedBody")}
            for row in bank["appendedNames"]]
    require(sum(row["bytes"] for row in rows) == 445376, "Actual eight body bytes")
    size_delta = candidate["bytes"] - bank["sourceFPK"]["bytes"]
    require(size_delta == 445632, "Only eight 32-byte rows and body payload size increment")
    receipt = dict(
        status="CLOSED_PRIVATE_ARM_BANK_PHYSICAL_AND_INDEPENDENT_POSE_ACCEPTED",
        candidateFPK=candidate, candidateMtar=bank["candidateMtar"],
        parentFPK=bank["sourceFPK"], parentFpkSha256=bank["parentFpkSha256"],
        parentMtarSha256=bank["parentMtarSha256"],
        sourceEntries=1403, finalEntries=1411, appendedCount=8, appendedNames=rows,
        fullRoundIntervals=290, setupHoldIntervals=6,
        allOriginal1403MotionsAndSidecarsByteExact=True,
        originalRegistrationKeysExact=True,
        originalMtarTableOrderExact=bank["originalMtarTableOrderExact"],
        originalRelativeMtarKeyOrderExact=True,
        orderQualification=order_pin,
        ordering=dict(parentUnsignedKeySorted=True, candidateUnsignedKeySorted=True,
            changedOriginalOrdinalCount=order["changedOriginalOrdinalCount"],
            unchangedOriginalOrdinalCount=order["unchangedOriginalOrdinalCount"],
            maximumOriginalOrdinalIncrease=order["maximumOriginalOrdinalIncrease"],
            originalNegativeOrdinalShifts=order["originalNegativeOrdinalShifts"],
            newRegistrations=order["newRegistrations"],
            scope="Exact sorted key merge. The raw build's prefix-order flag is false; all original relative key order is exact. Native loader acceptance remains unobserved."),
        sharedControlsExceptCountAndRelocationExact=True,
        otherFpkMembersExact=True, unchangedOtherFpkMembers=9,
        fpkMemberOrderAndReferencesExact=True,
        physicalMtarReopened=True, physicalFpkReopened=True,
        independentlyDecodedHolds=True, independentChecks=hold_summary,
        finalCandidateFpkFreshPhysicalHash=True, actualReopenedEightBodyHashesFreshlyChecked=True,
        inputAndOutputSizeAccounting=dict(
            parentFpkBytes=bank["sourceFPK"]["bytes"], candidateFpkBytes=candidate["bytes"],
            sizeDeltaBytes=size_delta, newBodyBytes=445376, eightMtarTableRowsBytes=256,
            offsets="Global bank offsets/count/relocation can change; original motion and sidecar payloads remain byte exact."),
        priorOneShotArmIdsPreserved=True, standingPunchKickGroundedPriorBankPreserved=True,
        gameVisibleAliasesActuallyRegisteredInCandidate=True,
        integrationContract=dict(setupHoldsOnlyAtFirstArrivalOrRealWalkedRecovery=True,
            cleanRoundsContinueDirectlyAfterPairedEnds=True, physicalSidesAndHeadingsRemainFixed=True),
        sourceBuildReceipt=bank_pin, independentHoldReview=review_pin,
        independentReviewWriterACK=review_ack_pin,
        originalFullBodyPacket=bank["sourceBodyPacket"],
        originalFullBodyWriterACK=bank["sourceBodyWriterACK"],
        originalRawHoldProof=bank["setupRawProof"],
        implementation=[file_info(HERE / name, 1024 * 1024) for name in (
            "Build-Packed-First-Key-Holds.py", "Materialize-Closed-R2-Holds.py",
            "Append-Closed-Arm-Bank.py", "Inspect-Arm-Bank-Order-R2.py", "Close-Arm-Bank.py")],
        limitsPreserved=bank["resourcePolicy"],
        scope="Private Soldier2 FPK asset only. Root owns controller, aggregate archive and native trial.",
        physicalDatReadOrWritten=False, gameProcessAccess=False, installed=False,
        nativeGameplayAccepted=False, publicFilesChanged=False, canonicalOrGitEdits=False,
        remainingGameplayAcceptance="Mount through root's separately verified archive; observe actual ordinary Command 1 actors, approach/facing/foot contact, both role cycles and duty release.",
        inspectionHistory="An earlier read-only ACK-name inspection matched a readback directory and stopped with PermissionError before bank/ACK inspection. The corrected selector admits regular files only. A separate R1 order observer stopped at its wrong header tuple-slice assertion; its script and diagnostic are preserved, and R2 uses the pinned parser's exact named header mapping. Neither failed observer changed source/candidate artifacts. Provisional quaternion byte-order concern was ruled out by the independent raw and native decoder checks.",
        bankWorkerClosed=True, finalAcceptanceWriterClosed=True)
    write_new(final_path, receipt)
    final_pin = file_info(final_path, 1024 * 1024)
    write_new(ack_path, dict(
        status="CLOSED_WRITER_ACK", acceptedReceipt=final_pin,
        sourceBuildReceipt=bank_pin, independentHoldReview=review_pin,
        candidateFPK=candidate, allThisCaseWritersClosed=True, noFurtherWritesPlanned=True,
        closesPrivateAssetFilesOnly=True, nativeGameOrArchiveWriterClosureClaimed=False))
    print(json.dumps(dict(receipt=final_pin, writerACK=file_info(ack_path, 1024 * 1024),
                          candidateFPK=candidate,
                          originalMtarTableOrderExact=bank["originalMtarTableOrderExact"]), indent=2))

if __name__ == "__main__":
    main()

