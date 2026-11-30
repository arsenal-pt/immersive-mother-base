from pathlib import Path
import hashlib,json,os,subprocess,sys
H=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def info(p):return {"path":str(p),"bytes":p.stat().st_size,"sha256":sha(p.read_bytes())}
def new(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open("xb") as f:f.write(b)
def save(p,v):new(p,(json.dumps(v,indent=2)+"\n").encode())
env=dict(os.environ,TEMP=str(H/"tmp"),TMP=str(H/"tmp"),DOTNET_CLI_HOME=str(H/"dotnet-home"),DOTNET_CLI_TELEMETRY_OPTOUT="1",DOTNET_NOLOGO="1",DOTNET_SKIP_FIRST_TIME_EXPERIENCE="1",DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1",MSBUILDDISABLENODEREUSE="1",DOTNET_PROCESSOR_COUNT="1",OMP_NUM_THREADS="1")
def run(argv,cwd,label):
 log=H/(label+".log")
 with log.open("xb") as f:r=subprocess.run(list(map(str,argv)),cwd=cwd,env=env,stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,timeout=60,creationflags=subprocess.CREATE_NO_WINDOW)
 save(H/(label+".COMMAND.PRIVATE.json"),{"argv":list(map(str,argv)),"cwd":str(cwd),"exitCode":r.returncode,"log":info(log)})
 return r.returncode
for name in ("texture-reader","selected-texture"):(H/name).mkdir(exist_ok=False)
original=H.parent/"command-target-q42010-physical/ReadCommandTargetPacksR2.cs"
new(H/"texture-reader/Original-ReadCommandTargetPacksR2.cs.txt",original.read_bytes())
new(H/"texture-reader/Program.cs",(H/"Read-R2-Pftxs.cs").read_bytes())
project='<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net10.0</TargetFramework><ImplicitUsings>disable</ImplicitUsings><Nullable>enable</Nullable></PropertyGroup><ItemGroup>'+''.join('<Reference Include="'+n+'"><HintPath>../tools/'+n+'.dll</HintPath></Reference>' for n in ("GzsTool.Core","CityHash","Zlib.Portable"))+'</ItemGroup></Project>'
new(H/"texture-reader/ReadTexture.csproj",project.encode());new(H/"texture-reader/NuGet.Config",b'<configuration><packageSources><clear /></packageSources></configuration>')
save(H/"TEXTURE-RANGE-ADAPTER.PRIVATE.json",{"originalReader":info(original),"derivedReader":info(H/"Read-R2-Pftxs.cs"),"oneNamedPath":"/Assets/tpp/pack/mission2/quest/mtbs/Command/quest_q42010.pftxs","inheritedPayloadBound":40000,"scope":"Only source header/directory and this exact selected stored range; no archive digest/census or repeated FPK extraction"})
assert run(["dotnet","build","ReadTexture.csproj","-c","Release","--configfile","NuGet.Config","--disable-build-servers","--nologo","-v","quiet","-p:UseSharedCompilation=false","-m:1"],H/"texture-reader","03-RANGE-READER-BUILD")==0
code=run(["dotnet",H/"texture-reader/bin/Release/net10.0/ReadTexture.dll",r"E:/SteamLibrary/steamapps/common/MGS_TPP/master/chunk3.dat",H/"selected-texture"],H,"04-EXACT-TEXTURE-RANGE")
row=H/"selected-texture/EXACT-PFTXS-DIRECTORY-ROW.PRIVATE.json"
print("rangeExitCode",code,flush=True)
if row.exists():print(row.read_text(),flush=True)
if code==0:
 p=H/"selected-texture/quest_q42010.pftxs"
 assert run(["dotnet",H/"build/bin/Release/net10.0/BoardPack.dll","pftxs",p,H/"SDK-PFTXS-REOPENED.PRIVATE.json"],H,"05-TEXTURE-SDK-REOPEN")==0
 print((H/"SDK-PFTXS-REOPENED.PRIVATE.json").read_text(),flush=True)
elif code==2:print("EXACT_MEMBER_METADATA_ONLY; inherited payload bound prevented extraction",flush=True)
else:
 print((H/"04-EXACT-TEXTURE-RANGE.log").read_text(encoding="utf-8-sig",errors="replace"),flush=True)
 raise SystemExit(code)
