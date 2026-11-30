"""Check that both packaged counter stations preserve actual, slightly off-centre walked positions."""
import argparse
import hashlib
import json
from pathlib import Path
import sys


def once(source, before, after):
    if source.count(before) != 1:
        raise ValueError("Different four-soldier regression fixture")
    return source.replace(before, after)


def run(project, work, destination):
    root=work.parent
    prior=root/"gun-rehearsal"
    scripts=root/"staff-identity/scene.25/core/GameDir/mod/nlab"
    regression=json.loads((prior/"qa-pairs/FORWARD-COUNTER-PAIR-REGRESSION.PRIVATE.json").read_bytes())
    def source(path, pin):
        data=path.read_bytes()
        if hashlib.sha256(data).hexdigest()!=pin:
            raise ValueError("Different source at "+str(path))
        return data.decode("utf-8-sig").replace("\r\n","\n")
    adapter=source(prior/"ForwardCounterPair.lua", regression["adapterSHA256"])
    profile=source(root/"staff-identity/handoff/ForwardCounterProfile.lua", regression["profileSHA256"])
    parent=source(scripts/"NativeCqcTraining.lua", regression["stage"]["nlab/NativeCqcTraining.lua"])
    if parent.count(adapter)!=1 or parent.count(profile)!=1:
        raise ValueError("The counter sources are absent from the private build")
    fixture=source(prior/"Test-Forward-Counter-Pair.lua",regression["fixtureSHA256"])
    needle="                    a.pos=point(spot.mark,spot.walkHeading,left,sideways)"
    fixture=once(fixture,needle,needle+"""
                    local x=station.number==1 and .011 or -.013
                    local z=station.number==1 and -.008 or .006
                    local y=station.number==1 and .003 or -.004
                    if a.side=="B" then x=x+.002 end
                    if station.number==1 and kind=="spacing" then x=a.side=="A" and -.008 or .008 end
                    if station.number==1 and kind=="still_moving" and a.side=="B" and t>=.8 then
                        x=x+(visits%2==0 and .0035 or -.0035)
                    end
                    if station.number==1 and kind=="wrong_height" then y=.04 end
                    a.pos.x=a.pos.x+x;a.pos.y=a.pos.y+y;a.pos.z=a.pos.z+z
""")
    needle="                    child.stableOrigin[a.id]=copy(start.anchor)"
    fixture=once(fixture,needle,needle+"""
                    local recorded=a.pos
                    assert(start.anchor.x==recorded.x and start.anchor.y==recorded.y and start.anchor.z==recorded.z,
                           "First motion replaced the actual walked location")
                    local mark=child.station[a.side].mark
                    capture_origin(number,a.id,start.anchor.x-mark.x,start.anchor.y-mark.y,start.anchor.z-mark.z)
""")
    fixture=once(fixture,"sideways_approach=0})[kind]",
                  "sideways_approach=0,spacing=0,still_moving=0,wrong_height=0})[kind]")
    sys.path.insert(0,str(project.parent/"python-libs"))
    from lupa.lua51 import LuaRuntime
    lua=LuaRuntime(unpack_returned_tuples=True)
    module=lua.eval('function(source,name) return assert(loadstring(source,"@"..name))() end')
    session=module((scripts/"CqcDrillSession.lua").read_text("utf-8-sig"),"packaged-session")
    pair=module(adapter,"packaged-counter"); locations=module(profile,"packaged-locations")
    exercise=module(fixture,"modeled-final-approach")
    tests={}
    for case in ("off_centre","spacing","still_moving","wrong_height"):
        origins=[]
        def capture(station, actor, x, y, z):
            origins.append({"station":station,"id":actor,"offsetFromRouteMarkMetres":[x,y,z]})
        lua.globals().capture_origin=capture
        result=exercise(session,pair,locations,case)
        rows=[dict(result[i].items()) for i in (1,2)]
        if len(origins)!=(4 if case=="off_centre" else 2) or min(abs(r["offsetFromRouteMarkMetres"][0]) for r in origins)<.005:
            raise ValueError("Insufficient off-centre arrivals")
        if rows[1]["cycles"]!=2 or (case=="off_centre" and rows[0]["cycles"]!=2):
            raise ValueError("An unaffected station failed to finish its two cycles")
        tests[case]={"stations":rows,"walkedOrigins":origins}
    proof={"cases":tests,"nativeGameplay":False,"motionAdapterSha256":regression["adapterSHA256"],
           "scope":"Actual Lua dispatch origins, completion events and cleanup on modeled engine positions. Rendered boot placement is separate."}
    with destination.open("x",encoding="utf8") as f:
        json.dump(proof,f,indent=2,allow_nan=False);f.write("\n")
    print(json.dumps({k:[(r["state"],r["cycles"],r["starts"]) for r in v["stations"]] for k,v in tests.items()}))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("project","work","destination"):
        parser.add_argument(key,type=Path)
    run(**vars(parser.parse_args()))
