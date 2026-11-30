"""Feed the scene.25 recorder the two stations published by the packaged Lua controller."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import sys


def run(native, project, work, destination):
    baseline = work.parent/"gun-rehearsal"
    original = work.parent/"staff-identity"
    stage = original/"scene.25/core/GameDir/mod"
    if hashlib.sha256((original/"scene.25/SCENE-TRIAL-VERIFIED.json").read_bytes()).hexdigest() != "873c8177e57bd03e3f68fbb02d9aa34151a9bf0d66c0ebde8bcf1c97e46d9072":
        raise ValueError("Different private counter build")
    fixture = runpy.run_path(str(baseline/"Run-Forward-Counter-Class.py"))
    env = fixture["pinned"](native/fixture["BASE_FIXTURE"][0],fixture["BASE_FIXTURE"][1]).partition("local config=")[0]
    roster = fixture["pinned"](native/fixture["ROSTER_FIXTURE"][0],fixture["ROSTER_FIXTURE"][1]).partition("local specs=")[0]
    body = (baseline/"Exercise-Forward-Counter-Class.lua").read_bytes()
    reference = json.loads((baseline/"qa-class/FORWARD-COUNTER-CLASS.PRIVATE.json").read_bytes())
    if hashlib.sha256(body).hexdigest() != reference["fixtureSHA256"]:
        raise ValueError("Different four-soldier fixture")
    injection = """
    if tick%5==0 or not status.active then
        local group=status.active or status.last
        local sample={epoch=group.epoch,pairSessions={}}
        local people, positions={},{}
        for slot,child in ipairs(group.pairSessions) do
            local leaf=child.active or child.last
            if leaf then
                local saved={epoch=leaf.epoch,state=leaf.state,cleanupComplete=leaf.cleanupComplete,participants={}}
                for _,v in ipairs(leaf.participants) do
                    saved.participants[#saved.participants+1]={id=v.id,identity=v.identity}
                    local physical=assert(actors[v.id])
                    people[#people+1]={id=v.id,identity=v.identity,staff=physical.staff}
                    positions[#positions+1]={id=v.id,staff=physical.staff,xyz={physical.x,physical.y,physical.z}}
                end
                sample.pairSessions[slot]={station=child.station,[child.active and "active" or "last"]=saved}
            end
        end
        trace_return(sample,people,positions,now)
    end
"""
    needle = "    local status=api.Snapshot()"
    body = body.decode("utf8")
    if body.count(needle) != 1:
        raise ValueError("Missing station sample")
    body = body.replace(needle, needle+injection)
    sys.path.insert(0,str(project.parent/"python-libs"))
    from lupa.lua51 import LuaRuntime
    lua=LuaRuntime(unpack_returned_tuples=True)
    modules={}
    def source(path):
        data=path.read_bytes()
        modules[path.name]=hashlib.sha256(data).hexdigest()
        return data.decode("utf-8-sig")
    lua.globals().read_module=lambda name: source(stage/"nlab"/name)
    lua.globals().read_provider=lambda: source(stage/"modules/NpcSoldiers.lua")
    lua.globals().read_counter_profile=lambda: source(original/"handoff/ForwardCounterProfile.lua")
    lua.globals().scenario="forward_native_1"
    motion=runpy.run_path(str(work/"counter_patrol_motion.py"))
    stations=motion["StationReturns"]()
    trace={}
    def observe(group, people, positions, tick):
        g, r, pos = (fixture["plain"](v) for v in (group, people, positions))
        stations.observe(g,g["epoch"],r,pos,tick,tick)
        trace.update(roster=r,positions=pos,time=tick)
    lua.globals().trace_return=observe
    # The original fixture's game command doubles finish the motions; they do not
    # animate the post-release patrol. This should yield a stationary verdict.
    result=fixture["plain"](lua.execute(env+roster+body,name="@scene25-actual-snapshots"))
    for i in range(1,25):
        now=trace["time"]+i*.25
        stations.append_tail({"positions":trace["positions"],"tick":now,"seconds":now})
    tracks=stations.summarize(trace["roster"])
    if stations.issues or len(tracks)!=4 or {v["station"] for v in tracks.values()}!={1,2}:
        raise ValueError("The real station snapshots failed to bind: "+str(stations.issues)+str(tracks))
    if {t["status"] for t in tracks.values()}!={"within_standing_area"} or result["cycles"]!=2 or result["ends"]!=80:
        raise ValueError("Unexpected stationary-patrol regression: "+str(result)+str(tracks))
    output={"source":"scene.25 packaged Lua with engine doubles","nativeGameplay":False,"modules":modules,
            "completedCyclesPerPair":result["cycles"],"matchedMotionEnds":result["ends"],
            "originalSoldiers":len(tracks),"stations":sorted(stations.pairs),
            "verdicts":{i:t["status"] for i,t in tracks.items()}}
    with destination.open("x",encoding="utf8") as f:
        json.dump(output,f,indent=2);f.write("\n")
    return output


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("native","project","work","destination"):
        parser.add_argument(name,type=Path)
    print(json.dumps(run(**vars(parser.parse_args()))))
