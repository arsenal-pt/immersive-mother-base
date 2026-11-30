"""Bind game-facing CQC actions and walk-in marks to the actual reopened private packages."""
import argparse
import hashlib
import json
import math
from pathlib import Path

BODY_PROOF = "f665414c58caa9da21318373427aed8d8af2c475de25a6238a2e65213985a209"
BANK_PROOF = "f7eb35d9647f03fadf7a73fb92945e72dd571523ce103d807ac1d6c9f4fae518"
OPENINGS = "333faa8c49b3baaa8d53e12286205aaabcc5701490ebb40c657a4b0864d3ca0c"
PHASES = ("original_action", "bridge", "recovery_a", "recovery_b", "opposite_role_step")
INTERVALS = (135, 24, 203, 230, 96)


def require(ok, why):
    if not ok:
        raise ValueError(why)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def proof(path, expected):
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == expected, f"Receipt differs at {path}")
    return json.loads(raw)


def checked(data):
    path = Path(data["path"])
    require(path.stat().st_size == data["bytes"] and sha(path) == data["sha256"], f"Physical file differs at {path}")
    return path


def vector(seq):
    require(len(seq) == 3 and all(math.isfinite(x) for x in seq), "Invalid animation coordinate")
    return dict(zip(("x","y","z"), seq))


def world(point, anchor, heading):
    c, s = math.cos(heading), math.sin(heading)
    return {"x":anchor["x"]+c*point["x"]+s*point["z"], "y":anchor["y"]+point["y"],
            "z":anchor["z"]-s*point["x"]+c*point["z"]}


def distance(a,b):
    return math.sqrt(sum((a[k]-b[k])**2 for k in ("x","y","z")))


def lua(value, depth=0):
    if isinstance(value, dict):
        parts=["["+json.dumps(k)+"] = "+lua(v, depth+1) for k,v in value.items()]
    elif isinstance(value,list):
        parts=[lua(v,depth+1) for v in value]
    elif isinstance(value,bool):
        return "true" if value else "false"
    elif isinstance(value,(int,float)):
        require(math.isfinite(value), "Lua profile contains a nonfinite value")
        return repr(value)
    elif isinstance(value,str):
        require(value.isascii() and value.isprintable(), "Unsupported Lua profile string")
        return json.dumps(value)
    else:
        raise TypeError(type(value).__name__)
    indent="  "*depth
    return "{\n"+",\n".join(indent+"  "+v for v in parts)+"\n"+indent+"}"


def main(args):
    n = args.native.resolve()
    base = n/"imb-forward-handoff-live-20261124"
    bodies = proof(base/"gun-bank-bodies/job-r2/output/GUN-ACTOR-LOCAL-BODIES.PRIVATE.json", BODY_PROOF)
    bank = proof(n/"imbgun24a/FORWARD-GUN-BANK.PRIVATE.json", BANK_PROOF)
    routes = proof(args.routes, args.route_sha256)
    marks = proof(base/"recovery-film/GUN-STANDING-MARKS.PRIVATE.json", OPENINGS)
    require(bank["status"] == "PHYSICALLY_REOPENED" and bank["bodyReceiptSha256"] == BODY_PROOF
            and bank["finalMotionCount"] == 1431 and routes["registeredRoutes"] == 748
            and routes["sourceOpening"]["sha256"] == OPENINGS, "Unbound motion or route package")
    for item in (bank["package"], bank["mountedMtar"], routes["candidateFRT"], routes["candidateFPK"]):
        checked(item)
    by_body = {(r["actor"],r["actionIndex"]):r for r in bodies["clips"]}
    reg = {(r["actor"],r["actionIndex"]):r for r in bank["registered"]}
    require(len(by_body)==len(reg)==20 and len(routes["observations"])==4, "Missing registered roles or routes")
    actions = []
    for index in range(1,11):
        phase=(index-1)%5
        action={"index":index, "name":PHASES[phase], "sourceRound":(index-1)//5+1, "frames":INTERVALS[phase]}
        for actor in ("A","B"):
            clip, alias = by_body[actor,index], reg[actor,index]
            require(alias["phase"] == clip["phase"] == action["name"] and alias["intervals"] == action["frames"]
                    and clip["output"]["sha256"]==alias["reopenedBody"]["sha256"], "Wrong registered phase")
            checked(alias["reopenedBody"])
            root=clip["root0RotationAndRoot1Translation"]
            action[actor]={"path":alias["path"]+".gani","bodySHA256":clip["output"]["sha256"],
                           "sourceRole":clip["role"],"entry":vector(root["first"]["positionXYZ"]),
                           "finish":vector(root["last"]["positionXYZ"])}
        require(action["A"]["sourceRole"]!=action["B"]["sourceRole"], "The paired roles must differ")
        actions.append(action)
    for who in ("A","B"):
        for i,r in enumerate(actions):
            require(distance(r[who]["finish"], actions[(i+1)%10][who]["entry"])<0.000001,
                    "The physical root would jump at a phase or cycle boundary")
    plan = {(r["station"],r["frame"]):r for r in routes["plan"]}
    observed = {(r["station"],r["frame"]):r for r in routes["observations"]}
    stations=[]
    matched=[]
    for site in marks["placements"]:
        slot=site["station"]; heading=math.radians(site["yawDegrees"])
        station={"number":slot, "heading":heading}
        for who in ("A","B"):
            p=plan[slot,who]; got=observed[slot,who]
            require(got["hash"]==p["hash"] and p["routePoint"]==0 and p["terminalPoint"]==1,
                    "Wrong route event or actor")
            anchor={axis:p[axis] for axis in ("x","y","z")}
            station[who]={"route":p["name"],"routePoint":0,"terminalPoint":1,"mark":anchor,
                          "walkHeading":math.radians(got["decodedYawDegreesSigned"])}
            errors=[]
            for k,i in enumerate((0,5)):
                pos=world(actions[i][who]["entry"],anchor,heading)
                errors.append(distance(pos,site["actorOriginsByRound"][k][who]))
            errors.append(distance(world(actions[-1][who]["finish"],anchor,heading),anchor))
            require(max(errors)<0.00001, f"Reopened root misses trained opening at station {slot}, {who}")
            matched.append({"station":slot,"actor":who,"round1Round2AndReturnErrorMetres":errors})
        stations.append(station)
    profile={"version":"forward-gun-manual-1","bankSHA256":bank["package"]["sha256"],
             "routePackageSHA256":routes["candidateFPK"]["sha256"],"actions":actions,"stations":stations}
    output=args.output.resolve()
    require(output.is_relative_to(n) and not output.exists(), "Fresh private output required")
    output.mkdir(parents=True)
    payload=output/"ForwardCounterProfile.lua"
    payload.write_text("return "+lua(profile)+"\n", encoding="ascii",newline="\n")
    with (output/"PROFILE-READBACK.PRIVATE.json").open("x",encoding="utf-8") as stream:
        json.dump({"bankSHA256":BANK_PROOF,"bodiesSHA256":BODY_PROOF,"routesSHA256":args.route_sha256,
                   "sourceOpeningsSHA256":OPENINGS,"luaSHA256":sha(payload),"actions":len(actions),"stations":2,
                   "registeredActorPaths":20,"observedRouteNames":4,"worldReadback":matched,
                   "nativePlayback":False,"weaponTransfer":False},stream,indent=2)
        stream.write("\n")
    print(f"Bound {len(reg)} registered actions and {len(observed)} walking routes to {payload}")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("native",type=Path)
    parser.add_argument("routes",type=Path)
    parser.add_argument("route_sha256")
    parser.add_argument("output",type=Path)
    main(parser.parse_args())
