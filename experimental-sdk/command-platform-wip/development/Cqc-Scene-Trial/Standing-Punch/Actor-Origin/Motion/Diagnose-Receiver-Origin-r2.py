from pathlib import Path
import hashlib,json,os,shutil,subprocess,sys
sys.stdout.reconfigure(encoding="utf-8")
H=Path(r"C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e/imb-punch-receiver-origin-20261120")
R=H/"diagnostic-r2";R.mkdir();W=R/"solver";W.mkdir();O=R/"readback";O.mkdir();T=R/"tmp";T.mkdir()
def info(p):return {"path":str(p),"bytes":p.stat().st_size,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()}
def save(p,v):
    with p.open("x",encoding="utf-8") as f:json.dump(v,f,indent=2);f.write("\n")
old=H/"ReceiverOrigin.cs";text=old.read_text(encoding="utf-8")
needle='''                Require(maximum < 0.01 && orientation < 0.001 && soleMaximum < 0.01 && heightMaximum < 0.01 &&
                    relativeGoalMaximum < 0.001 && rootTravelMaximum < 0.001,
                    "Rigid world-space equivalence at all 305 original poses and complete soles");'''
assert text.count(needle)==1
replacement='''                Console.WriteLine($"ALL_FIVE_METRICS boneMm={maximum:R} angleDeg={orientation:R} soleMm={soleMaximum:R} heightMm={heightMaximum:R} relativeGoalMm={relativeGoalMaximum:R} rootTravelMm={rootTravelMaximum:R} modelBoneMm={modelMaximum:R}");'''
text=text.replace(needle,replacement).replace('status = "RIGID_HORIZONTAL_BASIS_CHANGE_VERIFIED_ON_REOPENED_RECEIVER"','status = "DIAGNOSTIC_ONLY_NOT_YET_ACCEPTED"')
with (R/"ReceiverOrigin-Diagnostic-r2.cs").open("x",encoding="utf-8") as f:f.write(text)
for p in (H/"solver").glob("*.cs"):
    if p.name!="ReceiverOrigin.cs":shutil.copyfile(p,W/p.name)
shutil.copyfile(R/"ReceiverOrigin-Diagnostic-r2.cs",W/"ReceiverOrigin.cs")
for name in ("ReceiverOrigin.csproj","NuGet.Config"):shutil.copyfile(H/"solver"/name,W/name)
cfg=json.loads((H/"INPUTS.PRIVATE.json").read_bytes());cfg["output"]=str(O);save(R/"INPUTS.PRIVATE.json",cfg)
env=dict(os.environ,TEMP=str(T),TMP=str(T),DOTNET_CLI_HOME=str(R/"dotnet-home"),DOTNET_CLI_TELEMETRY_OPTOUT="1",
    DOTNET_NOLOGO="1",DOTNET_SKIP_FIRST_TIME_EXPERIENCE="1",DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1",
    MSBUILDDISABLENODEREUSE="1",DOTNET_PROCESSOR_COUNT="1",OMP_NUM_THREADS="1")
for i,(argv,cwd,log) in enumerate([
    (["dotnet","build","ReceiverOrigin.csproj","-c","Release","--configfile","NuGet.Config","--disable-build-servers","--nologo","-v","quiet","-p:UseSharedCompilation=false","-m:1"],W,"BUILD.log"),
    (["dotnet",str(W/"bin/Release/net10.0/ReceiverOrigin.dll"),str(R/"INPUTS.PRIVATE.json"),info(R/"INPUTS.PRIVATE.json")["sha256"]],R,"DECODE.log")],1):
    with (R/log).open("xb") as f:r=subprocess.run(argv,cwd=cwd,env=env,stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,timeout=90,creationflags=subprocess.CREATE_NO_WINDOW)
    save(R/f"COMMAND-{i}.PRIVATE.json",{"argv":argv,"cwd":str(cwd),"exitCode":r.returncode,"log":info(R/log)})
    assert r.returncode==0,(R/log).read_text(encoding="utf-8-sig",errors="replace")[-7000:]
d=json.loads((O/"RECEIVER-ORIGIN-READBACK.PRIVATE.json").read_bytes())
for row in d["results"]:
    before=H/"readback"/row["candidate"]/Path(row["file"]).name
    assert info(before)["sha256"]==row["sha256"],"Reporting-only revision must preserve candidate bytes"
save(R/"REPORTING-ONLY-REVISION.PRIVATE.json",{"beforeSource":info(old),"afterSource":info(R/"ReceiverOrigin-Diagnostic-r2.cs"),
    "change":"Preserve measurements instead of throwing before report. No body math or acceptance threshold changed; report explicitly diagnostic only.",
    "bothCandidateHashesSameAsFirstAttempt":True,"priorFailedCommand":info(H/"COMMAND-2.PRIVATE.json"),"readback":info(O/"RECEIVER-ORIGIN-READBACK.PRIVATE.json")})
print((R/"DECODE.log").read_text(encoding="utf-8-sig"))
print(json.dumps({"report":info(O/"RECEIVER-ORIGIN-READBACK.PRIVATE.json"),"offset":d["offsetXYZ"],
    "results":[{k:v for k,v in r.items() if k!="perPlacement"} for r in d["results"]],
    "originalRoots":d["sourceBodies"]},indent=2))
