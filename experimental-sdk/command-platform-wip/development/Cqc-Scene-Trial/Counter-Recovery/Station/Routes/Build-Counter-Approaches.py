"""Add the two counter partners' physical walk-in marks at each tested Command 1 station."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import runpy
import struct

import numpy as np


def pinned(path, expected):
    data=path.read_bytes()
    if hashlib.sha256(data).hexdigest()!=expected:
        raise ValueError(f"Unexpected route or motion source {path}")
    return data


def yaw_of_forward(quat):
    x,y,z,w=quat
    return math.atan2(2*(x*z+w*y),1-2*(x*x+y*y))


def in_station(point, origin, heading):
    x,y,z=point
    c,s=math.cos(heading),math.sin(heading)
    return np.asarray(origin)+np.asarray([x*c+z*s,y,z*c-x*s])


def heading_difference(a,b):
    return abs(math.atan2(math.sin(a-b),math.cos(a-b)))


def build(route_codec, parent_frt, parent_plan, poses, names, out):
    codec=runpy.run_path(str(route_codec))
    data=pinned(parent_frt,"8167477bb43d1cedaf829a0d63b4bd986b8ad4d6c65901cad00fd0a28cf26e92")
    plan=json.loads(pinned(parent_plan,"29ebc37dcc8accdfc4c063a492987e0a882209a8ff49f9293d7d9baf795fb4a2"))
    motion=json.loads(pinned(poses,"fb9e6bf2591f698330cf503f9d77780b17d97d6a62ac4abc24e5a76c836dd85b"))["poses"]
    old=codec["read_routes"](data)
    if len(old)!=728 or codec["encode_routes"](old)!=data:
        raise ValueError("The existing Command route table is not an exact baseline")
    slots={}
    for line in names.read_text(encoding="utf-8-sig").splitlines():
        station,side,name,code=line.split("\t")
        key=(int(station),side)
        if key in slots or int(code)<=old[-1][0] or not name.startswith(f"nlab_c1_counter_s{station}_{side}_"):
            raise ValueError("Incorrect new route key or unstable old ordinal")
        slots[key]=(name,int(code))
    if set(slots)!={(i,s) for i in (1,2) for s in ("lead","partner")} or len({c for _,c in slots.values()})!=4:
        raise ValueError("Four distinct physical route names required")
    local=np.asarray([motion[role][0][1] for role in ("player","soldier")],dtype=float)
    quats=[motion[role][0][0] for role in ("player","soldier")]
    delta=local[1]-local[0]
    width=float(np.linalg.norm(delta[[0,2]]))
    source_angle=math.atan2(delta[0],delta[2])
    if np.abs(local[:,1]).max()>1e-6:
        raise ValueError("The source mark reference is not at deck height")
    stations=[]; additions=[]
    for station in (1,2):
        controls={m["side"]:m for m in plan if m["drill"]=="kick" and m["site"]==station}
        lead,partner=controls["lead"],controls["partner"]
        start,end=[np.asarray([m[k] for k in ("x","y","z")]) for m in (lead,partner)]
        center=(start+end)/2
        axis=(end-start)/np.linalg.norm(end-start)
        heading=math.atan2(axis[0],axis[2])-source_angle
        origin=center-in_station(local.mean(axis=0),[0,0,0],heading)
        if np.linalg.norm(center-np.asarray(lead["center"]))>.00001 or width>=np.linalg.norm(end-start):
            raise ValueError("Counter marks must fit inside the retained wider route span")
        marks=[in_station(point,origin,heading) for point in local]
        rows=[]
        for side_index,side in enumerate(("lead","partner")):
            mark=marks[side_index]
            donor=controls[side]
            template=next(r for r in old if r[0]==donor["hash"])
            tables=list(codec["NODE"].iter_unpack(template[2]))
            events=bytearray(template[3])
            # Carry the already reopened two-node approach and standing event for this side.
            if tables!=[(1,0),(2,1)] or len(events)!=144 or events[100]!=1:
                raise ValueError("Unexpected event layout in the retained walking approach")
            actor_heading=heading+yaw_of_forward(quats[side_index])
            yaw=round((math.degrees(actor_heading)%360)*65535/360)
            struct.pack_into("<H",events,106,yaw)
            word=codec["POSITION"].pack(*mark)
            name,name_hash=slots[(station,side)]
            additions.append((name_hash,word*2,template[2],bytes(events)))
            decoded_point=np.array(codec["POSITION"].unpack(word))
            distance_to_edge=float(np.dot(decoded_point-start,axis))
            span=float(np.linalg.norm(end-start))
            if not 0<distance_to_edge<span or np.linalg.norm(decoded_point-start-axis*distance_to_edge)>.00001:
                raise ValueError("Walked point escaped the surveyed line between the outer marks")
            rows.append(dict(role=side,name=name,hash=name_hash,xyz=decoded_point.tolist(),
                routeYawDegrees=yaw*360/65535,sourceHeadingDegrees=math.degrees(actor_heading)%360,
                headingQuantizationDegrees=math.degrees(heading_difference(math.radians(yaw*360/65535),actor_heading)),
                distanceInsideWiderEndMetres=min(distance_to_edge,span-distance_to_edge),
                firstPoseRootErrorMm=float(np.linalg.norm(mark-decoded_point)*1000)))
        # In round two the unreversed source changes roles, at a constant 180 degrees about this midpoint.
        next_heading=heading+math.pi
        next_origin=center-in_station(local.mean(axis=0),[0,0,0],next_heading)
        next_marks=[in_station(point,next_origin,next_heading) for point in local]
        swap_error=max(float(np.linalg.norm(mark-np.asarray(row["xyz"]))) for mark,row in zip(next_marks,reversed(rows)))
        if swap_error>.00001 or max(r["headingQuantizationDegrees"] for r in rows)>.003:
            raise ValueError("A fixed-side role swap changes the physical opening mark or heading")
        stations.append(dict(station=station,center=center.tolist(),openingWorldOrigin=origin.tolist(),
            openingYawRadians=heading,oppositeWorldOrigin=next_origin.tolist(),oppositeYawRadians=next_heading,
            widthMetres=width,oppositeRoleMarkErrorMm=swap_error*1000,marks=rows))
    after=codec["encode_routes"](old+sorted(additions))
    output=out/"nlab_routes.frt"
    with output.open("xb") as stream:stream.write(after)
    reopened=codec["read_routes"](output.read_bytes())
    if reopened!=old+sorted(additions) or codec["encode_routes"](reopened[:728])!=data:
        raise ValueError("Physical route inverse failed")
    record=dict(scope="Four new passive Command 1 starting routes on the existing two tested station centre lines.",
        sourceRouteHash=hashlib.sha256(data).hexdigest(),newRouteHash=hashlib.sha256(after).hexdigest(),
        originalRoutes=728,totalRoutes=len(reopened),allPriorRoutesExact=True,priorOrdinalsExact=True,
        originalWalkGeometrySource=parent_plan.as_posix(),routeNames=names.as_posix(),
        runtimeInstalled=False,nativeWalkVerified=False,stationFrame="FOX +Y-up. A fixed world basis per round, with no per-frame actor repositioning.",
        testedStationCentresReused=True,stations=stations)
    with (out/"COUNTER-APPROACHES.PRIVATE.json").open("x",encoding="utf8") as stream:
        json.dump(record,stream,indent=2,allow_nan=False)
    print(json.dumps({"routeCount":len(reopened),"widthM":width,"maxRoleSwapMarkErrorMm":max(s["oppositeRoleMarkErrorMm"] for s in stations),
        "largestYawQuantizationDegrees":max(r["headingQuantizationDegrees"] for s in stations for r in s["marks"]),
        "routeSha":record["newRouteHash"]}))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("route_codec","parent_frt","parent_plan","poses","names","out"):
        p.add_argument(key,type=Path)
    build(**vars(p.parse_args()))
