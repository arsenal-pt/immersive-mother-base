"""One finite, single-CPU stock-gun counter decode. Never opens a DAT or MTAR."""
from pathlib import Path
import datetime,hashlib,json,math,os,shutil,struct,subprocess
CASE=Path("C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e/imb-stock-gun-counter-motion-20261120")
ROOT=CASE.parent
TRACE=ROOT/"imb-stock-weapon-take-20261120/evidence-r1/GUN-COUNTER-SOURCE-TRACE.PRIVATE.json"
STOCK=ROOT/"motherbase-scene-asset-identification-20261118/weapon-handoff-check/stock-counter-pose-check"
PAIR=ROOT/"motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification"
PLAYER=ROOT/"motherbase-scene-asset-identification-20261118/weapon-handoff-check/player2-rig-index-check"
FK=ROOT/"imb-counter-grip-continuity-20261120/FK-READER-SOURCES.PRIVATE.json"
READS=[]
def sha(data):return hashlib.sha256(data).hexdigest()
def new(path,data):
 with path.open("xb") as stream:stream.write(data)
def read(path,expected=None):
 assert path.suffix.lower() not in (".dat",".mtar"),"No DAT/MTAR opens allowed"
 data=path.read_bytes()
 actual=sha(data)
 if expected:assert actual==expected,(str(path),actual,expected)
 READS.append({"path":str(path),"bytes":len(data),"sha256":actual,"kind":"whole small retained input"})
 return data
def info(path):
 data=path.read_bytes()
 return {"path":str(path),"bytes":len(data),"sha256":sha(data)}
def jsave(path,value):new(path,(json.dumps(value,indent=2,ensure_ascii=False)+"\n").encode("utf-8"))
def copy_input(path,name,expected):
 data=read(path,expected);dest=INPUT/name;new(dest,data);return info(dest)
def qangle(a,b):
 na=math.sqrt(sum(v*v for v in a));nb=math.sqrt(sum(v*v for v in b))
 aa=[v/na for v in a];bb=[v/nb for v in b]
 dot=min(1.0,abs(sum(x*y for x,y in zip(aa,bb))))
 return math.degrees(2*math.acos(dot))
def pq(path,frame,bone,bones):
 data=path.read_bytes();at=((frame*bones)+bone)*7*4
 return struct.unpack_from("<7f",data,at)
INPUT=CASE/"inputs";WORK=CASE/"solver";OUTPUT=CASE/"poses";TEMP=CASE/"tmp"
for folder in (INPUT,WORK,OUTPUT,TEMP):folder.mkdir(exist_ok=False)
trace=json.loads(read(TRACE,"787649d857e825c4b87df37580f372a4f0f647372e61fc5cb553b0ea4232a6e3"))
source_close=ROOT/"imb-stock-weapon-take-20261120/CLOSED-GUN-COUNTER-SOURCE.PRIVATE.json"
read(source_close,"efe48b5baf4c71ffc6899f3917b84f8ff3ea99aeb6712df2d6adf7d181922b7c")
selected={row["role"]:row for row in trace["clips"]}
assert set(selected)=={"player2","soldier2"}
config={"output":str(OUTPUT)}
for role,key,expected in (("player2","playerBody","d3f83b668e2cc2c800666a433d59c7a0a4397a70993816bb12699afd9f9baa48"),
                          ("soldier2","soldierBody","04ca80895b292ab683443b93e3b50012625446298caf4e772d0253289bef4fe7")):
 row=selected[role];part=row["parts"]["gani.body"]
 assert row["frames"]==135 and part["sha256"]==expected
 config[key]=copy_input(Path(part["privateCopy"]),role+".gani.body",expected)
 assert config[key]["bytes"]==part["bytes"]
original=json.loads(read(STOCK/"COUNTER-INPUTS.PRIVATE.json","cbdf3b73dad5a3f98de2e8a94e6e109a9cd52c82ffa7d5cacc12e62b34ce3877"))
common={row["role"]:row["common"] for row in original["selected"]}
for role,key,expected in (("player","playerCommon","e7208c9fd1774438d04e195ff69933367d96b7c18887aca4f968331683e15788"),
                          ("soldier","soldierCommon","676e7360e5d26ba1dbad822042327b72aadbdfaa51f02510e903d77467a6f439")):
 row=common[role];assert row["sha256"]==expected
 config[key]=copy_input(STOCK/row["file"],role+".trk",expected)
 assert config[key]["bytes"]==row["bytes"]
config["ddRig"]=copy_input(PAIR/"DDS3-RIG-JOIN.PRIVATE.json","dds3-rig.json","d4f92e666997e888fa4605fa786c456adc8c884e8b89d9189ec5048725b369b6")
config["playerRig"]=copy_input(PLAYER/"PLAYER2-STOCK-RIG-BINDING.PRIVATE.json","player2-rig.json","33458857d8e2649ee1f714b52eea2bb3e8b581559942cc36e5760657b3376dbd")
config["frig"]=copy_input(PLAYER/"human_finger.frig","human_finger.frig","634c585c6b04c8d3b6118e72c4f4112c3385e927132977c96295095c5ff9d183")
config["playerHelpers"]=copy_input(PLAYER/"sna0_main0_def.frdv","sna0_main0_def.frdv","22f2a52857888c90d6fa92ce82d31ad6328522ce3c8ecfb95fa3515bf9f07d51")
dd_facts=json.loads((INPUT/"dds3-rig.json").read_bytes())
helper_pack=Path(dd_facts["stockFPK"])
before=helper_pack.stat()
with helper_pack.open("rb") as source:
 source.seek(1363216);helpers=source.read(3584)
after=helper_pack.stat()
assert (before.st_size,before.st_mtime_ns)==(after.st_size,after.st_mtime_ns)
assert len(helpers)==3584 and sha(helpers)=="2b820db39517550c643c50a12e157abbc2146a99d2f8cca053320df83d45691a"
new(INPUT/"dds3_main0_def.frdv",helpers);config["ddHelpers"]=info(INPUT/"dds3_main0_def.frdv")
READS.append({"path":str(helper_pack),"offset":1363216,"bytes":3584,"sha256":sha(helpers),
 "kind":"exact retained DDS3 helper member range","priorWholeFpkSHA256":dd_facts["stockFPKSha256"],
 "wholeFpkHashedThisRun":False,"statUnchanged":True})
fk_manifest=json.loads(read(FK))
pins=fk_manifest["copiedSources"];assert len(pins)>=20
critical={"CounterTransfer.cs":"aa7e3ea4babe6b020c971ba5b6f7b491bc3aea9746b6c03ee525fdac02461736",
 "AnimSkinner.cs":"fe6f519723c024fa1819e033e8ab376a4551477b7bcaa5534a7771db67aa307b",
 "GaniFile.cs":"2fab5b608545b3bac491180abff72e40019b8af3507868e5824c8f2e78931a55",
 "FrigFile.cs":"323528e2e2c51c19af41e1a5b628949060124ef9a8278090b660d17dd76b0f7f"}
copied=[]
for pin in pins:
 source=Path(pin["path"]);assert source.suffix.lower()==".cs"
 if source.name in critical:assert pin["sha256"]==critical[source.name]
 data=read(source,pin["sha256"]);new(WORK/source.name,data);copied.append(info(WORK/source.name))
assert set(critical)<=set(row["path"].split(os.sep)[-1] for row in copied)
new(WORK/"StockGunCounter.cs",read(CASE/"StockGunCounter.cs"))
old_project=Path(pins[0]["path"]).parent/"Shoes.csproj"
project=read(old_project).decode("utf-8-sig")
assert project.count("PhaseSoleCli")==1 and "PackageReference" not in project
new(WORK/"GunCounter.csproj",project.replace("PhaseSoleCli","GunCounterCli").encode("utf-8"))
nuget=read(old_project.parent/"NuGet.Config").decode("utf-8-sig")
assert "<clear" in nuget and "http" not in nuget
new(WORK/"NuGet.Config",nuget.encode("utf-8"))
jsave(CASE/"INPUTS.PRIVATE.json",config)
env=dict(os.environ,TEMP=str(TEMP),TMP=str(TEMP),DOTNET_CLI_HOME=str(CASE/"dotnet-home"),
 DOTNET_CLI_TELEMETRY_OPTOUT="1",DOTNET_NOLOGO="1",DOTNET_SKIP_FIRST_TIME_EXPERIENCE="1",
 DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1",MSBUILDDISABLENODEREUSE="1",
 DOTNET_PROCESSOR_COUNT="1",OMP_NUM_THREADS="1")
commands=[
 (["dotnet","build","GunCounter.csproj","-c","Release","--configfile","NuGet.Config","--disable-build-servers",
   "--nologo","-v","quiet","-p:UseSharedCompilation=false","-m:1"],WORK,"BUILD.log"),
 (["dotnet",str(WORK/"bin/Release/net10.0/GunCounter.dll"),str(CASE/"INPUTS.PRIVATE.json"),info(CASE/"INPUTS.PRIVATE.json")["sha256"]],CASE,"DECODE.log")
]
results=[]
for argv,cwd,log in commands:
 with (CASE/log).open("xb") as stream:
  result=subprocess.run(argv,cwd=cwd,env=env,stdin=subprocess.DEVNULL,stdout=stream,stderr=subprocess.STDOUT,
   timeout=45,creationflags=subprocess.CREATE_NO_WINDOW)
 results.append({"argv":argv,"cwd":str(cwd),"exitCode":result.returncode,"log":info(CASE/log)})
 jsave(CASE/("COMMAND-"+str(len(results))+".PRIVATE.json"),results[-1])
 assert result.returncode==0,(CASE/log).read_text("utf-8-sig",errors="replace")[-5000:]
report=json.loads((OUTPUT/"GUN-COUNTER-RIG-READBACK.PRIVATE.json").read_bytes())
seams=json.loads((OUTPUT/"EXIT-ENTRY-MISMATCH.PRIVATE.json").read_bytes())
assert report["targetDirectDrives"]==53 and report["uniqueNativeHashMappings"]==53 and report["identicalRigDriveMappings"]==53
output_files=[]
for clip in report["clips"]:
 assert clip["intervals"]==135 and clip["inclusiveSamples"]==136
 for row in clip["files"]:
  file=Path(row["path"]);actual=info(file);assert actual==row
  multiplier=16 if ".m44." in file.name else 7
  bone_count=1 if ".root." in file.name else clip["bones"]
  assert actual["bytes"]==136*bone_count*multiplier*4
  output_files.append(actual)
independent=[]
for seam,from_name,to_name in ((seams["seams"][0],"player2.on-dds3","soldier2.on-dds3"),
                               (seams["seams"][1],"soldier2.on-dds3","player2.on-dds3")):
 errors=[]
 for joint in seam["joints"]:
  if not joint["unitScaleRotationValid"]:continue
  bone=joint["bone"]
  a=pq(OUTPUT/(from_name+".local.pq.f32"),135,bone,96)
  b=pq(OUTPUT/(to_name+".local.pq.f32"),0,bone,96)
  measured=qangle(a[3:],b[3:]);errors.append(abs(measured-joint["angleDegrees"]))
 assert errors and max(errors)<.01,max(errors)
 independent.append({"label":seam["label"],"validDrivenJoints":len(errors),
  "maximumIndependentQuaternionAngleDifferenceDegrees":max(errors),
  "maximumDrivenLocalAngleDegrees":seam["drivenLocalRotationDegrees"]["maximum"],
  "rmsDrivenLocalAngleDegrees":seam["drivenLocalRotationDegrees"]["rms"],
  "rawRootDisplacementMetres":seam["rawSourceRootDisplacementMetres"],
  "rawRootRotationDegrees":seam["rawSourceRootAngleDegrees"]})
for key in ("playerBody","soldierBody"):
 actual=info(Path(config[key]["path"]));assert actual==config[key]
for role,key in (("player2","playerBody"),("soldier2","soldierBody")):
 part=selected[role]["parts"]["gani.body"];assert info(Path(part["privateCopy"]))["sha256"]==config[key]["sha256"]
jsave(CASE/"INDEPENDENT-SEAMS.PRIVATE.json",{"checks":independent,"sourceF32Only":True,"poseCorrections":False})
jsave(CASE/"READ-LEDGER.PRIVATE.json",{"reads":READS,"datOrMtarFileOpens":0,"selectedTrackReextractions":0,
 "oneOfflineWorker":True,"logicalProcessors":1,"nativeGame":False})
now=datetime.datetime.now(datetime.timezone.utc).isoformat()
handoff=f"""# Stock gun-counter decode on ordinary DDS3

Private offline check, {now}. Both selected stock bodies decode for135 source intervals with136 inclusive integer poses. All56 body controls are preserved exactly across the two original18-unit layouts. The53 source Player2 named drives map uniquely to the same53 DDS3 native drives; target uses96 bones,4 IK jobs and27 character helper operators. Original normal-fatigues Player2 uses153 bones,4 IK jobs and43 helpers and is retained as a separate source-basis evaluation.

No DAT/MTAR file was opened. Already saved884/908B common layouts and the two selected24,080/25,408B bodies were reused; only the exact3,584B retained DDS3 helper FPK range was read. One single-CPU finite worker built and decoded the motions. Original payloads are unchanged.

Pose buffers and per-bone order are in poses/*.POSES.PRIVATE.json. Matrix buffers are float32 row-major System.Numerics model transforms before viewShift. Motion PQ buffers apply only the saved action-root quaternion and translation, with identity external placement. Local PQ buffers are bone-parent relative. PQ fields are position XYZ and quaternion XYZW. Raw source frame indices are used; native seconds/rate are not asserted.

Exit135 to opposite entry0 was measured in the common DDS3 bone-parent frame with action-root placement excluded, with raw source-root changes reported separately:
{json.dumps(independent,indent=2)}

These are pose and endpoint diagnostics. No in-game/visual compatibility, synchronized pair placement, hand contact, floor support, prop visibility/transfer, smooth loop or native timing was proved. No correction, skin placement, source substitution, animation timing change, archive/package/install or public output was authored. Source/event trace remains owned by the references agent. Root owns independent acceptance and current continuity.
"""
new(CASE/"HANDOFF.md",handoff.encode("utf-8"))
closure={"schema":"stock-gun-counter-dds3-pose-closure-v1","createdUtc":now,
 "sourceTrace":info(TRACE),"sourceClosure":info(source_close),
 "inputs":info(CASE/"INPUTS.PRIVATE.json"),"solverManifest":info(FK),"copiedSources":copied,
 "authored":[info(CASE/"StockGunCounter.cs"),info(CASE/"Check-Gun-Counter.py")],
 "commands":results,"report":info(OUTPUT/"GUN-COUNTER-RIG-READBACK.PRIVATE.json"),
 "exitEntry":info(OUTPUT/"EXIT-ENTRY-MISMATCH.PRIVATE.json"),"independent":info(CASE/"INDEPENDENT-SEAMS.PRIVATE.json"),
 "readLedger":info(CASE/"READ-LEDGER.PRIVATE.json"),"handoff":info(CASE/"HANDOFF.md"),
 "outputs":output_files,"sourceTrackBodiesUnchanged":True,"nativeGame":False,
 "seams":independent,"placementCorrectionOrTimingChange":False,
 "limits":["No visuals rendered","No native/contact/prop proof","Raw root tracks are independent bank source frames; no pair alignment assumed",
  "Endpoint mismatch alone does not establish runtime blend behavior","Raw integer samples only; denser FK may be needed for continuous foot assessment"]}
jsave(CASE/"CLOSED-STOCK-GUN-MOTION.PRIVATE.json",closure)
jsave(CASE/"WRITER-ACK.PRIVATE.json",{"createdUtc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
 "closure":info(CASE/"CLOSED-STOCK-GUN-MOTION.PRIVATE.json"),"writerClosed":True,"noFurtherWrites":True,
 "scope":"Private offline motion packet only; no native/parent/process/guard closure asserted"})
print(json.dumps({"closure":info(CASE/"CLOSED-STOCK-GUN-MOTION.PRIVATE.json"),
 "writerAck":info(CASE/"WRITER-ACK.PRIVATE.json"),"seams":independent,"poseFiles":len(output_files)},indent=2))

