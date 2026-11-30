"""Check common state tags and the limited descriptor/event fields for the two verified selectors."""
from collections import defaultdict
from pathlib import Path
import hashlib
import importlib.util
import json
import re
import struct

D=Path(__file__).resolve().parent
W=D.parent
def read(path, pin=None):
    data=path.read_bytes()
    h=hashlib.sha256(data).hexdigest()
    if pin: assert h==pin,path
    return data,{"path":str(path),"bytes":len(data),"sha256":h}
def document(path, pin):
    data,proof=read(path,pin)
    return json.loads(data),proof

links,linksProof=document(D/"COUNTER-SELECTOR-LINKS.PRIVATE.json","23eb93d42964d89fed2b59085967675beb567ad40475fd7305e69709b01cb729")
g,gProof=document(W/"STOCK-COUNTER-GRAPH-REFERENCES.PRIVATE.json","251e00269f5386094017c86197c21a2dd27dd0c1acb1a3415dba7110810b9c55")
ev,evProof=document(W/"ROLE-EVENT-AND-POINT-BINDINGS.PRIVATE.json","2a2b547bc3436d3b7ca8bf3b4552a1754f6199f4fbf4cbfaf9d3b9dcbcb0cc52")
initial,initProof=document(W/"STOCK-COUNTER-CLOCK-AND-PROP-CLOSED.PRIVATE.json","a0c67d6a72c3f0c81100b4b55272ae2db3d77b9f093c78cccef6effb8fbf4b37")
assert len(links)==2
shared_a=links[0]["directTargetSelectors"][0]["stateTag"]["rawValue"]
shared_b=links[0]["directTargetSelectors"][0]["stateSecondaryTag"]["rawValue"]
assert (shared_a,shared_b)==("0000a4f07bff231e","0000c504b17ab3d5")

new=[]
for bind,lay,proof in zip(links,g["analysis"],initial["graphResourcePools"],strict=True):
    role=bind["role"]
    assert role==lay["role"]==proof["role"]
    blob,artifact=read(Path(proof["graph"]["path"]),proof["graph"]["sha256"])
    U=lambda o:struct.unpack_from("<I",blob,o)[0]
    I=lambda o:struct.unpack_from("<i",blob,o)[0]
    Q=lambda o:struct.unpack_from("<Q",blob,o)[0]
    F=lambda o:struct.unpack_from("<f",blob,o)[0]
    own,=bind["directTargetSelectors"]
    assert own["stateTag"]["rawValue"]==shared_a and own["stateSecondaryTag"]["rawValue"]==shared_b
    state=own["stateRecordAt"];blend=own["blendAt"];clip=own["pathCodeAt"]
    n_states=0
    all_state_addresses={}
    all_blend_addresses={}
    actual_tag_destinations=set()
    exact_primary=[]
    exact_pair=[]
    counts=defaultdict(int)
    for graph in lay["graphHeaders"]:
        h0=graph["stateOffset"]
        for i in range(graph["stateCount"]):
            h=h0+72*i
            all_state_addresses[h]=(graph["index"],i)
            assert blob[h+21:h+24]==b"\xa7"*3
            n_states+=1
            a=Q(h+24+U(h+24)) if U(h+24) else None
            b=Q(h+68+U(h+68)) if U(h+68) else None
            for off in (24,68):
                if U(h+off):actual_tag_destinations.add(h+off+U(h+off))
            if a==int(shared_a,16):exact_primary.append([graph["index"],i,h])
            if (a,b)==(int(shared_a,16),int(shared_b,16)):exact_pair.append([graph["index"],i,h])
            if I(h+12)==0:continue
            cursor=h+12+I(h+12)
            for q in range(U(h+8)):
                at=cursor+44*q
                all_blend_addresses[at]=(graph["index"],i,q)
                if blob[at] in (0,9):
                    counts[str(U(at+24))]+=1
    assert exact_pair==[[own["g"],own["state"],state]]
    rcount=U(blend+24)
    d20=blend+20+I(blend+20)
    d28=blend+28+I(blend+28)
    assert d20==d28==own["descriptorAt"]+4
    assert rcount<=4 and 0<=d20<=len(blob)-4*rcount
    first,last=proof["contiguousObservedPathCodeExtent"]
    extra=[]
    for i in range(rcount):
        x=d20+4*i
        raw=U(x);relative=x+I(x)
        if relative in all_state_addresses:target={"kind":"exact state record start","id":all_state_addresses[relative]}
        elif relative in all_blend_addresses:target={"kind":"exact blend record start","id":all_blend_addresses[relative]}
        elif relative in actual_tag_destinations:target={"kind":"exact known state-tag target","raw":f"{Q(relative):016x}"}
        elif first<=relative<last and (relative-first)%8==0:target={"kind":"motion PathCode word","raw":f"{Q(relative):016x}"}
        else:target={"kind":"no exact supported record start"}
        extra.append({"offset":x,"rawUnsigned":raw,"rawSigned":I(x),"candidateRelativeAddress":relative,
                      "candidateOnly":target,"first8AtCandidate":blob[relative:relative+8].hex() if 0<=relative<=len(blob)-8 else None})
    assert U(state)==0 and U(state+8)==1 and U(blend+8)==0
    assert F(blend+32)==1.0 and int.from_bytes(blob[clip:clip+8],"little")==int(bind["targetCode"],16)
    new.append({"role":role,"graph":artifact,"virtualGraphPath":proof["virtualGraphPath"],
                 "stateTagMatchesInScene":exact_primary,"bothTagMatchesInScene":exact_pair,
                 "scopeCounts":{"stateNodes":n_states,"singleFamilyUnknownWordAtBlendPlus24":counts},
                 "selectorEvidence":own,
                 "stateAdjacentCountAt0":U(state),"stateBranchCountAt8":U(state+8),
                 "selectorLinkDescriptorCountAt8":U(blend+8),"templateUnknownI":F(blend+32),
                 "descriptorAddressReachedFromBlendPlus20And28":d20,
                 "untypedWordAtBlendPlus24":rcount,"locallyAssociatedExtraWordProbe":extra})

allTags={int(shared_a,16),int(shared_b,16)}
script_dir=Path(r"G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/motherbase-native/private/outdoor-rest/refine_check/00_dat/Assets/tpp/script/lib")
hutil=Path("E:/MGSV Modding/Tools/fox_engine_mtar_tools_blender/py_utilities/util_hashing_cityhash.py")
_,hp=read(hutil,"35374e649bfdc65da7728dd9de61a8328dacc1a18560425b4b5aef2f1b7ed2b2")
spec=importlib.util.spec_from_file_location("same_strcode",hutil)
h=importlib.util.module_from_spec(spec)
spec.loader.exec_module(h)
def hash48(s):
    v=h.city_hash_64_with_seeds(h._encode(s+"\0"),h._K2,(ord(s[0])<<16)|len(s))
    return v & ((1<<48)-1)
assert hash48("ExecCommand")&0xffffffff==595181585
assert hash48("VisibleModel")&0xffffffff==1040836537
matchtable=defaultdict(set)
dictionary=Path(r"C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e/motherbase-scene-asset-identification-20261118/weapon-handoff-check/player2-rig-index-check/fox/fox_dictionary.txt")
raw,dictionaryProof=read(dictionary,"ae64294ca7eb7ff2ae173c04d3a81f7ba3f891eb255353dc3c64b484eee8a434")
for line in raw.decode("utf-8-sig",errors="replace").splitlines():
    name=line.strip().split("\t")[-1]
    if name.isascii() and 0<len(name)<=255 and hash48(name) in allTags:
        matchtable[name].add("retained Fox dictionary")
localCode=[]
patterns=[f"{q:x}" for q in allTags]+[f"{q&0xffffffff:x}" for q in allTags]+[str(q) for q in allTags]+[str(q&0xffffffff) for q in allTags]+["snapcqc_s_cnt_knf","enemhag_s_cnt_knf"]
for leaf in ("TppPlayer.lua","TppEnemy.lua","TppMission.lua","TppMain.lua","TppDemo.lua","TppGimmick.lua","TppMbFreeDemo.lua"):
    path=script_dir/leaf
    data,proof=read(path)
    code=data.decode("utf-8-sig",errors="replace")
    direct=[i for i,line in enumerate(code.splitlines(),1) if any(s.lower() in line.lower() for s in patterns)]
    for val in re.findall(r'''["']([^"'\r\n]{1,160})["']''',code):
        if val.isascii() and hash48(val) in allTags:
            matchtable[val].add(leaf)
    proof["literalOrNumericLineHits"]=direct
    localCode.append(proof)
out={
  "sourceArtifacts":[initProof,linksProof,gProof,evProof,hp,dictionaryProof],
  "verifiedCommonTags":["0x"+shared_a,"0x"+shared_b],
  "boundedDictionaryOrScriptNames":{a:sorted(s) for a,s in matchtable.items()},
  "ownedRetainedLuaEventSearch":localCode,
  "roles":new,
  "caption":"Each role selects its own archive resource in the exact same pair of graph tags. Matching raw tag identities and selector dispatch are distinct from a timing or attachment contract."
}
p=D/"STOCK-COUNTER-SHARED-STATE-EVIDENCE.PRIVATE.json"
with p.open("x",encoding="utf-8",newline="\n") as f:
    json.dump(out,f,indent=2);f.write("\n")
print(hashlib.sha256(p.read_bytes()).hexdigest())
for rec in new:
    print(rec["role"],rec["stateTagMatchesInScene"],rec["bothTagMatchesInScene"],
          rec["scopeCounts"],rec["locallyAssociatedExtraWordProbe"])
print("resolved literals",out["boundedDictionaryOrScriptNames"])
print("Lua hit lines",[(Path(r["path"]).name,r["literalOrNumericLineHits"]) for r in localCode])
