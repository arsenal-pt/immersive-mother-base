"""Bounded exact-string lookup. The only optional network reads are two pinned texts."""
import argparse
import base64
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import urllib.request

REV = "0d50b08a0e348e270abfff1c97cebf4454ac2b83"
REPO = "TinManTex/mgsv-lookup-strings"
FILES = {
    "IHStringsExe.txt": "202e41a4e984ec0783450a5d1a6ae9f50bee1ea6",
    "tpp-cityhash-logs_unique.txt": "3da67d331ef84f6a07105c1b5d7dd8ad7b30c6c5",
}
TARGETS = {0xfa472bd9d36b: "primary raw state value", 0x10d678eb6e42: "UnknownStringP (upstream template label)"}
HELPER = Path("E:/MGSV Modding/Tools/fox_engine_mtar_tools_blender/py_utilities/util_hashing_cityhash.py")
HELPER_SHA = "35374e649bfdc65da7728dd9de61a8328dacc1a18560425b4b5aef2f1b7ed2b2"
DLL = Path("C:/mgs_decompile/games/mgsv/analysis/motherbase-interiors/tools/gzs/CityHash.dll")
DLL_SHA = "def6c4506d461b65e4059b2936b2cbd5f852ba5d1d8a1a527f1c0e6dc7008c8f"
MASK = (1 << 48) - 1

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def records(raw):
    rows = raw.split(b"\n")
    if rows[-1] == b"":
        rows.pop()
    return [row[:-1] if row.endswith(b"\r") and (i < len(rows) - 1 or raw.endswith(b"\n")) else row for i, row in enumerate(rows)]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch-pinned", action="store_true", help="Fetch only missing exact pinned dictionary texts")
    parser.add_argument("--output", default="STATE-TAG-NAME-LOOKUP.PRIVATE.json")
    args = parser.parse_args()
    case = Path(__file__).resolve().parent
    out = case / args.output
    if out.exists():
        raise RuntimeError("Refusing to overwrite an existing receipt")
    if sha(HELPER.read_bytes()) != HELPER_SHA or sha(DLL.read_bytes()) != DLL_SHA:
        raise RuntimeError("Retained implementation identity changed")
    spec = importlib.util.spec_from_file_location("pinned_cityhash", HELPER)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)

    def strcode(raw):
        first = (raw[0] if raw[0] < 128 else raw[0] - 256) if raw else 0
        return helper.city_hash_64_with_seeds(raw + b"\0", helper._K2, ((first << 16) + len(raw)) & ((1 << 64) - 1)) & MASK

    expected = {"Default": "797fce5df5f8", "TppBear": "35f7b2706575", "TppBuddyDog2": "0d6974413c33", "DataSetFile2": "7286073100f1"}
    controls = []
    for text, wanted in expected.items():
        actual = format(strcode(text.encode("utf-8")), "012x")
        controls.append(dict(text=text, actual=actual, expected=wanted, passed=actual == wanted))
    if not all(item["passed"] for item in controls):
        raise RuntimeError("Primary positive control failed")
    conflict = dict(text="TppSahelan2", supplied="18037b588147", pythonActual=format(strcode(b"TppSahelan2"), "012x"), retainedDllActual="aa1b15b6a1eb", status="SOURCE_VECTOR_CONFLICT_PRESERVED")
    corpus = case / "private-corpus"
    corpus.mkdir(exist_ok=True)
    summaries = []
    all_matches = []
    for name, wanted_blob in FILES.items():
        path = corpus / name
        url = "https://raw.githubusercontent.com/" + REPO + "/" + REV + "/Strings/" + name
        if not path.exists():
            if not args.fetch_pinned:
                raise RuntimeError("Missing pinned private input: " + name)
            request = urllib.request.Request(url, headers={"User-Agent": "MGSV-private-source-lookup/1.0"})
            with urllib.request.urlopen(request, timeout=45) as response:
                if response.geturl() != url:
                    raise RuntimeError("Unexpected source redirect")
                raw = response.read(8 * 1024 * 1024 + 1)
            if len(raw) > 8 * 1024 * 1024:
                raise RuntimeError("Exact source exceeds bounded read")
            if hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest() != wanted_blob:
                raise RuntimeError("Raw Git blob identity mismatch: " + name)
            with path.open("xb") as f:
                f.write(raw)
        raw = path.read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()
        if blob != wanted_blob:
            raise RuntimeError("Retained corpus Git identity mismatch: " + name)
        rows = records(raw)
        digest = hashlib.sha256()
        matches = []
        for line, candidate in enumerate(rows, 1):
            candidate.decode("utf-8", errors="strict")
            if b"\0" in candidate:
                raise RuntimeError("Embedded NUL in dictionary record")
            value = strcode(candidate)
            digest.update(value.to_bytes(6, "little"))
            if value in TARGETS:
                matches.append(dict(line=line, hash=format(value, "012x"), bytesBase64=base64.b64encode(candidate).decode("ascii")))
                all_matches.append(dict(source=name, line=line, hash=format(value, "012x"), text=candidate.decode("utf-8")))
        checked = subprocess.run([str(case / "Check-Hash-Corpus.exe"), str(DLL), str(path)], cwd=case, capture_output=True, timeout=90, check=True)
        independent = json.loads(checked.stdout.decode("utf-8"))
        if independent["records"] != len(rows) or independent["hashStreamSHA256"] != digest.hexdigest() or independent["matches"] != matches:
            raise RuntimeError("Independent DLL corpus result disagrees: " + name)
        summaries.append(dict(name=name, url=url, revision=REV, gitBlobSHA1=blob, bytes=len(raw), sha256=sha(raw), lineRecords=len(rows), nonEmptyRecords=sum(bool(r) for r in rows), uniqueRecords=len(set(rows)), nonAsciiRecords=sum(any(c >= 128 for c in r) for r in rows), hashedLengthOver64Records=sum(len(r) + 1 > 64 for r in rows), rawCRLF=raw.count(b"\r\n"), hashStreamSHA256=digest.hexdigest(), independentDll=independent, matches=matches))
    result = dict(status="BOUNDED_DICTIONARY_CHECK_COMPLETE", targets={format(k, "012x"): v for k, v in TARGETS.items()}, algorithm="MGSV StrCode64: bytes plus NUL; signed-first-byte/byte-length seed; low 48 bits; exact line records, only CRLF terminators removed", positiveControls=controls, sourceVectorConflict=conflict, helper=dict(path=str(HELPER), sha256=HELPER_SHA), independentDll=dict(path=str(DLL), sha256=DLL_SHA), corpora=summaries, matches=all_matches, limitations=["A hash match names a raw value, not a transition, temporal predecessor, partner synchronization or prop event.", "UnknownStringP remains the upstream second-field label; semantic role unproved.", "No game/native binary oracle was run; source documentation and independently executed retained implementations were used.", "Search scope is exactly the two pinned lists; no generated candidate aliases."])
    if sha(HELPER.read_bytes()) != HELPER_SHA or sha(DLL.read_bytes()) != DLL_SHA:
        raise RuntimeError("Source implementation changed during check")
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(dict(path=str(out), sha256=sha(out.read_bytes()), matches=all_matches, counts=[(x["name"], x["lineRecords"]) for x in summaries])))

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except Exception as error:
        print(type(error).__name__ + ": " + str(error), file=sys.stderr)
        sys.exit(1)
