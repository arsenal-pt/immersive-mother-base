"""Validate the independently run training fixtures and the exact controller's release file set."""
import hashlib
import json
from pathlib import Path
import sys


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def main(base, candidate, table, kick, punch, regressions, out):
    prior=json.loads((base/"installer/package-manifest.json").read_bytes())
    assert prior["version"]=="1.0.0-scene.7" and len(prior["files"])==21
    changed={};hashes={}
    for row in prior["files"]:
        path=candidate/row["source"]
        h=digest(path);hashes[row["target"]]=h
        if row["sha256"]!=h:changed[row["target"]]=h
    assert set(changed)=={"mod/modules/NpcLife.lua","mod/nlab/CqcDrillSession.lua","mod/nlab/NativeCqcTraining.lua"}
    kb=json.loads(kick.read_bytes());pb=json.loads(punch.read_bytes());rb=json.loads(regressions.read_bytes())
    route=json.loads(table.read_bytes())
    assert route["decodedRouteSha256"]==kb["decodedRouteSha256"]==digest(Path(route["decodedRouteFile"]))
    assert pb["routeMapSha256"]==digest(table)
    assert rb["controller"]==changed["mod/nlab/NativeCqcTraining.lua"]=="2281ff01861964b0de186cd2acd03e09edfa607cb7d6af61fc539313476f137e"
    assert not kb["actualLoadedGame"] and not pb["nativeGameplay"] and not rb["nativeGameplay"]
    cases=kb["scenarios"]
    assert len(cases)==15 and len(rb["scenarios"])==13
    passed=[c for c in cases.values() if c["state"]=="FINISHED"]
    assert len(passed)==7
    assert all((c["rounds"],c["cycles"],c["actionStarts"],c["actionEnds"],c["readyHolds"])==(4,2,64,64,16) for c in passed)
    assert max(c["maximumHandoffSeconds"] for c in passed)<.101
    assert cases["narrow_arrival"]["actionStarts"]==0 and cases["narrow_arrival"]["readyHolds"]==0
    assert set(pb["cases"])=={"animated_root","translated_arrival","incompatible_spacing"}
    proof=dict(status="TRAINING_REHEARSALS_VERIFIED_OFFLINE",luaSHA256=hashes,changed=changed,
               routeMapSha256=digest(table),kickFixtureSha256=digest(kick),punchFixtureSha256=digest(punch),
               existingRegressionSha256=digest(regressions),kickScenarios=cases,punchScenarios=pb["cases"],
               nativeGameplay=False)
    with out.open("x",encoding="utf8") as f:json.dump(proof,f,indent=2)
    print(len(hashes),"release sources;",len(passed),"completed kick scenarios; native pending",digest(out))


if __name__=="__main__":main(*(Path(p) for p in sys.argv[1:]))
