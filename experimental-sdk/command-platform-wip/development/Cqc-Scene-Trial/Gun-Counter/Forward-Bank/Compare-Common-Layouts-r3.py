"""Static CommonInfo comparison against the actual retained target. No payload solve."""
from pathlib import Path
import hashlib
import json
import struct

CASE = Path(__file__).resolve().parent
N = CASE.parent.parent
INPUTS = {
    "preview": (N / "imb-stock-gun-counter-motion-20261120/inputs/soldier.trk", "676e7360e5d26ba1dbad822042327b72aadbdfaa51f02510e903d77467a6f439"),
    "playerNative": (N / "imb-stock-gun-counter-motion-20261120/inputs/player.trk", "e7208c9fd1774438d04e195ff69933367d96b7c18887aca4f968331683e15788"),
    "target": (N / "imbrx22/m/t_mtar/t.trk", "8d883f9d76434597b7756d32ecc1428d1a833117249b3e37bbb18e9cf5e63348"),
}


def parse(raw):
    nodes = []
    layout = None
    at = 0
    visited = set()
    spans = []
    while at + 16 <= len(raw):
        assert at not in visited
        visited.add(at)
        name, size, next_offset, padding = struct.unpack_from("<4I", raw, at)
        spans.append([at, at + 16, "nodeHeader"])
        nodes.append({"offset": at, "name": hex(name), "dataSize": size, "nextOffset": next_offset, "padding": padding})
        if name == 1337830127:
            start = at + 16
            units, segments, tid, frames, rate = struct.unpack_from("<IIH2xII", raw, start)
            spans.append([start, start + 20 + 4 * units, "layoutHeaderAndUnitOffsets"])
            offsets = struct.unpack_from("<" + "I" * units, raw, start + 20)
            rows = []
            for index, offset in enumerate(offsets):
                pos = start + offset
                name, count, flags, unit_padding = struct.unpack_from("<IBBH", raw, pos)
                descriptors = []
                for segment in range(count):
                    data, ms_id, packed, width = struct.unpack_from("<ihBB", raw, pos + 8 + segment * 8)
                    descriptors.append({"dataOffset": data, "msId": ms_id, "type": packed & 15,
                        "nextEntryOffset": packed >> 4, "componentBitSize": width})
                spans.append([pos, pos + 8 + count * 8, "unit" + str(index)])
                rows.append({"index": index, "nameHash32": hex(name), "segmentCount": count,
                    "unitFlags": flags, "padding": unit_padding, "segments": descriptors})
            layout = {"unitCount": units, "segmentCount": segments, "tid": tid, "frameCount": frames,
                "frameRateWord": rate, "signedFrameScaleByte": struct.unpack("b", bytes([rate & 255]))[0], "units": rows}
        if name == 2447659851:
            spans.append([at + 16, min(len(raw), at + 16 + size), "skeletonStrings"])
        if next_offset == 0:
            break
        assert next_offset > 0
        at += next_offset
    assert layout is not None
    assert all(0 <= a <= b <= len(raw) for a, b, _ in spans)
    return {"nodes": nodes, "nextHeaderOutsideExport": at + 16 > len(raw), "layout": layout, "consumedSpans": spans, "maxConsumedEnd": max(b for a,b,c in spans)}


def main():
    loaded = {}
    for label, (path, expected) in INPUTS.items():
        raw = path.read_bytes()
        assert hashlib.sha256(raw).hexdigest() == expected
        loaded[label] = {"source": {"path": str(path), "bytes": len(raw), "sha256": expected}, **parse(raw)}
    differences = []
    def compare(a, b, key="layout"):
        if isinstance(a, dict) and isinstance(b, dict):
            for field in sorted(set(a) | set(b)):
                compare(a.get(field), b.get(field), key + "." + field)
        elif isinstance(a, list) and isinstance(b, list):
            if len(a) != len(b): differences.append({"field": key + ".length", "preview": len(a), "target": len(b)})
            for index, (left, right) in enumerate(zip(a, b)):
                compare(left, right, key + "[" + str(index) + "]")
        elif a != b:
            differences.append({"field": key, "preview": a, "target": b})
    compare(loaded["preview"]["layout"], loaded["target"]["layout"])
    previewDiff = list(differences)
    differences.clear()
    compare(loaded["playerNative"]["layout"], loaded["target"]["layout"], "playerToSoldier")
    playerDiff = list(differences)
    differences[:] = previewDiff
    packet = {"schema": "actual-target-common-layout-comparison-v1", "inputs": loaded,
        "allOrderedLayoutFieldsEqual": not differences, "differences": differences, "playerNativeToTargetDifferences": playerDiff,
        "compared": "Header counts/TID/frame count/timing, all ordered unit names/flags/padding, every segment dataOffset/MsId/type/next/width",
        "codecSource": "GaniStructs.cs/ReadCommonInfoV2 retained Fox Parser family", "nativeProof": False,
        "note": "Container node sizes and linked-node offsets are retained separately; matching counts alone are insufficient"}
    target = CASE / "TARGET-LAYOUT-COMPARISON-R3.PRIVATE.json"
    with target.open("x", encoding="utf-8") as stream:
        json.dump(packet, stream, indent=2)
    print(json.dumps({"report": str(target), "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
        "allOrderedLayoutFieldsEqual": not differences, "differences": differences, "playerNativeToTargetDifferences": playerDiff,
        "playerNativeToTargetDifferences": playerDiff, "consumed": {k:v["maxConsumedEnd"] for k,v in loaded.items()}, "nodes": {key: value["nodes"] for key, value in loaded.items()}}, indent=2))


if __name__ == "__main__":
    main()
