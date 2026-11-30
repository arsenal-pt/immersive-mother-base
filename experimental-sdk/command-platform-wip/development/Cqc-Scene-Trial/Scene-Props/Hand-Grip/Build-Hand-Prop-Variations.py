"""Make private, reversible FV2 copies for a stock training prop on ordinary DD hand sockets.

The output changes the appearance of a single variation file. The owning body ID,
actor selection, attachment timing and game inventory are separate from this format.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import struct
import uuid


HEADER = struct.Struct("<8s4H2I")
ATTACHMENT = struct.Struct("<II6h")
EXTERNAL = struct.Struct("<Q")
EMPTY_NAME = 0xBF169F98
BLADE_MODEL = 0x84A356F302D4A100
BLADE_PATH = "/Assets/tpp/weapon/bld/Scenes/bl00_main0_def.fmdl"
BLADE_SHA = "bde8266b3037cc05ae83b7d58101a6e773a456629eaab6b0db8bafe1095a4845"
SOCKET_EVIDENCE = "6a7c17802af15fb0a07ff394f899b9a98f79aaefff2956b360ce1993f2dfcbae"
SOCKET_FILE_SHA = "3fc546709b823816fed8a6daf3182edd2e06682097eb928f821c0486166768c9"
CALIBRATED_CNP_SHA = "242131d74cd5616f6119e23d53ee46f74a0e99031a0ded801660fe4a20918a89"
FITTED_MODEL = 0x84A278198EAB1A9A
FITTED_MODEL_SHA = "a564fbdcbd36b67d81aaf4cc950b6e1967a477b245afa3409bdb598f4da3a199"
FITTED_MODEL_PATH = "/Assets/tpp/weapon/bld/Scenes/imb_training_blade_dd10.fmdl"
GRIP_NAME = "CNP_IMB_TRAINING_BLADE_R"
HANDS = {"CNP_RIGHT_HAND": ("SKL_023_RHAND", 0xDD617E37),
         "CNP_LEFT_HAND": ("SKL_013_LHAND", 0x24F2348A)}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def aligned(value):
    return (value + 15) & ~15


@dataclass(frozen=True)
class Variation:
    variable: int
    external: int
    variable_count: int
    external_count: int
    materials: int
    material_count: int
    static_end: int
    static_attachments: int
    socket_attachments: tuple
    external_paths: tuple


def parse(raw):
    require(len(raw) >= 40, "Truncated FV2 header")
    sig, var, ext, count, nfiles, mats, nmat = HEADER.unpack_from(raw)
    require(sig == b"FOV2win\x01", "Expected a TPP Windows FV2")
    hidden, shown, textures, _, bones, attachments = raw[32:38]
    static_cnp = 40 + 4 * (hidden + shown) + 12 * (textures + bones)
    end = static_cnp + attachments * ATTACHMENT.size
    require(end <= var <= mats <= ext and var + count * 16 <= mats
            and mats + nmat * 16 <= ext and ext + nfiles * 8 <= len(raw),
            "Unrecognized FV2 section layout")
    slots = [ATTACHMENT.unpack_from(raw, static_cnp + i * ATTACHMENT.size) for i in range(attachments)]
    for i in range(count):
        header = var + i * 16
        _, _, rows, mesh_count, tex_count, _, bone_count, cnp_count = raw[header:header + 8]
        at = struct.unpack_from("<I", raw, header + 12)[0]
        ordinary = mesh_count * 4 + (tex_count + bone_count) * 12
        stride = ordinary + cnp_count * ATTACHMENT.size
        if rows and stride:
            require(var + count * 16 <= at and at + rows * stride <= mats, "FV2 variable entry escapes its section")
        for row in range(rows):
            start = at + row * stride + ordinary
            slots.extend(ATTACHMENT.unpack_from(raw, start + column * ATTACHMENT.size) for column in range(cnp_count))
    for record in slots:
        require(0 <= record[2] < nfiles, "FV2 attachment refers to an absent model")
    paths = tuple(EXTERNAL.unpack_from(raw, ext + i * 8)[0] for i in range(nfiles))
    return Variation(var, ext, count, nfiles, mats, nmat, end, attachments, tuple(slots), paths)


def relocate_variable_headers(data, start, count, delta):
    for i in range(count):
        address = start + i * 16 + 12
        before = struct.unpack_from("<I", data, address)[0]
        if before:
            struct.pack_into("<I", data, address, before + delta)


def attach(raw, socket, model_code=BLADE_MODEL):
    base = parse(raw)
    require(base.static_attachments < 255, "FV2 has no static attachment slots left")
    for entry in base.socket_attachments:
        require(entry[0] != socket, "The selected socket already has a base or conditional attachment")
        require(base.external_paths[entry[2]] not in {BLADE_MODEL, FITTED_MODEL, model_code}, "The source variation already attaches this prop")
    require(not any(raw[base.static_end:base.variable]), "Unsupported non-padding data after static attachments")
    # Preserve extra alignment blocks of the source and keep the new variable table conventionally aligned.
    delta = aligned(base.static_end + ATTACHMENT.size) - aligned(base.static_end)
    new_var = base.variable + delta
    new_ext = base.external + delta
    require(new_var >= base.static_end + ATTACHMENT.size and new_ext <= 0xFFFF,
            "New FV2 offsets do not fit the file format")
    if model_code in base.external_paths:
        model = base.external_paths.index(model_code)
        append = b""
    else:
        model = base.external_count
        append = EXTERNAL.pack(model_code)
    require(model <= 0x7FFF, "Model index does not fit the signed FV2 attachment field")
    record = ATTACHMENT.pack(socket, EMPTY_NAME, model, -1, -1, -1, -1, -1)
    files_end = base.external + 8 * base.external_count
    data = bytearray(raw[:base.static_end] + record)
    data.extend(bytes(new_var - len(data)))
    data.extend(raw[base.variable:files_end] + append + raw[files_end:])
    data[37] += 1
    struct.pack_into("<HH", data, 8, new_var, new_ext)
    struct.pack_into("<H", data, 14, base.external_count + len(append)//8)
    struct.pack_into("<I", data, 16, base.materials + delta)
    relocate_variable_headers(data, new_var, base.variable_count, delta)
    result = bytes(data)
    after = parse(result)
    require(after.socket_attachments[base.static_attachments] == ATTACHMENT.unpack(record),
            "New physical attachment could not be reopened")
    preserved = after.socket_attachments[:base.static_attachments] + after.socket_attachments[base.static_attachments + 1:]
    require(preserved == base.socket_attachments, "Another attachment changed")
    require(after.external_paths == base.external_paths + ((model_code,) if append else ()), "An existing file reference changed")
    # Independently undo only the expected field, table and offset edits, and check every original byte.
    inverse = bytearray(result[:base.static_end] + bytes(base.variable - base.static_end))
    inverse.extend(result[new_var:files_end+delta] + result[files_end+delta+len(append):])
    inverse[37] -= 1
    struct.pack_into("<HH", inverse, 8, base.variable, base.external)
    struct.pack_into("<H", inverse, 14, base.external_count)
    struct.pack_into("<I", inverse, 16, base.materials)
    relocate_variable_headers(inverse, base.variable, base.variable_count, -delta)
    require(bytes(inverse) == raw, "The hand-attachment edit did not reverse to the original physical bytes")
    return result


def build(base_file, base_sha, socket_record, blade_file, output, sockets=None, calibrated_holder=None, stock_hand_model=None):
    require(not output.exists() and output.parent.is_dir(), "Choose a new private output directory")
    raw = base_file.read_bytes()
    require(sha(raw) == base_sha.lower(), "Base variation differs from the chosen source")
    evidence = socket_record.read_bytes()
    require(sha(evidence) == SOCKET_EVIDENCE and sha(blade_file.read_bytes()) == BLADE_SHA,
            "The DDS3 socket evidence or the low-morale prop differs")
    socket_bytes = (sockets or socket_record.with_name("dds3_main0_def.fcnp")).read_bytes()
    require(sha(socket_bytes) == SOCKET_FILE_SHA, "The physical soldier connection points differ")
    hand_rows = {row["name"]: row for row in json.loads(evidence)["criticalSockets"] if row["role"] == "soldier2"}
    for name, (bone, code) in HANDS.items():
        hand = hand_rows[name]
        require(hand["parentBone"] == bone and int(hand["strcode32"], 16) == code, "Incorrect DD hand socket")
        start = hand["offset"] + 48
        require(socket_bytes[start:start + 48] == bytes.fromhex(hand["rawTRS48"]),
                "Connection point transform differs at the named soldier hand")
    require(calibrated_holder is None or stock_hand_model is None, "Choose a single grip representation")
    model_path, model_code, model_sha = BLADE_PATH, BLADE_MODEL, BLADE_SHA
    attachments = HANDS
    connection_files = {}
    grip_evidence = None
    if calibrated_holder is not None:
        proof_path = calibrated_holder / "CALIBRATED-HOLDER.json"
        grip = json.loads(proof_path.read_bytes())
        connection = (calibrated_holder / "dds3_training_grip.fcnp").read_bytes()
        require(sha(connection) == CALIBRATED_CNP_SHA == grip["connectionSHA256"] and grip["holderSocket"] == GRIP_NAME
                and grip["parent"] == "SKL_023_RHAND" and grip["modelSHA256"] == BLADE_SHA,
                "Wrong cinematic grip socket or prop")
        attachments = {GRIP_NAME: ("SKL_023_RHAND", 0xDE7B76D2)}
        connection_files = {"dds3_training_grip.fcnp": connection, "duty-original.fcnp": socket_bytes}
        grip_evidence = {"connectionSHA256": CALIBRATED_CNP_SHA, "fixtureSHA256": grip["fixtureSHA256"],
                        "source": proof_path.resolve().as_posix(), "sourceFrames": grip["sourceFrames"]}
    if stock_hand_model is not None:
        proof_path = stock_hand_model / "STOCK-HAND-MODEL.json"
        fit = json.loads(proof_path.read_bytes())
        filename = Path(FITTED_MODEL_PATH).name
        fitted_bytes = (stock_hand_model / filename).read_bytes()
        require(sha(fitted_bytes) == FITTED_MODEL_SHA == fit["modelSHA256"]
                and fit["logicalModel"] == FITTED_MODEL_PATH and fit["sourceSHA256"] == BLADE_SHA
                and fit["existingSocket"] == "CNP_RIGHT_HAND", "Wrong stock-hand model or source fixture")
        model_path, model_code, model_sha = FITTED_MODEL_PATH, FITTED_MODEL, FITTED_MODEL_SHA
        attachments = {"CNP_RIGHT_HAND": HANDS["CNP_RIGHT_HAND"]}
        connection_files = {filename: fitted_bytes}
        grip_evidence = {"source": proof_path.resolve().as_posix(), "fixtureSHA256": fit["fixtureSHA256"],
                         "existingCharacterSocket": "CNP_RIGHT_HAND", "customCharacterRigRequired": False}
    variants = {}
    metadata = {}
    for name, (bone, code) in attachments.items():
        variants[name] = attach(raw, code, model_code)
        metadata[name] = dict(file=name.lower() + ".fv2", code=f"{code:08x}", bone=bone,
                              sha256=sha(variants[name]), bytes=len(variants[name]))
    summary = dict(source=base_file.resolve().as_posix(), originalSha256=base_sha.lower(), socketEvidence=SOCKET_EVIDENCE,
                   soldierConnectionPointsSHA256=SOCKET_FILE_SHA,
                   model=model_path, modelCode=f"{model_code:016x}", modelSHA256=model_sha, variants=metadata,
                   restore="duty-original.fv2", rollbackByteExact=True, installed=False,
                   gameplay=False, propOwnershipTransfer=False)
    if grip_evidence is not None:
        summary["cinematicHolder"] = grip_evidence
    stage = output.with_name(output.name + ".staging-" + uuid.uuid4().hex)
    stage.mkdir()
    files = {summary["restore"]: raw, **connection_files, **{metadata[name]["file"]: data for name, data in variants.items()}}
    try:
        for filename, data in files.items():
            path = stage / filename
            path.write_bytes(data)
            require(path.read_bytes() == data, "Private copy could not be verified")
        receipt = stage / "HAND-PROP-VARIATIONS.json"
        receipt.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        require(json.loads(receipt.read_bytes()) == summary, "Variation receipt could not be verified")
        stage.rename(output)
    finally:
        if stage.exists():
            for filename in (*files, "HAND-PROP-VARIATIONS.json"):
                (stage / filename).unlink(missing_ok=True)
            stage.rmdir()
    return summary


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for flag in ("base", "socket-record", "blade", "output"):
        cli.add_argument("--" + flag, type=Path, required=True)
    cli.add_argument("--base-sha256", required=True, help="SHA-256 of the exact platform/body variation being copied")
    cli.add_argument("--sockets", type=Path, help="Physical DDS3 FCNP, defaulting to the socket evidence directory")
    grip = cli.add_mutually_exclusive_group()
    grip.add_argument("--stock-hand-model", type=Path, help="Use the fitted private model on the unmodified stock hand")
    grip.add_argument("--calibrated-holder", type=Path, help="Directory made by Build-Cinematic-Holder for the actual stock grip")
    args = cli.parse_args()
    result = build(args.base, args.base_sha256, args.socket_record, args.blade, args.output, args.sockets, args.calibrated_holder, args.stock_hand_model)
    print(f"Saved {len(result['variants'])} physical hand variation(s) with the byte-exact duty original.")
