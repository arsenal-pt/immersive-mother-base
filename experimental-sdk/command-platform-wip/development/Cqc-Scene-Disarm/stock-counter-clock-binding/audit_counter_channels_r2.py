"""Correlate exact stored role metadata and only hash names from retained sources."""
from collections import defaultdict
from pathlib import Path
import hashlib
import importlib.util
import json
import re
import struct
import xml.etree.ElementTree as ET

D=Path(__file__).resolve().parent
CASE=Path(r"C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e/motherbase-scene-asset-identification-20261118/weapon-handoff-check")
P=Path(r"C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e/motherbase-scene-asset-identification-20261118/weapon-handoff-check/player2-rig-index-check")
K=Path(r"C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e/motherbase-scene-asset-identification-20261118/weapon-handoff-check/stock-counter-pose-check")
A=Path(r"C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e/motherbase-scene-asset-identification-20261118")
DD=Path(r"C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e/motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification")
N=Path(r"G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/motherbase-native")
def sha(data):
    return hashlib.sha256(data).hexdigest()
def read(path,expected=None):
    data=path.read_bytes()
    if expected: assert sha(data)==expected,path
    return data
def added(path,data):
    return {"path":str(path),"bytes":len(data),"sha256":sha(data)}

def pin_json(path,h):
    return json.loads(read(path,h))
x=pin_json(CASE/"STOCK-KNIFE-COUNTER-LEAD-R2.PRIVATE.json","563d2b972cd24ef66de3948a16bd586e6f61c4a3338062e695c6edc19b675390")
input_layer=pin_json(K/"COUNTER-INPUTS.PRIVATE.json","cbdf3b73dad5a3f98de2e8a94e6e109a9cd52c82ffa7d5cacc12e62b34ce3877")
prior=pin_json(P/"PLAYER2-COUNTERPART-CLOSED.PRIVATE.json","5af3af5885a950521d40838c1212cba60d03669f941b154e6688a169e7dc5c87")
j=pin_json(P/"PLAYER2-STOCK-RIG-BINDING.PRIVATE.json","33458857d8e2649ee1f714b52eea2bb3e8b581559942cc36e5760657b3376dbd")
dd=pin_json(DD/"DDS3-RIG-JOIN.PRIVATE.json","d4f92e666997e888fa4605fa786c456adc8c884e8b89d9189ec5048725b369b6")
motions={
   "soldier2":x["ordinarySoldier"]["lookup"]["opponent"],
   "player2":x["namedPlayerArchives"]["player2_resident"]["lookup"]["player"],
}

hash_backend=Path("E:/MGSV Modding/Tools/fox_engine_mtar_tools_blender/py_utilities/util_hashing_cityhash.py")
hash_pin="35374e649bfdc65da7728dd9de61a8328dacc1a18560425b4b5aef2f1b7ed2b2"
read(hash_backend,hash_pin)
spec=importlib.util.spec_from_file_location("accepted_strcode",hash_backend)
h=importlib.util.module_from_spec(spec)
spec.loader.exec_module(h)
def str48(text):
    seed1=h._u64((ord(text[0]) << 16) | len(text)) if text else 0
    return h.city_hash_64_with_seeds(h._encode(text+"\0"),h._K2,seed1) & ((1<<48)-1)
controls={"ExecCommand":595181585,"VisibleModel":1040836537,"MTEV_AG_SYNC_L":877721620,"rattle_weapon":2416440354,"right_foot_ground":2122718581}
assert all(h.strcode32(a)==b and str48(a)&0xffffffff==b for a,b in controls.items())
scene=pin_json(A/"fpkd-companions/TARGET-BINDINGS-R2.PRIVATE.json","2c193d8892137d03ca3594093103f4f423b0e9eb4b76f6c729ac86cbfc0c5c62")
target=next(a for a in scene["scenes"]["010060"]["targets"] if a.get("name")=="HM_hg03_main0_def1")
assert str48(target["name"])==int(target["hash64"],16),(target["hash64"],hex(str48(target["name"])))
sources=[]
candidates=defaultdict(set)
def append(name,tag):
    if 1<=len(name)<=255 and name.isascii() and not any(c in name for c in ("\x00","\r","\n")):
        candidates[name].add(tag)
dict_asset=P/"fox/fox_dictionary.txt"
data=read(dict_asset,"ae64294ca7eb7ff2ae173c04d3a81f7ba3f891eb255353dc3c64b484eee8a434")
sources.append(added(dict_asset,data))
for raw in data.decode("utf-8-sig",errors="ignore").splitlines():
    name=raw.strip()
    if "\t" in name:
        name=name.split("\t")[-1]
    append(name,"local Fox dictionary")
parts=[(P/"fpkd/sna0_main0_def_v00.parts.xml","dde6356419b59b0bafd17db231cfaea9d8d012f9cd5a8f639fbba718afbe364d"),
       (DD/"dds3_main0_def_v00.parts.xml",None)]
part_values={}
for path,pin in parts:
    body=read(path,pin)
    sources.append(added(path,body))
    xml=ET.fromstring(body)
    part_values[path.name]={}
    for node in xml.iter():
        if node.tag=="property":
            key=node.attrib.get("name","")
            if any(t in key.lower() for t in ("connectpoint","gamerig","model","skeleton","weapon","equip")) and node.findtext("value"):
                part_values[path.name].setdefault(key,[]).append(node.findtext("value"))
        if node.tag=="value":
            if node.text: append(node.text.strip(),path.name)
            if "key" in node.attrib: append(node.attrib["key"],path.name)
src=N/"private/outdoor-rest/refine_check/00_dat/Assets/tpp/script/lib"
script_code_paths=[]
for path in (src/"TppPlayer.lua",src/"TppEnemy.lua"):
    if not path.is_file():continue
    body=read(path)
    sources.append(added(path,body))
    text=body.decode("utf-8-sig",errors="replace")
    relevant=[]
    for i,line in enumerate(text.splitlines(),1):
        if re.search(r"cnt_knf|CQCThrow|EQP_WP_Knife|bl00_main0_def|MTEV_AG_SYNC|knife",line,re.I):
            relevant.append({"line":i,"matchingTerm":"stock knife-counter related","excerpt":line.strip()[:130]})
    script_code_paths.append({"source":path.name,"relatedLiteralLineHits":relevant[:20],"exactClipLiteralCount":len(re.findall(r"(?:snapcqc|enemhag)_s_cnt_knf",text))})
    for literal in re.findall(r'''["']([^'"\r\n]{1,200})["']''',text):
        append(literal,path.name)
for name in controls:append(name,"verified hash control")
for name in ("Normal","ag","cc","sd","vo","MTEV_AG_SYNC_R","left_foot_ground","rattle_suit","left_foot_leave","right_foot_leave"):
    append(name,"event template identifiers")
ends=[]
needed32=set()
needed48=set()
for kind,r in motions.items():
    for group in r["events"]["grouped"]:
        for e in group["events"]:
            needed32.add(e["nameHash"])
            needed48.update(int(v["storedHash"],16) for v in e["strings"])
for role in input_layer["selected"]:
    for row in role["actualMtpUnits"]:
        needed32.update(int(row[t],16) for t in ("nameHash","parentHash"))
m32=defaultdict(list)
m48=defaultdict(list)
for name,srcs in candidates.items():
    c=str48(name)
    if c in needed48:
        m48[c].append({"literal":name,"from":sorted(srcs)})
    if c&0xffffffff in needed32:
        m32[c&0xffffffff].append({"literal":name,"from":sorted(srcs)})

def bone_matches(id_,rig):
    return [b["boneIndex"] for b in rig["fmdlBoneHierarchy"] if int(b["nameHash64"],16)&0xffffffff==id_]
table={}
for side,r in motions.items():
    events=[]
    for group in r["events"]["grouped"]:
        for e in group["events"]:
            events.append({"category":group["group"],"eventHash":f'{e["nameHash"]:08x}',
                           "eventTemplateLabel":e["sourceFormatLabel"],"matchedEventLiterals":m32[e["nameHash"]],
                           "relativeClipRange":e["rawTimes"],"ints":e["ints"],"floats":e["floats"],
                           "strings":[{"id":v["storedHash"],"matchedLiterals":m48[int(v["storedHash"],16)]} for v in e["strings"]]})
    basis=dd if side=="soldier2" else j
    mtp=[]
    raw=input_layer["selected"][0 if side=="soldier2" else 1]
    for row in raw["actualMtpUnits"]:
        mtp.append({**row,"matchedPointName":m32[int(row["nameHash"],16)],
                    "matchedParentName":m32[int(row["parentHash"],16)],
                    "ownExactModelBoneIndicesForParent":bone_matches(int(row["parentHash"],16),basis)})
    body_frame_header=read(K/raw["body"]["file"],raw["body"]["sha256"])
    count=struct.unpack_from("<I",body_frame_header)[0]
    params=body_frame_header[5]
    assert count==r["frames"] and params<=16
    body_params=[{"hash":f"{n:08x}","float":v} for n,v in struct.iter_unpack("<If",body_frame_header[8:8+8*params])]
    table[side]={"miniHeaderFrames":count,"miniHeaderParams":body_params,"virtualMotionPath":r["logicalPath"],"bodyFrames":r["frames"],
                 "bodySHA":r["row"]["ganiSha256"],"ownedMotionPointOrEventFile":raw["motionPoint"],
                 "rawBodyModel":"DDS3" if side=="soldier2" else "normal fatigues Snake",
                 "boundMtp":mtp,"localEvents":events,"eventBlockData":{k:r["events"][k] for k in ("offset","bytes","sha256")}}

def units(role, categories):
    return [e for e in table[role]["localEvents"] if e["category"] in categories]
n0=units("soldier2",{"Normal","ag","cc"})
n1=units("player2",{"Normal","ag","cc"})
parameters=[{t["id"] for e in rm for t in e["strings"]} for rm in (n0,n1)]
shared_categories={}
for kind in ("Normal","ag","cc","sd","vo"):
    a=units("soldier2",{kind})
    b=units("player2",{kind})
    shared_categories[kind]={
         "soldierRows":len(a),"playerRows":len(b),
         "sharedOpcodeHashes":sorted({e["eventHash"] for e in a}&{e["eventHash"] for e in b}),
         "sharedLiteralParameterIDs":sorted({s["id"] for e in a for s in e["strings"]}&{s["id"] for e in b for s in e["strings"]})}
manifest={"sha":sha(Path(__file__).read_bytes()),"hashAlgorithm":added(hash_backend,hash_backend.read_bytes()),
          "controlsPassed":controls,"exact48BitNameWitness":target["name"],
          "scannedLiteralSources":sources,"numUniqueLiterals":len(candidates),
          "sourceBoundary":"Only names actually present in the retained dictionary, exact typed parts, and two retained Lua sources. Unique hash hits remain lexical evidence.",
          "compiledRoleTracks":table,"crossRoleEventAudit":shared_categories,
          "sharedNonSoundParameterIDs":sorted(parameters[0]&parameters[1]),
          "luaSourceSearch":script_code_paths,"partDescriptionFields":part_values}
result=D/"ROLE-EVENT-AND-POINT-BINDINGS.PRIVATE.json"
with result.open("x",encoding="utf-8",newline="\n") as f:
    json.dump(manifest,f,indent=2,allow_nan=False)
    f.write("\n")
print(sha(result.read_bytes()),len(candidates))
for side,row in table.items():
    print(side,"role points",[(m["nameHash"],m["parentHash"],m["matchedPointName"],m["matchedParentName"],m["ownExactModelBoneIndicesForParent"]) for m in row["boundMtp"]])
    print(side,"exact non-sound literal matches",[(e["eventHash"],e["relativeClipRange"],e["matchedEventLiterals"],
          [t["matchedLiterals"] for t in e["strings"]]) for e in units(side,{"Normal","ag","cc"}) if e["matchedEventLiterals"] or any(t["matchedLiterals"] for t in e["strings"])])
print("shared",shared_categories)
print("scripts",script_code_paths)
print("parts",part_values)
