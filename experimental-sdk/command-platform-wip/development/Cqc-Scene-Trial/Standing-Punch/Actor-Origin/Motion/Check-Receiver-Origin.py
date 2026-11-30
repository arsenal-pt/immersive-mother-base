"""One finite receiver-origin diagnostic and rigid-basis check. No DAT/MTAR access."""
from pathlib import Path
import datetime,hashlib,json,os,shutil,struct,subprocess,sys
sys.stdout.reconfigure(encoding="utf-8")
H=Path(__file__).resolve().parent
N=H.parent
READS=[]
def sha(data):return hashlib.sha256(data).hexdigest()
def new(p,data):
    with p.open("xb") as f:f.write(data)
def read(p,expected=None):
    assert p.suffix.lower() not in (".dat",".mtar"),"No whole archives or banks"
    data=p.read_bytes();actual=sha(data)
    if expected:assert actual==expected,(str(p),actual,expected)
    READS.append({"path":str(p),"bytes":len(data),"sha256":actual})
    return data
def info(p):return {"path":str(p),"bytes":p.stat().st_size,"sha256":sha(p.read_bytes())}
def save(p,value):new(p,(json.dumps(value,indent=2,ensure_ascii=False)+"\n").encode("utf-8"))
def copy(p,name,expected):
    target=INPUT/name;new(target,read(p,expected));return info(target)
for folder in ("inputs","solver","readback","tmp"):
    (H/folder).mkdir(exist_ok=False)
INPUT=H/"inputs";WORK=H/"solver";OUT=H/"readback"
seam_path=N/"imb-punch-command-seams-20261119/PUNCH-COMMAND-SEAMS.PRIVATE.json"
seam=json.loads(read(seam_path,"fbd96c2b75c40c7518f27a2eb0b5fae00774da8d8d8833e2c795b8e131136d28"))
expected={
"drill_lead":"f9a2eba2803a74f44c5c34e6af5478a7ee11876ee791549dbd348ecb60391033",
"drill_partner":"18125907a791fa3022fb90cd5f51e930334be7b73819da5ac257b4e416f61ed4",
"hold_punch":"92744c610850151fa09912bf9f94884121f431d4f1c131529d0811ec583150f7",
"hold_recoil":"7422da1bfe9308d5e1e181fa59de8c7fbf14131a6e034d800f74db69ee8e77a8"}
config={"output":str(OUT),"seamReceipt":info(seam_path)}
for role,pin in expected.items():
    row=seam["physicalBodies"][role];assert row["sha256"]==pin
    config[role]=copy(Path(row["path"]),role+".gani.body",pin)
    assert config[role]["bytes"]==row["bytes"]
old_config=json.loads(read(N/"imb-stock-gun-counter-motion-20261120/INPUTS.PRIVATE.json"))
for key in ("soldierCommon","ddRig","frig","ddHelpers"):
    row=old_config[key];config[key]=copy(Path(row["path"]),Path(row["path"]).name,row["sha256"])
config["weights"]=copy(N/"imb-cqc-soldier-counter-20261118/counter-ground/SOLE-WEIGHTS.PRIVATE.json",
    "SOLE-WEIGHTS.PRIVATE.json","741e81b8147fe32a474cc9125984c7dfb90bf0fb392ac955d9fdbd01dfa0d6d6")
def xyz(value):
    return [value[k] for k in ("x","y","z")] if isinstance(value,dict) else list(value)
placements=[];seen=set()
for index,row in enumerate(seam["joins"]):
    for key in ("oldCommandFrame","newCommandFrame"):
        frame=row[key];position=xyz(frame["position"]);yaw=frame["yawRadians"]
        unique=(row["station"],struct.pack("<4f",*position,yaw))
        if unique in seen:continue
        seen.add(unique);placements.append({"station":row["station"],"position":position,"yawRadians":yaw,
            "sourceJoinIndex":index,"sourceFrameField":key})
assert {r["station"] for r in placements}=={1,2} and len(placements)<=32
config["placements"]=placements
fk=json.loads(read(N/"imb-counter-grip-continuity-20261120/FK-READER-SOURCES.PRIVATE.json"))
critical={"CounterTransfer.cs":"aa7e3ea4babe6b020c971ba5b6f7b491bc3aea9746b6c03ee525fdac02461736",
"AnimSkinner.cs":"fe6f519723c024fa1819e033e8ab376a4551477b7bcaa5534a7771db67aa307b",
"GaniFile.cs":"2fab5b608545b3bac491180abff72e40019b8af3507868e5824c8f2e78931a55",
"FrigFile.cs":"323528e2e2c51c19af41e1a5b628949060124ef9a8278090b660d17dd76b0f7f"}
sources=[];seen_names=set()
for row in fk["copiedSources"]:
    p=Path(row["path"]);assert p.suffix.lower()==".cs"
    if p.name in critical:assert row["sha256"]==critical[p.name]
    new(WORK/p.name,read(p,row["sha256"]));sources.append(info(WORK/p.name));seen_names.add(p.name)
assert set(critical)<=seen_names
new(WORK/"ReceiverOrigin.cs",read(H/"ReceiverOrigin.cs"))
project_parent=Path(fk["copiedSources"][0]["path"]).parent
project=read(project_parent/"Shoes.csproj").decode("utf-8-sig")
assert project.count("PhaseSoleCli")==1 and "PackageReference" not in project
new(WORK/"ReceiverOrigin.csproj",project.replace("PhaseSoleCli","ReceiverOriginCli").encode("utf-8"))
nuget=read(project_parent/"NuGet.Config")
assert b"http" not in nuget and b"<clear" in nuget
new(WORK/"NuGet.Config",nuget)
save(H/"INPUTS.PRIVATE.json",config)
semantics=[]
for filename,words in [("AnimSkinner.cs",["DiagIkRootMode","rootInv","rootPos","rootRot","worldSpace","WorldSpace"]),
                       ("GaniFile.cs",["DecodeV2Gani","case 32","ReadVector","VectorRaw","SegmentType.Vec"])]:
    p=WORK/filename;lines=p.read_text(encoding="utf-8-sig").splitlines();indices=set()
    for i,line in enumerate(lines):
        if any(word in line for word in words):indices.update(range(max(0,i-3),min(len(lines),i+6)))
    semantics.append({"source":info(p),"lines":[{"line":i+1,"text":lines[i]} for i in sorted(indices)]})
save(H/"CODEC-AND-GOAL-SEMANTICS.PRIVATE.json",{"sources":semantics,
    "retainedWriter":info(N/"imbfoot9/paired2/solver/Make-Station-Relative-Phases.cs"),
    "meaning":"Raw vector key X/Z coordinate re-expression. Actual solver inverse-root semantics are pinned, and the root-only control is tested separately."})
save(H/"SETUP-OBSERVATION.PRIVATE.json",{"preservedScript":info(H/"Inspect-Punch-Origin.py"),
    "initialInspectionExit":1,"error":"UnicodeEncodeError: cp1252 cannot encode U+2192 while printing pinned source line120..; no motion read/write or candidate generation happened in that inspection.",
    "reason":"A console reporting encoding failure only. New worker uses UTF-8; original inspection source retained."})
env=dict(os.environ,TEMP=str(H/"tmp"),TMP=str(H/"tmp"),DOTNET_CLI_HOME=str(H/"dotnet-home"),
    DOTNET_CLI_TELEMETRY_OPTOUT="1",DOTNET_NOLOGO="1",DOTNET_SKIP_FIRST_TIME_EXPERIENCE="1",
    DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1",MSBUILDDISABLENODEREUSE="1",
    DOTNET_PROCESSOR_COUNT="1",OMP_NUM_THREADS="1",PYTHONUTF8="1")
commands=[
(["dotnet","build","ReceiverOrigin.csproj","-c","Release","--configfile","NuGet.Config","--disable-build-servers","--nologo","-v","quiet","-p:UseSharedCompilation=false","-m:1"],WORK,"BUILD.log",60),
(["dotnet",str(WORK/"bin/Release/net10.0/ReceiverOrigin.dll"),str(H/"INPUTS.PRIVATE.json"),info(H/"INPUTS.PRIVATE.json")["sha256"]],H,"DECODE.log",90)]
for index,(argv,cwd,log,bound) in enumerate(commands,1):
    with (H/log).open("xb") as stream:
        result=subprocess.run(argv,cwd=cwd,env=env,stdin=subprocess.DEVNULL,stdout=stream,stderr=subprocess.STDOUT,
            timeout=bound,creationflags=subprocess.CREATE_NO_WINDOW)
    save(H/f"COMMAND-{index}.PRIVATE.json",{"argv":argv,"cwd":str(cwd),"exitCode":result.returncode,"log":info(H/log)})
    assert result.returncode==0,(H/log).read_text(encoding="utf-8-sig",errors="replace")[-7000:]
report=json.loads(read(OUT/"RECEIVER-ORIGIN-READBACK.PRIVATE.json"))
assert report["status"]=="RIGID_HORIZONTAL_BASIS_CHANGE_VERIFIED_ON_REOPENED_RECEIVER"
for role,row in seam["physicalBodies"].items():
    assert info(Path(row["path"]))["sha256"]==expected[role]
for key in ("drill_partner","drill_lead","hold_punch","hold_recoil","soldierCommon","ddRig","frig","ddHelpers","weights"):
    assert info(Path(config[key]["path"]))==config[key]
body_results=[]
for row in report["results"]:
    actual=info(Path(row["file"]));assert actual["sha256"]==row["sha256"] and actual["bytes"]==row["bytes"]
    body_results.append(actual)
save(H/"READ-LEDGER.PRIVATE.json",{"reads":READS,"archiveOrMtarReads":0,"oneOfflineWorker":True,
    "logicalProcessors":1,"nativeGame":False,"upstreamBodiesUnchanged":True})
save(H/"CLOSED-RECEIVER-ORIGIN.PRIVATE.json",{"status":"CLOSED_PRIVATE_BODY_CANDIDATE",
    "utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"readback":info(OUT/"RECEIVER-ORIGIN-READBACK.PRIVATE.json"),
    "candidate":body_results[1],"diagnostic":body_results[0],"offsetXYZ":report["offsetXYZ"],
    "sourceSHA256":expected["drill_partner"],"maximumBoneMm":report["maximumBoneMm"],
    "maximumWeightedSoleMm":report["maximumWeightedSoleMm"],"rootOnlyDiagnosticBoneMm":report["rootOnlyDiagnosticBoneMm"],
    "sourceBodies":report["sourceBodies"],"authoredSources":[info(Path(__file__)),info(H/"ReceiverOrigin.cs")],
    "sourceManifest":sources,"readLedger":info(H/"READ-LEDGER.PRIVATE.json"),
    "semantics":info(H/"CODEC-AND-GOAL-SEMANTICS.PRIVATE.json"),"poseCSV":info(OUT/"ALL-305-POSES.PRIVATE.csv"),
    "unchangedOtherBodies":True,"newPhysicalArchive":False,"nativeGame":False,
    "nextOwner":"Root binds the localized receiver command origin, independently reopens its real bank/package, and verifies gameplay."})
save(H/"WRITER-ACK.PRIVATE.json",{"writerClosed":True,"workerExited":True,"noFurtherWrites":True,
    "closure":info(H/"CLOSED-RECEIVER-ORIGIN.PRIVATE.json"),"nativeGame":False})
print((H/"DECODE.log").read_text(encoding="utf-8-sig"))
print(json.dumps({"closure":info(H/"CLOSED-RECEIVER-ORIGIN.PRIVATE.json"),
    "ack":info(H/"WRITER-ACK.PRIVATE.json"),"candidate":body_results[1],"offset":report["offsetXYZ"],
    "rootOnlyDiagnosticBoneMm":report["rootOnlyDiagnosticBoneMm"],"maximumBoneMm":report["maximumBoneMm"],
    "maximumWeightedSoleMm":report["maximumWeightedSoleMm"],"roots":report["sourceBodies"],
    "candidateRoot":report["results"][1]["root"],"placements":len(placements)},indent=2))
