"""Close the scene.15 one-body bank handoff using physical container bytes."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BANK = ROOT / "bank-scene15"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(path, cap=64 * 1024 * 1024):
    require(path.is_file() and path.stat().st_size <= cap, "Unexpected artifact size")
    return path.read_bytes()


def obj(path):
    return json.loads(read(path, 4 * 1024 * 1024))


def info(path):
    body = read(path)
    return {"path": str(path), "bytes": len(body), "sha256": digest(body)}


def check(row):
    require(info(Path(row["path"])) == row, "Artifact changed after verification")


def write(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as output:
        json.dump(value, output, indent=2)
        output.write("\n")


def main():
    report_path = BANK / "TOE-BANK.PRIVATE.json"
    flow_path = BANK / "FLOW-SOURCES.PRIVATE.json"
    report, flow = obj(report_path), obj(flow_path)
    require(report["status"] == "PRIVATE_RECEIVER_TOE_CLEARANCE_BANK_VERIFIED"
            and report["verifiedEntries"] == 1403 and report["unchangedMotionBodies"] == 1402
            and report["changedMotionBodies"] == 1 and report["unchangedOtherFpkMembers"] == 9
            and report["totalFpkMembers"] == 10, "Completed one-body verification is required")
    for field in ("allSidecarsAndOffsetsExact", "allNamesAndParserTableOrderExact",
                  "mtarHeaderAndRawMetadataUnchanged", "sidecarBytesOutsideTargetExact",
                  "fpKBytesOutsideTargetExact", "mtarSourceInverseExact", "fpkSourceInverseExact"):
        require(report[field] is True, "Incomplete required verification: " + field)
    for field in ("normalRecipe", "builder", "parser", "parserSources", "hashUtility",
                  "tools", "parentBank", "scene14ArchiveProof", "closedMotion", "movementReview",
                  "visualReview", "report", "newGani"):
        check(flow[field])
    check(report["allEntryReadback"])
    entries = obj(Path(report["allEntryReadback"]["path"]))
    require(len(entries) == 1403 and [row["ordinal"] for row in entries] == list(range(1403)),
            "Full physical table order differs")
    changed = [row for row in entries if row["before"] != row["after"]]
    require(len(changed) == 1 and changed[0]["ordinal"] == 428
            and changed[0]["key"] == "0xfc5131314be93b16",
            "The physical readback changed a different entry")
    require(changed[0]["after"] == dict(changed[0]["before"],
            ganiSha256="82c4a2294e8653f600c06538060cd04ddfe775764ea9e3f25ea2d6f4a0a510c5"),
            "The target metadata or sidecar fields changed")

    source_path = Path(report["sourceFPK"]["path"])
    source = read(source_path)
    candidate_path = Path(report["fpkPath"])
    candidate = read(candidate_path)
    require(digest(source) == report["parentFpkSha256"]
            and digest(candidate) == report["fpkSha256"], "Physical container hash differs")
    change = report["changed"][0]
    low = report["embeddedMtarOffset"] + change["low"]
    high = report["embeddedMtarOffset"] + change["high"]
    require(len(source) == len(candidate) == 22043232 and high - low == 118832,
            "Container or target length changed")
    require(source[:low] == candidate[:low] and source[high:] == candidate[high:],
            "Physical bytes outside the target GANI changed")
    require(digest(source[low:high]) == change["before"]
            and digest(candidate[low:high]) == change["after"],
            "Physical target GANI identity differs")
    byte_changes = sum(before != after for before, after in zip(source, candidate, strict=True))
    require(byte_changes == 140, "The physical FPK has a different byte-change count")
    require(digest(candidate[:low] + source[low:high] + candidate[high:]) == report["parentFpkSha256"],
            "Restoring the old target does not reconstruct the physical source FPK")
    check(report["reopenedMtar"])
    reopened = read(Path(report["reopenedMtar"]["path"]))
    require(digest(reopened[change["low"]:change["high"]]) == change["after"],
            "The physically reopened MTAR target differs")
    repaired = next(row for row in entries if row["key"] == "0xfc520420dc50123b")["after"]
    start, size = repaired["tracksOffset"], repaired["ganiBytes"]
    require(size == 92400 and digest(reopened[start:start + size]) ==
            "13840116b2d41c9e34817b98d26b8dc793c5162adee5ea73594fd202f868a083",
            "The accepted repaired return differs")

    receipt = dict(
        status="CLOSED_PRIVATE_SCENE15_TOE_BANK_VERIFIED",
        fpk=info(candidate_path), mtar=report["reopenedMtar"],
        sourceFPK=report["sourceFPK"], sourceArchiveProof=report["sourceArchiveProof"],
        integrationReport=info(report_path), flowSources=info(flow_path),
        closingCode=info(Path(__file__)), changed=change,
        targetAbsoluteFPKRange=[low, high], physicalChangedBytes=byte_changes,
        verifiedMotionEntries=1403, unchangedMotionBodies=1402, unchangedOtherFpkMembers=9,
        repairedReturnBodySHA256=report["repairedReturnBodySHA256"],
        sizeDependentOffsetChanges=0, allSidecarsAndOffsetsExact=True,
        physicalSourceInverseExact=True, nativeGameplay=False, installed=False,
        wholeQarRead=False, wholeQarWritten=False,
    )
    write(BANK / "CLOSED-TOE-BANK-HANDOFF.PRIVATE.json", receipt)
    text = (
        "# Scene.15 receiver toe-clearance bank\n\n"
        "The private Soldier2 FPK is ready for the unified scene.15 archive build. Its physical reopen contains "
        "1,403 motion entries. The fall_strike body at ordinal 428 is the sole changed motion. "
        "All 1,402 other motion bodies, all sidecars and offsets, the names and table order, and nine other FPK members pass the retained comparisons.\n\n"
        f"The FPK is {len(candidate):,} bytes with SHA-256 {report['fpkSha256']}. "
        f"The preceding FPK SHA-256 is {report['parentFpkSha256']}. "
        f"The MTAR is {len(reopened):,} bytes with SHA-256 {report['mtarSha256']}. "
        f"The preceding MTAR SHA-256 is {report['parentMtarSha256']}.\n\n"
        f"The 118,832-byte GANI changes from {change['before']} to {change['after']}. "
        "The physical FPK contains exactly 140 changed bytes. Restoring the prior GANI reproduces the source FPK. "
        "The 92,400-byte repaired fall_return remains bound to SHA-256 "
        "13840116b2d41c9e34817b98d26b8dc793c5162adee5ea73594fd202f868a083. "
        "Both container sizes and all offsets are preserved.\n\n"
        "The source is the reopened Soldier2Common.fpk from the accepted scene.14 archive, tied to its archive proof "
        "and the accepted scene.13 bank receipt. The movement owner closed the toe-clearance visual and body packet before packaging. "
        "The build reuses the pinned normal MTAR parser, path-hash helper and GZS dependencies from the scene.13 integration flow.\n\n"
        "CLOSED-TOE-BANK-HANDOFF.PRIVATE.json binds the final physical files and ranges. TOE-BANK.PRIVATE.json holds "
        "the integration results. ALL-MOTION-ENTRIES.PRIVATE.json records the before and reopened entries in physical order. "
        "FLOW-SOURCES.PRIVATE.json records the source and tool fingerprints. "
        "Native playback, whole-QAR integration and deployment belong to the root handoff.\n"
    )
    (ROOT / "HANDOFF.md").write_text(text, encoding="utf-8")
    (ROOT / "MODLOG.md").write_text(
        "# Private scene.15 bank integration\n\n"
        "The closed movement packet was validated against its body, movement, visual and final-manifest hashes. "
        "The current scene.14 source FPK matched the retained scene.13 bank. "
        "The existing same-size one-body replacement flow patched the exact fall_strike slot and preserved the repaired fall_return. "
        "GZS reopened the physical output. The pinned MTAR reader compared every entry and the nine other FPK files. "
        "The closing pass compared physical FPK bytes outside the target and restored the old body to reconstruct the source hash. "
        "The successful integration helper and final closing pass exited with code 0. "
        "The work remained in the private C workspace and read the source FPK and archive metadata from the .14 case. "
        "Gameplay observation remains pending with root.\n",
        encoding="utf-8",
    )
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()

