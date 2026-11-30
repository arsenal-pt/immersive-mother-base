"""Read the named cinematic weapon events without reopening original archives."""
from collections import Counter
from pathlib import Path
import ast
import hashlib
import importlib.util
import json
import struct

HERE = Path(__file__).resolve().parent
A = HERE.parent
META = A / "fpkd-companions"
CAP = 1024 * 1024

def sha(data):
    return hashlib.sha256(data).hexdigest()

def load(path, expected):
    data = path.read_bytes()
    if sha(data) != expected:
        raise ValueError(f"Changed saved source: {path}")
    return json.loads(data)

scene_bind = load(META/"TARGET-BINDINGS-R2.PRIVATE.json",
                  "2c193d8892137d03ca3594093103f4f423b0e9eb4b76f6c729ac86cbfc0c5c62")["scenes"]
old = load(A/"010060-dd-technique-check/010060-CAST-ROOT-EVENTS.PRIVATE.json",
           "cb04a216f3c27655e078f53923067b7559d1a9253f66ee5d8d22ed3fbfcc9ece")
old_reader = A/"010060-dd-technique-check/trace_d060_scene.py"
module = ast.parse(old_reader.read_text(encoding="utf-8"))
ev_reader = [node for node in module.body if isinstance(node, ast.FunctionDef) and node.name == "event_packet"]
labels = [node for node in module.body if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "EVENTS" for t in node.targets)]
assert len(ev_reader) == len(labels) == 1
spec = importlib.util.spec_from_file_location("same_scene_literals", META/"bind_scene_targets_r2.py")
literal_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(literal_module)

def matches(s, name):
    if not name:
        return False
    tokens = ("hg03",) if s == "010060" else ("bl00", "knife")
    return any(t in name.lower() for t in tokens)

def hit_name(s, evt):
    return any(matches(s, x["sameSceneFOX2Name"]) for x in evt["strings"])

def brief(packet, event):
    return {"packetStart": packet["start"], "packetRawClockSeconds": packet["clockSource"],
            "evtType": event["sourceFormatLabel"], "evtTypeHash": f'{event["nameHash"]:08x}',
            "evtPayloadOffset": event["serializedOffset"], "times": event["rawTimes"],
            "ints": event["ints"], "floats": event["floats"], "strings": event["strings"]}

def classify_evt(s, packets, only):
    return [brief(p, e) for p in packets
            for e in (p["event"] or {}).get("units", [])
            if only(e)]

b = scene_bind["010040"]
f2 = META/"fox2-typed"/b["source"]["fox2"][0]
assert sha(f2.read_bytes()) == b["source"]["fox2"][1]
string_rows,_ = literal_module.read_literals(f2)
strings = {int(x["hash64"], 16):x["name"] for arr in string_rows.values() for x in arr}
ns = {"struct": struct, "names_for": strings.get}
exec(compile(ast.Module(body=labels+ev_reader,type_ignores=[]), str(old_reader), "exec"), ns)
S = load(A/"r2"/b["source"]["structure"][0], b["source"]["structure"][1])
fsm = A/"r2/p51_010040_000_final.fsm"
ident = fsm.stat()
stream = S["fsm"]["streamDescriptors"]
assert len(stream)==166
pos = [(e,16+e["eventsOffset"],e["bytes"]-16-e["eventsOffset"]) for e in stream if e["eventsOffset"]]
assert sum(n for _,_,n in pos) <= CAP
packets = []
with fsm.open("rb") as inp:
    for e, rel, n in pos:
        assert 8 <= n <= 96 * 1024 and 0 <= rel < e["bytes"]
        assert e["offset"] + rel + n <= ident.st_size
        inp.seek(e["offset"]+rel)
        block=inp.read(n)
        assert len(block)==n
        ev=ns["event_packet"](block,0)
        packets.append({"start":e["startFrame"],"clockSource":e["timeRaw"],
                        "count":e["frameCount"],
                        "blockRange":[e["offset"]+rel,n],"blockSha256":sha(block),"event":ev})
after=fsm.stat()
assert (after.st_mtime_ns,after.st_size,after.st_ino)==(ident.st_mtime_ns,ident.st_size,ident.st_ino)

def coverage(packets):
    return dict(Counter((e["sourceFormatLabel"] or f'unknown_0x{e["nameHash"]:08x}')
                        for p in packets for e in (p["event"] or {}).get("units",[])))

def refs(s):
    return [x for x in scene_bind[s]["targets"] if matches(s,x.get("name"))]

pistol = []
for packet in old["packets"]:
    sub = next(x for x in packet["poses"] if x["move"] == 34)
    if any(v["keys"] is not None for v in sub["root"].values()):
        pistol.append({k:packet[k] for k in ["start","count","clockSource","headSha"]})
assert len(pistol)==43 and pistol[0]["start"]==660 and pistol[-1]["start"]==3180

def command_other(s, packets):
    """Retain possible actor visibility transitions without treating them as prop ownership."""
    return classify_evt(s,packets,lambda e:e["sourceFormatLabel"]=="VisibleMesh")

out = {"sourceClock":"raw source sample frames, never mapped to linked upload or gameplay display",
       "originalBindingsFrom":str(META/"TARGET-BINDINGS-R2.PRIVATE.json"),
       "eventReaderSource":{"path":str(old_reader),"sha256":sha(old_reader.read_bytes())},
       "010040":{"fsmPath":str(fsm),"fsmIdentityFromPriorExtraction":S["fsm"]["identityFromExtractReceiptSha256"],
                  "fsmReReadBytes":sum(n for _,_,n in pos),"freshReadCap":CAP,
                  "typedScene":b["source"],"totalPacketDescriptors":len(stream),
                  "activeEventPackets":len(pos),"bindingTargets":refs("010040"),"eventCounts":coverage(packets),
                  "resolvedWeaponEvents":classify_evt("010040",packets,lambda e:hit_name("010040",e)),
                  "allVisibleMeshRecords":command_other("010040",packets),"retainedEventBlocks":[{
                     "start":p["start"],"range":p["blockRange"],"sha256":p["blockSha256"],
                     "unresolvedLiteralArguments":sum(v["sameSceneFOX2Name"] is None for e in p["event"]["units"] for v in e["strings"])} for p in packets]},
       "010060":{"savedReader":"010060-CAST-ROOT-EVENTS.PRIVATE.json",
                  "typedScene":scene_bind["010060"]["source"],"bindingTargets":refs("010060"),
                  "eventCounts":coverage(old["packets"]),"move34StoredPackets":pistol,
                  "resolvedWeaponEvents":classify_evt("010060",old["packets"],lambda e:hit_name("010060",e)),
                  "allVisibleMeshRecords":command_other("010060",old["packets"])}}
dest=HERE/"SCENE-WEAPON-EVENTS.PRIVATE.json"
with dest.open("x",encoding="utf-8") as f:
    json.dump(out,f,indent=2)
    f.write("\n")
print(sha(dest.read_bytes()))
for scene in ("010040","010060"):
    v=out[scene]
    print(scene,v.get("fsmReReadBytes"),v.get("activeEventPackets"),v["eventCounts"])
    for row in v["bindingTargets"]:
        print("target",row["name"],row["skelTrackId"],row["moveTrackId"],row["typedFields"])
    for evt in v["resolvedWeaponEvents"]:
        names=[x["sameSceneFOX2Name"] or x["storedHash"] for x in evt["strings"]]
        print("event",evt["evtType"],evt["times"],evt["ints"],names)
    print("mesh around blade",[(x["times"],x["ints"],[n["sameSceneFOX2Name"] or n["storedHash"] for n in x["strings"]]) for x in v["allVisibleMeshRecords"]])
