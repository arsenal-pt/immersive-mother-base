"""Integrate the corrected standing-punch pair with the grounded-counter Soldier2 bank."""
import argparse
import hashlib
import json
import os
import runpy
import shutil
import subprocess
from pathlib import Path


PARENT_RECEIPT = "7f1cb990c7001b52152ecee36903aa0b67605e4ee454abd628155bc16703a429"
PARENT_FPK = "9057f87dbe6d5ba0320513c5387d3f114ee634455aa7d9c46f79fd51987715ef"
PARENT_MTAR = "591ad60caa6e59cf456e76f57defb88d62d85e7550b5c2619298cce9500c3292"
ARCHIVE_TOOLS_SHA256 = "7e912c81c422e85cf7c3ebe1dd6e6854c2060bde00fcfbc4b54a614a70ef1d56"
ROLES = ("drill_lead", "drill_partner")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def patch_bank(original, parser, hash_name, sources, replacements):
    header, before = parser(original)
    require(len(before) == 1403 and set(sources) == set(replacements) == set(ROLES), "Expected two punch roles in the 1,403-clip bank")
    pending = []
    for role in ROLES:
        ref = sources[role]
        name = "/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_" + role + ".gani"
        key = 0xfc50000000000000 | hash_name(name[:-5])
        row = before[key]
        require(ref["assetPath"] == name and int(ref["mountKey"], 16) == key, "Logical name mismatch for " + role)
        require(row["ganiSha256"] == ref["bodySha256"] and row["tracksOffset"] == ref["tracksOffset"], "Wrong parent motion for " + role)
        new = replacements[role]
        blob = Path(new["bodyPath"]).read_bytes()
        require(row["ganiBytes"] == ref["bodyBytes"] == new["bytes"] == len(blob), "Changed body size for " + role)
        require(digest(blob) == new["sha256"] != ref["bodySha256"], "Wrong replacement bytes for " + role)
        pending.append((row["tracksOffset"], key, name, row["ganiSha256"], blob))
    # Build from unmodified slices so even padding between bodies survives.
    parts, changes = [], {}
    offset = 0
    for start, key, name, old_hash, blob in sorted(pending):
        stop = start + len(blob)
        require(offset <= start < stop <= len(original) and digest(original[start:stop]) == old_hash, "Invalid source extent for " + name)
        parts.extend((original[offset:start], blob))
        changes[key] = dict(name=name, lo=start, hi=stop, before=old_hash, after=digest(blob))
        offset = stop
    result = b"".join([*parts, original[offset:]])
    new_header, after = parser(result)
    require(new_header == header and after.keys() == before.keys(), "MTAR directory changed")
    for key, previous in before.items():
        expected = previous.copy()
        if key in changes:
            expected["ganiSha256"] = changes[key]["after"]
        require(after[key] == expected, "Unexpected motion or sidecar change at " + hex(key))
    return result, after, changes


def build(parent_receipt, input_binding, review, toolset, tools_manifest, output):
    require(file_hash(parent_receipt) == PARENT_RECEIPT, "Expected the accepted scene.10 parent receipt")
    parent = json.loads(parent_receipt.read_bytes())
    binding = json.loads(input_binding.read_bytes())
    accepted = json.loads(review.read_bytes())
    require(binding["archive"] == parent["fpkSha256"] == PARENT_FPK and binding["parentReceipt"] == PARENT_RECEIPT, "Scene.10 binding mismatch")
    require(accepted["status"] == "PAIRED_PUNCH_FOOTWORK_ACCEPTED" and accepted["bindingSha256"] == file_hash(input_binding), "Missing paired footwork review")
    require(file_hash(Path(accepted["motionReview"]["path"])) == accepted["motionReview"]["sha256"], "Motion measurement changed after review")
    source_package = Path(parent["fpkPath"])
    package = source_package.read_bytes()
    require(digest(package) == PARENT_FPK, "Wrong starting Soldier2 package")
    reader = toolset / "Build-Private-Alias-Package.py"
    require(file_hash(reader) == "312d3e097ed36037bb31f3a0e13678b2397e628cba54cb78410af7186e92d48b", "Unexpected MTAR reader")
    lib = runpy.run_path(str(reader))
    readers = toolset / "SOURCES.json"
    require(file_hash(readers) == "10fca8027c25e8d1769cfc01c93a95261221f394cf1231011c89d6f1c8b50484", "Unexpected MGSV tool selection")
    hash_tool = json.loads(readers.read_bytes())["files"]["pathHashUtility"]
    require(file_hash(Path(hash_tool["path"])) == hash_tool["sha256"], "Wrong asset-name hash utility")
    hash_name = lib["hash_utility"](Path(hash_tool["path"]))
    mount = lib["MOUNT"]
    old_dir = source_package.parent / "s_fpk"
    original = (old_dir / mount).read_bytes()
    require(digest(original) == binding["mtar"] == parent["mtarSha256"] == PARENT_MTAR, "Wrong parent MTAR")
    at = package.find(original)
    require(at >= 0 and package.find(original, at + 1) < 0, "Expected one embedded Soldier_common MTAR")
    bank, rows, changes = patch_bank(original, lib["parse_mtar_bytes"], hash_name, binding["entries"], accepted["replacements"])
    retained = {}
    require(len(parent["changed"]) == 3, "Missing three grounded-counter corrections")
    for corrected in parent["changed"]:
        name = corrected["name"]
        key = 0xfc50000000000000 | hash_name(name[:-5])
        require(rows[key]["ganiSha256"] == corrected["after"] and key not in changes, "Grounded-counter regression in " + name)
        retained[name] = corrected["after"]
    require(not output.exists(), "Use a fresh output folder")
    output.mkdir()
    temp = output / "temp"
    temp.mkdir()
    tools = output / "tools"
    tools.mkdir()
    require(file_hash(tools_manifest) == ARCHIVE_TOOLS_SHA256, "Unexpected archive tool manifest")
    for dep in json.loads(tools_manifest.read_bytes())["files"]:
        source = Path(dep["path"])
        require(file_hash(source) == dep["sha256"], "Wrong archive dependency " + source.name)
        shutil.copy2(source, tools / source.name)
    gzs = tools / "GzsTool.exe"
    require(file_hash(gzs) == "7c36a2b8bae42cea573dd38aa922c9215f1e19f90f08fa943afb6d49af87d809", "Unexpected GZS build")
    out_fpk = output / "s.fpk"
    out_fpk.write_bytes(package[:at] + bank + package[at + len(original):])
    with (output / "reopen.log").open("xb") as log:
        subprocess.run([str(gzs), str(out_fpk)], cwd=output, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                       env=dict(os.environ, TEMP=str(temp), TMP=str(temp)), timeout=150,
                       creationflags=subprocess.CREATE_NO_WINDOW, check=True)
    wanted = lib["tree_files"](old_dir)
    actual = lib["tree_files"](output / "s_fpk")
    require(wanted.keys() == actual.keys() and len(wanted) == 10, "Changed physical FPK member list")
    require(all(actual[k] == wanted[k] for k in wanted if k != mount) and (output / "s_fpk" / mount).read_bytes() == bank, "Reopened FPK differs")
    physical = out_fpk.read_bytes()
    require(physical[:at] == package[:at] and physical[at+len(bank):] == package[at+len(original):]
            and file_hash(source_package) == PARENT_FPK, "Unrelated package bytes changed")
    report = dict(status="PRIVATE_PUNCH_SOLDIER_BANK_VERIFIED", parentFpkSha256=PARENT_FPK, fpkPath=str(out_fpk),
                  fpkBytes=len(physical), fpkSha256=digest(physical), mount=mount, mtarSha256=digest(bank), verifiedEntries=1403,
                  unchangedMotionBodies=1401, unchangedOtherFpkMembers=9, allSidecarsAndOffsetsExact=True,
                  changed=list(changes.values()), retainedGroundedCounter=retained, pairedQaSha256=file_hash(review),
                  archiveToolManifest=str(tools_manifest), archiveToolManifestSha256=file_hash(tools_manifest),
                  installed=False, nativeGameplay=False)
    (output / "PUNCH-BANK.PRIVATE.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(report["fpkSha256"], "two fitted punch bodies, 1,401 other motions preserved")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("parent_receipt", "input_binding", "review", "toolset", "tools_manifest", "output"):
        parser.add_argument(name, type=Path)
    build(**{name: path.resolve() for name, path in vars(parser.parse_args()).items()})
