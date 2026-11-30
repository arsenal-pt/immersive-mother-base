"""Build and independently reopen the private DD training holder with GzsTool.

This is a separately named stock-body variation and a fitted copy of the stock
prop. Equipping the variation on one participant belongs to the game controller.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import uuid
import xml.etree.ElementTree as ET


STOCK_BODY = "e6da7402ab89651fd56c366a87149cc47bef10e36967c97b36db26379dac2e20"
GZS = "1a9c5b11e2355383ff485aee7e86abc026f5c1fad729daf8c0fd15ee0aae1c10"
FVTWOOL = "e9761db87e2a39f9bea88d41d0ea2b04875297972ee57ccc69dce06dc1f0f914"
BODY = "/Assets/tpp/fova/chara/dds/imb_training_dds3_blade_r.fv2"
MODEL = "/Assets/tpp/weapon/bld/Scenes/imb_training_blade_dd10.fmdl"
PACK = "/Assets/tpp/pack/fova/chara/dds/imb_training_dds3_blade_r.fpk"
STOCK_MODEL_TEXTURES = (
    1542645900987443354, 1543546580936632844,
    1542806201370253133, 1542930599544902080,
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def file_table(xml):
    entries = [node.attrib["FilePath"] for node in xml.findall("./Entries/Entry")]
    check(len(entries) == len(set(entries)), "Duplicate archive member")
    check(len(xml.findall("./References/*")) == 0, "Unexpected pack reference")
    return entries


def run_gzs(editor, source):
    result = subprocess.run(
        [str(editor), str(source)], cwd=source.parent, stdin=subprocess.DEVNULL,
        capture_output=True, timeout=30,
    )
    if result.returncode:
        message = result.stderr or result.stdout
        raise RuntimeError(message.decode(errors="replace").strip())


def build(variation, verification, layout, editor, output):
    variation, verification, layout, editor, output = (
        p.resolve() for p in (variation, verification, layout, editor, output)
    )
    form = read(variation / "HAND-PROP-VARIATIONS.json")
    verified = read(verification)
    check(digest(editor) == GZS, "Unexpected package editor")
    check(verified["editor"] == FVTWOOL and len(verified["variants"]) == 1,
          "Missing independent original and variation readback")
    check(set(form["variants"]) == {"CNP_RIGHT_HAND"} and form["model"] == MODEL,
          "Use the fitted model with the existing right-hand socket")
    holder = form["variants"]["CNP_RIGHT_HAND"]
    checked = verified["variants"][0]
    check(form["cinematicHolder"]["customCharacterRigRequired"] is False and
          checked["socket"] == "CNP_RIGHT_HAND" and checked["model"] == form["modelCode"],
          "Verification does not describe this stock hand")
    check(digest(variation / form["restore"]) == checked["original"] == STOCK_BODY,
          "The duty variation is not the verified original")
    members = {BODY: variation / holder["file"], MODEL: variation / Path(MODEL).name}
    expected = {name: digest(path) for name, path in members.items()}
    check(expected[BODY] == checked["copy"] == holder["sha256"] and
          expected[MODEL] == form["modelSHA256"], "Member differs from its review")

    original = ET.parse(layout)
    root = original.getroot()
    check(root.tag == "ArchiveFile" and root.get("FpkType") == "Fpk" and
          root.get("Name") == "dds3_main0_v00.fpk" and
          file_table(root) == ["/Assets/tpp/fova/chara/dds/dds3_main0_v00.fv2"],
          "Use the descriptor reopened from the original DDS3 pack")
    check(not output.exists(), "The output already exists")
    # GzsTool uses the legacy .NET file API for nested resource names.
    stage = output.with_name("p-" + uuid.uuid4().hex[:10])
    stage.mkdir()
    pack = stage / Path(PACK).name
    root.set("Name", pack.name)
    entries = root.find("Entries")
    entries.clear()
    folder = stage / (pack.stem + "_fpk")
    for name in members:
        longest = stage / "reopened" / folder.name / name.lstrip("/")
        check(len(str(longest)) < 260, "Choose a shorter private output directory for GzsTool")
    for name, path in members.items():
        member = folder / name.lstrip("/")
        member.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, member)
        ET.SubElement(entries, "Entry", FilePath=name)
    descriptor = stage / (pack.name + ".xml")
    original.write(descriptor, encoding="utf-8", xml_declaration=True)
    run_gzs(editor, descriptor)

    reopened = stage / "reopened"
    reopened.mkdir()
    probe = reopened / pack.name
    shutil.copyfile(pack, probe)
    run_gzs(editor, probe)
    decoded = ET.parse(reopened / (pack.name + ".xml")).getroot()
    check(decoded.get("Name") == pack.name and set(file_table(decoded)) == set(members),
          "The reopening changed the archive index")
    for name, wanted in expected.items():
        actual = reopened / folder.name / name.lstrip("/")
        check(digest(actual) == wanted, "Reopened member differs: " + name)
    evidence = dict(
        logicalArchive=PACK, archiveBytes=pack.stat().st_size, archiveSHA256=digest(pack),
        sourceDutySHA256=STOCK_BODY, model=MODEL, rightHand="CNP_RIGHT_HAND",
        members=expected, independentFv2VerificationSHA256=digest(verification),
        sourceModelTexturePaths=[f"{value:016x}" for value in STOCK_MODEL_TEXTURES],
        installed=False, actorSelectionVerifiedInGame=False,
        textureResidencyVerifiedInGame=False, propTransferVerifiedInGame=False,
    )
    (stage / "STOCK-HOLDER-PACK.json").write_text(
        json.dumps(evidence, indent=2) + "\n", encoding="utf-8",
    )
    stage.rename(output)
    return evidence


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("variation", "verification", "stock-layout", "editor", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    receipt = build(args.variation, args.verification, args.stock_layout, args.editor, args.output)
    print(receipt["logicalArchive"], receipt["archiveBytes"], receipt["archiveSHA256"])
