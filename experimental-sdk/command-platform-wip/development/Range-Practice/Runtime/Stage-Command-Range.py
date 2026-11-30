"""Stage the passive Command-target observer on the verified scene.22 runtime."""
from pathlib import Path
from types import ModuleType
import argparse
import hashlib
import json
from uuid import uuid4


PARENT_MANIFEST = "dc7c6e99ac035f160d764f444a48f94286d3773247716fc3843a1db93041a6e0"
PARENT_TREE = "5226638259fd906f2cd992944c09fe75310a7e560b3b3affa052613bbd119e0c"
PARENT_RECEIPT = "2133898d5f136d3e2e9636120270c1cfd921177f464e6957b1520e7500d5022e"
PARENT_WRAPPER = "5347384bd948068776729210f307b987c226c0e8b63c5859ba01b2a6d0326a12"
TARGET = "mod/modules/NpcRangePractice.lua"
VERSION = "1.0.0-range.1"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def dump(data):
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def read_pinned(path, expected):
    data = path.read_bytes()
    if sha(data) != expected:
        raise ValueError("Unexpected input bytes: " + str(path))
    return data


def loader(root, wrapper):
    module = ModuleType("private_range_installer")
    path = root / "installer/install.py"
    module.__file__ = str(path)
    exec(compile(wrapper, str(path), "exec"), module.__dict__)
    engine = module.load_engine(root / "installer/transaction_engine.py")
    return module.load_release(engine, root)[1:]


def stage(parent, observer, target):
    parent = parent.resolve(strict=True)
    target = target.resolve()
    if target == parent or parent in target.parents or target.exists():
        raise ValueError("Select a fresh destination outside the parent release")
    previous = read_pinned(parent / "installer/package-manifest.json", PARENT_MANIFEST)
    read_pinned(parent / "scene-runtime.json", PARENT_TREE)
    receipt = json.loads(read_pinned(parent / "SCENE-TRIAL-VERIFIED.json", PARENT_RECEIPT))
    wrapper = read_pinned(parent / "installer/install.py", PARENT_WRAPPER)
    manifest, original = loader(parent, wrapper)
    if manifest != json.loads(previous) or manifest["sourceTreeSha256"] != PARENT_TREE or len(original) != 21:
        raise ValueError("Unexpected scene.22 source tree")
    if TARGET in original or receipt["manifestSha256"] != PARENT_MANIFEST:
        raise ValueError("Unexpected source or existing observer")
    original_names = b'"NpcLife", "NpcSoldiers"'
    if wrapper.count(original_names) != 1:
        raise ValueError("Installer allowlist changed")
    candidate_wrapper = wrapper.replace(original_names, b'"NpcLife", "NpcRangePractice", "NpcSoldiers"')
    new_file = observer.read_bytes()
    row = dict(target=TARGET, source="core/GameDir/" + TARGET, sha256=sha(new_file), size=len(new_file))
    files = sorted([*manifest["files"], row], key=lambda item: item["target"])
    tree = dict(version=VERSION, parentManifest=PARENT_MANIFEST, parentSceneRuntime=PARENT_TREE,
                parentSceneReceipt=PARENT_RECEIPT, files=files, localDependencies=manifest["localDependencies"],
                targetQuest="mtbs_q42010", stockBoardObservation=True, nativeAccepted=False)
    tree_bytes = dump(tree)
    candidate = dict(manifest, version=VERSION, files=files, sourceTreeSha256=sha(tree_bytes))
    target.parent.mkdir(parents=True, exist_ok=True)
    build = target.parent / (target.name + "-staging-" + uuid4().hex)
    build.mkdir()
    for name, body in {**original, TARGET: new_file}.items():
        path = build / "core/GameDir" / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(body)
    (build / "installer").mkdir()
    (build / "installer/transaction_engine.py").write_bytes((parent / "installer/transaction_engine.py").read_bytes())
    (build / "installer/install.py").write_bytes(candidate_wrapper)
    (build / "scene-runtime.json").write_bytes(tree_bytes)
    (build / "installer/package-manifest.json").write_bytes(dump(candidate))
    (build / "VERSION").write_text(VERSION + "\n", encoding="ascii")
    (build / "LICENSE").write_bytes((parent / "LICENSE").read_bytes())
    (build / "README.md").write_text(
        "# Immersive Mother Base private range observation\n\n"
        "Includes the scene.22 training runtime. On ordinary Command, enter stock Side Op 151. "
        "At the start of practice the observer records two named boards in the Infinite Heaven log. "
        "Look for IMB_RANGE. A break record retains the raw event and a state record retains the engine response. "
        "Match these records to normal-speed footage for visible folding and rising. "
        "NPC firing and shooter attribution still need in-game evidence.\n", encoding="utf-8")
    reopened, actual = loader(build, candidate_wrapper)
    if reopened != candidate or set(actual) != set(original) | {TARGET} or actual[TARGET] != new_file:
        raise ValueError("Candidate readback failed")
    if any(actual[k] != data for k, data in original.items()) or reopened["localDependencies"] != manifest["localDependencies"]:
        raise ValueError("Inherited runtime or local dependencies changed")
    source_controller = original["mod/nlab/NativeCqcTraining.lua"]
    result = dict(version=VERSION, status="verified_staged_private", installed=False, nativeAccepted=False,
                  parentVersion=manifest["version"], parentManifest=PARENT_MANIFEST, parentReceipt=PARENT_RECEIPT,
                  manifestSha256=sha((build / "installer/package-manifest.json").read_bytes()),
                  sourceTreeSha256=sha(tree_bytes), observerSha256=sha(new_file),
                  originalScriptsIdentical=len(original), verifiedScriptCount=len(actual),
                  cqcControllerSha256=sha(source_controller), inheritedLocalDependencies=reopened["localDependencies"],
                  installerWrapperSha256=sha(candidate_wrapper), archiveReadThisStep=False)
    (build / "RANGE-TRIAL-VERIFIED.json").write_bytes(dump(result))
    build.rename(target)
    return result


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("parent", type=Path)
    args.add_argument("observer", type=Path)
    args.add_argument("destination", type=Path)
    options = args.parse_args()
    print(json.dumps(stage(options.parent, options.observer, options.destination)))
