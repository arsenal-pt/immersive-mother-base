"""Lossless first-key six-interval holds for the reviewed 56-segment layout.
The default check uses only two existing named hold ranges in the current MTAR.
It never builds a combined bank and never uses unclosed R2 bodies.
"""
from pathlib import Path
import hashlib
import json
import runpy
import struct

HERE = Path(__file__).resolve().parent
PRIVATE = HERE.parent
SEGMENTS = 56
INTERVALS = 6
TOOLSET = PRIVATE / "motherbase-training-repair-20261026/neutral-alias-r2/private-package-sc2-source"

def require(value, detail):
    if not value:
        raise ValueError(detail)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def first_keys(body):
    require(28 + 4 * SEGMENTS < len(body) <= 1024 * 1024, "Named GANi body bound")
    require(int.from_bytes(body[:4], "little") > 0 and not any(body[4:28]), "Supported body header")
    result = []
    for slot in range(SEGMENTS):
        descriptor = 28 + 4 * slot
        width = body[descriptor]
        require(width in (12, 32), "Unsupported first-key curve width")
        start = descriptor + int.from_bytes(body[descriptor+1:descriptor+4], "little")
        size = 12 if width == 32 else 5
        require(start >= 28 + 4 * SEGMENTS and start + size <= len(body), "First key outside body")
        raw = body[start:start+size]
        value = raw if width == 32 else int.from_bytes(raw, "little") & ((1 << 39)-1)
        result.append({"slot":slot, "width":width, "sourceStart":start, "value":value})
    return result

def build_hold(body):
    keys = first_keys(body)
    out = bytearray(struct.pack("<I", INTERVALS) + b"\0" * 24 + b"\0" * (4 * SEGMENTS))
    for key in keys:
        descriptor = 28 + 4 * key["slot"]
        offset = len(out) - descriptor
        require(0 < offset < (1 << 24), "Hold descriptor extent")
        out[descriptor] = key["width"]
        out[descriptor+1:descriptor+4] = offset.to_bytes(3, "little")
        if key["width"] == 32:
            raw = key["value"]
            payload = raw + b"".join(b"\1" + raw for _ in range(INTERVALS))
            payload += b"\0" * (-len(payload) % 2)
        else:
            first = key["value"]
            packed, bits = first, 39
            for _ in range(INTERVALS):
                packed |= 1 << bits
                bits += 8
                packed |= first << bits
                bits += 39
            size = ((bits + 15) // 16) * 2
            payload = packed.to_bytes(size, "little")
        out.extend(payload)
    out.extend(b"\0" * (-len(out) % 16))
    return bytes(out)

def audit_hold(source, hold):
    require(int.from_bytes(hold[:4], "little") == INTERVALS and not any(hold[4:28]), "Hold header")
    old, new = first_keys(source), first_keys(hold)
    extent = 28 + 4 * SEGMENTS
    report = []
    for before, after in zip(old, new):
        require(before["width"] == after["width"] and before["value"] == after["value"],
                "Actual packed first key changed")
        require(after["sourceStart"] == extent, "Noncontiguous hold payload")
        if after["width"] == 32:
            size = ((12 + INTERVALS * 13 + 1) // 2) * 2
            block = hold[extent:extent+size]
            raw = before["value"]
            require(block[:12] == raw, "Vector first bytes changed")
            for index in range(INTERVALS):
                at = 12 + index * 13
                require(block[at] == 1 and block[at+1:at+13] == raw, "Vector time/value changed")
            first_hex = raw.hex()
        else:
            bits = 39 + INTERVALS * (8 + 39)
            size = ((bits + 15) // 16) * 2
            packed = int.from_bytes(hold[extent:extent+size], "little")
            require(packed & ((1 << 39)-1) == before["value"], "Quaternion first bits changed")
            for index in range(INTERVALS):
                at = 39 + index * (8 + 39)
                require((packed >> at) & 255 == 1 and
                        (packed >> (at+8)) & ((1 << 39)-1) == before["value"],
                        "Quaternion time/value changed")
            first_hex = format(before["value"], "010x")
        report.append({"slot":before["slot"], "width":before["width"], "firstPackedValueHex":first_hex,
                       "absoluteFrames":list(range(INTERVALS+1))})
        extent += size
    require(len(hold)-extent == -extent % 16 and not any(hold[extent:]), "Hold terminal padding")
    return report

def check_existing_controls():
    output = HERE / "packed-key-control"
    require(not output.exists(), "Fresh control output required")
    output.mkdir()
    source_code = TOOLSET / "Build-Private-Alias-Package.py"
    source_manifest = TOOLSET / "SOURCES.json"
    require(sha(source_code.read_bytes()) == "312d3e097ed36037bb31f3a0e13678b2397e628cba54cb78410af7186e92d48b",
            "Pinned MTAR reader")
    require(sha(source_manifest.read_bytes()) == "10fca8027c25e8d1769cfc01c93a95261221f394cf1231011c89d6f1c8b50484",
            "Pinned hash manifest")
    lib = runpy.run_path(str(source_code))
    manifest = json.loads(source_manifest.read_bytes())
    hashing = manifest["files"]["pathHashUtility"]
    hash_source = Path(hashing["path"])
    require(sha(hash_source.read_bytes()) == hashing["sha256"], "Pinned path hashing")
    path_hash = lib["hash_utility"](hash_source)
    receipt = json.loads((PRIVATE / "imb-toe-integration-20261119/bank-scene15/TOE-BANK.PRIVATE.json").read_bytes())
    mtar = Path(receipt["reopenedMtar"]["path"])
    require(mtar.stat().st_size == 18972240, "Current named bank size")
    expected = {
        "hold_punch": "92744c610850151fa09912bf9f94884121f431d4f1c131529d0811ec583150f7",
        "hold_recoil": "7422da1bfe9308d5e1e181fa59de8c7fbf14131a6e034d800f74db69ee8e77a8",
    }
    codes = {role:0xfc50000000000000 | path_hash(
        "/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_"+role) for role in expected}
    observations = []
    bytes_read = 0
    with mtar.open("rb") as stream:
        header_bytes = stream.read(lib["HEADER"].size)
        header = dict(zip(lib["HEADER_KEYS"], lib["HEADER"].unpack(header_bytes)))
        require(header["fileCount"] == 1403, "Current source entry count")
        rows_blob = stream.read(lib["ROW"].size * header["fileCount"])
        bytes_read += len(header_bytes) + len(rows_blob)
        rows = [dict(zip(lib["ROW_KEYS"], lib["ROW"].unpack_from(rows_blob, i*lib["ROW"].size)))
                for i in range(header["fileCount"])]
        for role, expected_hash in expected.items():
            row = next(row for row in rows if row["path"] == codes[role])
            require(row["tracksSize16"] * 16 == 2896, "Existing short hold size")
            stream.seek(row["tracksOffset"])
            source = stream.read(2896)
            bytes_read += len(source)
            require(sha(source) == expected_hash, "Accepted existing hold changed")
            rebuilt = build_hold(source)
            timeline = audit_hold(source, rebuilt)
            require(rebuilt == source, "Raw first-key writer fails byte-exact existing hold control")
            path = output / (role + ".gani.body")
            path.write_bytes(rebuilt)
            observations.append({"role":role, "key":hex(codes[role]), "sourceOffset":row["tracksOffset"],
                                 "bytes":len(source), "sourceSha256":expected_hash, "rebuiltSha256":sha(rebuilt),
                                 "sourceInverseByteExact":True, "timeline":timeline})
    result = {"status":"RAW_FIRST_KEY_SIX_INTERVAL_WRITER_TWO_CURRENT_HOLDS_BYTE_EXACT",
              "sourceMtar":str(mtar), "precedingWholeMtarSha256":receipt["mtarSha256"],
              "freshWholeMtarHashRepeated":False, "selectedBankBytesRead":bytes_read,
              "segments":SEGMENTS, "intervals":INTERVALS, "samples":INTERVALS+1,
              "observations":observations, "R2BodiesRead":False, "combinedBankBuilt":False,
              "nativeGameplay":False,
              "remainingProof":"Four R2 holds still require final raw-key export binding and independent decoder/all96-bone pose comparison."}
    report = output / "PACKED-FIRST-KEY-CONTROL.PRIVATE.json"
    with report.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"report":str(report), "bytes":report.stat().st_size, "sha256":sha(report.read_bytes()),
                      "selectedBankBytesRead":bytes_read, "controls":[
                          {"role":row["role"],"bytes":row["bytes"],"sha256":row["rebuiltSha256"],
                           "byteExact":row["sourceInverseByteExact"]} for row in observations]},indent=2))

if __name__ == "__main__":
    check_existing_controls()
