"""Lay out the stock DD2/DD3 arm-check on the two existing Command 1 training lanes."""
from pathlib import Path
import hashlib
import json
import math
import sys

ROUTES = "bd7d0518e0c9f3a5053b3d9b042bc636012240f994c18cf4cbdf1a330f6bbc4f"
MOTION = "e36d131c5ea52a7b93f22dba552b6ed57296c5f02c672a4033318668feeb2621"
FORMATION = "1967eb6374898c4abdaa188bb507ec7045adfc34890f97ca6392b9495eb64210"


def pinned(path, digest):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Source differs: "+str(path))
    return data


def xyz(point):
    return [point[axis] for axis in "xyz"]


def point(lua, coordinates):
    return lua.table_from(dict(zip("xyz", coordinates)))


def angle(yaw):
    return math.atan2(math.sin(yaw),math.cos(yaw))


def layout(routes_file, motion_file, formation_file, libraries, output):
    routes = json.loads(pinned(routes_file, ROUTES))
    pinned(Path(routes["decodedRouteFile"]), routes["decodedRouteSha256"])
    motion = json.loads(pinned(motion_file,MOTION))
    source = motion["physicalActorFrames"]
    a,b = source["a"],source["b"]
    if a["originXZ"] != [0,0,0] or a["yawRadians"] != 0:
        raise ValueError("Expected participant-local checker frame")
    local_vector = b["originXZ"]
    spacing = math.dist(a["originXZ"],local_vector)
    if abs(spacing-motion["relativeMarkSpacingM"])>1e-7:
        raise ValueError("Source mark separation differs")
    sys.path.insert(0,str(libraries))
    from lupa.lua51 import LuaRuntime
    lua=LuaRuntime(unpack_returned_tuples=True)
    plan=lua.execute(pinned(formation_file,FORMATION).decode("utf-8-sig"))
    stations=[]
    for slot in (1,2):
        fits={}
        endpoints={}
        for key in ("punch_counter","kick_cycle"):
            station=routes["drills"][key][slot-1]
            first,second=(station[role]["nodes"][0] for role in ("initiator","receiver"))
            endpoints[key]=(first,second)
            fits[key]=plan.SceneMarks(point(lua,first),point(lua,second),point(lua,local_vector))
        fit=fits["punch_counter"]
        origin_a,origin_b=xyz(fit.common),xyz(fit.neutral)
        if max(math.dist(xyz(fits["kick_cycle"][key]),xyz(fit[key])) for key in ("common","neutral"))>.00001:
            raise ValueError("Existing training lanes disagree on the arm-check marks")
        if abs(math.dist(origin_a,origin_b)-spacing)>.000001:
            raise ValueError("Formation did not preserve source spacing")
        first,second=endpoints["kick_cycle"]
        span=math.dist(first,second)
        for q in (origin_a,origin_b):
            if abs(math.dist(first,q)+math.dist(q,second)-span)>.00001 or max(abs(q[1]-p[1]) for p in (first,second))>.001:
                raise ValueError("New point left the decoded lane segment or deck elevation")
        yaw_a,yaw_b=angle(fit.heading+a["yawRadians"]),angle(fit.heading+b["yawRadians"])
        reconstructed=xyz(plan.ScenePoint(point(lua,origin_a),yaw_a,point(lua,local_vector)))
        if math.dist(reconstructed,origin_b)>.000001 or abs(angle(yaw_b-yaw_a)-b["yawRadians"])>1e-7:
            raise ValueError("Participant-local yaw or decoded mark round trip failed")
        source_fit=plan.ArmCheckMarks(point(lua,first),point(lua,second))
        if math.dist([source_fit.neutral.x,source_fit.neutral.z],[origin_b[0],origin_b[2]])>.00001:
            raise ValueError("Current one-shot source and repeated drill disagree in X/Z")
        stations.append(dict(slot=slot, a=dict(xyz=origin_a,yawRadians=yaw_a,yawDegrees=math.degrees(yaw_a)),
                             b=dict(xyz=origin_b,yawRadians=yaw_b,yawDegrees=math.degrees(yaw_b)),
                             spacingMetres=spacing,punchSpacingMetres=math.dist(*endpoints["punch_counter"]),kickSpacingMetres=span,
                             offsetsFromPunchMarksMetres=[math.dist(p,q) for p,q in zip((origin_a,origin_b),endpoints["punch_counter"])],
                             closestDistanceToKickSegmentEndpointMetres=min(math.dist(q,e) for q in (origin_a,origin_b) for e in (first,second))))
    report=dict(status="DERIVED_ARM_CHECK_APPROACH_POINTS",sourceControlsSha256=MOTION,formationSha256=FORMATION,
                namedRoutesSha256=ROUTES,decodedRoutesSha256=routes["decodedRouteSha256"],sourceActorFrames=source,stations=stations,
                coordinateSpace="Same Command 1 coordinate frame as the two decoded practice lanes. Y is their standing deck elevation.",
                roleSwap="Both body frames stay at their physical marks. The motion file selects the role for that round.",
                scope="Offline position and facing. These marks still need named navigation routes, packed-motion acceptance and in-game approach and foot checks.",
                routeFileChanged=False,nativeGameplay=False)
    with output.open("x",encoding="utf-8") as stream:
        json.dump(report,stream,indent=2)
        stream.write("\n")
    print("Arm-check positions and facing verified against both existing training lanes")
    for row in stations:print(row["slot"],row["a"],row["b"],row["offsetsFromPunchMarksMetres"])


if __name__=="__main__":
    layout(*(Path(v).resolve() for v in sys.argv[1:]))
