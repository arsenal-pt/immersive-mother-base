"""One current scene.21 regular-shift replay with a 12 cm drift at each punch station.

Only test hooks are added to the retained current Exercise-Shift-Cqc.lua.
The actual staged controller/provider/core are read-only. No animation payload,
archive, installed file, native game or operating-system state is inspected.
"""
from pathlib import Path
import difflib
import hashlib
import json
import math
import sys

sys.dont_write_bytecode = True
sys.stdout.reconfigure(encoding="utf-8")
D = Path(__file__).resolve().parent
N = D.parent
MOD = N / "imb-training-crowd-focus-20261120/scene.21/core/GameDir/mod"
H = N / "imb-training-crowd-focus-20261120/shift-regression"
PIN = "8f89ef4c51da88393f582da231dc029efa7c1a52cea725ee86500d410c11070e"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def plain(x):
    if hasattr(x, "items"):
        d = {k: plain(v) for k, v in x.items()}
        if d and all(isinstance(k, int) for k in d) and set(d) == set(range(1, len(d) + 1)):
            return [d[i] for i in range(1, len(d) + 1)]
        return d
    return x


def save(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(value, f, indent=2, allow_nan=False)
        f.write("\n")


def one(source, old, new):
    assert source.count(old) == 1, ("retained fixture hook changed", old[:80])
    return source.replace(old, new)


HOOK = '''
local offmark={events={},actors={},native=false}
local function dist(a,b)return math.sqrt((a.x-b.x)^2+(a.y-b.y)^2+(a.z-b.z)^2)end
local function offevent(kind,id,extra)
 local e={kind=kind,id=id,at=now};for k,v in pairs(extra or{})do e[k]=v end
 offmark.events[#offmark.events+1]=e;return e
end
local function acceptedRoundOne(id)
 local leaf,slot=leafFor(id)
 if not leaf or leaf.rehearsal~="punch_counter"then return nil end
 local byActor={}
 for _,r in pairs(played)do
  if r.scene=="punch_counter"and not r.hold and r.round==1 and r.slot==slot and r.deliveredAt then
   byActor[r.id]={id=r.id,command=r.command,path=r.path,issuedAt=r.issuedAt,deliveredAt=r.deliveredAt}
  end
 end
 local ends={};for _,r in pairs(byActor)do ends[#ends+1]=r end
 if #ends~=2 then return nil end
 return leaf,slot,ends
end
'''


def instrument(source):
    source = one(source, "local original=GameObject.SendCommand", HOOK + "\nlocal original=GameObject.SendCommand")
    source = one(source, "GameObject.SendCommand=function(id,cmd)", '''GameObject.SendCommand=function(id,cmd)
 if cmd.id=="GetPosition"and(id==1 or id==4)and not offmark.actors[id]then
  local leaf,slot,ends=acceptedRoundOne(id)
  if leaf then
   local p=actors[id];local before=point(p);local dx,dz=id==4 and .12 or -.072,id==4 and 0 or .096
   p.x=p.x+dx;p.z=p.z+dz
   offmark.actors[id]={id=id,station=slot,priorEnds=ends,at=now,before=before,after=point(p),shiftDistance=dist(before,p),steps={}}
   offevent("displacement",id,{station=slot,before=before,after=point(p),priorEnds=ends,phase=leaf.state,round=leaf.round})
  end
 end
 if cmd.id=="SetSneakRoute"and offmark.actors[id]and offmark.actors[id].order and not offmark.actors[id].heldAt then
  local r=offmark.actors[id];r.nativeRouteCommands=(r.nativeRouteCommands or 0)+1
  assert(cmd.route==r.order.route and cmd.point==r.order.routePoint,"provider route differs from ordinary return order")
  offevent("provider_SetSneakRoute",id,{route=cmd.route,point=cmd.point,position=point(actors[id])})
 end''')
    source = one(source, ' assert(leaf.rehearsal==spec.scene,"wrong drill motion")', ''' assert(leaf.rehearsal==spec.scene,"wrong drill motion")
 local drift=offmark.actors[id]
 if drift and spec.scene=="punch_counter"and leaf.round>=2 and not drift.heldAt then
  assert(spec.hold,"displaced soldier resumed full body without real settled hold")
  assert(drift.order and drift.arrivedAt and not arrivals[id],"hold before ordinary return arrival")
  assert(dist(actors[id],drift.order.target)<=.020001,"hold while off target")
  assert(now-drift.arrivedAt>=.249,"hold before ordinary settling interval")
  drift.heldAt=now;drift.heldPosition=point(actors[id]);drift.holdPath=cmd.path;drift.holdCommand=cmd.commandId
  offevent("first_return_hold",id,{position=point(actors[id]),target=drift.order.target,path=cmd.path,command=cmd.commandId,settledSeconds=now-drift.arrivedAt})
 end''')
    source = one(source, " local v=apply(action,...)", ''' local drift=offmark.actors[id]
 if drift and action.kind=="move"and scene=="punch_counter"and not drift.heldAt then
  assert(not drift.order,"duplicate off-mark return order")
  drift.order={at=now,route=route,routePoint=action.target.routePoint,target=point(action.target),from=before}
  offevent("ordinary_return_order",id,drift.order)
 end
 local v=apply(action,...)''')
    source = one(source, "  arrivals[id]={from=before,target=point(t),issuedAt=now,due=now+delay,scene=scene}", '''  arrivals[id]={from=before,target=point(t),issuedAt=now,due=now+delay,scene=scene}
  if offmark.actors[id]and offmark.actors[id].order and scene=="punch_counter"and not offmark.actors[id].heldAt then arrivals[id].offmarkReturn=true end''')
    source = one(source, "  local f=math.min(1,(now-m.issuedAt)/(m.due-m.issuedAt));local p=actors[id]", "  local f=math.min(1,(now-m.issuedAt)/(m.due-m.issuedAt));local p=actors[id];local offBefore=point(p)")
    source = one(source, "  if f==1 then if m.scene and approaches[id]then approaches[id].arrivedAt=now end;arrivals[id]=nil end", '''  if m.offmarkReturn then
   local r=offmark.actors[id];r.steps[#r.steps+1]={at=now,before=offBefore,after=point(p),distance=dist(offBefore,p)}
   if f==1 and not r.arrivedAt then r.arrivedAt=now;r.arrivedPosition=point(p);offevent("return_arrival",id,{position=point(p),route=r.order.route})end
  end
  if f==1 then if m.scene and approaches[id]then approaches[id].arrivedAt=now end;arrivals[id]=nil end''')
    source = one(source, "return{supported=available,classes=classes", "return{offmark=offmark,supported=available,classes=classes")
    return source


def main():
    assert sha(MOD / "nlab/NativeCqcTraining.lua") == PIN
    stage_before = {str(p.relative_to(MOD)).replace("\\", "/"): sha(p) for p in MOD.rglob("*.lua")}
    assert len(stage_before) == 21
    assert stage_before["modules/NpcSoldiers.lua"] == "44a3e768e5a8536560bf53d9bbf91591ab5ef69b2442425139cf934a8e5aab57"
    original = (H / "Exercise-Shift-Cqc.lua").read_text(encoding="utf-8-sig")
    fixture = instrument(original)
    (D / "Exercise-Shift-Offmark.lua").write_text(fixture, encoding="utf-8", newline="\n")
    (D / "OFFMARK-FIXTURE.diff").write_text("".join(difflib.unified_diff(original.splitlines(True), fixture.splitlines(True), fromfile="current/Exercise-Shift-Cqc.lua", tofile="test/Exercise-Shift-Offmark.lua")), encoding="utf-8")
    facing = N / "imb-cqc-facing-20261118/Test-Cqc-Facing.lua"
    assert sha(facing) == "744094559e946754288633f3148b3b110d55a00e8a42d8da984a92945f0fcfdd"
    prefix = facing.read_text(encoding="utf-8-sig").partition("local config=")[0]
    frames = (H / "Source-Motion-Frames.lua").read_text(encoding="utf-8-sig")
    routes = (H / "Source-Approach-Routes.lua").read_text(encoding="utf-8-sig")
    sys.path.insert(0, "G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/python-libs")
    from lupa.lua51 import LuaRuntime
    rt = LuaRuntime(unpack_returned_tuples=True)
    def read_module(name):
        assert Path(name).name == name and name.endswith(".lua")
        return (MOD / "nlab" / name).read_text(encoding="utf-8-sig")
    rt.globals().read_module = read_module
    rt.globals().read_provider = lambda: (MOD / "modules/NpcSoldiers.lua").read_text(encoding="utf-8-sig")
    rt.globals().read_frames = lambda: frames
    rt.globals().read_routes = lambda: routes
    rt.globals().scenario = "normal"
    try:
        row = plain(rt.execute(prefix + fixture))
    except Exception as exc:
        save(D / "FAILURE.PRIVATE.json", {"error": str(exc), "diagnostic": plain(rt.globals().fixture_diagnostic), "controllerSHA256": PIN})
        raise
    save(D / "OFFMARK-RAW-SHIFT.PRIVATE.json", row)
    stage_after = {str(p.relative_to(MOD)).replace("\\", "/"): sha(p) for p in MOD.rglob("*.lua")}
    assert stage_before == stage_after
    assert not row["native"] and row["fixtureDirectPerClassStartCalls"] == 0 and not row["prepareActivityCalls"]
    assert len(row["classes"]) == 4
    drift = row["offmark"]["actors"]
    assert set(map(int, drift)) == {1, 4}
    assert {a["station"] for a in drift.values()} == {1, 2}
    route_record = N / "mbkickroutes/verified/ROUTE-READBACK.PRIVATE.json"
    assert sha(route_record) == "61544141adc5f9348afdc41236a895a5339746ca165cb1c49a5cd556053647d4"
    route_rows = {r["name"]: r for r in json.loads(route_record.read_bytes())["routes"]}
    measurements = []
    for actor, rec in drift.items():
        assert abs(rec["shiftDistance"] - .12) < 1e-10
        assert rec["nativeRouteCommands"] == 1 and rec["heldAt"] >= rec["arrivedAt"] + .249
        assert len(rec["steps"]) >= 4
        assert math.dist(list(rec["heldPosition"].values()), list(rec["order"]["target"].values())) <= .020001
        actual_route = route_rows[rec["order"]["route"]]
        target = rec["order"]["target"]
        x, y, z = actual_route["decodedNode0XYZ"]
        xz_error = math.hypot(target["x"] - x, target["z"] - z)
        assert xz_error < .000002, ("route target not physical registered mark", actor, xz_error)
        measurements.append({"actor": int(actor), "station": rec["station"], "shiftMm": rec["shiftDistance"] * 1000,
            "priorEnds": rec["priorEnds"], "displacedAt": rec["at"], "walkOrder": rec["order"],
            "providerSetSneakRouteCount": rec["nativeRouteCommands"], "arrivalAt": rec["arrivedAt"],
            "arrivedPosition": rec["arrivedPosition"], "holdAt": rec["heldAt"], "holdPosition": rec["heldPosition"],
            "holdPath": rec["holdPath"], "settledSeconds": rec["heldAt"] - rec["arrivedAt"],
            "walkSteps": len(rec["steps"]), "simulatedWalkDistanceMm": sum(s["distance"] for s in rec["steps"]) * 1000,
            "maximumSimulatedStepMm": max(s["distance"] for s in rec["steps"]) * 1000,
            "routeTargetXZVsDecodedNode0Mm": xz_error * 1000, "routeTargetYVsDecodedNode0Mm": (target["y"] - y) * 1000})
    punch, = [t["terminal"] for t in row["terminals"] if t["terminal"].get("rehearsal") == "punch_counter" or isinstance(t["terminal"].get("rehearsal"), dict) and t["terminal"]["rehearsal"].get("technique") == "punch_counter"]
    assert punch["state"] == "FINISHED" and punch["cleanupComplete"]
    pair_metrics = []
    for i, p in enumerate(punch["pairSessions"], 1):
        last = p["last"]
        assert last["state"] == "FINISHED" and last["completedRounds"] == 4 and last["completedCycles"] == 2 and last["cleanupComplete"]
        pair_metrics.append({"station": i, "state": last["state"], "rounds": last["completedRounds"], "cycles": last["completedCycles"], "cleanup": last["cleanupComplete"]})
    sources = [H / "Exercise-Shift-Cqc.lua", H / "Source-Motion-Frames.lua", H / "Source-Approach-Routes.lua", facing, route_record]
    report = {"status": "CURRENT_SCENE21_BOTH_STATIONS_12CM_OFFMARK_WALK_PASSED", "controllerSHA256": PIN,
        "scenario": "One normal four-class shift; inject one 12 cm displacement after both real fixture round-1 punch callbacks at each station.",
        "pairMetrics": pair_metrics, "measurements": measurements, "classes": row["classes"], "updateCadence": row["updateCadence"],
        "ordinaryProvider": stage_before["modules/NpcSoldiers.lua"], "stageReadOnly21LuaSHA256": stage_before,
        "stageUnchangedAfter": stage_before == stage_after,
        "sources": [{"path": str(p), "sha256": sha(p)} for p in sources],
        "nativeGameplay": False, "positionModel": row["positionModel"],
        "limits": "Existing fake-engine route interpolation and position model only. Actual heading, feet, contact, native approach/turn remain unproved. No motion payloads read. Historical shared-session wrapper not rerun per root's narrowed instruction."}
    save(D / "SCENE21-OFFMARK-RESULT.PRIVATE.json", report)
    print(json.dumps({"status": report["status"], "pairMetrics": pair_metrics, "measurements": measurements}, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(type(exc).__name__ + ": " + str(exc), file=sys.stderr)
        raise SystemExit(1)
