"""Read already validated graph records and inspect their untyped selector data."""
from collections import Counter,defaultdict
from pathlib import Path
import hashlib,json,struct

D=Path(__file__).resolve().parent
P=D.parent
pin="a0c67d6a72c3f0c81100b4b55272ae2db3d77b9f093c78cccef6effb8fbf4b37"
prior=(P/"STOCK-COUNTER-CLOCK-AND-PROP-CLOSED.PRIVATE.json").read_bytes()
assert hashlib.sha256(prior).hexdigest()==pin
receipt=json.loads(prior)
records=json.loads((P/"STOCK-COUNTER-GRAPH-REFERENCES.PRIVATE.json").read_bytes())
all_rows=[]
for ix,(a,source) in enumerate(zip(records["analysis"],receipt["graphResourcePools"],strict=True)):
    b=Path(source["graph"]["path"]).read_bytes()
    assert a["role"]==source["role"] and hashlib.sha256(b).hexdigest()==source["graph"]["sha256"]
    L=len(b)
    u=lambda p:struct.unpack_from("<I",b,p)[0]
    s=lambda p:struct.unpack_from("<i",b,p)[0]
    q=lambda p:struct.unpack_from("<Q",b,p)[0]
    target=source["clipLocalOrdinalInObservedRun"]
    poolStart,poolEnd=source["contiguousObservedPathCodeExtent"]
    words0={str(i):u(i) for i in range(16,52,4)}
    print(a["role"],"header",words0)
    print("near path run",[(j,b[j:j+8].hex()) for j in range(poolStart-64,poolStart+56,8)])
    print("last param",a["parameterHeaders"][-1])
    groups=defaultdict(list)
    matches=defaultdict(list)
    for g in a["graphHeaders"]:
        off=g["stateOffset"]
        n=g["stateCount"]
        for i in range(n):
            node=off+72*i
            count=u(node+8); connection=s(node+12)
            assert b[node+21:node+24]==b"\xa7"*3
            if not connection:continue
            for k in range(count):
                p=node+12+connection+44*k
                assert b[p+41:p+44]==b"\xa7"*3
                t=b[p]
                desc={"g":g["index"],"state":i,"stateAt":node,"blend":k,"blendAt":p,
                      "nodeType":t,"flags":b[p+2],"words":list(struct.unpack_from("<9I",b,p+4))}
                for key,loc in (("z4",p+4),("z36",p+36)):
                    val=s(loc)
                    if val==target:
                        matches[key+"ExactI32"].append(desc)
                    if val!=0 and 0<=loc+val<=L-24:
                        dest=loc+val
                        if dest==source["clipQwordOffset"]:
                            matches[key+"TypedRelativeToExactClip"].append(desc)
                        if key=="z4":
                            desc["z4RelativeFirst6"]=[u(dest+i) for i in range(0,24,4)]
                            desc["z4RelativeAt"]=dest
                            if target in desc["z4RelativeFirst6"]:
                                matches["z4RelativeFirst6"].append(desc)
                            if target in struct.unpack_from("<12H",b,dest):
                                matches["z4RelativeFirst12U16"].append(desc)
                        if key=="z36":
                            desc["z36RelativeFirst6"]=[u(dest+i) for i in range(0,24,4)]
                            desc["z36RelativeAt"]=dest
                            if target in desc["z36RelativeFirst6"]:
                                matches["z36RelativeFirst6"].append(desc)
                groups[t].append(desc)
    print("blends",[(kind,len(rows),[(i,len(set(q["words"][j] for q in rows))) for j,i in enumerate(range(4,40,4))]) for kind,rows in groups.items()])
    print("single few",json.dumps(groups[0][:6]))
    print("field hits",[(k,len(v),[(r["nodeType"],r["g"],r["state"],r["blend"],r["blendAt"],r.get("z4RelativeAt"),r.get("z36RelativeAt")) for r in v[:16]]) for k,v in matches.items()])
    all_rows.append({"role":a["role"],"targetOrdinal":target,"headerWords":words0,"selectorRecordCounts":{t:len(q) for t,q in groups.items()},
                     "candidatesByFieldTest":{k:{"count":len(v),"examples":v[:20]} for k,v in matches.items()},
                     "examplesPerNodeType":{k:v[:6] for k,v in groups.items()}})
out=D/"SELECTOR-FIELD-PROBE.PRIVATE.json"
with out.open("x",encoding="utf-8",newline="\n") as f:
    json.dump(all_rows,f,indent=2);f.write("\n")
print(hashlib.sha256(out.read_bytes()).hexdigest())
