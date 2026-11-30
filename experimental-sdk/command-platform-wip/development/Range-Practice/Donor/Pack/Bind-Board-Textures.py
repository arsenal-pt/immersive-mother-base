"""Verify typed board texture references against one actual stock PFTXS and retain the unchanged companion."""
from pathlib import Path
import hashlib,json,struct,datetime
H=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def info(p):return {"path":str(p),"bytes":p.stat().st_size,"sha256":sha(p.read_bytes())}
def read(p,pin=None):
 b=p.read_bytes()
 if pin:assert sha(b)==pin,(str(p),sha(b),pin)
 return b
def save(p,v):
 with p.open("x",encoding="utf-8",newline="\n") as f:json.dump(v,f,indent=2,ensure_ascii=False);f.write("\n")
source=H/"selected-texture/quest_q42010.pftxs"
b=read(source,"e43d66b82fb720d421a2185d733e50692172ebb61803a0c0ffb16f503474a00f")
sdk=json.loads(read(H/"SDK-PFTXS-REOPENED.PRIVATE.json"))
fmdl=json.loads(read(H/"FMDL-TEXTURE-REFERENCES.PRIVATE.json"))
pair=json.loads(read(H/"PAIR-REOPENED.PRIVATE.json"))
assert b[:4]==b"PFTX" and b[16:20]==b"TEXL"
size,count=struct.unpack_from("<II",b,20)
assert size+16==len(b)==34416 and count==sdk["fileCount"]==6
groups=[];at=32
for i in range(count):
 assert b[at:at+4]==b"FTEX"
 sz,gh,n=struct.unpack_from("<IQI",b,at+4)
 assert 32+n*16<=sz and at+sz<=len(b) and n==2
 entries=[]
 for j in range(n):
  hash64,off,length=struct.unpack_from("<Qii",b,at+32+j*16)
  assert off>=32+n*16 and length>0 and off+length<=sz
  data=b[at+off:at+off+length]
  record={"hash":f"{hash64:016x}","offset":off,"bytes":length,"sha256":sha(data)}
  actual=sdk["groups"][i]["entries"][j]
  assert all(actual[k]==record[k] for k in record) and actual["actualBytes"]==length
  entries.append(record)
 assert sdk["groups"][i]["hash"]==f"{gh:016x}"
 groups.append({"index":i,"absoluteOffset":at,"groupBytes":sz,"hash":f"{gh:016x}","entries":entries})
 at+=sz
assert at==len(b)
refs=fmdl["textureReferences"]
assert len(refs)==4 and len(fmdl["materialInstances"])==2
bound=[]
for row in refs:
 match=[g for g in groups if g["hash"]==row["pathHash"]]
 assert len(match)==1
 bound.append({"textureReferenceIndex":row["index"],"pathHash":row["pathHash"],"groupIndex":match[0]["index"],"match":"EXACT_FULL_64_BIT","groupBytes":match[0]["groupBytes"]})
used={x["groupIndex"] for x in bound}
extras=[g for g in groups if g["index"] not in used]
assert len(used)==4 and len(extras)==2
target=H/"pack/nlab_range_board01.pftxs"
with target.open("xb") as f:f.write(b)
assert read(target)==b
for c in pair["containers"]:read(Path(c["path"]),c["sha256"])
hook=H.parent/"imb-stage-actor-local-20261120/scene.22/core/GameDir/mod/modules/NpcTraining.lua"
hookdata=read(hook,"75cb1fc3eb06135a14d5d8c46c6b68cd3e5907343cc183295338eb77df1cb529")
assert b"function this.AddMissionPacks(missionCode,packPaths)" in hookdata and b"missionCode==30050" in hookdata and b"/Assets/tpp/pack/mission2/nlab/nlab_training.fpk" in hookdata
result={
 "status":"PRIVATE_ONE_BOARD_MATCHING_TEXTURE_COMPANION_VERIFIED",
 "source":info(source),"candidate":{**info(target),"gamePath":"/Assets/tpp/pack/mission2/nlab/nlab_range_board01.pftxs"},
 "physicalSelectedRange":json.loads(read(H/"selected-texture/EXACT-PFTXS-DIRECTORY-ROW.PRIVATE.json")),
 "selectedReadReceipt":info(H/"selected-texture/SELECTED-PFTXS-READ.PRIVATE.json"),
 "sdkReopen":info(H/"SDK-PFTXS-REOPENED.PRIVATE.json"),
 "rawHeaderAndAllTwelveEntryPayloadsMatchSdk":True,
 "rawGroups":groups,"fmdlTypedReferences":info(H/"FMDL-TEXTURE-REFERENCES.PRIVATE.json"),
 "boundTextures":bound,"allFourDeclaredMaterialTexturePathsMatchedExactly64Bit":True,
 "unrelatedToThisBoardModelGroups":extras,
 "unrelatedMeaning":"Not referenced by this FMDL's typed material texture list. No UI/other-asset filename or semantic attribution was established.",
 "includedWithoutChanges":True,"boardBoundGroupBytes":sum(g["groupBytes"] for g in groups if g["index"] in used),
 "extraGroupBytes":sum(g["groupBytes"] for g in extras),
 "noReencodingOrIndividualTextureExports":True,
 "commonDatTextureFallbackNeededForTheseFourPaths":False,
 "stockInputFileChanged":False,"nativeMaterialAppearance":"NOT_OBSERVED","archiveWritten":False,"installed":False,"gameLaunched":False}
save(H/"TEXTURE-BINDING.PRIVATE.json",result)
loader={
 "scope":"Documented package-load contract plus current private source, not native board presence",
 "addMissionPacksHook":info(hook),"missionCode":30050,
 "pathToAppend":"/Assets/tpp/pack/mission2/nlab/nlab_range_board01.fpk",
 "matchingCompanions":["/Assets/tpp/pack/mission2/nlab/nlab_range_board01.fpkd","/Assets/tpp/pack/mission2/nlab/nlab_range_board01.pftxs"],
 "fox2InsideFpkdAutomaticallyOpenedAccordingToWiki":True,
 "separateLoadScriptsForThisAssetOnlyDataset":"NOT_REQUIRED_BY_CITED_SOURCE_CONTRACT",
 "separateDatasetLuaRegistration":"NOT_REQUIRED_BY_CITED_SOURCE_CONTRACT",
 "sources":[
 {"url":"https://mgsvmoddingwiki.github.io/Creating_a_Custom_Sound_Bank/","revision":"2326cdf753a6fcfefb1867dd66ed97a078d4d114","path":"wiki/Creating_a_Custom_Sound_Bank.md","lines":[545,548]},
 {"url":"https://mgsvmoddingwiki.github.io/Create_Custom_Mission/","revision":"2326cdf753a6fcfefb1867dd66ed97a078d4d114","path":"wiki/Create_a_Custom_Mission.md","lines":[285,302]},
 {"url":"https://mgsvmoddingwiki.github.io/PFTXS/","revision":"2326cdf753a6fcfefb1867dd66ed97a078d4d114","path":"wiki/PFTXS.md","lines":[4,13]}],
 "nativeLoaderOrLocatorGameObjectId":"NOT_OBSERVED",
 "lbaInstanceCreationAndGlobalGimmickOffsetIsolation":"NATIVE_ACCEPTANCE_OPEN",
 "worldPlacement":"Only retained quest-LBA-local position (20.097156524658203,4,-12.047110557556152) / quaternion (0,1,0,0). Quest source applies GetDemoCenter(Command,plnt0) position and rotation. No current world coordinates were inferred.",
 "sideOp151":"Original q42010 quest registration is unchanged and absent from this donor. The generic ImportantBreakable asset is not evidenced SideOp-hardcoded; independent ordinary-freeplay lifetime remains unproved."}
save(H/"LOAD-CONTRACT.PRIVATE.json",loader)
summary={"status":"PRIVATE_ONE_BOARD_FPK_FPKD_PFTXS_VERIFIED","pair":info(H/"PAIR-REOPENED.PRIVATE.json"),"textures":info(H/"TEXTURE-BINDING.PRIVATE.json"),"loadContract":info(H/"LOAD-CONTRACT.PRIVATE.json"),"candidateFPK":next(c for c in pair["containers"] if c["group"]=="fpk"),"candidateFPKD":next(c for c in pair["containers"] if c["group"]=="fpkd"),"candidatePFTXS":result["candidate"],"stockQuestRegistrationChanged":False,"nativeGameRun":False,"archiveWritten":False,"installed":False,"writerClosed":False,"writerClosure":"Final receipt and scoped ACK follow after the pending unused source-file tool returns or is explicitly qualified."}
save(H/"BOARD-PACK-VERIFIED.PRIVATE.json",summary)
print(json.dumps({"receipt":info(H/"BOARD-PACK-VERIFIED.PRIVATE.json"),"textureBinding":info(H/"TEXTURE-BINDING.PRIVATE.json"),"loadContract":info(H/"LOAD-CONTRACT.PRIVATE.json"),"boundGroupBytes":result["boardBoundGroupBytes"],"extraGroupBytes":result["extraGroupBytes"],"candidateTexture":result["candidate"]}))
