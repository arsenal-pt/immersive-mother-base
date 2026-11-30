"""Check known MOG structures for typed references to the two exact motion PathCodes."""
from collections import defaultdict
from pathlib import Path
import hashlib
import json
import struct

D=Path(__file__).resolve().parent
src=D/"OWNED-MOTION-GRAPH-SLICES.PRIVATE.json"
assert hashlib.sha256(src.read_bytes()).hexdigest()=="28d34d1051184a075e6115fae6f88d135e0cfd9903e970e83fefc09d1f222b37"
cases=json.loads(src.read_bytes())["all"]
targets={0xfc526689df21b443:"player2",0xfc53f821133517d4:"soldier2"}
param_labels={2241582398:"AnimParamBinaryString list",408861599:"PlacementStaticTree"}
MOG_TEMPLATE="https://github.com/kapuragu/FoxEngineTemplates/blob/14e1396e109a81d99f96f6e873663c3a8e28a9ed/mog.bt"

def needle_locations(blob,n):
    out=[]
    start=0
    while (p:=blob.find(n,start))>=0:
        out.append(p);start=p+1
    return out

def inspect(meta):
    data=(D/meta["file"]).read_bytes()
    assert len(data)==meta["bytes"] and hashlib.sha256(data).hexdigest()==meta["sha256"]
    N=len(data)
    kword=lambda o: struct.unpack_from("<I",data,o)[0]
    sqword=lambda o: struct.unpack_from("<i",data,o)[0]
    qword=lambda o: struct.unpack_from("<Q",data,o)[0]
    hits={t:needle_locations(data,struct.pack("<Q",t)) for t in targets}
    reverse=defaultdict(list)
    unknown_rel=[]
    ranges=[]
    graphs=[]
    param_nodes=[]
    found_refs=[]
    def require(ok,label):
        if not ok:raise ValueError(label)
    def bound(o,n=1):
        require(isinstance(o,int) and 0<=o<=N-n, f"Range outside MOG {o}+{n}/{N}")
    def known_tag(o,label):
        bound(o,4)
        if kword(o)==0: return
        child=o+kword(o)
        bound(child,8)
        v=qword(child)
        reverse[child].append(label)
        if v in targets:
            found_refs.append({"target":targets[v],"value":hex(v),"readBy":label,"tagPointerAt":o,"receiverOffset":child})
    def candidate_rel(o,label,field):
        # Template explicitly leaves these fields unnamed. Only record exact
        # self-relative arithmetic matches for subsequent research.
        disp=sqword(o)
        q=o+disp
        for t,where in hits.items():
            if q in where and disp!=0:
                unknown_rel.append({"target":targets[t],"field":field,"from":label,"fieldAt":o,"rawSigned":disp,"landsAt":q})
    def walk_graphs():
        require(data[:15]==b"FOXMOTIONGRAPH\0" and data[15]==0xa7,"MOG format signature")
        require(data[26:28]==b"\xa7\xa7","MOG header padding")
        graph_count=kword(28); g_base=32+kword(32)
        require(0<graph_count<256,"MOG layer count")
        bound(g_base,56*graph_count)
        for g in range(graph_count):
            off=g_base+56*g
            require(data[off+5:off+8]==b"\xa7\xa7\xa7",f"Graph node {g} header padding")
            known_tag(off,f"g{g}.MaskName")
            state_count=kword(off+8)
            state_base=off+12+kword(off+12)
            bound(state_base,state_count*72)
            accesses=0
            g_stat={"index":g,"headerOffset":off,"layerCount":data[off+4],"stateOffset":state_base,
                    "stateCount":state_count,"blendDescriptors":0,"typedLinks":0}
            graphs.append(g_stat)
            ranges.append({"kind":"GraphStateNodes","graph":g,"range":[state_base,state_base+state_count*72]})
            for s in range(state_count):
                v=state_base+s*72
                require(data[v+21:v+24]==b"\xa7\xa7\xa7",f"g{g}.state{s} padding at {v}")
                prefix=f"g{g}.state{s}"
                known_tag(v+24,prefix+".Tag")
                known_tag(v+68,prefix+".UnknownStringP")
                for rel,field in ((4,"UnkAdjOffset"),(32,"UnknownOffsetG"),(40,"UnknownOffsetI"),
                                  (48,"UnknownOffsetK"),(56,"UnknownOffsetM"),(64,"UnknownOffsetO")):
                    candidate_rel(v+rel,prefix,field)
                n=kword(v+8); ptr=sqword(v+12)
                if not ptr:continue
                l_base=v+12+ptr
                bound(l_base,n*44)
                g_stat["blendDescriptors"]+=n
                for bi in range(n):
                    z=l_base+44*bi
                    require(data[z] in (0,1,2,3,4,5,6,7,9),f"g{g}.state{s}.blend{bi} unsupported type at {z}")
                    require(data[z+41:z+44]==b"\xa7\xa7\xa7",f"g{g}.state{s}.blend{bi} padding at {z}")
                    label=prefix+f".blend{bi}"
                    candidate_rel(z+4,label,"DataOffsetProbably")
                    candidate_rel(z+36,label,"UnknownJOffset")
                    cn=kword(z+8)
                    if cn==0:continue
                    a=z+12+kword(z+12)
                    bound(a,cn*8)
                    g_stat["typedLinks"]+=cn
                    for k in range(cn):
                        b=a+k*8
                        require(data[b+1:b+4]==b"\xa7\xa7\xa7",f"{label}.link{k} padding at {b}")
                        known_tag(b+4,label+f".link{k}.Tag")
    def walk_params():
        begin=48+kword(48)
        if kword(48)==0:return
        seen=set()
        while True:
            bound(begin,16)
            require(begin not in seen and len(seen)<40,"MOG param linked list cycle/limit")
            seen.add(begin)
            nex,shape,count,dataOff=struct.unpack_from("<4I",data,begin)
            ptr=begin+12+dataOff
            bound(ptr,0)
            label=param_labels.get(shape,"Unidentified parameter type")
            param_nodes.append({"headerOffset":begin,"nameHash":f"{shape:08x}","shape":label,
                                "declaredCount":count,"dataOffset":ptr,"nextHeaderDelta":nex})
            if shape==2241582398:
                bound(ptr,4*count)
                for j in range(count):
                    known_tag(ptr+4*j,f"Param@{begin}.Strings[{j}]")
            elif shape==408861599:
                bound(ptr,8*count)
                for j in range(count):
                    q=ptr+8*j; k=qword(q)
                    if k in targets:
                        found_refs.append({"target":targets[k],"value":hex(k),"readBy":f"Param@{begin}.PlacementStaticTree[{j}]",
                                           "tagPointerAt":None,"receiverOffset":q})
            if nex==0:break
            begin+=nex
    statuses=[]
    for name,fn in (("graphsAndKnownTags",walk_graphs),("knownParameterTypes",walk_params)):
        try:
            fn()
            statuses.append({"parser":name,"passed":True})
        except (ValueError,struct.error) as ex:
            statuses.append({"parser":name,"passed":False,"stoppedAt":str(ex)})
    nwords=[]
    for code, offsets in hits.items():
        for spot in offsets:
            word_before=[f"{qword(i):016x}" for i in range(max(0,spot-24),spot,8)]
            word_after=[f"{qword(i):016x}" for i in range(spot+8,min(N-7,spot+32),8)]
            matched_parameters=[]
            for node in param_nodes:
                if node["dataOffset"]==spot:matched_parameters.append(node["headerOffset"])
            nwords.append({"role":targets[code],"fullCode":hex(code),"byteOffset":spot,"priorThreeU64":word_before,
                           "nextThreeU64":word_after,"startsParamPayloadAtHeaders":matched_parameters,
                           "referencedByKnownTags":reverse[spot],
                           "containingSupportedStateRanges":[r for r in ranges if r["range"][0]<=spot<r["range"][1]]})
    return {"role":meta["role"],"logicalPath":meta["virtualPath"],"sha256":meta["sha256"],
            "formatVersionWord":kword(16),"knownStructures":statuses,"graphHeaders":graphs,
            "parameterHeaders":param_nodes,"decodedOwnOrPeerPathReferences":found_refs,
            "literalClipRecords":nwords,"unnamedFieldsLandingOnPathCode":unknown_rel,
            "note":"Typed name/reference hits are scoped to the template. Candidate arithmetic of its unnamed fields does not establish their meaning or a clock."}
out={"filenameTemplate":MOG_TEMPLATE,"templateBlobSha":"852efaa9d0613a195ae10eb4939a67615abc5168",
     "analysis":[inspect(s) for s in cases]}
p=D/"STOCK-COUNTER-GRAPH-REFERENCES.PRIVATE.json"
with p.open("x",encoding="utf-8",newline="\n") as f:
    json.dump(out,f,indent=2)
    f.write("\n")
print(hashlib.sha256(p.read_bytes()).hexdigest())
for j in out["analysis"]:
    print(j["role"],j["knownStructures"],j["graphHeaders"])
    print("params",j["parameterHeaders"])
    print("known",j["decodedOwnOrPeerPathReferences"])
    print("pathCodeRecord",j["literalClipRecords"])
    print("ambiguous",j["unnamedFieldsLandingOnPathCode"])
