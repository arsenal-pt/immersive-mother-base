"""Compare two explicit mock position-reporting models on unchanged scene.21.

The common-origin replay is an instrumentation-only control for immutable R1.
The alternative reports the saved encoded punch/hold endpoint at callbacks.
It never substitutes a controller target and never changes production Lua.
"""
from pathlib import Path
import difflib
import hashlib
import json
import math
import runpy
import sys

sys.dont_write_bytecode = True
sys.stdout.reconfigure(encoding="utf-8")
D = Path(__file__).resolve().parent
ROOT = D.parent
N = ROOT.parent
MOD = N / "imb-training-crowd-focus-20261120/scene.21/core/GameDir/mod"
H = N / "imb-training-crowd-focus-20261120/shift-regression"
PIN = "8f89ef4c51da88393f582da231dc029efa7c1a52cea725ee86500d410c11070e"
base = runpy.run_path(str(ROOT / "Run-Scene21-Offmark.py"))
one, plain, save_new, sha = (base[x] for x in ("one", "plain", "save", "sha"))
def save(path,value):
    if path.exists():
        assert json.loads(path.read_bytes()) == value, ("existing immutable artifact differs", path)
        return
    save_new(path,value)
def lua_pairs(value):
    return value.items() if isinstance(value,dict) else enumerate(value,1)
def lua_get(value,key):
    return value[key] if isinstance(value,dict) else value[key-1]


def pinned(path, expected):
    assert sha(path) == expected, str(path)
    return json.loads(path.read_bytes())


def instrument(source):
    text = base["instrument"](source)
    text = one(text, "local original=GameObject.SendCommand", '''local function encodedEndpoint(rec)
 local v=assert(punch_root_oracle[rec.path],"missing saved root endpoint")
 local p=assert(rec.origin,"punch command lacks recorded origin");local y=assert(rec.yaw,"punch command lacks recorded yaw")
 local c,s=math.cos(y),math.sin(y)
 return{x=p.x+c*v[1]+s*v[3],y=p.y+v[2],z=p.z+c*v[3]-s*v[1]}
end
offmark.endpointReports={};offmark.preDrift={};offmark.nextHolds={};offmark.allReturnOrders={}
local original=GameObject.SendCommand''')
    text = one(text, "  if leaf then\n   local p=actors[id]", '''  if leaf then
   if not offmark.preDrift[slot]then
    local peers={}
    for _,r in ipairs(ends)do
     local rec=assert(played[r.command]);peers[#peers+1]={id=r.id,reported=point(actors[r.id]),encodedEndpoint=encodedEndpoint(rec),command=r.command,path=r.path,origin=rec.origin,yaw=rec.yaw}
    end
    offmark.preDrift[slot]=peers
   end
   local p=actors[id]''')
    text = one(text, ' local record={id=id,command=cmd.commandId,path=cmd.path,', ''' local record={origin=cmd.startPos and{x=cmd.startPos:GetX(),y=cmd.startPos:GetY(),z=cmd.startPos:GetZ()},yaw=cmd.startRot,id=id,command=cmd.commandId,path=cmd.path,''')
    text = one(text, ' assert(leaf.rehearsal==spec.scene,"wrong drill motion")', ''' assert(leaf.rehearsal==spec.scene,"wrong drill motion")
 if spec.scene=="punch_counter"and spec.hold and leaf.round==2 then
  offmark.nextHolds[id]={at=now,path=cmd.path,reportedBefore=point(actors[id]),startPos=cmd.startPos and{x=cmd.startPos:GetX(),y=cmd.startPos:GetY(),z=cmd.startPos:GetZ()},startRot=cmd.startRot,command=cmd.commandId}
 end''')
    text = one(text, " local v=apply(action,...)", ''' if action.kind=="move"and scene=="punch_counter"and moveKey and moveOrdinals[moveKey]>1 then
  offmark.allReturnOrders[#offmark.allReturnOrders+1]={id=id,at=now,route=route,routePoint=action.target.routePoint,before=before,target=point(action.target),classMoveOrdinal=moveOrdinals[moveKey]}
 end
 local v=apply(action,...)''')
    text = one(text, "  if cb and rec then", '''  if cb and rec then
   if rec.scene=="punch_counter"then
    local p=encodedEndpoint(rec);local before=point(actors[e.id]);local changed=position_report_model=="encoded_endpoint"
    if changed then actors[e.id].x=p.x;actors[e.id].y=p.y;actors[e.id].z=p.z end
    offmark.endpointReports[#offmark.endpointReports+1]={id=e.id,at=now,path=rec.path,round=rec.round,hold=rec.hold,origin=rec.origin,yaw=rec.yaw,encodedEndpoint=p,mockBefore=before,mockAfter=point(actors[e.id]),appliedToMock=changed}
   end''')
    return text


def vec(p):
    return [p[k] for k in ("x", "y", "z")]


def summarize(row, model):
    punch, = [t["terminal"] for t in row["terminals"] if t["terminal"].get("rehearsal") == "punch_counter" or isinstance(t["terminal"].get("rehearsal"), dict) and t["terminal"]["rehearsal"].get("technique") == "punch_counter"]
    pairs = []
    for i, p in enumerate(punch["pairSessions"], 1):
        last = p["last"]
        assert last["state"] == "FINISHED" and last["completedRounds"] == 4 and last["completedCycles"] == 2 and last["cleanupComplete"]
        pairs.append({"station": i, "rounds": last["completedRounds"], "cycles": last["completedCycles"], "cleanup": last["cleanupComplete"]})
    rows = []
    for slot, peers in lua_pairs(row["offmark"]["preDrift"]):
        for peer in peers:
            actor = peer["id"]
            shift = row["offmark"]["actors"].get(actor)
            requests = [x for x in row["offmark"]["allReturnOrders"] if x["id"] == actor]
            hold = lua_get(row["offmark"]["nextHolds"],actor)
            entry = {"actor": actor, "station": slot, "preDriftReported": peer["reported"], "encodedRoleEndpoint": peer["encodedEndpoint"],
                     "preDriftReportedVsEncodedMm": math.dist(vec(peer["reported"]), vec(peer["encodedEndpoint"])) * 1000,
                     "completedMotion": peer, "injectionVector": None,
                     "allOrdinaryReturnOrders": requests, "nextHoldRequested": hold}
            if shift:
                entry.update({"injectionVector": [shift["after"][k] - shift["before"][k] for k in ("x", "y", "z")],
                    "injectionMm": shift["shiftDistance"] * 1000, "ordinaryRouteTarget": shift["order"]["target"],
                    "route": shift["order"]["route"], "routePoint": shift["order"]["routePoint"], "providerRouteCommands": shift["nativeRouteCommands"],
                    "walkDistanceMm": sum(s["distance"] for s in shift["steps"]) * 1000,
                    "displacedAt": shift["at"], "walkOrderedAt": shift["order"]["at"], "arrivedAt": shift["arrivedAt"],
                    "heldAt": shift["heldAt"], "settledSeconds": shift["heldAt"] - shift["arrivedAt"],
                    "heldVsTargetMm": math.dist(vec(shift["heldPosition"]), vec(shift["order"]["target"])) * 1000})
                assert entry["providerRouteCommands"] == 1 and entry["settledSeconds"] >= .249 and entry["heldVsTargetMm"] <= 20.001
                if model == "encoded_endpoint":
                    assert abs(entry["walkDistanceMm"] - 120) < .02
            if model == "encoded_endpoint":
                assert entry["preDriftReportedVsEncodedMm"] < 1e-7
            rows.append(entry)
    assert len(rows) == 4
    return {"model": model, "pairs": pairs, "actors": sorted(rows, key=lambda x: x["actor"]), "classes": row["classes"],
            "positionModel": row["positionModel"], "native": False}


def main():
    assert sha(MOD / "nlab/NativeCqcTraining.lua") == PIN
    before = {str(p.relative_to(MOD)): sha(p) for p in MOD.rglob("*.lua")}
    assert len(before) == 21
    opening_path = N / "imb-cqc-facing-20261118/punch-screen/PUNCH-PAIR-CONTROLS.PRIVATE.json"
    return_path = N / "imb-cqc-return-20261118/RETURN-CONTROLS-R3.PRIVATE.json"
    seams_path = N / "imb-punch-command-seams-20261119/PUNCH-COMMAND-SEAMS.PRIVATE.json"
    opening = pinned(opening_path, "2f08e4ec666522073013752c793446bc7d71055d8388261cb7ab6a7bf47a9cf5")["actors"]
    returned = pinned(return_path, "c1ba52d6561d690c9e7b84fa4ce2c00c716614ec2937881206b1bb210d117c14")["actors"]
    seams = pinned(seams_path, "fbd96c2b75c40c7518f27a2eb0b5fae00774da8d8d8833e2c795b8e131136d28")
    assert seams["coordinateRule"].startswith("All readback positions")
    prefix_path = "/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_"
    endpoints = {prefix_path + "drill_lead.gani": returned["return_stagger"]["frames"][-1]["controls"][1],
                 prefix_path + "drill_partner.gani": returned["return_counter"]["frames"][-1]["controls"][1]}
    for name, role in [("hold_punch", "punch"), ("hold_recoil", "recoil")]:
        v = opening[role]["frames"][0]["controls"][1]
        endpoints[prefix_path + name + ".gani"] = [0, v[1], 0]
    save(D / "SAVED-ROOT-ENDPOINT-ORACLE.PRIVATE.json", {"endpoints": endpoints, "source": [{"path": str(p), "sha256": sha(p)} for p in [opening_path, return_path, seams_path]],
        "currentQualifiedBodies": seams["physicalBodies"], "scope": "Reused saved root controls and packed seam qualification. No new GANI/F32/rig/body decode. Holds retain Y and remove only their own horizontal first root."})
    original = (H / "Exercise-Shift-Cqc.lua").read_text(encoding="utf-8-sig")
    lua_source = instrument(original)
    (D / "Exercise-Position-Comparison.lua").write_text(lua_source, encoding="utf-8")
    (D / "FIXTURE-ONLY.diff").write_text("".join(difflib.unified_diff(original.splitlines(True), lua_source.splitlines(True), fromfile="retained/Exercise-Shift-Cqc.lua", tofile="test/Exercise-Position-Comparison.lua")), encoding="utf-8")
    facing = N / "imb-cqc-facing-20261118/Test-Cqc-Facing.lua"
    assert sha(facing) == "744094559e946754288633f3148b3b110d55a00e8a42d8da984a92945f0fcfdd"
    setup = facing.read_text(encoding="utf-8-sig").partition("local config=")[0]
    frames = (H / "Source-Motion-Frames.lua").read_text(encoding="utf-8-sig")
    routes = (H / "Source-Approach-Routes.lua").read_text(encoding="utf-8-sig")
    sys.path.insert(0, "G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/python-libs")
    from lupa.lua51 import LuaRuntime
    summaries = []
    for model in ("common_origin", "encoded_endpoint"):
        rt = LuaRuntime(unpack_returned_tuples=True)
        def read_module(name):
            assert Path(name).name == name and name.endswith(".lua")
            return (MOD / "nlab" / name).read_text(encoding="utf-8-sig")
        rt.globals().read_module = read_module
        rt.globals().read_provider = lambda: (MOD / "modules/NpcSoldiers.lua").read_text(encoding="utf-8-sig")
        rt.globals().read_frames = lambda: frames
        rt.globals().read_routes = lambda: routes
        rt.globals().scenario = "normal"
        rt.globals().position_report_model = model
        rt.globals().punch_root_oracle = rt.table_from(endpoints, recursive=True)
        raw_path=D/(model+"-RAW.PRIVATE.json")
        if raw_path.exists():
            raw=json.loads(raw_path.read_bytes())
            raw["offmark"]["actors"]={int(k):v for k,v in raw["offmark"]["actors"].items()}
        else:
            try:
                raw=plain(rt.execute(setup+lua_source))
            except Exception as exc:
                save(D/(model+"-FAILURE.PRIVATE.json"),{"error":str(exc),"diagnostic":plain(rt.globals().fixture_diagnostic)})
                raise
            save(raw_path,raw)
        if model == "common_origin":
            prior = json.loads((ROOT / "OFFMARK-RAW-SHIFT.PRIVATE.json").read_bytes())
            assert raw["commands"] == prior["commands"] and raw["providerEvents"] == prior["providerEvents"], "Diagnostics changed the original control run"
        summary = summarize(raw, model)
        save(D / (model + "-SUMMARY.PRIVATE.json"), summary)
        summaries.append(summary)
    after = {str(p.relative_to(MOD)): sha(p) for p in MOD.rglob("*.lua")}
    assert before == after
    save(D / "POSITION-REPORTING-COMPARISON.PRIVATE.json", {"controllerSHA256": PIN, "stageUnchanged21Lua": before == after,
        "models": summaries, "commonOriginControlCommandsExactlyReproduceR1": True,
        "changedOnlyMockPositionReportingAtCompletedPunchOrHoldCallbacks": True,
        "actualGameGetPositionContract": "UNKNOWN; neither mock case establishes it", "nativeGameplay": False,
        "sourceRootControlsReusedNotFreshlyDecoded": True})
    print(json.dumps({"controllerSHA256": PIN, "stageUnchanged21Lua": before == after,
        "models": [{"model": s["model"], "pairs": s["pairs"], "actors": [{k: a.get(k) for k in ["actor", "station", "preDriftReportedVsEncodedMm", "injectionMm", "walkDistanceMm", "settledSeconds", "providerRouteCommands"]} for a in s["actors"]]} for s in summaries]}, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(type(exc).__name__ + ": " + str(exc), file=sys.stderr)
        raise SystemExit(1)
