"""Assemble the private Command CQC rehearsal from the verified motion pack, routes and Lua sources."""
from pathlib import Path
import hashlib
import json
import runpy
import shutil
import sys
import uuid


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save(path, value):
    with path.open("xb") as stream:
        stream.write((json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode())


def stage(parent, candidate, archive_receipt, tests, dest):
    if dest.exists():
        raise FileExistsError(dest)
    expected_changes = {"mod/modules/NpcLife.lua", "mod/nlab/NativeCqcTraining.lua", "mod/nlab/CqcDrillSession.lua"}
    assert sha(parent / "installer/package-manifest.json") == "a5064470679cb1677c73c740a3f162fc2c9d7907e578e0eba02ca7c48fd5b984"
    installer = parent / "installer/install.py"
    assert sha(installer) == "5347384bd948068776729210f307b987c226c0e8b63c5859ba01b2a6d0326a12"
    tools = runpy.run_path(str(installer))
    engine = tools["load_engine"](parent / "installer/transaction_engine.py")
    _, manifest, old = tools["load_release"](engine, parent)
    assert manifest["version"] == "1.0.0-scene.7" and len(old) == 21
    archive = json.loads(archive_receipt.read_bytes())
    assert archive["status"] == "PRIVATE_MOTION_AND_ROUTE_ARCHIVE_VERIFIED"
    assert archive["manifestFlagsPreserved"] and archive["allOtherMemberBytesExact"]
    assert (archive["membersReopened"], archive["priorMembersPreserved"]) == (1989, 1987)
    assert archive["inputSha256"] == manifest["localDependencies"]["master/0/00.dat"]["sha256"]
    dat = Path(archive["candidate"])
    assert dat.stat().st_size == archive["bytes"] and sha(dat) == archive["candidateSHA256"]
    proof = json.loads(tests.read_bytes())
    assert proof["status"] == "TRAINING_REHEARSALS_VERIFIED_OFFLINE"
    assert proof["routeMapSha256"] == archive["routeMapSha256"]
    stage_dir = dest.with_name("training-stage-" + uuid.uuid4().hex)
    stage_dir.mkdir(); changed = set()
    expected = {}
    for row in manifest["files"]:
        target = row["target"]
        source = candidate / row["source"]
        assert sha(source) == proof["luaSHA256"][target]
        raw = source.read_bytes()
        if raw != old[target]:
            changed.add(target)
        expected[target] = raw
        row.update(size=len(raw), sha256=proof["luaSHA256"][target])
        output = stage_dir / row["source"]
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(raw)
    assert set(expected) == set(proof["luaSHA256"]) and changed == expected_changes
    (stage_dir / "installer").mkdir(exist_ok=True)
    for name in ("installer/install.py", "installer/transaction_engine.py", "LICENSE"):
        shutil.copyfile(parent / name, stage_dir / name)
    version = "1.0.0-scene.8"
    manifest["localDependencies"]["master/0/00.dat"].update(bytes=archive["bytes"], sha256=archive["candidateSHA256"])
    save(stage_dir / "scene-runtime.json", dict(version=version, parentSha256=sha(parent / "installer/package-manifest.json"),
         archiveProofSha256=sha(archive_receipt), routeMapSha256=proof["routeMapSha256"], rehearsalProofSha256=sha(tests),
         files=manifest["files"], localDependencies=manifest["localDependencies"], nativeAcceptance=False))
    manifest.update(version=version, sourceTreeSha256=sha(stage_dir / "scene-runtime.json"))
    save(stage_dir / "installer/package-manifest.json", manifest)
    shutil.copyfile(tests, stage_dir / "SCENE-REGRESSION.json")
    (stage_dir / "VERSION").write_text(version+"\n", encoding="utf-8")
    (stage_dir / "README.md").write_text("# Command 1 training rehearsal\n\n"
        "Use `cqc_punch_counter` for the punch and counterstrike or `cqc_kick_cycle` for the kick, fall and recovery. "
        "Each command runs four alternating rounds at two stations. Soldiers approach the points assigned to their drill on foot. "
        "Each pair exchanges roles where they stand. Use `cqc_stop` to return them to duty.\n\n"
        "This is a private rehearsal package. It requires the private archive identified in its manifest. "
        "Command and file verification was performed offline. In-game acceptance is pending.\n", encoding="utf8")
    _, read_manifest, payload = tools["load_release"](engine, stage_dir)
    assert read_manifest == manifest and payload == expected
    receipt = dict(status="PRIVATE_TRAINING_REHEARSALS_STAGED", version=version,
        commands=["cqc_punch_counter","cqc_kick_cycle"], archiveSHA256=archive["candidateSHA256"],
        archiveBytes=archive["bytes"], manifestSHA256=sha(stage_dir / "installer/package-manifest.json"),
        changeList=sorted(changed), unchangedLua=18, testsSHA256=sha(tests), routeMapSha256=proof["routeMapSha256"],
        nativeAcceptance=False, installed=False)
    save(stage_dir / "SCENE-TRIAL-VERIFIED.json", receipt)
    stage_dir.rename(dest)
    print(json.dumps(receipt))


if __name__ == "__main__":
    stage(*(Path(a).resolve() for a in sys.argv[1:]))
