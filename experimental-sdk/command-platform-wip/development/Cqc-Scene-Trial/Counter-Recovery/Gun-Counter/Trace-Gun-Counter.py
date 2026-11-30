"""Bounded read-only trace of a new stock gun-counter candidate; never runs game tools.

CLI: C:/Python314/python.exe -B Trace-Gun-Counter.py [new-output-directory]
Only two named graphs, two cached MTAR indexes and the selected records are read.
The reused graph pointer rule is established by the prior independent selector proof.
Unknown event and state hashes remain unknown, irrespective of the motion names.
"""
from pathlib import Path
import ast
import hashlib
import importlib.util
import json
import struct
import sys

sys.dont_write_bytecode = True
sys.stdout.reconfigure(encoding="utf-8")
N = Path("C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e")
HERE = Path(__file__).resolve().parent
OUT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else HERE / "evidence-r1"
assert OUT.is_relative_to(HERE) and not OUT.exists(), "Use a fresh child of this private case"
W = N / "motherbase-scene-asset-identification-20261118/weapon-handoff-check"
P = W / "stock-counter-clock-binding"
S = N / "motherbase-training-repair-20261026/neutral-alias-r2/private-package-sc2-source"
G = Path("G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/motherbase-native")
ledger = []


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def checked(path, pin=None):
    raw = path.read_bytes()
    assert len(raw) <= 2 * 1024 * 1024, ("named source cap", path)
    h = digest(raw)
    if pin:
        assert h == pin, ("source changed", path)
    ledger.append({"path": str(path), "bytes": len(raw), "sha256": h})
    return raw


def saved_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def main():
    names = {
        "player2": "/Assets/tpp/motion/SI_game/fani/bodies/snap/snapcqc/snapcqc_s_cnt_gun",
        "soldier2": "/Assets/tpp/motion/SI_game/fani/bodies/enem/enemhag/enemhag_s_cnt_gun",
    }
    dictionary = checked(Path("E:/MGSV Modding/Tools/MtarTool/MtarTool v0.2.7/mtar_dictionary.txt.release-original"),
                         "30c11a1f6478db700bdb7df5327ddf8a21bab35111c3aec01e84cf8572fad591")
    lines = dictionary.decode("utf-8-sig").splitlines()
    assert all(s in lines for s in names.values())
    manifest = json.loads(checked(S / "SOURCES.json", "10fca8027c25e8d1769cfc01c93a95261221f394cf1231011c89d6f1c8b50484"))
    hp = manifest["files"]["pathHashUtility"]
    checked(Path(hp["path"]), hp["sha256"])
    spec = importlib.util.spec_from_file_location("pinned_pure_cityhash", hp["path"])
    hm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hm)
    assert hm.hash_file_name("/Assets/tpp/motion/SI_game/fani/bodies/snap/snapcqc/snapcqc_s_thw_f") == 0x36022E867F75
    codes = {role: 0xFC50000000000000 | hm.hash_file_name(name) for role, name in names.items()}
    # Obtain table field definitions from the pinned, previously round-tripped writer;
    # no writer, resource sampler, subprocess or top-level converter code is executed.
    source = checked(S / "Build-Private-Alias-Package.py", "312d3e097ed36037bb31f3a0e13678b2397e628cba54cb78410af7186e92d48b")
    assigns = {t.id: n.value for n in ast.parse(source).body if isinstance(n, ast.Assign)
               for t in n.targets if isinstance(t, ast.Name)}
    head = struct.Struct(ast.literal_eval(assigns["HEADER"].args[0]))
    row = struct.Struct(ast.literal_eval(assigns["ROW"].args[0]))
    hkeys = ast.literal_eval(assigns["HEADER_KEYS"])
    rkeys = ast.literal_eval(assigns["ROW_KEYS"])
    clock = json.loads(checked(P / "STOCK-COUNTER-CLOCK-AND-PROP-CLOSED.PRIVATE.json",
                              "a0c67d6a72c3f0c81100b4b55272ae2db3d77b9f093c78cccef6effb8fbf4b37"))
    layouts = json.loads(checked(P / "STOCK-COUNTER-GRAPH-REFERENCES.PRIVATE.json",
                                "251e00269f5386094017c86197c21a2dd27dd0c1acb1a3415dba7110810b9c55"))["analysis"]
    # Reuse only the already exercised event-record function, not script entrypoints.
    event_source = W.parent / "010060-dd-technique-check/trace_d060_scene.py"
    eb = checked(event_source)
    fn, = [n for n in ast.parse(eb).body if isinstance(n, ast.FunctionDef) and n.name == "event_packet"]
    ctx = {"struct": struct, "names_for": lambda _: None, "EVENTS": {}}
    exec(compile(ast.Module(body=[fn], type_ignores=[]), str(event_source), "exec"), ctx)
    cats = {3371498678: "Normal", 2079928349: "ag", 3342815349: "cc", 2569337208: "fx", 179473302: "sd", 1455888052: "vo"}
    OUT.mkdir()
    (OUT / "selected").mkdir()
    results = {"status": "BOUNDED_STOCK_GUN_COUNTER_CANDIDATE", "names": names,
               "codes": {k: hex(v) for k, v in codes.items()}, "graphs": [], "clips": []}
    for saved, layout in zip(clock["graphResourcePools"], layouts, strict=True):
        role = saved["role"]
        b = checked(Path(saved["graph"]["path"]), saved["graph"]["sha256"])
        lo, hi = saved["contiguousObservedPathCodeExtent"]
        U = lambda p: struct.unpack_from("<I", b, p)[0]
        I = lambda p: struct.unpack_from("<i", b, p)[0]
        Q = lambda p: struct.unpack_from("<Q", b, p)[0]

        def tag(p):
            if not U(p):
                return None
            at = p + U(p)
            assert 0 <= at <= len(b) - 8
            return {"pointerField": p, "valueAt": at, "rawHash": hex(Q(at))}

        hits = []
        for block in layout["graphHeaders"]:
            for si in range(block["stateCount"]):
                t = block["stateOffset"] + si * 72
                assert b[t + 21:t + 24] == b"\xa7" * 3
                if not I(t + 12):
                    continue
                start = t + 12 + I(t + 12)
                for bi in range(U(t + 8)):
                    v = start + 44 * bi
                    assert 0 <= v <= len(b) - 44 and b[v + 41:v + 44] == b"\xa7" * 3
                    if b[v] not in (0, 9):
                        continue
                    a = v + 4
                    y = a + I(a)
                    assert 0 <= y <= len(b) - 4
                    z = y + I(y)
                    assert lo <= z <= hi - 8 and (z - lo) % 8 == 0
                    if Q(z) != codes[role]:
                        continue
                    hits.append({"layer": block["index"], "state": si, "stateAt": t,
                                 "stateTag": tag(t + 24), "secondaryTag": tag(t + 68),
                                 "selector": bi, "selectorAt": v, "selectorType": b[v],
                                 "descriptorAt": y, "resourceWordAt": z, "poolOrdinal": (z - lo) // 8,
                                 "selectorRaw44Hex": b[v:v + 44].hex(), "stateRaw72Hex": b[t:t + 72].hex()})
        results["graphs"].append({"role": role, "path": saved["graph"]["path"], "sha256": saved["graph"]["sha256"], "targetSelectors": hits})
    archives = [
        ("player2", G / "private/mtar-punch-combos-20261015/library/mtars/player2_resident/player2_resident.mtar", 1285,
         "18c4a35c524dcc46f19e712f61a261c94283720a0f119340cecc17eef37fc0d0"),
        ("soldier2", Path("E:/MGSV Modding/Private-Trials/sc14/package/original/member.mtar"), 1353,
         "aa2204f1e453fcde568460a676c8cb44129a66177393d2cc8ef9f81834ef77cf")]
    for role, path, count, prior_hash in archives:
        before = path.stat()
        actual_reads = 0
        with path.open("rb") as f:
            def read(at, length):
                nonlocal actual_reads
                assert 0 <= at <= before.st_size - length and 0 <= length <= 65536
                f.seek(at)
                raw = f.read(length)
                assert len(raw) == length
                actual_reads += length
                return raw
            hraw = read(0, head.size)
            header = dict(zip(hkeys, head.unpack(hraw)))
            assert header["fileCount"] == count and header["flags"] & 0x1000
            raw_table = read(head.size, count * row.size)
            rows = [dict(zip(rkeys, row.unpack_from(raw_table, i * row.size))) for i in range(count)]
            hits = [(i, r) for i, r in enumerate(rows) if r["path"] == codes[role]]
            clip = {"role": role, "archive": str(path), "archiveBytes": before.st_size,
                    "priorWholeArchiveSHA256": prior_hash, "wholeArchiveHashedThisRun": False,
                    "currentHeaderAndIndexSHA256": digest(hraw + raw_table), "header": header,
                    "logicalPath": names[role] + ".gani", "pathCode": hex(codes[role]), "present": bool(hits)}
            if hits:
                assert len(hits) == 1
                ordinal, r = hits[0]
                off = r["tracksOffset"]
                body = read(off, 16 * r["tracksSize16"])
                clip.update({"ordinal": ordinal, "row": r, "frames": struct.unpack_from("<I", body)[0]})
                parts = {"gani.body": (off, body)}
                if r["motionPointSize16"]:
                    a, length = off + 16 * r["motionPointOffset16"], 16 * r["motionPointSize16"]
                    parts["exchnk"] = (a, read(a, length))
                if r["eventsOffset"]:
                    a = r["eventsOffset"]
                    end = min([r2["eventsOffset"] for r2 in rows if r2["eventsOffset"] > a] + [before.st_size])
                    side = read(a, end - a)
                    parts["enchnk"] = (a, side)
                    fmt, groups = struct.unpack_from("<II", side)
                    assert fmt == 201207030 and 1 <= groups <= 16
                    offsets = list(struct.unpack_from("<" + "I" * groups, side, 8))
                    assert offsets[0] == 8 + 4 * groups and offsets == sorted(set(offsets))
                    clip["eventGroups"] = []
                    for a, z in zip(offsets, offsets[1:] + [len(side)]):
                        event = ctx["event_packet"](side[a:z], 0)
                        assert event["category"] in cats
                        clip["eventGroups"].append({"category": cats[event["category"]], "offsetWithinSidecar": a, "records": event["units"]})
                clip["parts"] = {}
                for ext, (at, raw) in parts.items():
                    dest = OUT / "selected" / (role + "." + ext)
                    dest.write_bytes(raw)
                    clip["parts"][ext] = {"sourceOffset": at, "bytes": len(raw), "sha256": digest(raw), "privateCopy": str(dest)}
        after = path.stat()
        assert (before.st_size, before.st_mtime_ns) == (after.st_size, after.st_mtime_ns), "Original changed"
        clip["actualArchiveBytesRead"] = actual_reads
        clip["originalStatUnchanged"] = True
        results["clips"].append(clip)
    a, b = results["graphs"]
    results["sharedRawStateTagPairs"] = sorted({(x["stateTag"]["rawHash"], x["secondaryTag"]["rawHash"])
        for x in a["targetSelectors"] if x["stateTag"] and x["secondaryTag"]} &
        {(x["stateTag"]["rawHash"], x["secondaryTag"]["rawHash"])
        for x in b["targetSelectors"] if x["stateTag"] and x["secondaryTag"]})
    results["sourceReads"] = ledger
    results["actualArchiveBytesRead"] = sum(x["actualArchiveBytesRead"] for x in results["clips"])
    results["evidenceLimits"] = {
        "namedMotionAndTypedGraphBindingOnly": True, "normalWeaponTakeActionControllerVerified": False,
        "sharedStartClockVerified": False, "visiblePropOwnershipEventVerified": False,
        "nativeOrVisualAcceptance": False,
        "eventWords": "Raw event hashes and operands are preserved; unknowns are not named as attach/take/hide events.",
        "body": "Selected original body bytes copied and identified; no pose solve or render performed."}
    saved_json(OUT / "GUN-COUNTER-SOURCE-TRACE.PRIVATE.json", results)
    print(json.dumps({"report": str(OUT / "GUN-COUNTER-SOURCE-TRACE.PRIVATE.json"),
                      "sharedTagPairs": results["sharedRawStateTagPairs"],
                      "graphs": [{"role": x["role"], "selectors": x["targetSelectors"]} for x in results["graphs"]],
                      "clips": [{k: x[k] for k in ("role", "present", "pathCode", "frames", "parts") if k in x} for x in results["clips"]],
                      "actualArchiveBytesRead": results["actualArchiveBytesRead"]}, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(type(exc).__name__ + ": " + str(exc), file=sys.stderr)
        raise SystemExit(1)
