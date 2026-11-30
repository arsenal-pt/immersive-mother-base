"""Integrate the closed receiver toe-clearance body into a private Soldier2 FPK."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess


PARENT_FPK = "e06ebba6ddc28d6c2d5e0809acb611838d4d962368dce439eec3947fbea0c3e9"
PARENT_MTAR = "c93bc794e1d20e73d0db05e57f086beb124b501caa50344a7128fd987a6a6952"
OLD_BODY = "6df830ae775592f23df7348a6920b48b7b0a3f7e0f2934fa1de97c7d57e195d5"
NEW_BODY = "82c4a2294e8653f600c06538060cd04ddfe775764ea9e3f25ea2d6f4a0a510c5"
BODY_BYTES = 118832
TARGET = "/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_fall_strike.gani"
REPAIRED_RETURN = "/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_fall_return.gani"
RETURN_BODY = "13840116b2d41c9e34817b98d26b8dc793c5162adee5ea73594fd202f868a083"
PARENT_RECEIPT = "90eb82243fe0496a544fcc1f8d28b9273afea5d4e7f80d61c4704656cb18f57c"
ARCHIVE14 = "a339d892039135778ac8b838451457fedb7883368f7e3da9c6fa096f0449e21b"
ARCHIVE14_PROOF = "eb52a72edf5dbe58b9d97c368c95c4cce4def8d28585ce71e01654ec2287265d"
CLOSED = "1ffa3abcea8c9bc90f92d144687ab688536fcb82bdc02e7e17cbfc02e3c036b8"
REVIEW = "646416cf2cb05046d45589deafcee4c65b174c30faea2d145cac1957c1857217"
VISUAL = "1e115329e8ef0096ce0e870413cd899c35edad09766a50365f1f7ec78dfd6f43"
EVIDENCE_MANIFEST = "25f72128895c6262648dab534a27035da358559432831dc4399eb4985a1f8ed1"
READER = "312d3e097ed36037bb31f3a0e13678b2397e628cba54cb78410af7186e92d48b"
READER_SOURCES = "10fca8027c25e8d1769cfc01c93a95261221f394cf1231011c89d6f1c8b50484"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_hash(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def read(path, cap=64 * 1024 * 1024):
    require(path.is_file() and path.stat().st_size <= cap, "Named input exceeds its bound: " + str(path))
    return path.read_bytes()


def obj(path):
    return json.loads(read(path, 4 * 1024 * 1024))


def artifact(path):
    return {"path": str(path), "bytes": path.stat().st_size, "sha256": file_hash(path)}


def write_json(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as output:
        json.dump(value, output, ensure_ascii=False, indent=2)
        output.write("\n")


def entry_key(hash_name, name):
    return 0xfc50000000000000 | hash_name(name[:-5])


def replace_body(original, parser, hash_name, replacement, retained):
    header, before = parser(original)
    key = entry_key(hash_name, TARGET)
    require(len(before) == 1403 and key in before, "Wrong Soldier2 MTAR or target name")
    target = before[key]
    require(target["ganiSha256"] == OLD_BODY, "Actual source fall_strike differs from the closed candidate parent")
    low = target["tracksOffset"]
    high = low + target["ganiBytes"]
    require(0 <= low < high <= len(original)
            and high - low == len(replacement) == BODY_BYTES, "The fixed target slot must keep its original length")
    old_body = original[low:high]
    require(digest(old_body) == OLD_BODY and digest(replacement) == NEW_BODY, "Target body identity differs")
    changed_bytes = sum(old != new for old, new in zip(old_body, replacement, strict=True))
    require(changed_bytes == 140, "The reopened candidate must retain its reviewed byte difference")
    return_key = entry_key(hash_name, REPAIRED_RETURN)
    require(before[return_key]["ganiSha256"] == RETURN_BODY and before[return_key]["ganiBytes"] == 92400,
            "The repaired scene.13 fall_return differs")
    for name, expected in retained.items():
        previous = entry_key(hash_name, name)
        require(previous != key and before[previous]["ganiSha256"] == expected,
                "Earlier accepted motion differs: " + name)

    bank = original[:low] + replacement + original[high:]
    after_header, after = parser(bank)
    require(after_header == header and tuple(after) == tuple(before), "MTAR header, names or table order changed")
    for motion, previous in before.items():
        expected = previous if motion != key else dict(previous, ganiSha256=NEW_BODY)
        require(after[motion] == expected, "A body, sidecar, offset or decoded entry field changed at " + hex(motion))
    require(bank[:low] == original[:low] and bank[high:] == original[high:], "Bytes outside the target changed")
    require(bank[:low] + old_body + bank[high:] == original, "Restoring the target does not reconstruct the source MTAR")
    change = dict(name=TARGET, key=hex(key), ordinal=list(before).index(key), indexBasis="Physical MTAR table order in the pinned reader",
                  low=low, high=high, before=OLD_BODY, after=NEW_BODY,
                  bytesBefore=len(old_body), bytesAfter=len(replacement), changedBytes=changed_bytes)
    return bank, header, before, after, change


def build(parent_receipt, archive_proof, source_fpk, evidence_directory, toolset, output):
    require(not output.exists(), "Choose a fresh private output directory")
    require(file_hash(parent_receipt) == PARENT_RECEIPT and file_hash(archive_proof) == ARCHIVE14_PROOF,
            "Accepted parent bank or scene.14 archive proof differs")
    parent, archive = obj(parent_receipt), obj(archive_proof)
    require(parent["status"] == "PRIVATE_RECEIVER_STEP_BANK_VERIFIED"
            and parent["fpkSha256"] == archive["unchangedMotionBank"] == PARENT_FPK
            and parent["mtarSha256"] == PARENT_MTAR and parent["verifiedEntries"] == 1403,
            "The scene.14 source must retain the accepted scene.13 Soldier2 bank")
    require(archive["status"] == "PRIVATE_TRAINING_AUDIENCE_ARCHIVE_VERIFIED"
            and archive["candidateSHA256"] == ARCHIVE14 and archive["membersReopened"] == 1989
            and archive["allMemberOrdinalsExact"] and archive["manifestFlagsPreserved"],
            "Scene.14 physical archive hierarchy differs")

    closed_path = evidence_directory / "CLOSED-TOE-HANDOFF.PRIVATE.json"
    review_path = evidence_directory / "PREIMPACT-REVIEW.PRIVATE.json"
    visual_path = evidence_directory / "visual/VISUAL-PREIMPACT.PRIVATE.json"
    evidence_manifest = evidence_directory / "SOURCE-AND-EVIDENCE-MANIFEST-R2.PRIVATE.json"
    for path, expected in ((closed_path, CLOSED), (review_path, REVIEW), (visual_path, VISUAL),
                           (evidence_manifest, EVIDENCE_MANIFEST)):
        require(file_hash(path) == expected, "Closed toe evidence differs: " + path.name)
    closed, review, visual = obj(closed_path), obj(review_path), obj(visual_path)
    require(closed["status"] == "CLOSED_PRIVATE_RECEIVER_TOE_CLEARANCE_CANDIDATE"
            and closed["writerClosed"] and closed["solverRendererEncoderExited"]
            and closed["noFurtherWritesPlanned"] and closed["logicalTarget"] == TARGET
            and closed["expectedPriorBodySHA256"] == OLD_BODY and closed["frames"] == 318
            and closed["onlyPhaseFirstBodyChanged"] and closed["noSidecarNameOrdinalChangeAuthored"],
            "The exact motion must have a closed owner handoff")
    require(closed["reviewSHA256"] == REVIEW and closed["visualReceiptSHA256"] == VISUAL
            and closed["manifestSHA256"] == EVIDENCE_MANIFEST, "Closed evidence chain differs")
    body_path = Path(closed["body"]["path"])
    replacement = read(body_path, 128 * 1024)
    require(digest(replacement) == closed["body"]["sha256"] == review["candidate"]["sha256"] == NEW_BODY
            and len(replacement) == closed["body"]["bytes"] == review["candidate"]["bytes"] == BODY_BYTES,
            "Closed GANI body identity differs")
    require(review["status"] == "PRIVATE_RECEIVER_FREE_TOE_CLEARANCE_REOPENED"
            and review["sourceBodySHA256"] == OLD_BODY and review["rootByteIdentical"]
            and review["leftShoeByteIdentical"] and review["phaseEndpointsAnd148PlusByteIdentical"]
            and review["noTimeReversalOrSpeedChange"] and review["rotationsAndKeyTimesPreservedByCopiedWriter"]
            and review["fitChangedBytes"] == 140, "Closed movement review differs")
    require(visual["status"] == "PRIVATE_TWO_VIEW_BEFORE_AFTER_CLOSED", "Closed visual receipt differs")

    reader = toolset / "Build-Private-Alias-Package.py"
    reader_sources = toolset / "SOURCES.json"
    require(file_hash(reader) == READER and file_hash(reader_sources) == READER_SOURCES,
            "Use the accepted MTAR parser and name-hash sources")
    library = runpy.run_path(str(reader))
    hash_spec = obj(reader_sources)["files"]["pathHashUtility"]
    hash_path = Path(hash_spec["path"])
    require(file_hash(hash_path) == hash_spec["sha256"], "Accepted motion name-hash helper differs")
    hash_name = library["hash_utility"](hash_path)
    parser, mount = library["parse_mtar_bytes"], library["MOUNT"]
    require(parent["mount"] == mount, "The accepted Soldier2 MTAR member differs")
    source_parent = Path(parent["fpkPath"])
    old_directory = source_parent.parent / "s_fpk"
    original = read(old_directory / mount)
    require(digest(original) == PARENT_MTAR and file_hash(source_parent) == PARENT_FPK,
            "Accepted source bank copy differs")
    package = read(source_fpk)
    require(digest(package) == PARENT_FPK and len(package) == parent["fpkBytes"] == 22043232,
            "Current scene.14 reopened Soldier2 FPK differs")
    bank_offset = package.find(original)
    require(bank_offset >= 0 and package.find(original, bank_offset + 1) == -1,
            "Expected one exact embedded accepted motion bank")
    retained = dict(parent["retainedPriorMotions"])
    retained.update({change["name"]: change["after"] for change in parent["changed"]})
    require(len(retained) == 7 and retained[REPAIRED_RETURN] == RETURN_BODY,
            "The six earlier corrections and scene.13 repaired return must remain present")
    bank, header, before, after, change = replace_body(original, parser, hash_name, replacement, retained)

    tools_manifest = Path(parent["archiveToolManifest"])
    require(file_hash(tools_manifest) == parent["archiveToolManifestSha256"] ==
            "7e912c81c422e85cf7c3ebe1dd6e6854c2060bde00fcfbc4b54a614a70ef1d56",
            "Accepted GZS dependencies differ")
    output.mkdir()
    tools, temp, inputs = (output / name for name in ("tools", "temp", "inputs"))
    for folder in (tools, temp, inputs):
        folder.mkdir()
    for row in obj(tools_manifest)["files"]:
        source = Path(row["path"])
        require(file_hash(source) == row["sha256"], "Archive dependency differs: " + source.name)
        shutil.copy2(source, tools / source.name)
        require(file_hash(tools / source.name) == row["sha256"], "Copied dependency differs: " + source.name)
    for source in (parent_receipt, archive_proof, closed_path, review_path, visual_path, evidence_manifest, reader_sources):
        target = inputs / source.name
        shutil.copyfile(source, target)
        require(file_hash(target) == file_hash(source), "Private evidence copy differs")
    (inputs / "fall_strike.gani.body").write_bytes(replacement)
    require(file_hash(inputs / "fall_strike.gani.body") == NEW_BODY, "Private GANI copy differs")

    candidate = output / "s.fpk"
    candidate_package = package[:bank_offset] + bank + package[bank_offset + len(original):]
    absolute_low = bank_offset + change["low"]
    absolute_high = bank_offset + change["high"]
    require(len(bank) == len(original) and len(candidate_package) == len(package),
            "Same-size body replacement changed a container size")
    require(candidate_package[:absolute_low] == package[:absolute_low]
            and candidate_package[absolute_high:] == package[absolute_high:],
            "FPK bytes outside the single target GANI changed")
    require(candidate_package[:absolute_low] + original[change["low"]:change["high"]] +
            candidate_package[absolute_high:] == package, "FPK source inverse differs")
    candidate.write_bytes(candidate_package)
    gzs = tools / "GzsTool.exe"
    require(file_hash(gzs) == "7c36a2b8bae42cea573dd38aa922c9215f1e19f90f08fa943afb6d49af87d809",
            "Accepted GZS executable differs")
    with (output / "reopen.log").open("xb") as log:
        subprocess.run(
            [str(gzs), str(candidate)], cwd=output,
            env=dict(os.environ, TEMP=str(temp), TMP=str(temp), DOTNET_PROCESSOR_COUNT="2"),
            stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW, timeout=150, check=True,
        )
    wanted = library["tree_files"](old_directory)
    reopened_directory = output / "s_fpk"
    actual = library["tree_files"](reopened_directory)
    require(len(wanted) == 10 and actual.keys() == wanted.keys()
            and all(actual[name] == wanted[name] for name in wanted if name != mount),
            "One of the nine other physical FPK members differs")
    reopened = read(reopened_directory / mount)
    require(reopened == bank, "The physically reopened MTAR differs from the candidate")
    reopened_header, reopened_rows = parser(reopened)
    require(reopened_header == header and reopened_rows == after
            and tuple(reopened_rows) == tuple(before), "Physical reopened MTAR table, body or sidecar differs")
    key = entry_key(hash_name, TARGET)
    target_row = reopened_rows[key]
    reopened_body = reopened[target_row["tracksOffset"]:target_row["tracksOffset"] + target_row["ganiBytes"]]
    require(reopened_body == replacement and digest(reopened_body) == NEW_BODY, "Physical target GANI readback differs")
    require(reopened_rows[entry_key(hash_name, REPAIRED_RETURN)]["ganiSha256"] == RETURN_BODY,
            "The repaired return changed during packaging")
    require(file_hash(source_fpk) == PARENT_FPK and file_hash(source_parent) == PARENT_FPK
            and file_hash(body_path) == NEW_BODY, "An original input changed during packaging")

    entry_readback = [
        dict(key=hex(motion), ordinal=index, before=row, after=reopened_rows[motion])
        for index, (motion, row) in enumerate(before.items())
    ]
    write_json(output / "ALL-MOTION-ENTRIES.PRIVATE.json", entry_readback)
    report = dict(
        status="PRIVATE_RECEIVER_TOE_CLEARANCE_BANK_VERIFIED",
        parentFpkSha256=PARENT_FPK, parentMtarSha256=PARENT_MTAR,
        sourceArchive=archive["candidate"], sourceArchiveSHA256=ARCHIVE14,
        sourceArchiveProof=artifact(archive_proof), sourceFPK=artifact(source_fpk),
        sourceBankReceipt=artifact(parent_receipt),
        fpkPath=str(candidate), fpkSha256=file_hash(candidate), fpkBytes=candidate.stat().st_size,
        mount=mount, mtarSha256=digest(bank), mtarBytes=len(bank),
        reopenedMtar=artifact(reopened_directory / mount), embeddedMtarOffset=bank_offset,
        verifiedEntries=len(before), unchangedMotionBodies=len(before)-1, changedMotionBodies=1,
        unchangedOtherFpkMembers=9, totalFpkMembers=len(actual),
        allSidecarsAndOffsetsExact=True, allNamesAndParserTableOrderExact=True,
        decodedTargetEntryChangedFields=["ganiSha256"], sizeDependentOffsetChanges=0,
        mtarHeaderAndRawMetadataUnchanged=True, sidecarBytesOutsideTargetExact=True,
        ganiBytesBefore=change["bytesBefore"], ganiBytesAfter=change["bytesAfter"],
        mtarBytesBefore=len(original), mtarBytesAfter=len(bank),
        fpkBytesBefore=len(package), fpkBytesAfter=len(candidate_package),
        fpKBytesOutsideTargetExact=True, mtarSourceInverseExact=True, fpkSourceInverseExact=True,
        changed=[change], repairedReturnBodySHA256=RETURN_BODY,
        retainedPriorMotions=retained, pairedQaSha256=REVIEW,
        closedCandidate=artifact(closed_path), visualReceipt=artifact(visual_path),
        archiveToolManifest=str(tools_manifest), archiveToolManifestSha256=file_hash(tools_manifest),
        allEntryReadback=artifact(output / "ALL-MOTION-ENTRIES.PRIVATE.json"),
        installed=False, nativeGameplay=False, wholeQarRead=False, wholeQarWritten=False,
    )
    write_json(output / "TOE-BANK.PRIVATE.json", report)
    sources = dict(
        status="PRIVATE_SCENE15_BANK_FLOW_SOURCES",
        normalRecipe=artifact(Path(__file__).parent / "Integrate-Receiver-Step.reference.py"),
        builder=artifact(Path(__file__)), parser=artifact(reader), parserSources=artifact(reader_sources),
        hashUtility=artifact(hash_path), tools=artifact(tools_manifest),
        parentBank=artifact(parent_receipt), scene14ArchiveProof=artifact(archive_proof),
        closedMotion=artifact(closed_path), movementReview=artifact(review_path), visualReview=artifact(visual_path),
        report=artifact(output / "TOE-BANK.PRIVATE.json"),
        sourceMtar=artifact(old_directory / mount), sourceFPK=artifact(source_fpk),
        newGani=artifact(body_path), priorRepairedReturn=parent["changed"],
    )
    write_json(output / "FLOW-SOURCES.PRIVATE.json", sources)
    print(json.dumps({key: value for key, value in report.items()
                      if key not in ("retainedPriorMotions",)}, indent=2))


if __name__ == "__main__":
    arguments = argparse.ArgumentParser(description=__doc__)
    for name in ("parent_receipt", "archive_proof", "source_fpk", "evidence_directory", "toolset", "output"):
        arguments.add_argument(name, type=Path)
    build(**{name: value.resolve() for name, value in vars(arguments.parse_args()).items()})

