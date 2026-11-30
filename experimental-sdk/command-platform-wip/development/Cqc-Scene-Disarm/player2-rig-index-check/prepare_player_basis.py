"""Prepare the exact normal-fatigues Player2 pose basis from pinned local assets."""
from pathlib import Path
import ast
import hashlib
import json
import math
import struct
import xml.etree.ElementTree as ET

D=Path(__file__).resolve().parent
previous=Path(r"C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e/motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification")
def sha(data):
    return hashlib.sha256(data).hexdigest()
def pin(path,expected):
    data=path.read_bytes()
    assert sha(data)==expected,path
    return data
def carried(path):
    return {"path":str(path),"bytes":path.stat().st_size,"sha256":sha(path.read_bytes())}

contents=pin(D/"plparts_normal.fpk","0fe61f1021813b8a724d93110eff2c40b1569cd1e693b53d93e717658ccd4cb6")
details=pin(D/"plparts_normal.fpkd","e21acf4301c648673684b59703878cde1e4d7eb7ca625017459880171283cb98")
part_path=D/"fpkd/sna0_main0_def_v00.parts"
parts=pin(part_path,"7ea90d58936f7a0bfa27935c9aed58e6b9fbdd62793c4f7b9a827aea0bfac878")
assert parts==details[2896:2896+31888]
xml=part_path.with_suffix(".parts.xml")
values=[]
for model in ET.parse(xml).findall(".//entity[@class='ModelDescription']"):
    values.append({p.attrib["name"]:p.findtext("value") for p in model.findall("staticProperties/property")})
model,=[r for r in values if r["modelFile"]=="/Assets/tpp/chara/sna/Scenes/sna0_main0_def.fmdl"]
assert model["gameRigFile"]=="/Assets/tpp/rig/frig/human_finger.frig"
assert model["helpBoneFile"]=="/Assets/tpp/chara/sna/Scenes/sna0_main0_def.frdv"
fmdl=contents[720:720+287520]
frdv=contents[297584:297584+5696]
assert sha(fmdl)=="9f06e0cd4e7a97bcba0884d8b27f6986ecba91d5f1a7f69ee64abf30ef7ac009"
assert sha(frdv)=="22f2a52857888c90d6fa92ce82d31ad6328522ce3c8ecfb95fa3515bf9f07d51"
stock=Path(r"C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e/motherbase-cutscene-training-20261026/selected-cinematic-packages-01/f30050_d000.fpk")
stock_fpk=pin(stock,"a81a2bd05a5dfa009335b238e5c0df6b7084f359bb39de06aa22be23abd95682")
idx=stock.with_suffix(".fpk.index.jsonl")
ix=[json.loads(row) for row in idx.read_bytes().splitlines()]
rig,=[r for r in ix if r.get("name")==model["gameRigFile"]]
assert rig["offset"]==3696 and rig["declared_size"]==2648
frig=stock_fpk[3696:3696+2648]
assert sha(frig)=="634c585c6b04c8d3b6118e72c4f4112c3385e927132977c96295095c5ff9d183"

# Reuse the established exact FMDL/FRIG readers. Only the previous DDS3
# fixture's fixed bone count is scoped to the supported model bound here.
prior=previous/"join_dds3_rig.py"
base=prior.read_text(encoding="utf-8")
funcs=[node for node in ast.parse(base).body if isinstance(node,ast.FunctionDef) and node.name in ("fmdl_bones","frig_bones")]
assert len(funcs)==2
text="\n\n".join(ast.get_source_segment(base,node) for node in funcs)
assert text.count("count==96")==1
text=text.replace("count==96","0<count<=256")
module={"struct":struct}
exec(compile(text,str(prior),"exec"),module)
bones=module["fmdl_bones"](fmdl)
rig_info=module["frig_bones"](frig)
assert rig_info["unitCount"]==18 and rig_info["segmentCount"]==56
assert all(b["parentIndex"]<b["boneIndex"] for b in bones)
assert all(math.isfinite(v) for b in bones for a in ("localPosition4f","modelPosition4f") for v in b[a])
new={"sna0_main0_def.fmdl":fmdl,"sna0_main0_def.frdv":frdv,"human_finger.frig":frig}
for leaf,bytes_ in new.items():
    with (D/leaf).open("xb") as f:
        f.write(bytes_)
out={"modelChoice":"Stock normal fatigues Snake, PlayerPartsType.NORMAL. A supported demonstration basis for the Player2 clip.",
     "partDescriptionAsset":{"logicalPath":"/Assets/tpp/parts/chara/sna/sna0_main0_def_v00.parts",
                            "binary":carried(part_path),"typedXml":carried(xml),
                            "boundModel":model["modelFile"],"boundGameRig":model["gameRigFile"],"boundHelpers":model["helpBoneFile"]},
     "ownedPartPacks":[carried(D/"plparts_normal.fpk"),carried(D/"plparts_normal.fpkd")],
     "ownedIndexProof":[carried(D/"ORIGINAL-SNAPSHOT.PRIVATE.json"),carried(D/"LIVE-SELECTED-INDEX-CHECK.txt"),carried(D/"OWNED-PACK-MEMBERS-R2.tsv")],
     "selectedPhysicalFpkAssets":[carried(D/n) for n in new],
     "rigSuppliedByAnotherRetainedStockMember":{"fpk":carried(stock),"index":carried(idx),"member":rig},
     "capturedOffsets":{"model":720,"frdv":297584,"frig":3696},
     "moduleReference":"https://github.com/TinManTex/InfiniteHeaven/blob/b0bfab4c0cebc7b8945c4efa4481020bedaec696/tpp/gamedir-ih/GameDir/mod/modules/InfPlayerParts.lua#L49-L59",
     "referenceBlobSha":"754a314b35106d464b49d07b28bb052cfce13e04",
     "reader":carried(prior),"fmdlBoneHierarchy":bones,"frigInfo":rig_info,
     "ownershipLimit":"No other outfit variant and no installed runtime override was tested."}
p=D/"PLAYER2-STOCK-RIG-BINDING.PRIVATE.json"
with p.open("x",encoding="utf-8",newline="\n") as f:
    json.dump(out,f,indent=2)
    f.write("\n")
print(sha(p.read_bytes()),len(bones),"bones",len(rig_info["boneRecords"]),"FRIG bone entries")
