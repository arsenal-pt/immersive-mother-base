"""Reopen the installer's Lua payload and review the two independent counter sessions."""
from pathlib import Path
import argparse
import copy
import hashlib
import json
import runpy
import sys


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def require(test, message):
    if not test:
        raise ValueError(message)


def write(path, record):
    with path.open("x", encoding="utf8") as f:
        json.dump(record, f, indent=2)


def verify(parent, candidate, suite, facing, libraries, legacy_proof, profile_proof, soldier_proof, route_proof, out):
    sys.path.insert(0, str(libraries))
    from lupa.lua51 import LuaRuntime
    if out.exists():
        raise FileExistsError(out)
    profile = read(profile_proof)
    soldier = read(soldier_proof)
    routes = read(route_proof)
    require(profile["archiveReceipt"] == digest(soldier_proof) and profile["routePackageReceipt"] == digest(route_proof)
            and profile["exactPhysicalSinglePrecisionTransforms"], "Matching physical package and profile")
    manifest_file = parent / "installer/package-manifest.json"
    require(digest(manifest_file) == "6e534e860f6e9466ad769919c6de5d5a5b76ac152134380642a1be14dc7fa294",
            "Reviewed scene.8 installer manifest")
    manifest = read(manifest_file)
    runtime = LuaRuntime(unpack_returned_tuples=True)
    check = runtime.eval("function(text, name) local f, err=loadstring(text, name); assert(f,err); return true end")
    sha = {}
    changed = set()
    for row in manifest["files"]:
        name = row["target"]
        original, new = parent / row["source"], candidate / row["source"]
        require(digest(original) == row["sha256"], "Scene.8 payload " + name)
        check(new.read_text(encoding="utf-8-sig"), name)
        sha[name] = digest(new)
        if sha[name] != row["sha256"]:
            changed.add(name)
    require(len(sha) == 21 and changed == {"mod/nlab/NativeCqcTraining.lua", "mod/modules/NpcLife.lua"},
            "Normal installable source set")
    physical_profile = suite.parent / "profile/CounterPhaseProfile.lua"
    require(digest(physical_profile) == profile["profileSha256"], "Source of physical profile")
    source_lua = (candidate / "core/GameDir/mod/nlab/NativeCqcTraining.lua").read_text(encoding="utf-8-sig")
    require(physical_profile.read_text(encoding="utf-8-sig").strip() in source_lua, "Profile is in the installed entry point")
    old = read(legacy_proof)
    require(old["status"] == "WALKED_PUNCH_KICK_PRESERVED" and len(old["kickCases"]) == 15 and len(old["punchCases"]) == 3
            and old["candidateHashes"] == {k: sha[k] for k in changed}, "Rehearsal regressions for this source")
    review = runpy.run_path(str(Path(__file__).with_name("Review-Counter-Session.py")))["review"]
    conditions = {}
    terminal = {}
    def capture(case, record):
        if case in ("animated_endpoint", "nav_anchor", "delayed_arrivals", "independent_pair_delay"):
            conditions[case] = review(record)
            if case == "animated_endpoint":
                terminal.update(record)
    packet = runpy.run_path(str(suite))["run"](candidate, facing, libraries, terminal_sink=capture)
    require(not packet["failures"] and packet["profileSourceSHA256"] == profile["profileSha256"]
            and packet["sourceSHA256"]["NativeCqcTraining.lua"] == sha["mod/nlab/NativeCqcTraining.lua"],
            "Real Lua counter source and profile")
    require(set(conditions) == {"animated_endpoint", "nav_anchor", "delayed_arrivals", "independent_pair_delay"},
            "Independent pair runs")
    require(all("matchedActionEnds" in v and v["matchedActionEnds"] == 64 and v["distinctActors"] == 4 for v in conditions.values()),
            "Distinct participant and end counts")
    require(all(packet["cases"][case]["transformOverrides"] == 0 for case in conditions), "Omitted motion transforms")
    require(all(not pair["endsRequiringFootage"] for pair in conditions["animated_endpoint"]["pairs"]),
            "Simulated animated endpoint differs from its own controls")
    require(all(pair["endsRequiringFootage"] for pair in conditions["nav_anchor"]["pairs"]),
            "Stationary navigation reports must flag visually ambiguous movement for both pairs")
    for name in ("cancel_return", "departure", "foreign_owner"):
        require(packet["cases"][name]["state"] == "INTERRUPTED", name + " failed to exit the session")
    require(not packet["cases"]["foreign_owner"]["cleanup"], "Foreign lease falsely reported clean")

    for stage in range(1, 5):
        for failure in ("late", "missing", "wrong"):
            require(packet["cases"][failure + "_" + str(stage)]["state"] == "INTERRUPTED", "Incomplete phase")
    for missing in ("wrong_alias", "wrong_profile_origin"):
        require(packet["cases"][missing]["state"] == "REFUSED", "Unqualified source or origin admitted")
    bad = copy.deepcopy(terminal)
    bad["sceneEnds"][0] = bad["sceneEnds"][1]
    try:
        review(bad)
    except ValueError:
        pass
    else:
        raise ValueError("Telemetry reviewer accepted a repeated end event")
    report = {
        "status": "COMMAND_COUNTER_CONTROLLER_VERIFIED_OFFLINE", "luaSHA256": sha, "olderManifest": digest(manifest_file),
        "soldierPackageSha256": soldier["fpkSha256"], "routePackageSha256": routes["packageHash"],
        "runtimeFixture": suite.as_posix(), "fixtureSHA256": packet["fixtureSHA256"], "fixtureCases": packet["cases"],
        "independentSessions": conditions, "repeatedEndRejected": True, "scene8WalkedRegression": digest(legacy_proof),
        "profileReceipt": digest(profile_proof), "sourceProfileSha256": profile["profileSha256"],
        "visualContinuityObservedInMGSV": False, "simulatedEngineSemantics": packet["semantics"],
    }
    write(out, report)
    print(len(packet["cases"]), "counter scenarios, 64 distinct ends per four-person complete run, 18 legacy scenarios")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("parent", "candidate", "suite", "facing", "libraries", "legacy_proof", "profile_proof",
                 "soldier_proof", "route_proof", "out"):
        parser.add_argument(name, type=Path)
    verify(**vars(parser.parse_args()))
