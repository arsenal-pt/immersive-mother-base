"""Stage only two pinned motion bodies, sidecars and their exact CommonInfo."""
from pathlib import Path
import hashlib
import json
import struct

ROOT=Path(__file__).resolve().parent
P=ROOT.parent
REF=P/"DISARM-SOURCE-CHECK.PRIVATE.json"
R2=P/"STOCK-KNIFE-COUNTER-LEAD-R2.PRIVATE.json"
def sha(data):
    return hashlib.sha256(data).hexdigest()
def read(path,pin):
    data=path.read_bytes()
    assert sha(data)==pin,path
    return data
def dump(path,data):
    with path.open("xb") as f:
        f.write(data)
    return {"file":path.name,"bytes":len(data),"sha256":sha(data)}

check=json.loads(read(REF,"1956d07de89d28a105036e404c4e87d9923c4cba20d4ee8cc949af0653d61e88"))
stock=json.loads(read(R2,"563d2b972cd24ef66de3948a16bd586e6f61c4a3338062e695c6edc19b675390"))
roles={"soldier":stock["ordinarySoldier"],"player":stock["namedPlayerArchives"]["player2_resident"]}
result={"sourceIdentity":str(REF),"selected":[]}
for i,(role,sp) in enumerate(roles.items()):
    key=("opponent","player")[i]
    expected=check["stockMembers"][i]
    assert sp["sha256"]==expected["archiveSha256"]
    src=Path(sp["path"])
    data=read(src,sp["sha256"])
    h=sp["header"]
    row=sp["lookup"][key]["row"]
    o=row["tracksOffset"]
    body=data[o:o+row["ganiBytes"]]
    assert sha(body)==expected["bodySha256"] and len(body)==expected["bodyBytes"]
    pts=expected["motionPoint"]
    m=data[pts["offset"]:pts["offset"]+pts["bytes"]]
    assert sha(m)==pts["sha256"]
    raw_header=struct.unpack_from("<iIHBBIB3s",m)
    units,segs,idx,unk,kind,count,scale,pad=raw_header
    assert 0<units<=32 and segs<=256 and count==expected["frames"] and pad==b"\0"*3
    uoff=list(struct.unpack_from(f"<{units}I",m,20))
    descriptors=[]
    for pos in uoff:
        name,n,flags,pad=struct.unpack_from("<IBBH",m,pos)
        assert pad==0 and n<=10
        values=[]
        for segment in range(n):
            q=pos+8+8*segment
            rel,ms,tp,bits=struct.unpack_from("<ihBB",m,q)
            location=q+rel if rel else None
            assert location is None or 0<=location<len(m)
            values.append({"id":ms,"type":tp&15,"nextOffsetCode":tp>>4,"bits":bits,"dataOffset":location})
        descriptors.append({"nameHash":f"{name:08x}","flags":flags,"segments":values})
    assert sum(len(d["segments"]) for d in descriptors)==segs
    co=h["commonInfoOffset"]
    p=co
    nodes=[]
    mapping={}
    for _ in range(4):
        kind,size,next_offset,unused=struct.unpack_from("<4I",data,p)
        assert kind in (1337830127,999978884,2447659851),hex(kind)
        assert 0<size<8192 and unused==0,size
        block=data[p+16:p+16+size]
        assert len(block)==size
        nodes.append({"nameHash":f"{kind:08x}","bytes":size,"offset":p,"sha256":sha(block),
                      "nextNodeOffset":next_offset})
        if kind==999978884:
            n,=struct.unpack_from("<I",block)
            assert 0 < n <= 64 and 4+n*8<=size, (role,n,size,h["motionPointUnitCount"])
            for a,b in struct.iter_unpack("<2I",block[4:4+n*8]):
                mapping[f"{a:08x}"]=f"{b:08x}"
        if next_offset==0:
            end=p+16+size
            break
        assert next_offset>=16 and next_offset<8192
        p+=next_offset
    else:
        raise ValueError("CommonInfo did not close")
    assert 0 < len(mapping) <= 64
    for pt in descriptors:
        assert pt["nameHash"] in mapping,pt
        pt["parentHash"]=mapping[pt["nameHash"]]
    common=data[co:end]
    result["selected"].append({"role":role,"archive":sp["path"],"archiveSha256":sp["sha256"],"frameCount":count,
        "archiveMotionPointUnitCount":h["motionPointUnitCount"],"layoutTrackCount":h["trackCount"],"layoutSegmentCount":h["segmentCount"],"motionPointStoredScale":scale,
        "body":dump(ROOT/(role+".gani"),body),"common":dump(ROOT/(role+".trk"),common),
        "motionPoint":dump(ROOT/(role+".exchnk"),m),"actualMtpUnits":descriptors,
        "availableMtpNameParentMap":mapping,"commonNodes":nodes})
dest=ROOT/"COUNTER-INPUTS.PRIVATE.json"
dump(dest,(json.dumps(result,indent=2)+"\n").encode("utf-8"))
print(sha(dest.read_bytes()))
for item in result["selected"]:
    print(item["role"],item["layoutTrackCount"],item["layoutSegmentCount"],item["motionPointStoredScale"])
    print(item["availableMtpNameParentMap"])
    print(item["actualMtpUnits"])
