"""Read the waypoints from the final ROUT bytes paired with the individually verified route names."""
import hashlib
import json
from pathlib import Path
import runpy
import sys


def main(source, plan, candidate, output):
    helpers=runpy.run_path(str(Path(__file__).with_name("Assemble-Training-Route-Sections.py")))
    read_routes, encode, positions=helpers["read_routes"],helpers["encode_routes"],helpers["POSITION"]
    digest=helpers["digest"]
    before=source.read_bytes();after=candidate.read_bytes()
    assert digest(before)==helpers["ORIGINAL"] and digest(plan.read_bytes())==helpers["PLAN"]
    old,routes=read_routes(before),read_routes(after)
    assert len(old)==720 and len(routes)==728 and routes[:720]==old
    assert encode(routes[:720])==before and encode(routes)==after
    new={r[0]:r for r in routes[720:]}
    drills={group:[{},{}] for group in ("punch_counter","kick_cycle")}
    names=set()
    for mark in json.loads(plan.read_bytes()):
        row=new.pop(mark["hash"]); nodes=list(positions.iter_unpack(row[1]))
        assert len(nodes)==2 and nodes[0]==nodes[1]
        assert positions.pack(*nodes[0])==positions.pack(*(mark[c] for c in "xyz"))
        group={"punch":"punch_counter","kick":"kick_cycle"}[mark["drill"]]
        role={"lead":"initiator","partner":"receiver"}[mark["side"]]
        slot=drills[group][mark["site"]-1]
        assert role not in slot and mark["name"] not in names
        names.add(mark["name"])
        slot[role]=dict(name=mark["name"],point=mark["routePoint"],hash=mark["hash"],nodes=nodes)
    assert not new and len(names)==8 and all(len(slot)==2 for rows in drills.values() for slot in rows)
    result=dict(decodedRouteFile=str(candidate.resolve()),decodedRouteSha256=digest(after),inputRouteSha256=digest(before),
        planSha256=helpers["PLAN"],originalRouteCount=len(old),routeCount=len(routes),originalRoutesExact=True,drills=drills)
    with output.open("x",encoding="utf-8") as stream:
        json.dump(result,stream,indent=2)
    print(digest(output.read_bytes()),"eight distinct physical approaches verified")


if __name__=="__main__":
    main(*(Path(p) for p in sys.argv[1:]))
