"""Test the local extra-selector pointer-chain hypothesis without assigning field semantics."""
from pathlib import Path
import hashlib,json,struct
from collections import Counter

D=Path(__file__).resolve().parent
P=D.parent
def data(p,h):
    b=p.read_bytes()
    assert hashlib.sha256(b).hexdigest()==h
    return b

groups=json.loads(data(D/"STOCK-COUNTER-SHARED-STATE-EVIDENCE.PRIVATE.json","c5effbef7fe096ceeb57ed77c6ded621d5fc93633cec3c9c9e6c6ab2012f6e9c"))["roles"]
template=json.loads(data(P/"STOCK-COUNTER-GRAPH-REFERENCES.PRIVATE.json","251e00269f5386094017c86197c21a2dd27dd0c1acb1a3415dba7110810b9c55"))["analysis"]
mtp=json.loads(data(P/"ROLE-EVENT-AND-POINT-BINDINGS.PRIVATE.json","2a2b547bc3436d3b7ca8bf3b4552a1754f6199f4fbf4cbfaf9d3b9dcbcb0cc52"))["compiledRoleTracks"]
out=[]
for role,layer in zip(groups,template,strict=True):
    s=role["role"]
    assert s==layer["role"]
    b=data(Path(role["graph"]["path"]),role["graph"]["sha256"])
    def u(o):return struct.unpack_from("<I",b,o)[0]
    def i(o):return struct.unpack_from("<i",b,o)[0]
    def q(o):return struct.unpack_from("<Q",b,o)[0]
    point_ids={int(t["nameHash"],16) for t in mtp[s]["boundMtp"]}
    point_ids.update(int(t["parentHash"],16) for t in mtp[s]["boundMtp"])
    event_ids={int(t["eventHash"],16) for t in mtp[s]["localEvents"]}
    operands={int(v["id"],16) for t in mtp[s]["localEvents"] for v in t["strings"]}

    def sample(blend):
        n=u(blend+24)
        if n==0:return []
        assert 1<=n<=3
        anchor=blend+20+i(blend+20)
        if anchor!=blend+28+i(blend+28):return None
        result=[]
        for wing in range(2):
            f=anchor+4*wing
            if not 0<=f<=len(b)-4:return None
            p=f+i(f)
            if not 0<=p<=len(b)-n*4:return None
            cells=[]
            for j in range(n):
                a=p+4*j
                v=a+i(a)
                if not 0<=v<=len(b)-12:return None
                raw48=q(v)&0xffffffffffff
                words=list(struct.unpack_from("<3I",b,v))
                cells.append({"listWordAt":a,"relativeDestination":v,
                              "destinationRaw12Hex":b[v:v+12].hex(),"destinationWords":words,
                              "exactKnownPointOrEventU32Words":[f"{w:08x}" for w in words if w in point_ids or w in event_ids],
                              "exactKnownEventParameter48":f"{raw48:012x}" if raw48 in operands else None})
            result.append({"descriptorWordAt":f,"listAt":p,"elements":cells})
        return result

    totals=Counter()
    controls=[]
    checked=role["selectorEvidence"]["blendAt"]
    for h in layer["graphHeaders"]:
        for idx in range(h["stateCount"]):
            state=h["stateOffset"]+72*idx
            if i(state+12)==0:continue
            start=state+12+i(state+12)
            for j in range(u(state+8)):
                c=start+44*j
                if b[c] not in (0,9) or u(c+24)==0:continue
                totals["nonZeroWordAtPlus24"]+=1
                r=sample(c)
                if r is None:totals["nestedOffsetsDoNotFit"]+=1
                else:
                    totals["nestedOffsetsWithinBounds"]+=1
                    if len(controls)<4 and c!=checked:
                        controls.append({"selector":c,"rawWordAtPlus24":u(c+24),"result":r})
    out.append({"role":s,"hypothesisAcrossSingleAndSingle2":dict(totals),
                "selectedSelector":checked,"selectedRawWord":u(checked+24),
                "selectedCandidateExtraDescriptorLists":sample(checked),"illustrativeSameGraphControls":controls,
                "interpretation":"Range-validated arithmetic candidate for unknown metadata. This does not imply known parameter, owner, reference frame or clock semantics."})
p=D/"SELECTOR-EXTRA-DESCRIPTOR-PROBE.PRIVATE.json"
with p.open("x",encoding="utf-8",newline="\n") as f:
    json.dump(out,f,indent=2);f.write("\n")
print(hashlib.sha256(p.read_bytes()).hexdigest())
for x in out:
    print(x["role"],x["hypothesisAcrossSingleAndSingle2"],x["selectedCandidateExtraDescriptorLists"])
