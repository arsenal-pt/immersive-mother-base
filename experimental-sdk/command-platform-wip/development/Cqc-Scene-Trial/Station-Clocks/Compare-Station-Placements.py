"""Compare every full-body request for the punch and kick against the reviewed four-person build."""
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import sys

BASELINE = "b97a6b281cd1704cffb7587f044c0217d480d44f1a6b9fc53974a96ec31a3569"
PUNCH_GEOMETRY = "0449b244c44f4b9f950cf2a7687410fe67172b3dd96b31082ff05d2949d90d2e"
SPATIAL = ("actor", "id", "disabled", "path", "position", "startPos", "startRot", "startFrame")
BODY = "/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_"
PUNCH = {"hold_punch","hold_recoil","drill_lead","drill_partner"}
KICK = {f"{role}_{phase}" for role in ("kick","fall") for phase in ("hold","strike","watch","rise","return")}

def read(path):
    return json.loads(path.read_bytes())

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def summarize(trace, names):
    result = defaultdict(list)
    counts = Counter()
    for row in trace["commands"]:
        path = row.get("path","")
        name = path.removeprefix(BODY).removesuffix(".gani")
        if path == BODY+name+".gani" and name in names:
            assert row["id"] == "SpecialAction" and not row["disabled"] and row["startFrame"] == 0
            result[row["actor"]].append(tuple(row[k] for k in SPATIAL))
            counts[name] += 1
    assert set(counts) == names and set(counts.values()) == {8}
    assert len(result) == 4 and all(len(rows) == len(names)*2 for rows in result.values())
    return dict(result)

def check(parent, candidate, output):
    prior = parent/"ROOT-SHIFT-CADENCE.PRIVATE-normal.PRIVATE.json"
    geometry = parent/"ROOT-PUNCH-SPATIAL-COMMANDS.PRIVATE.json"
    assert sha(prior) == BASELINE and sha(geometry) == PUNCH_GEOMETRY
    before,after = read(prior),read(candidate)
    stats, approaches, separations = {}, {}, {}
    for scene, names in (("punch_counter",PUNCH),("kick_cycle",KICK)):
        left, right = summarize(before,names), summarize(after,names)
        assert left == right, f"{scene} changed a physical actor, request, route endpoint or transform"
        stats[scene] = sum(map(len, right.values()))
        terminal = next(t["terminal"] for t in after["terminals"] if t["terminal"]["rehearsal"] == scene)
        station = {p["id"]:p["station"] for p in terminal["participants"]}
        assert set(station) == set(right) and Counter(station.values()) == {1:2,2:2}
        # The first command is the physical soldier's ready pose after route arrival.
        marks = {actor:rows[0][4] for actor,rows in right.items()}
        for actor, rows in right.items():
            assert rows[0][5] == marks[actor], "Initial hold changed the physical arrival point"
        separations[scene] = min(math.hypot(a["x"]-b["x"],a["z"]-b["z"])
            for i,a in marks.items() for j,b in marks.items() if station[i] != station[j])
        route_prefix = "nlab_c1_"+("punch" if scene=="punch_counter" else "kick")+"_s"
        def route_dispatches(trace):
            return [(row["actor"],row.get("route")) for row in trace["commands"]
                    if row["id"]=="SetSneakRoute" and str(row.get("route","")).startswith(route_prefix)]
        old_routes, new_routes = route_dispatches(before), route_dispatches(after)
        assert len(new_routes)==4 and sorted(old_routes)==sorted(new_routes)
        for actor,route in new_routes:
            assert route.startswith(f"{route_prefix}{station[actor]}_")
        approaches[scene] = sorted(new_routes)
    result = dict(status="BOTH_STATIONS_RETAIN_REVIEWED_SPATIAL_COMMANDS", fields=SPATIAL,
        requests=stats, approachRoutes=approaches, minimumCrossStationMarkSeparationMetres=separations,
        baselineTrace=BASELINE, candidateTrace=sha(candidate), priorStandingPunchGeometry=PUNCH_GEOMETRY,
        decodedPunchJoins=read(geometry)["joins"], groundTruth="simulated provider commands; visible continuity requires the live game")
    with output.open("x",encoding="utf8") as f:
        json.dump(result,f,indent=2)
    return result

if __name__=="__main__":
    print(check(*map(Path,sys.argv[1:])))
