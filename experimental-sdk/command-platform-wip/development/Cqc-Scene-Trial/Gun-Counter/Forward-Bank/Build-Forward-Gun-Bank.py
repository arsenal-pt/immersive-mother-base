"""Append the two forward counter rounds to a copy of the registered Soldier2 motion bank."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
import xml.etree.ElementTree as ET

PARENT_BANK = "7482389a62708426c6941fb20bec452e5288fc4fd81d4587fd170eafeecb6490"
PARENT_ARCHIVE = "d940347b5bf709a189de3eff3e19dd3b7503933d674e08c7ffc7842932b3224f"
STANDING_ARCHIVE = "ac2fab8ed7ebd762af6b2ca3835b0e9056deecb51941962a1e7b6f5c9dde7f87"
BINDINGS = "979d5039fa70e6f21ab026e211458c1b468fe32dd4fa7da8b84f800e0234945e"
BANK_TOOLS = "312d3e097ed36037bb31f3a0e13678b2397e628cba54cb78410af7186e92d48b"
TOOL_SOURCES = "10fca8027c25e8d1769cfc01c93a95261221f394cf1231011c89d6f1c8b50484"
DICTIONARY = "ed4bc1b1fdff1e5d9c6e53d1bac5c98570fa70238d68669dd4165cfcd6a2d061"
PAIRED_PHASES = ("original_action", "bridge", "recovery_a", "recovery_b", "opposite_role_step")
INTERVALS = (135, 24, 203, 230, 96)
VIRTUAL_DIR = "/Assets/tpp/motion/SI_game/fani/bodies/nlab"
STABLE_FIELDS = ("tracksSize16", "motionPointOffset16", "motionPointSize16", "shaderOffset16",
                 "shaderSize16", "padding0", "padding1", "ganiBytes", "ganiSha256")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def pinned_json(path, expected):
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == expected, f"Unexpected input at {path}")
    return json.loads(data)


def record(path):
    return {"path": str(path), "bytes": path.stat().st_size, "sha256": digest(path)}


def verified_file(info):
    path = Path(info["path"])
    require(path.is_file() and path.stat().st_size == info["bytes"] and digest(path) == info["sha256"],
            f"File differs from its recorded contents at {path}")
    return path


def tooling(native):
    folder = native / "motherbase-training-repair-20261026/neutral-alias-r2/private-package-sc2-source"
    script = folder / "Build-Private-Alias-Package.py"
    require(digest(script) == BANK_TOOLS, "Soldier2 parser and converter driver differ")
    sources = pinned_json(folder / "SOURCES.json", TOOL_SOURCES)
    spec = importlib.util.spec_from_file_location("soldier2_bank", script)
    bank = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bank)
    utility = sources["files"]["pathHashUtility"]
    require(digest(Path(utility["path"])) == utility["sha256"], "Motion-path hash implementation differs")
    return bank, sources, bank.hash_utility(Path(utility["path"]))


def phase_registrations(bindings, path_hash):
    rows = {}
    for phase in bindings["actions"]:
        actor, index = phase["actor"], phase["actionIndex"]
        require(actor in ("A", "B") and 1 <= index <= 10, "Unexpected actor or action")
        slot = (index - 1) % 5
        require(phase["phase"] == PAIRED_PHASES[slot] and phase["intervals"] == INTERVALS[slot]
                and phase["sourceRound"] == (index - 1) // 5 + 1, "A source phase changed")
        alias = f"{VIRTUAL_DIR}/nlab_ddgun_{actor.lower()}{index:02d}_{phase['phase']}"
        key = (actor, index)
        require(key not in rows, f"Duplicate phase for {actor}, action {index}")
        rows[key] = {"actor": actor, "actionIndex": index, "phase": phase["phase"],
                     "role": phase["role"], "sourceRound": phase["sourceRound"], "intervals": phase["intervals"],
                     "path": alias, "key": 0xfc50000000000000 | path_hash(alias),
                     "sourceSha256": phase["sourceSha256"]}
    expected = {(a, i) for a in ("A", "B") for i in range(1, 11)}
    require(set(rows) == expected and len({row["key"] for row in rows.values()}) == 20,
            "The counter needs twenty distinct physical actor/action registrations")
    return [rows[a, i] for i in range(1, 11) for a in ("A", "B")]


def parent_inputs(native, bank, path_hash):
    stage = native / "imb-standing-ready-handoff-stage-20261120/scene.23"
    archive = pinned_json(stage / "ACTOR-LOCAL-ARCHIVE.PRIVATE.json", PARENT_ARCHIVE)
    proof = pinned_json(stage / "ACTOR-LOCAL-BANK-READBACK.PRIVATE.json", PARENT_BANK)
    require(archive["candidateSHA256"] == STANDING_ARCHIVE and archive["bankReadbackSha256"] == PARENT_BANK
            and proof["physicallyReopened"] and proof["registeredMotions"] == 1411 and proof["physicalFpkMembers"] == 10,
            "Missing scene.23 parent bank association")
    mtar_path = verified_file(proof["candidateMTAR"])
    package = verified_file(proof["candidateFPK"])
    header, old = bank.read_mtar(mtar_path)
    require(len(old) == 1411 and list(old) == sorted(old) and
            (header["trackCount"], header["segmentCount"]) == (18, 56), "Unexpected parent motion table")
    path = native / "imb-forward-handoff-live-20261124/recovery-film/FIXED-FRAME-PHASES.PRIVATE.json"
    rows = phase_registrations(pinned_json(path, BINDINGS), path_hash)
    original_names = {key & bank.LOW52 for key in old}
    for row in rows:
        bank.safe_virtual(row["path"])
        require((row["key"] & bank.LOW52) not in original_names, f"Existing motion collision at {row['path']}")
    return proof, package, header, old, rows


def associate_bodies(rows, path, expected_sha):
    proof = pinned_json(path, expected_sha)
    require(proof.get("status") == "TWENTY_PHYSICAL_BODIES_REOPENED_AND_MEASURED"
            and proof["fixedFrameManifest"]["sha256"] == BINDINGS
            and proof["targetCommon"]["sha256"] == "8d883f9d76434597b7756d32ecc1428d1a833117249b3e37bbb18e9cf5e63348"
            and proof["solver"]["sampleStepSourceFrames"] == 0.25 and proof["solver"]["bones"] == 96,
            "Missing reopened Soldier2 body qualification")
    binding_rows = pinned_json(verified_file(proof["fixedFrameManifest"]), BINDINGS)["actions"]
    bindings = {(phase["actor"], phase["actionIndex"]): phase for phase in binding_rows}
    verified_file(proof["targetCommon"])
    links = {(cut["actor"], cut["fromAction"], cut["toAction"]): cut for cut in proof["seams"]}
    require(len(proof["seams"]) == len(links) == 20 and
            set(links) == {(a, i, i % 10 + 1) for a in ("A", "B") for i in range(1, 11)}
            and all(x["all96Bones"]["positionMm"] < 0.001 and x["all96Bones"]["rotationDegrees"] < 0.001
                    for x in links.values()), "One or more physical phase joins failed to meet the reference")
    overall = proof["maximumAll96BoneQuarterFrameComparison"]
    require(overall["samples"] == sum((r["intervals"] * 4 + 1) * 96 for r in rows)
            and overall["positionMm"] < 0.05 and overall["rotationDegrees"] < 0.05,
            "Physical bone samples differ from the approved forward motion")
    clips = {(clip["actor"], clip["actionIndex"]): clip for clip in proof["clips"]}
    require(len(proof["clips"]) == len(clips) == len(rows), "Body count or duplicate actor action")
    root = path.parent.resolve()
    for row in rows:
        clip = clips[row["actor"], row["actionIndex"]]
        bound = bindings[row["actor"], row["actionIndex"]]
        comparison = clip["all96BoneQuarterFrameComparison"]
        require(clip["sourceToFixedActorYawDegrees"] == bound["sourceToFixedActorYawDegrees"]
                and len(clip["sourceToFixedActorOffsetXYZ"]) == 3
                and all(abs(a-b) < 0.000001 for a,b in zip(clip["sourceToFixedActorOffsetXYZ"],
                                                          bound["sourceToFixedActorOffsetXYZ"]))
                and comparison["samples"] == (row["intervals"] * 4 + 1) * 96
                and clip["packedPreservation"]["untouchedControlBlocksByteExact"]
                and clip["packedPreservation"]["originalDeltaSchedulePreserved"],
                "Body transform, coverage or source frame schedule differs from the bound actor")
        require(all(clip[key] == row[key] for key in ("role", "sourceRound", "phase", "intervals")) and
                clip["source"]["sha256"] == row["sourceSha256"], "Encoded motion was assigned to the wrong phase")
        body = verified_file(clip["output"])
        require(body.resolve().is_relative_to(root) and body.stat().st_size <= 1024 * 1024,
                f"Unexpected encoded body file at {body}")
        with body.open("rb") as stream:
            require(int.from_bytes(stream.read(4), "little") == row["intervals"], f"Wrong duration at {body}")
        row["encodedBody"] = clip["output"]


def compare_tables(before, after, rows):
    additions = {r["key"]: r for r in rows}
    require(list(after) == sorted(set(before) | set(additions)) and
            [key for key in after if key in before] == list(before), "Motion registrations have changed")
    for key, old in before.items():
        new = after[key]
        require(all(new[x] == old[x] for x in STABLE_FIELDS) and bool(old["eventsOffset"]) == bool(new["eventsOffset"]),
                f"Original GANI registration changed at {key:x}")
    for key, row in additions.items():
        new = after[key]
        require((new["ganiSha256"], new["ganiBytes"]) == (row["encodedBody"]["sha256"], row["encodedBody"]["bytes"]),
                f"Wrong body for {row['path']}")
        require(all(new[field] == 0 for field in ("eventsOffset", "motionPointOffset16", "motionPointSize16",
                                                  "shaderOffset16", "shaderSize16")),
                f"Unexpected auxiliary data for skeletal phase {row['path']}")


def original_action_components(native, rows):
    trace = pinned_json(native / "imb-stock-weapon-take-20261120/evidence-r1/GUN-COUNTER-SOURCE-TRACE.PRIVATE.json",
                        "787649d857e825c4b87df37580f372a4f0f647372e61fc5cb553b0ea4232a6e3")
    roles = {"player2": "gun_player", "soldier2": "gun_soldier"}
    result = {}
    for clip in trace["clips"]:
        role = roles[clip["role"]]
        require(role not in result and clip["frames"] == 135, "Unexpected stock action")
        uses = [row for row in rows if row["phase"] == "original_action" and row["role"] == role]
        components = {}
        for suffix in ("gani.body", "exchnk", "enchnk"):
            part = clip["parts"][suffix]
            components[suffix] = {"path": part["privateCopy"], "bytes": part["bytes"], "sha256": part["sha256"]}
            verified_file(components[suffix])
        require(len(uses) == 2 and all(r["sourceSha256"] == components["gani.body"]["sha256"] for r in uses),
                "Original motion and its paired stock point/event data differ")
        result[role] = {"source": clip["logicalPath"], "components": components,
                        "eventGroups": [group["category"] for group in clip["eventGroups"]],
                        "counterActions": [[r["actor"], r["actionIndex"]] for r in uses]}
    require(set(result) == set(roles.values()), "Missing original stock counter participant")
    return result

def append(native, work, bank, sources, path_hash, proof, package, header, old, rows, body_sha):
    auxiliaries = original_action_components(native, rows)
    bank.WORK = work
    budget = bank.resource_sample(start=True)
    work.mkdir()
    runner = bank.Runner(work)
    result = {"status": "INCOMPLETE", "installed": False, "nativeGameplay": False,
              "sourceBindingsSha256": BINDINGS, "bodyReceiptSha256": body_sha,
              "sourceBankReceiptSha256": PARENT_BANK, "sourcePackage": proof["candidateFPK"],
              "sourceMtar": proof["candidateMTAR"], "initialResources": budget,
              "originalPointAndEventSources": auxiliaries,
              "newGameAliasesIncludePointOrEventChunks": False}
    try:
        for name in ("f", "m", "mv", "fv", "temp"):
            (work / name).mkdir()
        os.environ.update(TEMP=str(work / "temp"), TMP=str(work / "temp"), DOTNET_PROCESSOR_COUNT="2")
        tools = bank.copy_tools(sources, work)
        parent_dict = native / "imbrx22/tools/mtar/mtar_dictionary.txt"
        require(digest(parent_dict) == DICTIONARY, "Different parent motion dictionary")
        dictionary = tools["mtar"].parent / "mtar_dictionary.txt"
        shutil.copyfile(parent_dict, dictionary)
        with dictionary.open("ab") as stream:
            stream.write(b"\n")
            for row in rows:
                stream.write(row["path"].encode("ascii") + b"\n")
        fpk = work / "f/s.fpk"
        shutil.copyfile(package, fpk)
        runner.run(tools["gzs"], fpk, "01-open-soldier-package")
        fpk_tree = work / "f/s_fpk"
        original_fpk = bank.tree_files(fpk_tree)
        member = fpk_tree / bank.MOUNT
        require(len(original_fpk) == 10 and digest(member) == proof["candidateMTAR"]["sha256"],
                "The parent FPK contains a different motion bank")
        fpk_xml = fpk.with_suffix(".fpk.xml")
        original_xml = fpk_xml.read_bytes()
        mtar = work / "m/m.mtar"
        shutil.copyfile(member, mtar)
        runner.run(tools["mtar"], mtar, "02-open-original-motions")
        motion_tree = work / "m/m_mtar"
        payloads = bank.tree_files(motion_tree)
        layouts = {name: pin for name, pin in payloads.items() if name.lower().endswith(".trk")}
        target_layout = sources["files"]["soldierLayout"]
        require(list(layouts.values()) == [{"bytes": target_layout["bytes"], "sha256": target_layout["sha256"]}],
                "The actual ordinary Soldier2 shared layout differs from the parent")
        result["originalSharedLayouts"] = layouts
        original = bank.canonical_inventory(payloads, path_hash)
        xml = mtar.with_suffix(".mtar.xml")
        document = ET.parse(xml)
        entries = document.getroot().find("Entries")
        require(entries is not None and len(entries) == len(old) and all(x.tag == "Gani" for x in entries),
                "Unexpected MTAR registration list")
        new_payloads = {}
        for row in rows:
            virtual = row["path"]
            target = motion_tree / (virtual.lstrip("/") + ".gani")
            require(not target.exists() and len(str(target)) < 248, f"Unusable staging path at {target}")
            target.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(verified_file(row["encodedBody"]), target)
            ET.SubElement(entries, "Gani", {"FilePath": virtual})
            new_payloads[f"{row['key'] & bank.LOW52:013x}.gani"] = {
                key: row["encodedBody"][key] for key in ("bytes", "sha256")}
        ET.register_namespace("xsi", "http://www.w3.org/2001/XMLSchema-instance")
        ET.indent(document.getroot())
        document.write(xml, encoding="utf-8", xml_declaration=True)
        runner.run(tools["mtar"], xml, "03-pack-forward-gun-phases")
        reopened = work / "mv/m.mtar"
        shutil.copyfile(mtar, reopened)
        runner.run(tools["mtar"], reopened, "04-reopen-all-motion-payloads")
        extracted = work / "mv/m_mtar"
        inventory = bank.canonical_inventory(bank.tree_files(extracted), path_hash)
        require(not set(original).intersection(new_payloads) and inventory == {**original, **new_payloads},
                "An original motion, auxiliary payload, or new body differs after reopening")
        for row in rows:
            got = record(extracted / (row["path"].lstrip("/") + ".gani"))
            require(got["sha256"] == row["encodedBody"]["sha256"], f"Physical name readback failed for {row['path']}")
            row["reopenedBody"] = got
        shutil.copyfile(mtar, member)
        runner.run(tools["gzs"], fpk_xml, "05-pack-soldier-package")
        final_fpk = work / "fv/s.fpk"
        shutil.copyfile(fpk, final_fpk)
        runner.run(tools["gzs"], final_fpk, "06-reopen-soldier-package")
        final_tree = work / "fv/s_fpk"
        mounted = final_tree / bank.MOUNT
        final_mtar = record(mounted)
        require(bank.tree_files(final_tree) == {**original_fpk, bank.MOUNT: {
                    key: final_mtar[key] for key in ("bytes", "sha256")}}
                and final_fpk.with_suffix(".fpk.xml").read_bytes() == original_xml
                and final_mtar["sha256"] == digest(reopened), "Physical FPK ordering or contents differ")
        new_header, after = bank.read_mtar(mounted)
        require(all(new_header[k] == v for k, v in header.items() if k not in ("fileCount", "commonInfoOffset"))
                and new_header["fileCount"] == 1431, "Shared motion controls or entry count changed")
        compare_tables(old, after, rows)
        positions = {key: i for i, key in enumerate(after)}
        for row in rows:
            key = row.pop("key")
            row["unsignedKeyHex"] = hex(key)
            row["ordinal"] = positions[key]
        require(digest(package) == proof["candidateFPK"]["sha256"], "Original Soldier2 package changed")
        result.update(status="PHYSICALLY_REOPENED", registered=rows, originalMotionCount=len(old),
                      finalMotionCount=len(after), originalPhysicalPayloads=len(original),
                      originalMotionsShiftedInTable=sum(i != positions[k] for i, k in enumerate(old)),
                      relativeOriginalOrderPreserved=True, otherFpkMembersPreserved=9,
                      package=record(final_fpk), mountedMtar=final_mtar,
                      scope="Skeletal actions. Visible weapon attachment, equipment and native root motion require gameplay.")
    except BaseException as exc:
        result.update(status="FAILED", reason=str(exc))
        raise
    finally:
        result["converterCalls"] = runner.calls
        with (work / "FORWARD-GUN-BANK.PRIVATE.json").open("x", encoding="utf-8") as stream:
            json.dump(result, stream, indent=2)
            stream.write("\n")
    print(f"Reopened {result['finalMotionCount']} motions and all ten FPK members at {final_fpk}")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("native", type=Path, help="Private evidence root")
    cli.add_argument("--output", type=Path)
    cli.add_argument("--bodies", type=Path)
    cli.add_argument("--body-sha256")
    cli.add_argument("--check-names", action="store_true")
    args = cli.parse_args()
    sys.dont_write_bytecode = True
    native = args.native.resolve()
    bank, sources, path_hash = tooling(native)
    proof, package, header, old, rows = parent_inputs(native, bank, path_hash)
    if args.check_names:
        print(f"Validated {len(old)} registered parent motions and {len(rows)} free named actions.")
        for row in rows:
            print(row["actor"], row["actionIndex"], row["path"], hex(row["key"]))
    else:
        if not args.bodies or not args.body_sha256 or not args.output:
            cli.error("Building needs --bodies, --body-sha256 and --output")
        work = args.output.resolve()
        require(work.is_relative_to(native) and work.parent.is_dir() and not work.exists(),
                "Select a new private work directory below the evidence root")
        associate_bodies(rows, args.bodies.resolve(), args.body_sha256)
        append(native, work, bank, sources, path_hash, proof, package, header, old, rows, args.body_sha256)
