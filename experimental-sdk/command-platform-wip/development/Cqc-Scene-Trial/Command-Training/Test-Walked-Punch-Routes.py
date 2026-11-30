"""Exercise the normal punch rehearsal through named routes decoded from the FRT."""
import hashlib
import json
import math
from pathlib import Path
import runpy
import sys


def main(candidate, route_map, harness, facing, opening, reply, returns, libraries, output, terminal_sink=None):
    here=Path(__file__).resolve().parent
    previous=runpy.run_path(str(harness/"Test-Continuous-Controller.py"))
    common=runpy.run_path(str(here/"Test-Walked-Training-Routes.py"))
    change=common["one"];read=previous["pinned"]
    proof=json.loads(route_map.read_bytes())
    assert hashlib.sha256(Path(proof["decodedRouteFile"]).read_bytes()).hexdigest()==proof["decodedRouteSha256"]
    lead=json.loads(read(opening,previous["OPEN_SHA"]))["actors"]
    response=json.loads(read(reply,previous["REPLY_SHA"]))["actors"]
    recovery=json.loads(read(returns,previous["RETURN_SHA"]))["actors"]
    body=common["PROVIDER"]+"\n"+(harness/"Test-Continuous-Controller.lua").read_text("utf8")
    setup=read(facing/"Test-Cqc-Facing.lua",previous["HARNESS_SHA"]).decode().partition("api.Start(roster,observations(),4,false,true)")[0]
    lo=body.index("  local pos=actors[action.actor]");hi=body.index(" end\n return result\nend",lo)
    body=body[:lo]+body[hi:]
    body=change(body," now=step/8"," now=step/8;walk(.125)")
    body=change(body,"at(p,points[round][i].origin)",'at(p,points[round][i][role.."_origin"])')
    body=change(body,"   preps[id]={name=name,round=round","""   if round==1 then
    assert(seenWalk[id] and not nav[id],"punch started before arriving")
    assert(sameXZ(actors[id],p),"punch hold changed walked X/Z")
   end
   preps[id]={name=name,round=round""")
    body=change(body,"assert(swaps[id]==3 and moves[id]==1 and disables[id]==2)","assert(routeCalls[id] and swaps[id]==3 and moves[id]==1 and disables[id]==2)")
    nlab=candidate/"core/GameDir/mod/nlab"
    provider=read(nlab.parent/"modules/NpcSoldiers.lua","44a3e768e5a8536560bf53d9bbf91591ab5ef69b2442425139cf934a8e5aab57")
    sys.path.insert(0,str(libraries))
    from lupa.lua51 import LuaRuntime
    def read_module(name):
        if Path(name).name!=name or not name.endswith(".lua"):raise ValueError(name)
        return (nlab/name).read_text("utf-8-sig")
    results={}
    lead0=lead["punch"]["frames"][0]["controls"][1];other0=lead["recoil"]["frames"][0]["controls"][1]
    dx,dz=other0[0]-lead0[0],other0[2]-lead0[2]
    for case in ("animated_root","translated_arrival","incompatible_spacing"):
        rounds,targets={},{}
        for n in range(1,5):
            sites={}
            for slot,station in enumerate(proof["drills"]["punch_counter"],1):
                marks=[station[r] for r in ("initiator","receiver")]
                pts=[m["nodes"][0] for m in marks]
                for mark,point in zip(marks,pts):
                    x,y,z=point
                    if case=="translated_arrival":x+=.18;z-=.12
                    if case=="incompatible_spacing":
                        x+=.5*(x-(pts[0][0]+pts[1][0])/2)
                        z+=.5*(z-(pts[0][2]+pts[1][2])/2)
                    targets[mark["name"]]=dict(x=x,y=y,z=z)
                a,b=pts if n%2 else reversed(pts)
                axis=math.atan2(b[0]-a[0],b[2]-a[2]);yaw=axis-math.atan2(dx,dz)
                co,si=math.cos(yaw),math.sin(yaw)
                def rotate(v):return (co*v[0]+si*v[2],v[1],co*v[2]-si*v[0])
                off=rotate(other0)
                ao=dict(zip("xyz",a));bo=dict(x=b[0]-off[0],y=b[1],z=b[2]-off[2])
                site=dict(origin=ao.copy(),initiator=dict(zip("xyz",a)),receiver=dict(zip("xyz",b)),initiator_origin=ao,receiver_origin=bo,
                          yaw=yaw,initiatorYaw=axis,receiverYaw=math.atan2(-math.sin(axis),-math.cos(axis)))
                for name,actor in (lead|response|recovery).items():
                    v=rotate(actor["frames"][-1]["controls"][1]);base=ao if name in ("punch","stagger","return_stagger") else bo
                    site[name]={j:base[j]+dv for j,dv in zip("xyz",v)}
                sites[slot]=site
            rounds[n]=sites
        rt=LuaRuntime(unpack_returned_tuples=True)
        if terminal_sink is not None:
            rt.globals().terminal_sink = lambda last, scenario=case: terminal_sink(scenario, last)
        rt.globals().read_module=read_module
        rt.globals().read_adapter=lambda:(nlab.parent/"modules/NpcLife.lua").read_text("utf-8-sig")
        rt.globals().read_provider=lambda:provider.decode("utf-8-sig")
        rt.globals().route_dest=rt.table_from(targets,recursive=True)
        rt.globals().points=rt.table_from(rounds,recursive=True);rt.globals().scenario=case
        results[case]=dict(rt.execute(setup+body).items())
    with output.open("x",encoding="utf8") as stream:
        json.dump(dict(cases=results,routeMapSha256=hashlib.sha256(route_map.read_bytes()).hexdigest(),nativeGameplay=False),stream,indent=2)
    print(results)


if __name__=="__main__":
    main(*(Path(a) for a in sys.argv[1:]))
