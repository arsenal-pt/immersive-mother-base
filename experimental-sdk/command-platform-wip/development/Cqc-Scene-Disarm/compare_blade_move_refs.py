"""Test the 010040 blade MOVE track continuity on the existing source clock."""
from pathlib import Path
import importlib.util, hashlib, json, math

HERE = Path(__file__).resolve().parent
A = HERE.parent
def sha(data):
    return hashlib.sha256(data).hexdigest()
def exact(path, pin):
    b=path.read_bytes()
    assert sha(b)==pin,path
    return b
def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    obj=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj

meta=exact(A/"fpkd-companions/TARGET-BINDINGS-R2.PRIVATE.json","2c193d8892137d03ca3594093103f4f423b0e9eb4b76f6c729ac86cbfc0c5c62")
b=json.loads(meta)["scenes"]["010040"]
s=json.loads(exact(A/"r2"/b["source"]["structure"][0],b["source"]["structure"][1]))
cut=module("approved_010040_move",A/"010040-dd-pair-qualification/measure_dd_move_r2.py")
rdr=A/"gani-compatibility-check/compare_gani_layout.py"
exact(rdr,"6264bce7300ed7f596979a60cccf1ff6147a97fb99cc802da5a85d5ebd4941f4")
qmath=module("approved_dequant",rdr)
move={t["id"]:t for t in s["sand"]["tracks"]}
prop=[a for a in b["targets"] if a.get("moveTrackId") in {12,16,18,20}]
agents=[a for a in b["targets"] if a.get("moveTrackId") in {25,28,62,65}]
picked=prop+agents
assert len(prop)==4 and len(agents)==4
track_rows=[]
for a in picked:
    mov=a["moveTrackId"]
    unit,=move[mov]["units"]
    q,v=unit["segments"]
    assert (q["type"],q["componentBits"],v["type"],v["componentBits"])==(0,18,3,32)
    track_rows.append({"moveTrack":mov,"label":a["name"],"moveQuatId":q["id"],"moveVecId":v["id"],"skelSegmentIds":[]})

# Single nearest-root test around each authored blade cue. Include only
# descriptors with a cue or one selected before/after sample inside.
sample=[2480,2487,2490,2585,3150,3250,3265,3300,3397,3464,4053,4141,5384,7470,8055,8310,8791,8924]
stream=s["fsm"]["streamDescriptors"]
dsc=[e for e in stream if any(e["startFrame"]<=t<e["startFrame"]+e["frameCount"] for t in sample)]
assert len(dsc)<=len(sample)
cut.CAP=1024*1024
source=A/"r2/p51_010040_000_final.fsm"
i=source.stat()
assert i.st_size==31418368
with source.open("rb") as file:
    packets=[cut.segments(file,qmath,e,track_rows) for e in dsc]
z=source.stat()
assert (z.st_ino,z.st_size,z.st_mtime_ns)==(i.st_ino,i.st_size,i.st_mtime_ns)

def at(channel, t, base):
    key=channel["keys"]
    if key is None: return None
    if len(key)==1 or t<=key[0][0]:
        return cut.rebased(key[0],channel["flags"],base)
    if t>=key[-1][0]:
        return cut.rebased(key[-1],channel["flags"],base)
    for a,b in zip(key,key[1:]):
        if a[0]<=t<=b[0]:
            u=(t-a[0])/(b[0]-a[0])
            x=cut.rebased(a,channel["flags"],base)
            y=cut.rebased(b,channel["flags"],base)
            return [s+(r-s)*u for s,r in zip(x,y)]
    raise RuntimeError("No bracketed keys")

audits=[]
labels={x["moveTrack"]:x["label"] for x in track_rows}
for frame in sample:
    p,=[o for o in packets if o["start"]<=frame<o["start"]+o["frames"]]
    t=frame-p["start"]
    writes={m["moveTrack"]:at(m["channels"]["position"],t,p["globalBase"]) for m in p["moves"]}
    agents_world={o:writes[o] for o in (25,28,62,65) if writes[o] is not None}
    for prop_id in (12,16,18,20):
        x=writes[prop_id]
        if x is None: continue
        w=sorted([{"actor":labels[o],"move":o,"distance3D":math.dist(x,world),
                    "actorRoot":world} for o,world in agents_world.items()],key=lambda p:p["distance3D"])
        audits.append({"sample":frame,"prop":labels[prop_id],"propMove":prop_id,"propPosition":x,"nearestComparisonActorRoots":w})
out={"sourceFsmFromPriorExtraction":s["fsm"]["identityFromExtractReceiptSha256"],
     "sourceFsmPath":str(source),"selectedLogicalBytesWithVerifiedRawPacketHeaders":cut.READ, "frameSamples":sample,
     "sourceClock":"raw cinematic source samples", "probePurpose":"world MOVE proximity only with sampled translate interpolation; no hand, mesh visibility, rig, force, owner or attachment definition inferred",
     "selectedPropAndActorTracks":track_rows, "packets":packets, "samples":audits}
p=HERE/"010040-BLADE-MOVE-SAMPLES.PRIVATE.json"
with p.open("x",encoding="utf-8") as f:
    json.dump(out,f,indent=2)
    f.write("\n")
print(sha(p.read_bytes()),cut.READ)
for row in audits:
    near=[(x["actor"],round(x["distance3D"],3)) for x in row["nearestComparisonActorRoots"][:2]]
    print(row["sample"],row["propMove"],near)
