"""Cross-check the actual Lua 5.1 station profile against reopened motions and routes."""
from pathlib import Path
import argparse
import hashlib
import json
import math
import struct
import sys


def sha(p):
    with p.open("rb") as source:
        return hashlib.file_digest(source,"sha256").hexdigest()


def check(condition,message):
    if not condition:
        raise ValueError(message)


def array(value):
    return [value[i] for i in range(1,len(value)+1)]


def xyz(value):
    return [value[k] for k in ("x","y","z")]


def same_f32(a,b):
    # Compare the actual game single-precision values represented by the two files.
    return len(a)==len(b) and struct.pack("<"+"f"*len(a),*a)==struct.pack("<"+"f"*len(b),*b)


def verify(lua_source, libraries, bank_path, coordinate_path, route_path, out):
    sys.path.insert(0,str(libraries))
    from lupa.lua51 import LuaRuntime
    check(sha(lua_source)=="b941472cea9fb0ad3ca61aacd9ae8db4526df31df19fbb913c9933c29e8b41c7","Numeric Lua data source")
    lua=LuaRuntime(unpack_returned_tuples=True)
    table=lua.execute(lua_source.read_text(encoding="utf8"))
    bank=json.loads(bank_path.read_bytes())
    coord=json.loads(coordinate_path.read_bytes())
    route=json.loads(route_path.read_bytes())
    check(sha(bank_path)==table["bankReceiptSHA256"] and bank["fpkSha256"]==table["privateBankSha256"],"Actor archive")
    check(sha(coordinate_path)==table["coordinatesSHA256"] and coord["frameKind"]=="section","Physical motion coordinates")
    check(table["approachesSHA256"]=="cf7fb71cacc733db20183f623cb2d8b53971b180f30037f1ef85b69d48b0cc5d" and
          sha(route_path)=="f322b6f71e8743e50868abd161c6f71196f0b10a08f8487abde61037d57e305e","Four route marks")
    check(table["optionalTransformOverrides"]=="omitted" and table["basis"]=="section-local-rigid" and
          not table["nativeAccepted"],"Profile scope")
    rows={r["name"]:r for r in coord["results"]}
    actions=array(table["actions"])
    check(array(table["frameIntervals"])==[185,203,230,96] and [a["frames"] for a in actions]==[185,203,230,96],
          "Four matching phase durations")
    check(table["rounds"]==4 and table["cycles"]==2,"Two alternating role cycles")
    ordered={"initiator":["counter","watch_a","watch_b","step_lead","ready_lead"],
             "receiver":["fall","recover_a","recover_b","step_partner","ready_partner"]}
    seen=set()
    for role,names in ordered.items():
        entries=[action[role] for action in actions]+[table["holds"][role]]
        for suffix,member in zip(names,entries):
            stem="ddwalk_"+suffix
            path="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_"+stem+".gani"
            r=rows[stem]
            check(member["path"]==path and member["frames"]==r["intervals"] and
                  member["bodySHA256"]==bank["newMotions"][path]==r["sha256"],"Actual role/phase bytes "+stem)
            check(same_f32(xyz(member["entry"]),r["entryLocalRoot"]) and xyz(member["entry"])==[0,0,0] and
                  same_f32(xyz(member["finish"]),r["exitLocalRoot"]) and
                  same_f32(array(member["entryRotation"]),r["entryLocalRotation"]) and
                  same_f32(array(member["exitRotation"]),r["exitLocalRotation"]),"Root keys "+stem)
            check(same_f32(xyz(member["sourceEntry"]),r["actor"]) and
                  same_f32([member["sourceEntryYawRadians"]],[r["actorYawRadians"]]),"Handoff frame "+stem)
            x,y,z,w=r["exitLocalRotation"]
            length=math.sqrt(x*x+y*y+z*z+w*w)
            x,y,z,w=(v/length for v in (x,y,z,w))
            exit_yaw=math.atan2(2*(x*z+w*y),1-2*(x*x+y*y))
            delta=member["exitYawRadians"]-exit_yaw
            check(abs(math.atan2(math.sin(delta),math.cos(delta)))<0.000002,"Terminal yaw "+stem)
            seen.add(path)
    check(seen==set(bank["newMotions"]),"Complete ten-path binding")
    stations=array(table["stations"])
    check(len(stations)==len(route["stations"])==2,"Two stations")
    for candidate,real in zip(stations,route["stations"]):
        check(candidate["station"]==real["station"],"Station ordinal")
        for mark,expected in zip(array(candidate["marks"]),real["marks"]):
            check(mark["hash"]==expected["hash"] and mark["name"]==expected["name"] and
                  array(mark["xyz"])==expected["xyz"] and mark["routeYawDegrees"]==expected["routeYawDegrees"],
                  "Same actual FRT point and heading")
    record=dict(scope="Independent Lua 5.1 profile readback",profileSha256=sha(lua_source),
                archiveReceipt=sha(bank_path),coordinateReceipt=sha(coordinate_path),routePackageReceipt=sha(route_path),
                exactPhysicalSinglePrecisionTransforms=True,tenSeparatedActionPaths=sorted(seen),fourRoutes=4,phaseIntervals=[185,203,230,96],
                roundCount=4,nativeObserved=False)
    with out.open("x",encoding="utf8") as stream:json.dump(record,stream,indent=2)
    print("Verified ten phase and hold aliases, both actor roots and four physical walk-in routes in Lua 5.1")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("lua_source","libraries","bank_path","coordinate_path","route_path","out"):
        p.add_argument(key,type=Path)
    verify(**vars(p.parse_args()))
