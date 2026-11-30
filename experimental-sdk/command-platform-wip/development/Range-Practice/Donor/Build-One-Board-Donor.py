"""Create one private, separately named Command board donor from immutable retained stock bytes."""
from pathlib import Path
import copy,datetime,hashlib,json,math,os,re,shutil,struct,subprocess,sys
import xml.etree.ElementTree as ET
sys.stdout.reconfigure(encoding="utf-8")
H=Path(__file__).resolve().parent
N=H.parent
A=N/"command-target-q42010-physical"
B=N/"command-target-q42010-behavior"
P=Path(r"G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/motherbase-native")
READS=[]
DATASET="/Assets/tpp/level/mission2/quest/mtbs/Command/nlab_range_board01.fox2"
LBA_PATH="/Assets/tpp/level/mission2/quest/mtbs/Command/lba/nlab_range_board01.lba"
LOCATOR="nlab_range_board01_gim_n0000|srt_nlab_range_board01"
PERMANENT="nlab_range_board01_gim_i0000|TppPermanentGimmick_nlab_range_board01"
OLD_DATASET="/Assets/tpp/level/mission2/quest/mtbs/Command/quest_q42010.fox2"
OLD_LOCATOR="mtbs_bord001_vrtn003_ev_gim_n0000|srt_mtbs_bord001_vrtn003_ev"
def sha(data):return hashlib.sha256(data).hexdigest()
def info(p):return {"path":str(p),"bytes":p.stat().st_size,"sha256":sha(p.read_bytes())}
def read(p,expected=None):
    assert p.suffix.lower() not in (".dat",".mtar"),"No game archive or motion-bank reads"
    data=p.read_bytes()
    if expected:assert sha(data)==expected,(str(p),sha(data),expected)
    READS.append({"path":str(p),"bytes":len(data),"sha256":sha(data)})
    return data
def new(p,data):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("xb") as f:f.write(data)
def save(p,v):new(p,(json.dumps(v,indent=2,ensure_ascii=False)+"\n").encode())
def prop(entity,name):
    items=entity.findall("./staticProperties/property")
    found=[p for p in items if p.attrib["name"]==name]
    assert len(found)==1,name
    return found[0]
def scalar(entity,name):
    values=prop(entity,name).findall("value");assert len(values)==1
    return values[0].text or ""
def set_scalar(entity,name,value):prop(entity,name).find("value").text=value
def sole_class(root,name):
    found=root.findall("./entities/entity[@class='"+name+"']");assert len(found)==1,name
    return found[0]
def xml_bytes(root):
    ET.indent(root,space="  ")
    return ET.tostring(root,encoding="utf-8",xml_declaration=True)
for folder in ("inputs","tools/fox","tools/lba","hash-solver","work/fox-write","work/fox-read","work/lba-read","tmp","donor"):
    (H/folder).mkdir(parents=True,exist_ok=False)
env=dict(os.environ,TEMP=str(H/"tmp"),TMP=str(H/"tmp"),DOTNET_CLI_HOME=str(H/"dotnet-home"),
    DOTNET_CLI_TELEMETRY_OPTOUT="1",DOTNET_NOLOGO="1",DOTNET_SKIP_FIRST_TIME_EXPERIENCE="1",
    DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1",MSBUILDDISABLENODEREUSE="1",DOTNET_PROCESSOR_COUNT="1",OMP_NUM_THREADS="1")
commands=[]
def run(argv,cwd,label,bound=30):
    log=H/(label+".log")
    with log.open("xb") as f:
        result=subprocess.run(list(map(str,argv)),cwd=cwd,env=env,stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,
            timeout=bound,creationflags=subprocess.CREATE_NO_WINDOW)
    record={"argv":list(map(str,argv)),"cwd":str(cwd),"exitCode":result.returncode,"log":info(log)}
    commands.append(record);save(H/("COMMAND-"+str(len(commands))+".PRIVATE.json"),record)
    assert result.returncode==0,log.read_text(encoding="utf-8-sig",errors="replace")[-5000:]
    return log.read_text(encoding="utf-8-sig",errors="replace")
source_pins={
    A/"quest_q42010.fpk":"4ec3e06bed6a8f77b427144834ed3d73d8fd6280d0ada1796c87b5aaacbe245e",
    A/"quest_q42010.fpkd":"9de507c5d03a1926e54e4d4b781abbca77704306149f1b0bfbcf868266795285",
    A/"fpk/mtbs_bord001_vrtn003_ev_q42010.lba":"c07f42f5de53f8cb756c98b8b92c55d9473c8af7c7ede541a125c513c576d982",
    A/"fpkd/quest_q42010.fox2":"d6c86a00151dac604556b20d22650d98ddf4830fac8652d71806f0df7888aad1",
    A/"fpkd/quest_q42010.fox2.xml":"32858dfd0711150e32abf2fef7a1d2a9aa193ac8eabdad026d9cfc9063c4c802",
    B/"board.parts":"6e00e47ad22a4bafa93c723bffe56327aa42176f0d04f686e35f047a0989bdd4",
    B/"board.tgt":"970836b1dcbbc4af9a805d3dca35dae9995c6e6811aa0fffe4771d9889fc5076",
    B/"board.parts.xml":"f59862fbee2b011b66403853b2b61b4308554a494fe954d8b1d755e6ac0f0fc7",
    B/"quest_q42010.decoded.lua":"b9899d8418e615ee1d7b89a8473a14bb445ea8802edfdf5569af86a66e4264dd",
}
raw={p:read(p,pin) for p,pin in source_pins.items()}
physical=json.loads(read(A/"COMMAND-Q42010-PHYSICAL.json","c8fc7eb50f5294030bbfe0c37c9f1e350d90ef0100e593304e154f55e9579fac"))
behavior=json.loads(read(B/"ONE-BOARD-BEHAVIOR.PRIVATE.json"))
stock_lba=raw[A/"fpk/mtbs_bord001_vrtn003_ev_q42010.lba"]
assert struct.unpack_from("<II",stock_lba)==(35,2) and len(stock_lba)==1416
assert struct.unpack_from("<II",stock_lba,16+35*32)==(0xc817711b,0xde55259e)
transform=stock_lba[16:48];position=struct.unpack_from("<3f",transform);rotation=struct.unpack_from("<4f",transform,16)
assert position==(20.097156524658203,4.0,-12.047110557556152) and rotation==(0.0,1.0,0.0,0.0)
source_fox=ET.fromstring(raw[A/"fpkd/quest_q42010.fox2.xml"])
parts_root=ET.fromstring(raw[B/"board.parts.xml"])
stock_gim=sole_class(source_fox,"TppPermanentGimmickData")
parts_path=scalar(stock_gim,"partsFile")
model_path=scalar(sole_class(parts_root,"ModelDescription"),"modelFile")
geom_path=scalar(sole_class(parts_root,"GeomDescription"),"geomFile")
target_path=scalar(sole_class(parts_root,"FoxTargetDescription"),"targetFile")
assert scalar(sole_class(source_fox,"TexturePackLoadConditioner"),"texturePackPath")==""
for filename,source,pin in (
    ("LbaTool.exe",A/"lbatool-named/LbaTool.exe","fe06a1d4236f47db27fee3baed8fac9b12ba8b2db4c73bd0d93f068e0bbb648e"),
    ("CityHash.dll",A/"lbatool-named/CityHash.dll","def6c4506d461b65e4059b2936b2cbd5f852ba5d1d8a1a527f1c0e6dc7008c8f")):
    new(H/"tools/lba"/filename,read(source,pin))
for filename,pin in (
    ("FoxTool.exe","6983814ef64954e86a561cfde1991c57f9751947424497bd4b6f633307a97dc9"),
    ("CityHash.dll",None),("FoxTool.exe.config",None)):
    new(H/"tools/fox"/filename,read(B/"fox"/filename,pin))
dictionary=read(B/"fox/fox_dictionary.txt","ae64294ca7eb7ff2ae173c04d3a81f7ba3f891eb255353dc3c64b484eee8a434")
new(H/"tools/fox/fox_dictionary.txt",dictionary+b"\n"+("\n".join((DATASET,LBA_PATH,LOCATOR,PERMANENT))+"\n").encode())
work=H/"hash-solver"
new(work/"Identity-Hashes.cs",read(H/"Identity-Hashes.cs"))
new(work/"Hashes.csproj",b'<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net10.0</TargetFramework><ImplicitUsings>disable</ImplicitUsings><Nullable>enable</Nullable></PropertyGroup><ItemGroup><Reference Include="CityHash"><HintPath>../tools/lba/CityHash.dll</HintPath></Reference></ItemGroup></Project>')
new(work/"NuGet.Config",b'<configuration><packageSources><clear/></packageSources></configuration>')
identity_lines=[("old_locator","StrCode32",OLD_LOCATOR),("old_dataset","PathCode32",OLD_DATASET),
    ("new_locator","StrCode32",LOCATOR),("new_dataset","PathCode32",DATASET)]
new(H/"IDENTITY-INPUTS.tsv",("\n".join("\t".join(row) for row in identity_lines)+"\n").encode())
run(["dotnet","build","Hashes.csproj","-c","Release","--configfile","NuGet.Config","--disable-build-servers","--nologo","-v","quiet","-p:UseSharedCompilation=false","-m:1"],work,"HASH-BUILD",60)
hash_text=run(["dotnet",work/"bin/Release/net10.0/Hashes.dll",H/"IDENTITY-INPUTS.tsv"],H,"IDENTITY-HASHES")
hash_rows=json.loads(hash_text);hashes={r["label"]:int(r["hash32"],16) for r in hash_rows}
assert hashes["old_locator"]==0xc817711b and hashes["old_dataset"]==0xde55259e
stock_locator_hashes={struct.unpack_from("<II",stock_lba,16+35*32+i*8)[0] for i in range(35)}
assert hashes["new_locator"] not in stock_locator_hashes and hashes["new_dataset"]!=0xde55259e
save(H/"IDENTITY-HASHES.PRIVATE.json",{"method":"Independently implemented published StrCode32/PathCode32 seed construction, using retained CityHash primitive; known original binary controls match.",
    "sourceRevision":"youarebritish/LbaTool@14d81b4dc597328a14bc13186a0aaf0437511d85","records":hash_rows})
candidate_lba=struct.pack("<IIQ",1,2,0)+transform+struct.pack("<II",hashes["new_locator"],hashes["new_dataset"])
assert len(candidate_lba)==56 and candidate_lba[16:48]==stock_lba[16:48]
fox=copy.deepcopy(source_fox)
entities=fox.find("entities")
for entity in list(entities):
    if entity.attrib["class"]=="ScriptBlockScript":entities.remove(entity)
for item in list(fox.find("classes")):
    if item.attrib["name"]=="ScriptBlockScript":fox.find("classes").remove(item)
dataset=sole_class(fox,"DataSet")
gimmick=sole_class(fox,"TppPermanentGimmickData")
data_list=prop(dataset,"dataList")
for item in list(data_list):
    if item.attrib["key"]=="ScriptBlockScript0000":data_list.remove(item)
    elif item.text==gimmick.attrib["addr"]:item.attrib["key"]=PERMANENT
data_list.attrib["arraySize"]=str(len(data_list))
assert len(data_list)==2
set_scalar(gimmick,"name",PERMANENT);set_scalar(gimmick,"locaterFile",LBA_PATH)
fox_input=H/"work/fox-write/nlab_range_board01.fox2.xml"
new(fox_input,xml_bytes(fox))
fox_binary=fox_input.with_suffix("")
log=run([H/"tools/fox/FoxTool.exe","-c",fox_input],fox_input.parent,"FOX2-WRITE")
assert "Error compiling" not in log and fox_binary.exists() and fox_binary.stat().st_size>0
fox_data=read(fox_binary)
assert fox_data[:4]==raw[A/"fpkd/quest_q42010.fox2"][:4] and sha(fox_data)!=source_pins[A/"fpkd/quest_q42010.fox2"]
fox_read=H/"work/fox-read/nlab_range_board01.fox2";new(fox_read,fox_data)
run([H/"tools/fox/FoxTool.exe","-d",fox_read],fox_read.parent,"FOX2-READBACK")
fox_read_xml=fox_read.with_name(fox_read.name+".xml")
reopened=ET.fromstring(read(fox_read_xml))
assert {e.attrib["class"] for e in reopened.findall("./entities/entity")}=={
    "DataSet","TppPermanentGimmickData","TppPermanentGimmickImportantBreakableParameter","TexturePackLoadConditioner"}
assert len(reopened.findall("./entities/entity"))==4
rd=sole_class(reopened,"DataSet");rg=sole_class(reopened,"TppPermanentGimmickData")
rp=sole_class(reopened,"TppPermanentGimmickImportantBreakableParameter")
rt=sole_class(reopened,"TexturePackLoadConditioner")
assert scalar(rg,"name")==PERMANENT and scalar(rg,"partsFile")==parts_path and scalar(rg,"locaterFile")==LBA_PATH
assert scalar(rg,"dataSet")==rd.attrib["addr"] and scalar(rg,"parameters")==rp.attrib["addr"]
assert scalar(rp,"owner")==rg.attrib["addr"] and (scalar(rp,"life"),scalar(rp,"flag1"),scalar(rp,"flag2"))==("1","79","768")
assert (scalar(rg,"flags1"),scalar(rg,"flags2"))==("3","0")
assert scalar(rt,"dataSet")==rd.attrib["addr"] and scalar(rt,"texturePackPath")==""
assert {v.attrib["key"]:v.text for v in prop(rd,"dataList")}=={
    PERMANENT:rg.attrib["addr"],scalar(rt,"name"):rt.attrib["addr"]}
assert prop(rd,"dataList").attrib["arraySize"]=="2"
assert not reopened.findall("./entities/entity[@class='ScriptBlockScript']")
assert "quest_q42010.lua" not in ET.tostring(reopened,encoding="unicode")
lba_read=H/"work/lba-read/nlab_range_board01.lba";new(lba_read,candidate_lba)
new(lba_read.parent/"lba name dictionary.txt",(LOCATOR+"\n"+OLD_LOCATOR+"\n").encode())
new(lba_read.parent/"lba dataset dictionary.txt",(DATASET+"\n"+OLD_DATASET+"\n").encode())
run([H/"tools/lba/LbaTool.exe",lba_read.name],lba_read.parent,"LBA-READBACK")
lba_xml=lba_read.with_name(lba_read.name+".xml");lr=ET.fromstring(read(lba_xml));nodes=lr.findall("locator")
assert lr.attrib["type"]=="2" and len(nodes)==1 and nodes[0].attrib=={"name":LOCATOR,"dataSet":DATASET}
read_xyz=tuple(float(nodes[0].find("translation").attrib[axis]) for axis in "xyz")
read_q=tuple(float(nodes[0].find("rotation").attrib[axis]) for axis in "xyzw")
assert all(math.isclose(a,b,rel_tol=1e-6,abs_tol=1e-7) for a,b in zip(position+rotation,read_xyz+read_q))
assert struct.unpack_from("<II",candidate_lba)==(1,2) and struct.unpack_from("<II",candidate_lba,48)==(hashes["new_locator"],hashes["new_dataset"])
fpk=raw[A/"quest_q42010.fpk"];fpkd=raw[A/"quest_q42010.fpkd"]
leaves=[
    (parts_path,raw[B/"board.parts"],"fpkd","6e00e47ad22a4bafa93c723bffe56327aa42176f0d04f686e35f047a0989bdd4"),
    (target_path,raw[B/"board.tgt"],"fpkd","970836b1dcbbc4af9a805d3dca35dae9995c6e6811aa0fffe4771d9889fc5076"),
    (model_path,fpk[2816:2816+12720],"fpk","bdeda57e70755e8dc7bf9f9cb2ecda1b2a1c04b3fb3424cfc8d2698dbf46286e"),
    (geom_path,fpk[15536:15536+2592],"fpk","df1ee4b7ffea7db6b12aadc0d411c08553c0886df7da282eb5fd6411a9d2325c"),
]
artifacts=[]
for game,data,container,pin in [(DATASET,fox_data,"fpkd",sha(fox_data)),(LBA_PATH,candidate_lba,"fpk",sha(candidate_lba))]+leaves:
    assert sha(data)==pin
    path=H/"donor"/game.lstrip("/");new(path,data)
    artifacts.append({"gamePath":game,"suggestedContainer":container,**info(path),"stockBytesUnchanged":game not in (DATASET,LBA_PATH)})
model_data=next(row[1] for row in leaves if row[0]==model_path)
material_strings=[value.decode("ascii") for value in re.findall(rb"[\x20-\x7e]{5,}",model_data)
    if any(term in value.lower() for term in (b"assets",b"ftex",b"texture",b"mtbs_"))]
for path,pin in source_pins.items():assert info(path)["sha256"]==pin
save(H/"READ-LEDGER.PRIVATE.json",{"reads":READS,"wholeDatOrMtarReads":0,"savedStockFpkRead":True,
    "installedGameWrites":False,"oneHelperAtATime":True,"maximumLogicalProcessors":1})
receipt={"status":"PRIVATE_SINGLE_BOARD_DONOR_BINARY_READBACK_VERIFIED","utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "dataset":DATASET,"locator":LOCATOR,"permanentGimmick":PERMANENT,
    "typeSymbol":"TppGameObject.GAME_OBJECT_TYPE_IMPORTANT_BREAKABLE",
    "locatorStrCode32":f"0x{hashes['new_locator']:08x}","datasetPathCode32":f"0x{hashes['new_dataset']:08x}",
    "nativeGameObjectId":"NOT_OBSERVED","boardCount":1,"lbaType":2,"foxEntityCount":4,"questScriptCopied":False,
    "questScriptRegistrationRemoved":True,"emptyStockTextureConditionerRetained":True,
    "gimmickFlags":{"flags1":3,"flags2":0},"breakableParameter":{"life":1,"flag1":79,"flag2":768},
    "localPositionXYZ":position,"localQuaternionXYZW":rotation,"original32TransformBytesExact":True,
    "positionWRawHex":f"{struct.unpack_from('<I',transform,12)[0]:08x}",
    "coordinateSpace":"Authored quest-LBA coordinates before Command/plnt0 GetDemoCenter position AND rotation. No new world transform or floor placement has been observed.",
    "stockIdentity":{"dataset":OLD_DATASET,"locator":OLD_LOCATOR,"locatorHash":"0xc817711b","datasetHash":"0xde55259e",
        "all35StockLocatorsUnchanged":True,"sourceFpkSha256":source_pins[A/"quest_q42010.fpk"],
        "sourceFpkdSha256":source_pins[A/"quest_q42010.fpkd"]},
    "sourceOwnership":{"priorIndependentFreeplayInstanceInReviewedCurrentRecords":False,
        "stockDefaultInstanceQuestControlled":True,
        "assetClassHardcodedSideOp151GateFound":False,
        "note":"The source board is a generic ImportantBreakable. Its q42010 ScriptBlockScript owns the SideOp lifecycle, hides/shows and quest UI. The private donor contains no quest Lua registration; its real freeplay load/lifetime is unproved."},
    "artifacts":artifacts,"directDependenciesFromActualParts":{"model":model_path,"collision":geom_path,"target":target_path},
    "modelMaterialStringEvidence":material_strings,
    "independentChecks":{"pythonRawLbaHeaderAndFooter":True,"knownOriginalHashControlsMatchBinary":True,
        "allSourceTransformBytesPreserved":True,"publisherLbaToolDecodedExactlyOneNamedLocator":info(lba_xml),
        "publisherFoxToolReopenedTheNewBinaryAndLinks":info(fox_read_xml)},
    "packagingContract":{"proposedNewBundleStem":"/Assets/tpp/pack/mission2/quest/mtbs/Command/nlab_range_board01",
        "fpk":[r["gamePath"] for r in artifacts if r["suggestedContainer"]=="fpk"],
        "fpkd":[r["gamePath"] for r in artifacts if r["suggestedContainer"]=="fpkd"],
        "stockQuestLuaOrUiEntriesIncluded":False,"fpkOrFpkdBuilt":False,"qarBuilt":False},
    "sources":{"physicalReceipt":info(A/"COMMAND-Q42010-PHYSICAL.json"),"behaviorReceipt":info(B/"ONE-BOARD-BEHAVIOR.PRIVATE.json"),
        "primaryToolSourceSnapshot":info(H/"PRIMARY-SOURCE-SNAPSHOT.PRIVATE.json")},
    "authoredSources":[info(Path(__file__)),info(H/"Identity-Hashes.cs")],"commands":commands,
    "limits":["This is an independently named private binary donor, not an observed ordinary-freeplay game object.",
        "Root must supply an independently owned, ordinary-freeplay dataset/pack load route and verify one actual object ID.",
        "Preserved local coordinates are not a measured current Command world/floor position; stock uses GetDemoCenter position and rotation.",
        "The stock texture conditioner has an empty path. The model's printed strings do not prove complete texture residency or native appearance.",
        "No new FPK/FPKD/QAR, install or game launch occurred. The four stock model/parts/collision/target bodies are byte-exact.",
        "Visible break/fold behavior, reset, second hit and shooter attribution remain separate native acceptance tasks."]}
save(H/"ONE-BOARD-DONOR.PRIVATE.json",receipt)
guide=f"""# Independently named Command board donor

One private board, not installed or observed in freeplay.
Dataset: {DATASET}
Locator: {LOCATOR}
Permanent data name: {PERMANENT}
Type: IMPORTANT_BREAKABLE
Locator StrCode32: {receipt['locatorStrCode32']}
Dataset PathCode32: {receipt['datasetPathCode32']}

The new FOX2 has the stock DataSet/permanent/ImportantBreakableParameter/empty-texture-conditioner graph, with the quest ScriptBlockScript removed. Its new one-row LBA retains all32 source transform bytes, including the non-placement W field. Publisher FoxTool and LbaTool reopen the generated binaries and exact links/identities. The independently implemented published hash seeds match the original n0000/de55259e binary controls.

The source q42010 instance belongs to Side Op151's quest-controlled setup, visibility and UI. The generic board data itself has no SideOp151 field. No already-owned ordinary-freeplay instance was found in the reviewed current records. This donor removes that quest-script registration, but a genuinely separate freeplay load route and native object identity are still unverified.

All six loose virtual members are below donor/. The four stock children are byte-exact. FPK should carry the new LBA plus stock FMDL/GEOM; FPKD should carry the new FOX2 plus stock PARTS/TGT. No container/archive was built. Omit the stock q42010 Lua and all UI entries.

Local source position is {position}, rotationXYZW {rotation}. The stock path applies GetDemoCenter(Command,plnt0)'s position AND rotation. The current native world transform, floor, reachability and line of fire are not established. Avoid assuming the shared quest offset API is scoped only to this donor.

Root owns pack/runtime wiring, physical freeplay presence, appearance, first/second shot, reset and attribution acceptance. No native behavior is claimed here.
"""
new(H/"HANDOFF.md",guide.encode("utf-8"))
save(H/"WRITER-ACK.PRIVATE.json",{"scope":"This private one-board donor case only","writerClosed":True,"noFurtherWrites":True,
    "receipt":info(H/"ONE-BOARD-DONOR.PRIVATE.json"),"handoff":info(H/"HANDOFF.md"),
    "stockSourcesUnchanged":True,"nativeGame":False,"doesNotCloseOtherWorkers":True})
print(json.dumps({"receipt":info(H/"ONE-BOARD-DONOR.PRIVATE.json"),"ack":info(H/"WRITER-ACK.PRIVATE.json"),
    "dataset":DATASET,"locator":LOCATOR,"permanent":PERMANENT,"locatorHash":receipt["locatorStrCode32"],
    "datasetHash":receipt["datasetPathCode32"],"artifacts":artifacts,"materialStrings":material_strings},indent=2))
