"""Independently prove the nested Single-family motion resource lookup on two owned graphs."""
from collections import Counter,defaultdict
from pathlib import Path
import hashlib,importlib.util,json,struct

D=Path(__file__).resolve().parent
P=D.parent
def load(p,h):
    raw=p.read_bytes()
    assert hashlib.sha256(raw).hexdigest()==h,p
    return json.loads(raw)
trace=load(P/"STOCK-COUNTER-CLOCK-AND-PROP-CLOSED.PRIVATE.json","a0c67d6a72c3f0c81100b4b55272ae2db3d77b9f093c78cccef6effb8fbf4b37")
graphs=load(P/"STOCK-COUNTER-GRAPH-REFERENCES.PRIVATE.json","251e00269f5386094017c86197c21a2dd27dd0c1acb1a3415dba7110810b9c55")["analysis"]
names={0xfc526689df21b443:"snapcqc_s_cnt_knf",0xfc53f821133517d4:"enemhag_s_cnt_knf"}
arr=[]
for check,layout in zip(trace["graphResourcePools"],graphs,strict=True):
    p=Path(check["graph"]["path"])
    b=p.read_bytes()
    assert hashlib.sha256(b).hexdigest()==check["graph"]["sha256"]
    first,last=check["contiguousObservedPathCodeExtent"]
    target=int(check["clipPathCode"],16)
    U=lambda o:struct.unpack_from("<I",b,o)[0]
    I=lambda o:struct.unpack_from("<i",b,o)[0]
    Q=lambda o:struct.unpack_from("<Q",b,o)[0]
    def tag(o):
        rel=U(o)
        if rel==0:return None
        t=o+rel
        assert 0<=t<=len(b)-8
        return {"referenceAt":o,"destination":t,"rawValue":f"{Q(t):016x}"}
    def follows(p):
        a=p+4
        y=a+I(a)
        if not 0<=y<=len(b)-4:return None
        d1=I(y)
        z=y+d1
        if first<=z<=last-8 and (z-first)%8==0:
            uid=Q(z)
            assert uid>>52==0xfc5
            return {"code":uid,"ordinal":(z-first)//8,
                    "blendFieldAt":a,"blendFieldSignedOffset":I(a),
                    "descriptorAt":y,"descriptorLeadingSignedOffset":d1,"pathCodeAt":z}
        return None
    counts=defaultdict(Counter)
    linked=defaultdict(list)
    state_details={}
    for block in layout["graphHeaders"]:
        g=block["index"]
        for si in range(block["stateCount"]):
            t=block["stateOffset"]+si*72
            assert b[t+21:t+24]==b"\xa7"*3
            sz=U(t+8)
            start=t+12+I(t+12)
            if I(t+12)==0:continue
            assert 0<=start<=len(b)-sz*44
            myrows=[]
            for bi in range(sz):
                v=start+44*bi
                assert b[v+41:v+44]==b"\xa7"*3
                z=b[v]
                counts[z]["total"]+=1
                resolved=follows(v)
                if resolved:
                    counts[z]["inPool"]+=1
                    row={"g":g,"state":si,"stateRecordAt":t,"stateTag":tag(t+24),
                         "stateSecondaryTag":tag(t+68),"blend":bi,"blendAt":v,
                         "blendNodeType":z,"blendFlags":b[v+2],"linkDescriptorCount":U(v+8),
                         "rawBlendUninterpretedWords":list(struct.unpack_from("<9I",b,v+4)),
                         "descriptor16Hex":b[resolved["descriptorAt"]:resolved["descriptorAt"]+16].hex(),
                         **resolved}
                    linked[resolved["code"]].append(row)
                    myrows.append({"branch":bi,"type":z,"clipPathCode":hex(row["code"]),"clipTableOrdinal":row["ordinal"]})
                else:
                    myrows.append({"branch":bi,"type":z,"pathCodeUnresolved":True})
            state_details[g,si]={"stateRaw72Hex":b[t:t+72].hex(),"selectorBranches":myrows}
    hits=linked.get(target,[])
    assert all(r["code"]==target and r["ordinal"]==check["clipLocalOrdinalInObservedRun"] and r["pathCodeAt"]==check["clipQwordOffset"] for r in hits)
    other=[]
    for c,j in linked.items():
        # Positive controls are independent stock PathCode words in the same
        # checked table reached by the very same numeric mechanism.
        row=j[0]
        if c!=target and row["blendNodeType"]==0 and len(other)<8:
            other.append({"code":hex(c),"type":0,"stateTag":row["stateTag"],
                          "selector":row["blendAt"],"descriptor":row["descriptorAt"],"pathnameOffset":row["pathCodeAt"]})
    assert len(other)==8
    out={"role":check["role"],"sourceGraph":p.name,"sourceGraphSha256":check["graph"]["sha256"],"pathPool":[first,last],
        "target":names[target],"targetCode":hex(target),"countsByBlendType":{kind:dict(c) for kind,c in counts.items()},
        "sameGraphPositiveControls":other,"resolvedResourceCount":len(linked),"directTargetSelectors":[{**row,
              "otherStateBranchChoices":state_details[row["g"],row["state"]]} for row in hits],
        "peerPathCodePresentAnyLinkedSelector":any(d in linked for d in names if d!=target),
        "interpretationLimit":"The second relative lookup reaches a verified PathCode pool word. Adjacent descriptor fields and state tags are preserved as bytes rather than assigned clock, sync or attach meanings."}
    arr.append(out)
dest=D/"COUNTER-SELECTOR-LINKS.PRIVATE.json"
with dest.open("x",encoding="utf-8",newline="\n") as f:
    json.dump(arr,f,indent=2);f.write("\n")
print(hashlib.sha256(dest.read_bytes()).hexdigest())
for row in arr:
    print(row["role"],row["countsByBlendType"],"unique encoded",row["resolvedResourceCount"])
    print("controls",row["sameGraphPositiveControls"][:4])
    for exact in row["directTargetSelectors"]:
        print("selector",json.dumps(exact))
    print("matches",len(row["directTargetSelectors"]))
