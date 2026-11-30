"""Exercise the hand-attachment edit on three actual TPP file layouts and refusal cases."""
import argparse
import hashlib
from importlib import util
import json
from pathlib import Path
import sqlite3
import struct
import sys


CONTROLS = {
    "mtbs-containers": ("/Assets/tpp/fova/environ/guantanamo/gntn_cntn001/gntn_cntn001_mb.fv2", "mtbs_common.fpk", 296),
    "mtbs-foundation": ("/Assets/tpp/fova/environ/mother_base/mtbs_fndt_plnt_superlow_uc.fv2", "mtbs_common.fpk", 64),
    "afgh-box": ("/Assets/tpp/fova/item/cbx/2d_down_01.fv2", "afgh_common.fpk", 120),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load_builder():
    path = Path(__file__).with_name("Build-Hand-Prop-Variations.py")
    spec = util.spec_from_file_location("hand_fv2_builder", path)
    module = util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def extract(db, member, pack, known_size):
    sql = """select o.offset,o.declared_size,o.ordinal,c.input_path,c.name
        from occurrences o indexed by member_type join containers c on c.id=o.container_id
        where o.extension='fv2' and o.name=? and c.name like ? order by c.id,o.ordinal"""
    hits = db.execute(sql, (member, "%/" + pack)).fetchall()
    require(hits, "Named control is absent from the saved archive index: " + member)
    offset, size, ordinal, source, name = hits[0]
    require(size == known_size, "Saved control size differs")
    with Path(source).open("rb") as stream:
        header = stream.read(48)
        require(header[:3] == b"fox", "Unexpected FPK header")
        stream.seek(48 + 48 * ordinal)
        record = stream.read(48)
        at, declared, filename, length = struct.unpack_from("<4Q", record)
        require((at, declared) == (offset, size) and 0 < length <= 1024, "Member differs from its physical FPK directory")
        stream.seek(filename)
        actual_name = stream.read(length).rstrip(b"\x00")
        require(actual_name.decode("utf-8") == member, "Embedded member name differs")
        require(hashlib.md5(actual_name).digest() == record[32:48], "Embedded member name digest differs")
        stream.seek(offset)
        raw = stream.read(size)
    require(len(raw) == size, "Truncated member")
    return raw, dict(parent=name, physical=source, entry=ordinal, offset=offset, bytes=size,
                     member=member, sha256=hashlib.sha256(raw).hexdigest())


def refused(action, expected):
    try:
        action()
    except ValueError as error:
        require(expected in str(error), "Unexpected refusal: " + str(error))
        return
    raise ValueError("Invalid edit was accepted: " + expected)


def run(database, sockets, blade, work):
    require(not work.exists(), "Choose a new private output directory")
    builder = load_builder()
    work.mkdir(parents=True)
    evidence = []
    with sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True) as db:
        for label, (member, parent, size) in CONTROLS.items():
            case = work / label
            case.mkdir()
            original, source = extract(db, member, parent, size)
            donor = case / "control.fv2"
            donor.write_bytes(original)
            output = case / "hands"
            result = builder.build(donor, source["sha256"], sockets, blade, output)
            require(donor.read_bytes() == (output / result["restore"]).read_bytes() == original, "Control changed")
            right = (output / result["variants"]["CNP_RIGHT_HAND"]["file"]).read_bytes()
            left = (output / result["variants"]["CNP_LEFT_HAND"]["file"]).read_bytes()
            before = builder.parse(original)
            after = builder.parse(right)
            differences = [i for i, (a, b) in enumerate(zip(right, left)) if a != b]
            require(len(right) == len(left) and all(before.static_end <= i < before.static_end + 4 for i in differences)
                    and differences, "The left/right variants disagree beyond their socket field")
            refused(lambda: builder.attach(right, builder.HANDS["CNP_RIGHT_HAND"][1]), "already has")
            refused(lambda: builder.attach(right, builder.HANDS["CNP_LEFT_HAND"][1]), "already attaches")
            refused(lambda: builder.parse(right[:38]), "Truncated")
            refused(lambda: builder.build(donor, source["sha256"], sockets, blade, output), "new private output")
            require(not (case / "bad-source").exists(), "Unexpected existing negative-test output")
            refused(lambda: builder.build(donor, "0"*64, sockets, blade, case / "bad-source"), "differs from")
            require(not (case / "bad-source").exists(), "Failed edit produced partial output")
            if before.external_count:
                reuse = bytearray(original)
                struct.pack_into("<Q", reuse, before.external, builder.BLADE_MODEL)
                reused = builder.parse(builder.attach(bytes(reuse), builder.HANDS["CNP_LEFT_HAND"][1]))
                require(reused.external_count == before.external_count
                        and reused.socket_attachments[before.static_attachments][2] == 0, "Existing model reference was duplicated")
            evidence.append(dict(label=label, formatControl=True, ordinarySoldier=False, source=source,
                variables=before.variable_count, existingFiles=before.external_count, newFiles=after.external_count,
                variantDirectory=output.resolve().as_posix(),
                receiptSha256=builder.sha((output / "HAND-PROP-VARIATIONS.json").read_bytes())))
    summary = dict(cases=evidence, decodedVariants=2*len(evidence), dutyCopies=len(evidence),
                   occupiedSocketRejected=True, duplicatePropRejected=True, existingModelIndexReused=True,
                   installation=False, nativeGameplay=False)
    (work / "FORMAT-CONTROLS.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"Reopened {2*len(evidence)} variants on three real FV2 control layouts.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("database", "socket-record", "blade", "output"):
        cli.add_argument("--" + name, required=True, type=Path)
    args = cli.parse_args()
    run(args.database, args.socket_record, args.blade, args.output)
