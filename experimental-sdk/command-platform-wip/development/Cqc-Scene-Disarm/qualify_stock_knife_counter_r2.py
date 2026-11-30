"""Read archived Soldier2 and player knife-counter motion records without extraction."""
from pathlib import Path
import importlib.util
import hashlib
import ast
import json
import math
import struct

HERE=Path(__file__).resolve().parent
PARENT=Path(r"C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e/mb40pair")
SOURCE=Path(r"G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/motherbase-native/private/mtar-punch-combos-20261015/library/mtars")
PIN_SOLDIER="aa2204f1e453fcde568460a676c8cb44129a66177393d2cc8ef9f81834ef77cf"
ARCHIVES={
    "player2_cqc":("e75addc327f7602041f3e309317f5cc580be65189f31350bd9e3c45d1146aa85",94),
    "player2_resident":("18c4a35c524dcc46f19e712f61a261c94283720a0f119340cecc17eef37fc0d0",1285),
}
NAMES={
    "opponent":"/Assets/tpp/motion/SI_game/fani/bodies/enem/enemhag/enemhag_s_cnt_knf",
    "player":"/Assets/tpp/motion/SI_game/fani/bodies/snap/snapcqc/snapcqc_s_cnt_knf",
}

def module(n,path):
    spec=importlib.util.spec_from_file_location(n,path)
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

def sha(data):
    return hashlib.sha256(data).hexdigest()

v=module("stored_parent_writer",PARENT/"build_pair_alias_package_r2.py")
b=v.source()
man=json.loads((v.SOURCE/"SOURCES.json").read_bytes())
s=man["files"]["pathHashUtility"]
assert b.sha(s["path"])==s["sha256"]
calc=b.hash_utility(Path(s["path"]))
hashes={key:calc(val)&b.LOW52 for key,val in NAMES.items()}
pp=Path(r"C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e/motherbase-scene-asset-identification-20261118/010060-dd-technique-check/trace_d060_scene.py")
parse,=[n for n in ast.parse(pp.read_bytes()).body if isinstance(n,ast.FunctionDef) and n.name=="event_packet"]
CATS={3371498678:"Normal",2079928349:"ag",3342815349:"cc",2569337208:"fx",179473302:"sd",1455888052:"vo"}
EVENTS={877721620:"MTEV_AG_SYNC_L",3647133869:"MTEV_AG_SYNC_R",2051014260:"MTEV_FOOT_STOP_R",4246579437:"MTEV_FOOT_STOP_L",
        3689287927:"MTEV_FOOT_START_R",3049626829:"MTEV_FOOT_START_L",2122718581:"right_foot_ground",3453979597:"right_foot_leave",
        1190238672:"left_foot_ground",3446064903:"left_foot_leave",2416440354:"rattle_weapon",1532442511:"rattle_suit",312449893:"FX_CREATE_EFFECT_WITH_SKL"}
ctx={"struct":struct,"names_for":lambda n:None,"EVENTS":EVENTS}
exec(compile(ast.Module(body=[parse],type_ignores=[]),str(pp),"exec"),ctx)

def grouped(side,frames):
    fmt,n=struct.unpack_from("<II",side)
    assert fmt==201207030 and 1<=n<=16, ("header",fmt,n)
    offsets=list(struct.unpack_from("<"+"I"*n,side,8))
    assert offsets[0]==8+4*n and offsets==sorted(set(offsets)), offsets
    groups=[]
    for a,z in zip(offsets,offsets[1:]+[len(side)]):
        assert a%4==0 and a+8<=z, (a,z)
        obj=ctx["event_packet"](side[a:z],0)
        assert obj["category"] in CATS, obj["category"]
        label=CATS[obj["category"]]
        for e in obj["units"]:
            assert all(math.isfinite(x) for x in e["floats"]), label
            e["rawTimesOutsideFrameDomain"] = [pair for pair in e["rawTimes"] if any(y < -1 or y > frames+1 for y in pair)]
        groups.append({"group":label,"offset":a,"events":obj["units"]})
    return groups

def lookup(path,pin,total,names,exports=None):
    data=path.read_bytes()
    assert sha(data)==pin,path
    head,rows=b.parse_mtar_bytes(data)
    assert len(rows)==total,(path,len(rows))
    out={"path":str(path),"sha256":pin,"bytes":len(data),"header":head,"lookup":{}}
    for n in names:
        needle=hashes[n]
        found=[r for k,r in rows.items() if k&b.LOW52==needle]
        if not found:
            out["lookup"][n]={"pathCodeLow52":hex(needle),"present":False}
            continue
        row,=found
        off=row["tracksOffset"]
        frames=struct.unpack_from("<I",data,off)[0]
        entry={"logicalPath":NAMES[n]+".gani","fullPathCodeHex":hex(row["path"]),
               "present":True,"frames":frames,"row":row}
        body=data[off:off+row["ganiBytes"]]
        assert sha(body)==row["ganiSha256"]
        mtp_n=16*row["motionPointSize16"]
        mtp_off=off+16*row["motionPointOffset16"]
        inline=data[mtp_off:mtp_off+mtp_n]
        assert len(inline)==mtp_n
        if inline:
            entry["inlineMotionPoint"]={"offset":mtp_off,"bytes":len(inline),"sha256":sha(inline)}
        if row["eventsOffset"]:
            e_off=row["eventsOffset"]
            e_end=min([r["eventsOffset"] for r in rows.values() if r["eventsOffset"]>e_off]+[len(data)])
            assert 1<=e_end-e_off<=65536
            side=data[e_off:e_end]
            if exports is not None:
                for ext,ref in (("gani",body),("exchnk",inline),("enchnk",side)):
                    p=exports/(format(needle,"013x")+"."+ext)
                    existing=p.read_bytes()
                    assert ref.startswith(existing) and (ext=="enchnk" or ref==existing),p
                    entry[ext]={"path":str(p),"bytes":len(existing),"sha256":sha(existing)}
                    if ext=="enchnk":
                        side=existing
            entry["events"]={"offset":e_off,"bytes":len(side),"sha256":sha(side)}
            try:
                entry["events"]["grouped"]=grouped(side,frames)
            except (AssertionError,struct.error,ValueError) as err:
                entry["events"]["layoutStatus"]="UNVERIFIED_SEQUENCE_OR_SECTION_LAYOUT"
                entry["events"]["refusal"]=repr(err)
        out["lookup"][n]=entry
    return out

dict_path=Path(r"E:/MGSV Modding/Tools/MtarTool/MtarTool v0.2.7/mtar_dictionary.txt.release-original")
dict_pin="30c11a1f6478db700bdb7df5327ddf8a21bab35111c3aec01e84cf8572fad591"
assert b.sha(dict_path)==dict_pin
assert all(name.encode("ascii") in dict_path.read_bytes().splitlines() for name in NAMES.values())
out={
    "paths":NAMES,"nameDictionary":{"path":str(dict_path),"sha256":dict_pin},
    "semanticLimit":"Same-family key names alone cannot certify role pairing, a weapon handoff or ordinary Soldier2 attacker support.",
    "ordinarySoldier":lookup(Path("E:/MGSV Modding/Private-Trials/sc14/package/original/member.mtar"),
                            PIN_SOLDIER,1353,NAMES,PARENT/"m/m_mtar"),
    "namedPlayerArchives":{},
}
for key,(pin,n) in ARCHIVES.items():
    root=SOURCE/key
    files=list(root.rglob(key+".mtar"))
    assert 1<=len(files)<=3,(root,files)
    found=[p for p in files if b.sha(p)==pin]
    assert found,(root,files)
    p=sorted(found,key=lambda p:len(p.parts))[0]
    candidate=lookup(p,pin,n,["player"])
    out["namedPlayerArchives"][key]=candidate
    if candidate["lookup"]["player"]["present"]:
        break

def ordinary_events(record):
    return {(g["group"],e["nameHash"]):e for g in record["events"].get("grouped",[]) for e in g["events"]}

opponent=out["ordinarySoldier"]["lookup"]["opponent"]
player=out["namedPlayerArchives"]["player2_resident"]["lookup"]["player"]
assert player["present"] and opponent["frames"]==182 and player["frames"]==167
out["rejectedStrictTimeDomainAttempt"]={"path":"STOCK-KNIFE-COUNTER-LEAD.PRIVATE.json",
     "sha256":sha((HERE/"STOCK-KNIFE-COUNTER-LEAD.PRIVATE.json").read_bytes()),
     "reason":"Both structurally bounded tables contain raw one-byte end values of 255. Preserve rather than interpreting these as ordinary clip-frame end positions."}
e0,e1=ordinary_events(opponent),ordinary_events(player)
out["sharedExactEventHashRows"]=[{"group":g,"hash":f"{h:08x}","label":e0[g,h]["sourceFormatLabel"],
     "opponentTimes":e0[g,h]["rawTimes"],"playerTimes":e1[g,h]["rawTimes"]}
     for g,h in sorted(e0.keys() & e1.keys())]
out["rawFrameCountDifference"]=opponent["frames"]-player["frames"]

dest=HERE/"STOCK-KNIFE-COUNTER-LEAD-R2.PRIVATE.json"
with dest.open("x",encoding="utf-8") as f:
    json.dump(out,f,indent=2,allow_nan=False)
    f.write("\n")
print(sha(dest.read_bytes()))
print("shared exact event hashes",json.dumps(out["sharedExactEventHashRows"]))
for k,z in [("Soldier_common",out["ordinarySoldier"])]+list(out["namedPlayerArchives"].items()):
    print(k,z["path"])
    for n,x in z["lookup"].items():
        print(n,{k:x.get(k) for k in ("present","fullPathCodeHex","frames","pathCodeLow52")})
        if x["present"] and x.get("events"):
            v=x["events"]
            print("events",v.get("layoutStatus","PASS"),v.get("refusal"),[(u["group"],[(e["sourceFormatLabel"] or f'{e["nameHash"]:08x}',e["rawTimes"]) for e in u["events"]]) for u in v.get("grouped",[]) if u["group"] in ("Normal","ag","cc","fx")])
