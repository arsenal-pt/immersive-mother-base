"""Replace the kick strike in the reviewed Soldier2 motion bank and reopen the result."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess


PARENT_RECEIPT = "3d18d036e4fc64322a3a7504d0e41dea19c2116c9f3af577022c990b331bd814"
PARENT_FPK = "07d7000131de636f35d2b4a91c85dc5dae23d2b81b7e9c9eada09d730ea22ded"
PARENT_MTAR = "186bfa9020a2f32b60972bb949db970fe86b53639ccd046f4d20f87225bbebbf"
OLD_BODY = "b78dc98582554ecef2a53f5e123305fdda9f90ef7166885548eff33ca290a0f8"
NEW_BODY = "f4960e949625407888dc05ffd96aeac5addde0d984c1773952e90f8139bcccf8"
REVIEW = "b35397c4ecd46a98bfb251cc2e96c0953437b63608e175e07d36d54b4dc0249e"
KICK = "/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_kick_strike.gani"


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_json(path):
    return json.loads(path.read_bytes())


def replace_strike(original, parser, hash_name, replacement, retained):
    header, before = parser(original)
    key = 0xfc50000000000000 | hash_name(KICK[:-5])
    row = before[key]
    require(len(before) == 1403 and row["ganiSha256"] == OLD_BODY, "Wrong Soldier2 strike")
    start = row["tracksOffset"]
    stop = start + row["ganiBytes"]
    require(0 <= start < stop <= len(original) and len(replacement) == stop - start == 118832,
            "The strike extent or length differs")
    require(digest(original[start:stop]) == OLD_BODY and digest(replacement) == NEW_BODY, "Strike byte identity")
    for name, expected in retained.items():
        previous_key = 0xfc50000000000000 | hash_name(name[:-5])
        require(previous_key != key and before[previous_key]["ganiSha256"] == expected, "Prior correction " + name)
    bank = original[:start] + replacement + original[stop:]
    new_header, after = parser(bank)
    require(new_header == header and before.keys() == after.keys(), "Changed motion index")
    for motion, original_row in before.items():
        wanted = original_row if motion != key else dict(original_row, ganiSha256=NEW_BODY)
        require(after[motion] == wanted, "Changed motion body, sidecar or offset at " + hex(motion))
    return bank, dict(name=KICK, key=hex(key), lo=start, hi=stop, before=OLD_BODY, after=NEW_BODY)


def build(parent_receipt, evidence, toolset, output):
    require(file_hash(parent_receipt) == PARENT_RECEIPT and file_hash(evidence) == REVIEW,
            "Accepted parent or fitted kick evidence differs")
    parent, review = read_json(parent_receipt), read_json(evidence)
    closed_file = evidence.with_name("CLOSED-KICK-SUPPORT.PRIVATE.json")
    require(file_hash(closed_file) == "76957f974794d9eff5737817c296390b6e242217f2e30c5a100e83a202fe4e15",
            "Final paired movement review")
    closed = read_json(closed_file)
    visual = Path(closed["visual"]["path"])
    require(file_hash(visual) == closed["visual"]["sha256"] ==
            "476aa9744d4e40a42e2e4a72197f36eb1f2be29d4cd5343419bec8f0f2c1c2ea" and
            closed["allPriorPhaseAndRoleSeamsRetained"] and closed["partnerAndOtherActionsUnchanged"] and
            all(not review["lowPatchScreens"]["R2"][side]["episodes"] for side in ("left", "right")),
            "Walked handoffs, kicked partner, and both supporting shoes")
    require(closed["finalBody"] == review["R2body"] and closed["fullReview"]["sha256"] == REVIEW,
            "Closed review and measured strike differ")
    require(parent["fpkSha256"] == PARENT_FPK and parent["mtarSha256"] == PARENT_MTAR,
            "Expected the cumulative standing-punch and grounded-counter bank")
    body_row = review["R2body"]
    replacement = Path(body_row["path"]).read_bytes()
    require(review["status"] == "REOPENED_R2_MEASURED" and review["originalBodySha256"] == OLD_BODY
            and body_row["sha256"] == digest(replacement) == NEW_BODY and review["rootSampleBytesIdenticalToOriginal"]
            and review["rightOriginalContactRestoredAtFrame"] == 124 and review["rightOriginalContactQuarterSamplesByteIdenticalThroughEnd"]
            and review["R1leftShoeAndPrincipalLegSamplesByteIdentical"], "Reopened support correction")
    reader = toolset / "Build-Private-Alias-Package.py"
    sources = toolset / "SOURCES.json"
    require(file_hash(reader) == "312d3e097ed36037bb31f3a0e13678b2397e628cba54cb78410af7186e92d48b"
            and file_hash(sources) == "10fca8027c25e8d1769cfc01c93a95261221f394cf1231011c89d6f1c8b50484", "Motion and path readers")
    lib = runpy.run_path(str(reader))
    hash_spec = read_json(sources)["files"]["pathHashUtility"]
    hash_path = Path(hash_spec["path"])
    require(file_hash(hash_path) == hash_spec["sha256"], "Motion name hash utility")
    hash_name = lib["hash_utility"](hash_path)
    source = Path(parent["fpkPath"])
    package = source.read_bytes()
    old_dir, mount = source.parent / "s_fpk", lib["MOUNT"]
    original = (old_dir / mount).read_bytes()
    require(digest(package) == PARENT_FPK and digest(original) == PARENT_MTAR,
            "Physical parent package or extracted bank differs")
    at = package.find(original)
    require(at >= 0 and package.find(original, at + 1) == -1, "Expected one embedded motion bank")
    retained = dict(parent["retainedGroundedCounter"])
    retained.update({entry["name"]: entry["after"] for entry in parent["changed"]})
    require(len(retained) == 5 and len(parent["changed"]) == 2, "Two punch and three grounded-counter corrections")
    bank, change = replace_strike(original, lib["parse_mtar_bytes"], hash_name, replacement, retained)
    tools_manifest = Path(parent["archiveToolManifest"])
    require(file_hash(tools_manifest) == parent["archiveToolManifestSha256"] ==
            "7e912c81c422e85cf7c3ebe1dd6e6854c2060bde00fcfbc4b54a614a70ef1d56", "GZS dependencies")
    output.mkdir()
    temp, tools = output / "temp", output / "tools"
    temp.mkdir()
    tools.mkdir()
    for dependency in read_json(tools_manifest)["files"]:
        src = Path(dependency["path"])
        require(file_hash(src) == dependency["sha256"], "Archive dependency " + src.name)
        shutil.copy2(src, tools / src.name)
        require(file_hash(tools / src.name) == dependency["sha256"], "Copied dependency " + src.name)
    result = output / "s.fpk"
    result.write_bytes(package[:at] + bank + package[at+len(original):])
    gzs = tools / "GzsTool.exe"
    require(file_hash(gzs) == "7c36a2b8bae42cea573dd38aa922c9215f1e19f90f08fa943afb6d49af87d809", "GZS executable")
    with (output / "reopen.log").open("xb") as log:
        subprocess.run([str(gzs), str(result)], cwd=output, env=dict(os.environ, TEMP=str(temp), TMP=str(temp)),
                       stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                       creationflags=subprocess.CREATE_NO_WINDOW, timeout=150, check=True)
    wanted = lib["tree_files"](old_dir)
    actual = lib["tree_files"](output / "s_fpk")
    require(len(wanted) == 10 and actual.keys() == wanted.keys()
            and all(actual[k] == wanted[k] for k in wanted if k != mount)
            and (output / "s_fpk" / mount).read_bytes() == bank, "Reopened FPK member mismatch")
    require(file_hash(source) == PARENT_FPK, "Parent package changed")
    report = dict(status="PRIVATE_KICK_SOLDIER_BANK_VERIFIED", parentFpkSha256=PARENT_FPK, fpkPath=str(result),
                  fpkSha256=file_hash(result), fpkBytes=result.stat().st_size, mount=mount, mtarSha256=digest(bank),
                  verifiedEntries=1403, unchangedMotionBodies=1402, unchangedOtherFpkMembers=9,
                  allSidecarsAndOffsetsExact=True, changed=[change], retainedPriorMotions=retained,
                  pairedQaSha256=REVIEW, archiveToolManifest=str(tools_manifest),
                  archiveToolManifestSha256=file_hash(tools_manifest), installed=False, nativeGameplay=False)
    (output / "KICK-BANK.PRIVATE.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(report["fpkSha256"], "1,402 other motion bodies preserved")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("parent_receipt", "evidence", "toolset", "output"):
        parser.add_argument(name, type=Path)
    build(**{name: path.resolve() for name, path in vars(parser.parse_args()).items()})
