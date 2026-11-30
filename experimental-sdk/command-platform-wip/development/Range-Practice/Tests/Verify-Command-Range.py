"""Replay actual IH module discovery and message forwarding against the staged observer in Lua 5.1."""
from pathlib import Path
import argparse
import hashlib
import json

from lupa.lua51 import LuaRuntime


REF = "b0bfab4c0cebc7b8945c4efa4481020bedaec696"
SOURCES = (
    ("discoverCode", "InfMain.discovery.lua", "tpp/gamedir-ih/GameDir/mod/Assets/tpp/script/ih/InfMain.lua",
     ((1432, 1524),), "892af6a5463c5a133a4e7b171919b1fd979d70f0399b379ac792dc3ff39736a6"),
    ("forwardCode", "TppMain.forward.lua", "tpp/data1_dat-lua-ih/Assets/tpp/script/lib/TppMain.lua",
     ((1090, 1118), (1128, 1190)), "5a44ace3452beceae66e0e7c3563996899c26e6005f4618ecbad446d26855fa9"),
    ("dispatchCode", "Tpp.dispatch.lua", "tpp/data1_dat-lua-ih/Assets/tpp/script/lib/Tpp.lua",
     ((291, 322),), "8eaf9cf9e118cdf1ee17fde0a6fae0b5071b65d1c4410d713000e5c05564a4ac"),
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def source_fragment(root, fragment, path, spans, expected):
    source = root / path
    if source.is_file():
        lines = source.read_text(encoding="utf-8-sig").splitlines()
        text = "\n".join("\n".join(lines[first-1:last]) for first, last in spans) + "\n"
        raw = text.encode("utf-8")
    else:
        raw = (root / fragment).read_bytes()
    if sha(raw) != expected:
        raise ValueError("Changed upstream function: " + path)
    return raw.decode("utf-8")


def save(path, data):
    if path.exists():
        if path.read_bytes() != data:
            raise FileExistsError(path)
    else:
        with path.open("xb") as out:
            out.write(data)


def verify(release, source, fixture, output):
    install = json.loads((release / "RANGE-TRIAL-VERIFIED.json").read_bytes())
    manifest_data = (release / "installer/package-manifest.json").read_bytes()
    if install["manifestSha256"] != sha(manifest_data):
        raise ValueError("Staged package manifest changed")
    manifest = json.loads(manifest_data)
    for entry in manifest["files"]:
        body = (release / entry["source"]).read_bytes()
        if len(body) != entry["size"] or sha(body) != entry["sha256"]:
            raise ValueError("Staged module changed: " + entry["source"])
    root = release / "core/GameDir/mod"
    names = sorted(f.stem for f in (root / "modules").glob("*.lua"))
    if len(names) != 6 or names.count("NpcRangePractice") != 1:
        raise ValueError("Module discovery would see a different package")
    lua = LuaRuntime(unpack_returned_tuples=True)
    env = lua.globals()
    for key, fragment, path, spans, digest in SOURCES:
        env[key] = source_fragment(source, fragment, path, spans, digest)
    env.moduleNames = lua.table_from(names)
    env.moduleRoot = root.resolve().as_posix() + "/"
    env.observerSource = (root / "modules/NpcRangePractice.lua").read_text(encoding="utf-8-sig")
    env.soldierSource = (root / "modules/NpcSoldiers.lua").read_text(encoding="utf-8-sig")
    result = lua.execute(fixture.read_text(encoding="utf-8-sig"))
    records = [result["logs"][index] for index in range(1, len(result["logs"])+1)]
    first_session = [r for r in records if "window=1 " in r]
    breaks = [r for r in first_session if "event=break " in r]
    if len(breaks) != 6 or "board=n0001" not in breaks[1] or "board=n0000" not in breaks[2]:
        raise ValueError("Independent-board sequence changed")
    output.mkdir(parents=True, exist_ok=True)
    log_data = ("\n".join(records) + "\n").encode("utf-8")
    save(output / "command-range-fixture.log", log_data)
    proof = dict(version=manifest["version"], status="verified_lua51_with_modeled_events",
                 installed=False, nativeGameplayProof=False, nativeRangeFiring=False, shooterAttribution=False,
                 physicalFoldAndRiseObserved=False, runtimeManifest=sha(manifest_data), upstreamRevision=REF,
                 upstreamFunctions=[dict(path=p, lines=r, sha256=h) for _, _, p, r, h in SOURCES],
                 gameplayModuleSha256=install["observerSha256"], fixtureSha256=sha(fixture.read_bytes()),
                 verifiedWindows=result["verifiedWindows"], stockQuestCallbacks=result["stockMessages"],
                 baseCallbacks=result["baseCallbacks"], modeledStateReads=result["nativeReads"],
                 checkedNamedActorLookups=result["namedActorLookups"], firstWindowRawEvents=len(breaks),
                 rawLogSha256=sha(log_data), firstThreeBoards=["n0000", "n0001", "n0000"],
                 controls=["wrong class, message, dataset and locator", "signed identifiers and raw nil versus NULL_ID",
                           "independent control board", "actor locator reused", "unknown physical state and recovery",
                           "mission allocation, online exclusion, time and event bounds"])
    data = (json.dumps(proof, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    save(output / "COMMAND-RANGE-FORWARDING.PRIVATE.json", data)
    print(json.dumps({k:proof[k] for k in ("status","verifiedWindows","stockQuestCallbacks","firstWindowRawEvents","rawLogSha256")}))
    print("Receipt SHA-256", sha(data))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("release", "source", "fixture", "output"):
        parser.add_argument(key, type=Path)
    opts = parser.parse_args()
    verify(opts.release, opts.source, opts.fixture, opts.output)
