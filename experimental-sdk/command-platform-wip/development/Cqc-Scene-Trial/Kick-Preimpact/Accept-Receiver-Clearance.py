"""Verify the receiver's packed foot correction and its exact extent in Soldier2 before staging."""
from pathlib import Path
import hashlib
import json
import sys


PARENT = "e06ebba6ddc28d6c2d5e0809acb611838d4d962368dce439eec3947fbea0c3e9"
PACKAGE = "76365c46234e48d1bff5d747839fd5cc471a642a3af421e004213056679b1d4f"
SOURCE = "6df830ae775592f23df7348a6920b48b7b0a3f7e0f2934fa1de97c7d57e195d5"
BODY = "82c4a2294e8653f600c06538060cd04ddfe775764ea9e3f25ea2d6f4a0a510c5"
RETURN = "13840116b2d41c9e34817b98d26b8dc793c5162adee5ea73594fd202f868a083"
CLOSE = "1ffa3abcea8c9bc90f92d144687ab688536fcb82bdc02e7e17cbfc02e3c036b8"
VIDEO = "8f4a27c8f891f4121fa4f83ab32da919c1b188aad1634f9ded9832d798caa143"
TARGET = "/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_fall_strike.gani"


def require(condition, label):
    if not condition:
        raise ValueError(label)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sha(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def check_review(root):
    closed_file = root / "CLOSED-TOE-HANDOFF.PRIVATE.json"
    review_file = root / "PREIMPACT-REVIEW.PRIVATE.json"
    visual_file = root / "visual/VISUAL-PREIMPACT.PRIVATE.json"
    video = root / "visual/Receiver-preimpact-toe-before-after-110-145.mp4"
    closed = read(closed_file)
    require(sha(closed_file) == CLOSE and closed["writerClosed"] and closed["solverRendererEncoderExited"]
            and closed["onlyPhaseFirstBodyChanged"] and not closed["nativeGameplay"], "Closed receiver fit")
    require(sha(Path(closed["manifestPath"])) == closed["manifestSHA256"]
            and sha(review_file) == closed["reviewSHA256"] and sha(visual_file) == closed["visualReceiptSHA256"]
            and sha(root / "HANDOFF.md") == closed["handoffSHA256"], "Physical evidence for the corrected motion")
    review, visual = read(review_file), read(visual_file)
    candidate = Path(closed["body"]["path"])
    require(closed["expectedPriorBodySHA256"] == review["sourceBodySHA256"] == SOURCE
            and closed["logicalTarget"] == TARGET and closed["body"] == review["candidate"]
            and candidate.stat().st_size == 118832 and sha(candidate) == BODY, "Correct role, phase and physical body")
    protected = ("rootByteIdentical", "leftShoeByteIdentical", "upper53PrincipalExceptLegsByteIdentical",
                 "all96AndBothShoesOutside116to142ByteIdentical", "phaseEndpointsAnd148PlusByteIdentical",
                 "noTimeReversalOrSpeedChange", "rotationsAndKeyTimesPreservedByCopiedWriter")
    require(all(review[field] for field in protected) and review["fitChangedBytes"] == 140
            and review["authoredFrames"] == [116, 142] and review["maximumTargetResidualMm"] < 0.05
            and review["rightShoeMaximumXZDeviationMm"] < 0.65, "Foot fit, protected channels and forward timing")
    def feet(which):
        matches = [m["feet"] for m in review["windowMeasures"][which] if m["absoluteFrames"] == [122, 128]]
        require(len(matches) == 1, "Unique measured contact window")
        return matches[0]
    before, after = feet("source"), feet("candidate")
    old_floor = before["right"]["lowestSoleRangeMm"]
    new_floor = after["right"]["lowestSoleRangeMm"]
    travel = before["right"]["leastPersistentNearDeckMaxTravelMm"]
    require(before["left"] == after["left"] and 359 < travel < 361 and 2 < old_floor[0] < 3
            and 10 < old_floor[1] < 11 and 28 < new_floor[0] < 29 and 41 < new_floor[1] < 43
            and after["right"]["persistentNearDeckPoints"] == 0, "Reopened shoe and opposite foot")
    require(visual["forwardOnly"] and (visual["first"],visual["last"],visual["frames"],visual["fps"]) == (110,145,36,30)
            and sha(video) == VIDEO, "Forward skinned before-and-after reference")
    metrics = dict(frames=[122,128],sourceRightSoleHeightMm=old_floor,correctedRightSoleHeightMm=new_floor,
                   priorNearDeckTravelMm=travel,leftNearDeckTravelMm=before["left"]["leastPersistentNearDeckMaxTravelMm"],
                   maxShoeHorizontalDeviationMm=review["rightShoeMaximumXZDeviationMm"],
                   maximumFitResidualMm=review["maximumTargetResidualMm"])
    return candidate.read_bytes(), metrics, closed, video


def accept(root, parent, bank_file, bank_close, close_hash, output):
    body, metrics, closed, video = check_review(root)
    bank = read(bank_file)
    closure = read(bank_close)
    require(sha(bank_close) == close_hash and closure["integrationReport"]["sha256"] == sha(bank_file)
            and closure["physicalSourceInverseExact"] and closure["physicalChangedBytes"] == 140
            and closure["fpk"]["sha256"] == PACKAGE, "Bank owner's closed receipt and physical inverse")
    require(bank["verifiedEntries"] == 1403 and bank["unchangedMotionBodies"] == 1402
            and bank["unchangedOtherFpkMembers"] == 9 and bank["allSidecarsAndOffsetsExact"]
            and bank["allNamesAndParserTableOrderExact"] and bank["fpKBytesOutsideTargetExact"]
            and bank["repairedReturnBodySHA256"] == RETURN and not bank["nativeGameplay"]
            and not bank["installed"], "Motion bank, sidecars and earlier walked return")
    row, = bank["changed"]
    require((row["ordinal"], row["key"], row["name"], row["low"], row["high"], row["before"], row["after"]) ==
            (428,"0xfc5131314be93b16",TARGET,5936384,6055216,SOURCE,BODY), "Target motion in physical order")
    package = Path(bank["fpkPath"])
    require(parent.stat().st_size == package.stat().st_size == 22043232, "Expected parent and candidate file size")
    old, new = parent.read_bytes(), package.read_bytes()
    require(digest(old) == bank["parentFpkSha256"] == PARENT and digest(new) == bank["fpkSha256"] == PACKAGE,
            "Original and corrected physical Soldier2 archives")
    lo = new.find(body)
    require(lo >= 0 and new.find(body,lo+1) == -1 and lo == bank["embeddedMtarOffset"]+row["low"],
            "Unique exact receiver bytes at the pinned package offset")
    hi = lo + len(body)
    old_body = old[lo:hi]
    require(digest(old_body) == SOURCE and sum(a!=b for a,b in zip(old_body,body)) == 140
            and old[:lo] == new[:lo] and old[hi:] == new[hi:], "Physical byte range of the only edit")
    report=dict(status="PRIVATE_RECEIVER_FOOT_CLEARANCE_ACCEPTED_OFFLINE",bodySha256=BODY,priorBodySha256=SOURCE,
                parentFpkSha256=PARENT,newFpk=package.as_posix(),newFpkSha256=PACKAGE,bankReceiptSha256=sha(bank_file),
                bankCloseSha256=close_hash,fitCloseSha256=CLOSE,fitReviewSha256=closed["reviewSHA256"],
                allOtherBodiesIdentical=True,allOtherPackageEntriesIdentical=True,packedShoeReviewPassed=True,
                singleChangedMotion=TARGET,physicalOrdinal=row["ordinal"],bodyBytes=len(body),changedBytes=140,
                otherMotionBodies=1402,otherFpkEntries=9,forwardTimingPreserved=True,previousReturnBody=RETURN,
                soleMeasurements=metrics,referenceVideo=video.as_posix(),referenceVideoSha256=VIDEO,
                inspectedStill="frame-0125.png",nativeGameplay=False,installed=False)
    with output.open("x",encoding="utf-8") as file:
        json.dump(report,file,indent=2)
        file.write("\n")
    print(output.name,sha(output),"packed toe clearance verified")


if __name__=="__main__":
    args=sys.argv[1:]
    accept(*(Path(v).resolve() for v in args[:4]),args[4],Path(args[5]).resolve())
