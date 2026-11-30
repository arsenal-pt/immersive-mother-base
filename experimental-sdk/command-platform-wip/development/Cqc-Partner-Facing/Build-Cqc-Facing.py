"""Build the private Command 1 facing candidate from the verified local shower.1 package."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import uuid

VERSION = "1.0.0-facing.1"
PARENT_MANIFEST = "1e2b9d39466a91e52ae41881712b5965e1c77a899dfb2c441e3235c753b7e4b7"
INSTALLER_SHA = "5347384bd948068776729210f307b987c226c0e8b63c5859ba01b2a6d0326a12"
TARGETS = {"mod/nlab/CqcTrainingPlan.lua", "mod/nlab/NativeCqcTraining.lua"}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def as_json(value):
    return (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode("utf-8")

def build(parent, output, lua_libs):
    parent, output = parent.resolve(), output.resolve()
    if output.exists() or parent == output or parent in output.parents:
        raise ValueError("Choose a new output directory outside the parent package.")
    manifest_bytes = (parent / "installer/package-manifest.json").read_bytes()
    if sha(manifest_bytes) != PARENT_MANIFEST:
        raise ValueError("The source package must match the verified shower.1 parent.")
    installer = parent / "installer/install.py"
    if sha(installer.read_bytes()) != INSTALLER_SHA:
        raise ValueError("Installer checksum differs.")
    loader = runpy.run_path(str(installer))
    engine = loader["load_engine"](parent / "installer/transaction_engine.py")
    _, manifest, old_payload = loader["load_release"](engine, parent)
    here = Path(__file__).resolve().parent
    patch = here / "Cqc-Partner-Facing.patch"
    run_test = runpy.run_path(str(here / "Test-Cqc-Facing.py"))["run"]
    output.parent.mkdir(exist_ok=True, parents=True)
    # Inherit the private workspace ACL when publishing the staged folder on Windows.
    stage = output.with_name("." + output.name + "-stage-" + uuid.uuid4().hex)
    stage.mkdir()
    for row in manifest["files"]:
        source = stage / row["source"]
        source.parent.mkdir(exist_ok=True, parents=True)
        source.write_bytes(old_payload[row["target"]])
    for rel in ("installer/install.py", "installer/transaction_engine.py", "LICENSE"):
        dest = stage / rel
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(parent / rel, dest)
    subprocess.run(["git", "apply", "--no-index", "--whitespace=error", str(patch)],
                   cwd=stage, check=True)
    changed = set()
    for row in manifest["files"]:
        data = (stage / row["source"]).read_bytes()
        if data != old_payload[row["target"]]:
            changed.add(row["target"])
            row.update(size=len(data), sha256=sha(data))
    if changed != TARGETS:
        raise ValueError(f"Unexpected changed targets {changed}")
    checks = run_test(stage, None, lua_libs)
    (stage / "FACING-REGRESSION.json").write_bytes(as_json(checks))
    record = {"version":VERSION, "parentManifestSha256":PARENT_MANIFEST,
              "patchSha256":sha(patch.read_bytes()), "files":manifest["files"],
              "localDependencies":manifest["localDependencies"], "nativeAcceptance":False}
    (stage / "facing-runtime.json").write_bytes(as_json(record))
    manifest.update(version=VERSION, sourceTreeSha256=sha(as_json(record)))
    manifest_data = as_json(manifest)
    (stage / "installer/package-manifest.json").write_bytes(manifest_data)
    (stage / "VERSION").write_bytes((VERSION+"\n").encode("ascii"))
    (stage / "README.md").write_text("# Command 1 partner-facing trial\n\nPrivate gameplay candidate for the existing Mother Base trial installer. Each DD soldier faces their partner's stance mark before the throw and after recovery. In-game facing and posture need visual verification.\n",encoding="utf-8")
    _, checked, payload = loader["load_release"](engine,stage)
    assert checked==manifest and len(payload)==len(old_payload)==21
    report = {"status":"CQC_FACING_RUNTIME_VERIFIED_OFFLINE","version":VERSION,
              "gameArchiveSha256":manifest["localDependencies"]["master/0/00.dat"]["sha256"],
              "packageManifestSha256":sha(manifest_data), "sourceTreeSha256":manifest["sourceTreeSha256"],
              "changedLuaTargets":sorted(changed),"unchangedLuaTargets":19,"installerLoaded":True,
              "offlineRegressionSha256":sha(as_json(checks)), "nativeAcceptance":False}
    (stage / "FACING-RUNTIME-PROOF.json").write_bytes(as_json(report))
    stage.rename(output)
    return report

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parent",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--lua-libs",type=Path,required=True)
    args=parser.parse_args()
    print(json.dumps(build(args.parent, args.output, args.lua_libs),indent=2))
