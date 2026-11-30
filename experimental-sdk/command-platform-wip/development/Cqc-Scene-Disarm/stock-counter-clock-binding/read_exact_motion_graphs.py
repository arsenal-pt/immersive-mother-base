"""Read the two source-backed owned motion graph members by exact byte extent."""
from pathlib import Path
import contextlib
import hashlib
import json
import struct

D=Path(__file__).resolve().parent
ROOT=Path(r"G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/motherbase-native/private/immersion")
def sha(b):
    return hashlib.sha256(b).hexdigest()
def scan(raw,needle):
    answer=[]
    pos=0
    while (pos:=raw.find(needle,pos))!=-1:
        answer.append(pos)
        pos+=len(needle)
        assert len(answer)<4000
    return answer

d=[
 ("player2","player2_resident_motion.fpk",10604000,"22a6a75782f1b80978e5990211700a5f75e7496c2550ddf56450aed8236501a3",
  "/Assets/tpp/motion/motion_graph/player2/TppPlayer2_layers.mog",297584,732872),
 ("soldier2","Soldier2Common.fpk",18968160,"7b44821cda5ecb657abb44fed05e856dbe99373cf7bfd53e9c1e126523d0be36",
  "/Assets/tpp/motion/motion_graph/soldier2/Soldier2_layers.mog",33024,320832)
]
strings={
    "playerClip":"snapcqc_s_cnt_knf",
    "soldierClip":"enemhag_s_cnt_knf",
    "prefix":"cnt_knf",
    "knifeLower":"knife",
    "cqcLower":"cqc",
    "exactCinematicBladeModel":"/Assets/tpp/weapon/bld/Scenes/bl00_main0_def.fmdl",
}
codes={"playerMotionFull":0xfc526689df21b443,"soldierMotionFull":0xfc53f821133517d4,
       "playerHashLow52":0x26689df21b443,"soldierHashLow52":0x3f821133517d4}
results=[]
for role,pack,source_size,pin,virtual,offset,size in d:
    path=ROOT/pack
    before=path.stat()
    assert before.st_size==source_size and 0<offset<offset+size<before.st_size
    hashc=hashlib.sha256()
    with path.open("rb") as f:
        while block:=f.read(1024*1024):
            hashc.update(block)
        assert hashc.hexdigest()==pin,path
        f.seek(offset)
        blob=f.read(size)
        assert len(blob)==size
    end=path.stat()
    assert (before.st_ino,before.st_size,before.st_mtime_ns)==(end.st_ino,end.st_size,end.st_mtime_ns)
    name=Path(virtual).name
    with (D/name).open("xb") as f:f.write(blob)
    results.append({"role":role,"archivePath":str(path),"archiveSha256":pin,"virtualPath":virtual,
                    "internalOffset":offset,"bytes":size,"sha256":sha(blob),"file":name,
                    "head32":blob[:32].hex(),
                    "exactAsciiOffsets":{label:scan(blob,text.encode("ascii")) for label,text in strings.items()},
                    "exactU64Offsets":{label:scan(blob,struct.pack("<Q",k)) for label,k in codes.items()}})
out=D/"OWNED-MOTION-GRAPH-SLICES.PRIVATE.json"
with out.open("x",encoding="utf-8",newline="\n") as f:
    json.dump({"selectedPayloadBytes":sum(p["bytes"] for p in results),"all":results,
               "method":"Recheck retained FPK identity, then copy only the two exact indexed MOG members. Raw substring observations require separate structural interpretation."},f,indent=2)
    f.write("\n")
print(sha(out.read_bytes()))
for row in results:
    print(row["role"],row["virtualPath"],row["bytes"],row["sha256"],row["head32"])
    print({**row["exactAsciiOffsets"],**row["exactU64Offsets"]})
