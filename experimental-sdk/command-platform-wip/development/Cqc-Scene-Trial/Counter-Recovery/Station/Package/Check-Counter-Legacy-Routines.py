"""Exercise scene.8's walked punch and kick tests against the selected Command counter candidate."""
from pathlib import Path
import argparse
import hashlib
import json
import copy
import re
import runpy


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def compare_walked_kick(candidate, fixtures, actual, previous):
    # Only these three errors carry Lua line numbers. Verify the original assertion at both source locations.
    qualified = copy.deepcopy(actual)
    locations = {}
    pattern = re.compile(r"NativeCqcTraining[.]lua:(\d+): ")
    old_file = fixtures / "scene.8/core/GameDir/mod/nlab/NativeCqcTraining.lua"
    new_file = candidate / "core/GameDir/mod/nlab/NativeCqcTraining.lua"
    old_lines = old_file.read_text(encoding="utf-8-sig").splitlines()
    new_lines = new_file.read_text(encoding="utf-8-sig").splitlines()
    for case in ("urgent_need", "departure", "foreign_owner"):
        saved = previous["scenarios"][case]["reason"]
        fresh = actual["scenarios"][case]["reason"]
        left, right = list(pattern.finditer(saved)), list(pattern.finditer(fresh))
        if len(left) != 1 or len(right) != 1 or pattern.sub("", saved) != pattern.sub("", fresh):
            raise ValueError("The accepted failure reason changed for " + case)
        old_n, new_n = int(left[0][1]), int(right[0][1])
        if old_lines[old_n - 1].strip() != new_lines[new_n - 1].strip():
            raise ValueError("The assertion that stopped " + case + " changed")
        locations[case] = {"scene8Line": old_n, "candidateLine": new_n, "rawCandidateReason": fresh}
        qualified["scenarios"][case]["reason"] = saved
    if qualified != previous:
        raise ValueError("Walked kick differs beyond the three verified source line numbers")
    return locations


def main(candidate, fixtures, routes, kick_phases, facing, punch_harness, opening, reply, returns, libraries, directory):
    directory.mkdir(exist_ok=False)
    kick = directory / "WALKED-KICK.json"
    punch = directory / "WALKED-PUNCH.json"
    old_kick = fixtures / "WALKED-TRAINING-FIXTURE.PRIVATE.json"
    old_punch = fixtures / "WALKED-PUNCH-FIXTURE.PRIVATE.json"
    old_checks = read(fixtures / "TRAINING-CONTROLLER-CLOSED.PRIVATE.json")
    if (digest(old_kick), digest(old_punch), digest(routes)) != (
        old_checks["kickFixtureSha256"], old_checks["punchFixtureSha256"], old_checks["routeMapSha256"]
    ):
        raise ValueError("Walked scene.8 reference or route export has changed")
    runpy.run_path(str(fixtures / "Test-Walked-Training-Routes.py"))["main"](
        candidate, routes, kick_phases, facing, libraries, kick
    )
    runpy.run_path(str(fixtures / "Test-Walked-Punch-Routes.py"))["main"](
        candidate, routes, punch_harness, facing, opening, reply, returns, libraries, punch
    )
    locations = compare_walked_kick(candidate, fixtures, read(kick), read(old_kick))
    if read(punch) != read(old_punch):
        raise ValueError("Walked punch or kick result differs from the accepted scene.8 result")
    root = candidate / "core/GameDir"
    changed = ["mod/modules/NpcLife.lua", "mod/nlab/NativeCqcTraining.lua"]
    result = {
        "status": "WALKED_PUNCH_KICK_PRESERVED",
        "candidate": candidate.as_posix(),
        "candidateHashes": {name: digest(root / name) for name in changed},
        "kickCases": sorted(read(kick)["scenarios"]),
        "punchCases": sorted(read(punch)["cases"]),
        "kickResultSha256": digest(kick),
        "punchResultSha256": digest(punch),
        "scene8Reference": digest(fixtures / "TRAINING-CONTROLLER-CLOSED.PRIVATE.json"),
        "verifiedErrorSourceLocations": locations,
        "nativeGameplay": False,
    }
    with (directory / "VERIFIED.json").open("x", encoding="utf8") as output:
        json.dump(result, output, indent=2)
    print(len(result["kickCases"]), "kick cases and", len(result["punchCases"]), "punch cases match scene.8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("candidate", "fixtures", "routes", "kick_phases", "facing", "punch_harness",
                 "opening", "reply", "returns", "libraries", "directory"):
        parser.add_argument(name, type=Path)
    main(**vars(parser.parse_args()))
