"""Pack one privately owned board donor with the actual retained GzsTool SDK."""
from pathlib import Path
import datetime,hashlib,json,os,shutil,struct,subprocess,sys
H=Path(__file__).resolve().parent
N=H.parent
DONOR=N/"imb-command-range-board-donor-20261120"
TOOLS=N/"command-target-q42010-behavior"
STEM="/Assets/tpp/pack/mission2/nlab/nlab_range_board01"
PIN_DONOR="e6a67dba97830fdaa97ed29de04299145d00c20ec2af279c9cbdb2b98cb52559"
PIN_ACK="5b73b1d22650e730efcff5ce321beb157c804e58cd79141d6de03201763600fa"
def sha(b):return hashlib.sha256(b).hexdigest()
def info(p):return {"path":str(p),"bytes":p.stat().st_size,"sha256":sha(p.read_bytes())}
def read(p,pin=None):
 b=p.read_bytes()
 if pin:assert sha(b)==pin,(str(p),sha(b),pin)
 return b
def new(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open("xb") as f:f.write(b)
def save(p,v):new(p,(json.dumps(v,ensure_ascii=False,indent=2)+"\n").encode())
def env():
 return dict(os.environ,TEMP=str(H/"tmp"),TMP=str(H/"tmp"),DOTNET_CLI_HOME=str(H/"dotnet-home"),DOTNET_CLI_TELEMETRY_OPTOUT="1",DOTNET_NOLOGO="1",DOTNET_SKIP_FIRST_TIME_EXPERIENCE="1",DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1",MSBUILDDISABLENODEREUSE="1",DOTNET_PROCESSOR_COUNT="1",OMP_NUM_THREADS="1")
def run(argv,cwd,label):
 log=H/(label+".log")
 with log.open("xb") as f:r=subprocess.run(list(map(str,argv)),cwd=cwd,env=env(),stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,timeout=60,creationflags=subprocess.CREATE_NO_WINDOW)
 save(H/(label+".COMMAND.PRIVATE.json"),{"argv":list(map(str,argv)),"cwd":str(cwd),"exitCode":r.returncode,"log":info(log)})
 assert r.returncode==0,read(log).decode("utf-8-sig","replace")[-5000:]
 return r
def members():
 return [
 ("fpk","/Assets/tpp/level/mission2/quest/mtbs/Command/lba/nlab_range_board01.lba","482ff4bd255d22cf9e52904e4778d80415c812d669108f663263d0e38b6af1a5"),
 ("fpk","/Assets/tpp/environ/object/mother_base/board/mtbs_bord001/scenes/mtbs_bord001_vrtn004.fmdl","bdeda57e70755e8dc7bf9f9cb2ecda1b2a1c04b3fb3424cfc8d2698dbf46286e"),
 ("fpk","/Assets/tpp/environ/object/mother_base/board/mtbs_bord001/scenes/mtbs_bord001_vrtn004.geom","df1ee4b7ffea7db6b12aadc0d411c08553c0886df7da282eb5fd6411a9d2325c"),
 ("fpkd","/Assets/tpp/level/mission2/quest/mtbs/Command/nlab_range_board01.fox2","221a47f14cc60c4ccb324ff8b7a733c4288dc17b42e66e6b663545bc3d985925"),
 ("fpkd","/Assets/tpp/parts/environ/object/mother_base/board/mtbs_bord001/mtbs_bord001_vrtn003_ev.parts","6e00e47ad22a4bafa93c723bffe56327aa42176f0d04f686e35f047a0989bdd4"),
 ("fpkd","/Assets/tpp/parts/environ/object/mother_base/board/mtbs_bord001/mtbs_bord001_vrtn004.tgt","970836b1dcbbc4af9a805d3dca35dae9995c6e6811aa0fffe4771d9889fc5076"),
 ]
def fmdl_refs(b):
 assert b[:4]==b"FMDL" and len(b)==12720
 u32=lambda o:struct.unpack_from("<I",b,o)[0]
 start=u32(8);nf,nb,fd,fs,bd,bs=struct.unpack_from("<6I",b,32)
 assert nf<100 and nb<100 and start+nf*8+nb*12<=len(b) and fd+fs<=len(b) and bd+bs<=len(b)
 descriptors=[]
 sizes={4:16,6:4,7:4,21:8,22:8}
 blocks={}
 for i in range(nf):
  typ,overflow,count,off=struct.unpack_from("<BBHI",b,start+i*8);count+=overflow*65536
  row={"type":typ,"count":count,"offset":off,"absoluteOffset":fd+off};descriptors.append(row)
  assert fd+off<=len(b)
  if typ in sizes:
   assert typ not in blocks and off+count*sizes[typ]<=fs
   blocks[typ]=[b[fd+off+j*sizes[typ]:fd+off+(j+1)*sizes[typ]] for j in range(count)]
 assert all(t in blocks for t in (4,6,7,21))
 paths=[struct.unpack("<Q",v)[0] for v in blocks[21]]
 textures=[]
 for i,v in enumerate(blocks[6]):
  name,pidx=struct.unpack("<HH",v);assert pidx<len(paths)
  textures.append({"index":i,"nameIndex":name,"pathIndex":pidx,"pathHash":f"{paths[pidx]:016x}"})
 params=[struct.unpack("<HH",v) for v in blocks[7]]
 materials=[]
 for i,v in enumerate(blocks[4]):
  name,pad,mat,tc,vc,ts,vs,pad2=struct.unpack("<HHHBBHHI",v);assert ts+tc<=len(params)
  links=[]
  for pi in range(ts,ts+tc):
   pn,ref=params[pi];assert ref<len(textures)
   links.append({"parameterIndex":pi,"parameterNameIndex":pn,"textureReferenceIndex":ref,**textures[ref]})
  materials.append({"index":i,"nameIndex":name,"materialIndex":mat,"textureParameterCount":tc,"textureParameters":links})
 return {"schema":"fmdl-typed-texture-references-v1","bytes":len(b),"sha256":sha(b),"header":{"fileDescriptorOffset":start,"featureCount":nf,"bufferCount":nb,"featuresDataOffset":fd,"featuresDataSize":fs,"buffersDataOffset":bd,"buffersDataSize":bs},"featureDescriptors":descriptors,"pathHashes":[f"{x:016x}" for x in paths],"textureReferences":textures,"materialInstances":materials,"scope":"Declared material instances and typed texture links; no guessed filename or material name"}
def build():
 read(DONOR/"ONE-BOARD-DONOR.PRIVATE.json",PIN_DONOR);read(DONOR/"WRITER-ACK.PRIVATE.json",PIN_ACK)
 for folder in ("content","tools","build","pack","verify","tmp"): (H/folder).mkdir(exist_ok=False)
 trows=[]
 for name,pin in [("GzsTool.Core.dll","9da447ae3c375cce2e46744eeff6af50f1591062afdf479d1a0b49edb47daaa3"),("CityHash.dll","def6c4506d461b65e4059b2936b2cbd5f852ba5d1d8a1a527f1c0e6dc7008c8f"),("Zlib.Portable.dll",None)]:
  b=read(TOOLS/name,pin);new(H/"tools"/name,b);assert read(H/"tools"/name)==b;trows.append(info(H/"tools"/name))
 rows=[]
 for group,path,pin in members():
  b=read(DONOR/"donor"/path.lstrip("/"),pin);target=H/"content"/path.lstrip("/");new(target,b)
  rows.append({"group":group,"gamePath":path,"bytes":len(b),"sha256":pin,"source":str(DONOR/"donor"/path.lstrip("/"))})
 save(H/"PAIR-INPUTS.PRIVATE.json",{"donorReceipt":info(DONOR/"ONE-BOARD-DONOR.PRIVATE.json"),"donorAck":info(DONOR/"WRITER-ACK.PRIVATE.json"),"virtualStem":STEM,"contentRoot":str(H/"content"),"outputRoot":str(H/"pack"),"verifyRoot":str(H/"verify"),"tools":trows,"members":rows})
 project='<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net10.0</TargetFramework><ImplicitUsings>disable</ImplicitUsings><Nullable>enable</Nullable></PropertyGroup><ItemGroup>'+''.join('<Reference Include="'+Path(r["path"]).stem+'"><HintPath>../tools/'+Path(r["path"]).name+'</HintPath></Reference>' for r in trows)+'</ItemGroup></Project>'
 new(H/"build/BoardPack.csproj",project.encode());new(H/"build/Program.cs",read(H/"Pack-R2-Readback.cs"));new(H/"build/NuGet.Config",b'<configuration><packageSources><clear /></packageSources></configuration>')
 run(["dotnet","build","BoardPack.csproj","-c","Release","--configfile","NuGet.Config","--disable-build-servers","--nologo","-v","quiet","-p:UseSharedCompilation=false","-m:1"],H/"build","01-BUILD")
 run(["dotnet",H/"build/bin/Release/net10.0/BoardPack.dll","pack",H/"PAIR-INPUTS.PRIVATE.json",H/"SDK-PAIR-REOPENED.PRIVATE.json"],H,"02-PACK-REOPEN")
 sdk=json.loads(read(H/"SDK-PAIR-REOPENED.PRIVATE.json"));rawcheck=[]
 for c in sdk["containers"]:
  b=read(Path(c["path"]),c["sha256"])
  assert b[:6]==b"foxfpk" and b[6]==(0 if c["group"]=="fpk" else 100) and b[7:10]==b"win"
  size=struct.unpack_from("<I",b,10)[0];magic,count,refs=struct.unpack_from("<III",b,32)
  assert (size,magic,count,refs)==(len(b),2,3,0)
  payloads=[]
  for i,(group,path,pin) in enumerate(sorted([r for r in members() if r[0]==c["group"]],key=lambda r:r[1])):
   off=struct.unpack_from("<I",b,48+i*48)[0];sz=struct.unpack_from("<i",b,56+i*48)[0]
   assert off%16==0 and sz>0 and off>=48+3*48 and off+sz<=len(b)
   expected=read(H/"content"/path.lstrip("/"),pin)
   assert sz==len(expected) and b[off:off+sz]==expected
   actual=c["members"][i];assert actual["gamePath"]==path and actual["offset"]==off and actual["storedSize"]==sz
   assert read(Path(actual["readback"]),pin)==expected
   payloads.append({"gamePath":path,"offset":off,"bytes":sz,"sha256":pin,"rawAndSdkAndLooseExact":True})
  rawcheck.append({"group":c["group"],"path":c["path"],"bytes":len(b),"sha256":sha(b),"headerFileSizeExact":True,"referenceCount":0,"members":payloads})
 modelrow=next(r for r in rows if r["gamePath"].endswith(".fmdl"))
 save(H/"FMDL-TEXTURE-REFERENCES.PRIVATE.json",fmdl_refs(read(H/"content"/modelrow["gamePath"].lstrip("/"),modelrow["sha256"])))
 save(H/"PAIR-REOPENED.PRIVATE.json",{"status":"PRIVATE_ONE_BOARD_FPK_FPKD_VERIFIED","writer":"GzsTool.Core API; independent Python raw header and payload readback","sourceDonorReceipt":PIN_DONOR,"virtualStem":STEM,"containers":rawcheck,"looseMemberCount":6,"sourceBodyChanges":0,"stockInputsUnchanged":all(sha(read(DONOR/"donor"/path.lstrip("/")))==pin for _,path,pin in members()),"noQuestLuaOrUi":True,"archiveWritten":False,"installed":False,"nativeGameRun":False,"textureCompanionStatus":"PENDING_EXACT_SELECTED_MEMBER_AND_TYPED_BINDING","sourceProof":info(H/"PRIMARY-SOURCE-REFERENCES.PRIVATE.json")})
 print(json.dumps({"status":"PAIR_VERIFIED","receipt":info(H/"PAIR-REOPENED.PRIVATE.json"),"containers":[{k:c[k] for k in ("group","path","bytes","sha256")} for c in rawcheck]}))
def textures(p):
 assert p.is_file() and p.resolve().is_relative_to(H.resolve()) and p.suffix==".pftxs"
 run(["dotnet",H/"build/bin/Release/net10.0/BoardPack.dll","pftxs",p,H/"SDK-PFTXS-REOPENED.PRIVATE.json"],H,"04-TEXTURE-REOPEN")
 # Final binding is authored only after inspecting exact actual raw hashes; no automatic filename guesses.
 print(json.dumps(json.loads(read(H/"SDK-PFTXS-REOPENED.PRIVATE.json"))))
if __name__=="__main__":
 sys.stdout.reconfigure(encoding="utf-8")
 if len(sys.argv)==1:build()
 elif len(sys.argv)==3 and sys.argv[1]=="--inspect-textures":textures(Path(sys.argv[2]))
 else:raise SystemExit("Use no args to build once, or --inspect-textures PRIVATE_PFTXS")
