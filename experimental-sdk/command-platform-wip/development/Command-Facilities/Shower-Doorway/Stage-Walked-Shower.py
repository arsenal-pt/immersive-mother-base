"""Stage the doorway correction on a copy of the private scene.25 package."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile


VERSION = "1.0.0-scene.25.doorway.1"
TARGET = "mod/modules/NpcLife.lua"
PARENT_MANIFEST = "5e0b74b34886dbc815d6eb648a7910c775cdba691e32f36cb2d7ce063dbc4056"
PARENT_TREE = "5716fabb29868d310ee3e8eefb0ca783a26f3e7a5a6186d79cddf227fedbc013"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path, expected):
    data = path.read_bytes()
    if sha(data) != expected:
        raise ValueError(f"Source differs: {path}")
    return data


def put(path, data):
    raw = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    path.write_bytes(raw)
    return sha(raw)


def build(parent, patch, tests, output):
    parent, output = parent.resolve(strict=True), output.resolve()
    if output.is_relative_to(parent) or parent.is_relative_to(output):
        raise ValueError("Choose a separate directory for the new package")
    manifest = json.loads(read(parent / "installer/package-manifest.json", PARENT_MANIFEST))
    tree = json.loads(read(parent / "scene-runtime.json", PARENT_TREE))
    if output.exists():
        raise FileExistsError(output)
    if manifest["sourceTreeSha256"] != PARENT_TREE or manifest["files"] != tree["files"]:
        raise ValueError("Parent manifests disagree")
    report = json.loads(tests.read_bytes())
    if report["parentManifestSha256"] != PARENT_TREE or report["after"]["failed"] or not report["before"]["failed"]:
        raise ValueError("Expected a passing comparison against the original scene.25")
    if not report["after"]["dispatches"] or len(report["before"]["cases"]) != len(report["after"]["cases"]):
        raise ValueError("Incomplete doorway comparison")
    if any(s["commandStart"] is not None or s["forcedYaw"] is not None or s["firstFrame"] != 0
           for s in report["after"]["dispatches"]):
        raise ValueError("The tested motion has an explicit transform or starts partway through")
    parent_proof = json.loads((parent / "SCENE-TRIAL-VERIFIED.json").read_bytes())
    if parent_proof["treeSha256"] != PARENT_TREE or parent_proof["manifestSha256"] != PARENT_MANIFEST:
        raise ValueError("Parent package proof disagrees")
    regression = json.loads(read(parent / "SCENE-REGRESSION.json", tree["controllerProofSha256"]))
    parent_payload = {row["target"]: read(parent / row["source"], row["sha256"]) for row in manifest["files"]}
    if len(parent_payload) != 21 or sha(parent_payload[TARGET]) != report["originalAdapterSha256"]:
        raise ValueError("Unexpected parent payload")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="walked-doorway-", dir=output.parent) as tmp:
        stage = Path(tmp) / "package"
        shutil.copytree(parent, stage)
        stat = subprocess.check_output(["git", "apply", "--numstat", "-z", str(patch.resolve())], cwd=stage)
        files = [record.split(b"\t", 2)[-1] for record in stat.split(b"\0") if record]
        if files != [b"core/GameDir/mod/modules/NpcLife.lua"]:
            raise ValueError("The patch must change only the doorway adapter")
        subprocess.run(["git", "-c", "core.autocrlf=false", "apply", "--no-index", "--whitespace=error",
                        str(patch.resolve())], cwd=stage, check=True)
        changed = []
        for row in manifest["files"]:
            data = (stage / row["source"]).read_bytes()
            if data != parent_payload[row["target"]]:
                changed.append(row["target"])
            if row["target"] == TARGET:
                if sha(data) != report["sourceSha256"]["modules/NpcLife.lua"]:
                    raise ValueError("Staged adapter differs from the tested one")
                row.update(sha256=sha(data), size=len(data))
        if changed != [TARGET]:
            raise ValueError(f"Unexpected payload changes: {changed}")
        qa = "WALKED-SHOWER-ADAPTER.PRIVATE.json"
        shutil.copyfile(tests, stage / qa)
        shared = dict(version=VERSION, parentVersion=tree["version"], parentControllerReceipt=tree["controllerProofSha256"],
                      parentSceneProof=sha((parent / "SCENE-TRIAL-VERIFIED.json").read_bytes()),
                      walkedShower=sha(tests.read_bytes()), nativeAccepted=False)
        regression.update(shared)
        regression["luaSHA256"][TARGET] = report["sourceSha256"]["modules/NpcLife.lua"]
        proof_hash = put(stage / "SCENE-REGRESSION.json", regression)
        tree.update(shared, parentManifest=PARENT_MANIFEST, files=manifest["files"], controllerProofSha256=proof_hash,
                    stagingScriptSha256=sha(Path(__file__).read_bytes()),
                    parentEvidenceScope="The parent supplies the four-soldier counter. The doorway adapter was exercised offline.")
        tree_hash = put(stage / "scene-runtime.json", tree)
        manifest.update(version=VERSION, sourceTreeSha256=tree_hash)
        manifest_hash = put(stage / "installer/package-manifest.json", manifest)
        (stage / "VERSION").write_bytes((VERSION+"\n").encode())
        (stage / "README.md").write_text(
            "# Command 1 private doorway trial\n\nThe shower visitor starts the forward motion where the soldier stopped. "
            "The counter and patrol paths come from scene.25. Normal-speed gameplay is pending.\n", encoding="utf-8")
        installer = runpy.run_path(str(stage / "installer/install.py"))
        engine = installer["load_engine"](stage / "installer/transaction_engine.py")
        _, checked_manifest, checked = installer["load_release"](engine, stage)
        if checked_manifest != manifest or set(checked) != set(parent_payload) or checked[TARGET] != (stage / "core/GameDir" / TARGET).read_bytes():
            raise ValueError("The installer's payload readback differs")
        if any(checked[k] != data for k, data in parent_payload.items() if k != TARGET):
            raise ValueError("Another installed script would change")
        child = dict(parent_proof, **shared)
        child.update(status="PRIVATE_WALKED_SHOWER_STAGED", treeSha256=tree_hash, manifestSha256=manifest_hash,
                     controllerReceipt=proof_hash, parentManifest=PARENT_MANIFEST, changedLua=1, unchangedLua=20,
                     installerFilesRead=len(checked), installed=False)
        put(stage / "SCENE-TRIAL-VERIFIED.json", child)
        stage.rename(output)
    return child


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("parent", "patch", "tests", "output"):
        parser.add_argument(name, type=Path)
    result = build(**vars(parser.parse_args()))
    print(result["version"], result["installerFilesRead"], result["manifestSha256"])
