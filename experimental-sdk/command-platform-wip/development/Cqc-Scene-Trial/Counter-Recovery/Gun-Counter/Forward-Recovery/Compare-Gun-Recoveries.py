"""Fixed endpoint comparison of two explicitly retained forward recovery chains."""
from pathlib import Path
import datetime,hashlib,json,math,os,struct,subprocess
CASE=Path("C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e/imb-gun-counter-recovery-edges-20261120")
ROOT=CASE.parent
GUN=ROOT/"imb-stock-gun-counter-motion-20261120"
FWD=ROOT/"imb-cqc-soldier-counter-20261118/counter-ground/forward-contact"
WATCH=ROOT/"imb-counter-watch-20261118"
READS=[]
def sha(data):return hashlib.sha256(data).hexdigest()
def new(path,data):
 with path.open("xb") as output:output.write(data)
def read(path,expected=None):
 assert path.suffix.lower() not in (".dat",".mtar",".fpk",".fpkd"),"Retained loose inputs only"
 data=path.read_bytes();h=sha(data)
 if expected:assert h==expected,(str(path),h,expected)
 READS.append({"path":str(path),"bytes":len(data),"sha256":h})
 return data
def info(path):
 data=path.read_bytes();return {"path":str(path),"bytes":len(data),"sha256":sha(data)}
def jsave(path,value):new(path,(json.dumps(value,indent=2,ensure_ascii=False)+"\n").encode("utf-8"))
def normal(q):
 length=math.sqrt(sum(v*v for v in q));return tuple(v/length for v in q)
def qangle(a,b):
 a=normal(a);b=normal(b);return math.degrees(2*math.acos(min(1.0,abs(sum(x*y for x,y in zip(a,b))))))
def qrotate(q,v):
 x,y,z,w=normal(q);vx,vy,vz=v
 tx=2*(y*vz-z*vy);ty=2*(z*vx-x*vz);tz=2*(x*vy-y*vx)
 return (vx+w*tx+y*tz-z*ty,vy+w*ty+z*tx-x*tz,vz+w*tz+x*ty-y*tx)
def minus(a,b):return tuple(x-y for x,y in zip(a,b))
def length(v):return math.sqrt(sum(x*x for x in v))
INPUT=CASE/"inputs";WORK=CASE/"solver";OUTPUT=CASE/"endpoints";TEMP=CASE/"tmp"
for folder in (INPUT,WORK,OUTPUT,TEMP):folder.mkdir(exist_ok=False)
closed=json.loads(read(GUN/"CLOSED-STOCK-GUN-MOTION.PRIVATE.json","b974bf44f6b4a51d540d690e370bd8b3e7beb79ff72c26b52276530bc4b6dae9"))
gun_inputs=json.loads(read(Path(closed["inputs"]["path"]),closed["inputs"]["sha256"]))
fw_raw=read(FWD/"FORWARD-CONTACT-READBACK.PRIVATE.json");fw=json.loads(fw_raw)
assert fw["sourceTimeForward"] and fw["fixedActorTransforms"] and fw["bodyBones"]==96
watch_raw=read(WATCH/"CLOSED-WATCH-HANDOFF.PRIVATE.json");watch=json.loads(watch_raw)
assert watch["status"]=="CLOSED_AUTHORED_WATCH_NUMERIC_PASS_VISUAL_PENDING"
config={"output":str(OUTPUT),"inputs":{},"clips":[],"edges":[]}
for key in ("soldierCommon","ddRig","frig","ddHelpers"):
 row=gun_inputs[key];source=Path(row["path"]);data=read(source,row["sha256"])
 dest=INPUT/source.name;new(dest,data);config["inputs"][key]=info(dest)
def clip(id,path,expected,intervals,subject,clock):
 data=read(path,expected);dest=INPUT/(id+".gani.body");new(dest,data)
 config["clips"].append({"id":id,"path":str(dest),"sha256":expected,"intervals":intervals,"subject":subject,"clock":clock})
for role,key in (("gun_player","playerBody"),("gun_soldier","soldierBody")):
 row=gun_inputs[key];clip(role,Path(row["path"]),row["sha256"],135,
 "selected gun-counter body evaluated on ordinary DDS3","native body indices0..135; native seconds not asserted")
source_clocks={}
for id in ("counter","fall","recover_a","recover_b","step_counter","step_risen"):
 row=fw["outputs"][id]
 times=row["sourceTimes"];assert all(b>=a for a,b in zip(times,times[1:])),"No backward source time"
 subject="prior standing counter, retargeted Player2 on DDS3" if id in ("counter","step_counter") else "prior fallen ordinary DD/forward rise"
 clock={"authoredIntervals":row["authoredIntervals"],"sourceIntervals":row["sourceIntervals"],
  "sourceTimesFirst":times[0],"sourceTimesLast":times[-1],"sourceTimesCount":len(times),
  "sourceTimeMonotonicForward":True,"nativeSharedPairClockProved":False}
 source_clocks[id]=clock
 clip(id,FWD/("dd-contact-"+id+".gani.body"),row["bodySha"],row["authoredIntervals"],subject,clock)
for id,expected,intervals,row in zip(("watch_a","watch_b"),
 ("3c811874a083f460afc02a2841585153da2c079b594b448d8bbac4b80aebc060","74bdfa8c418959ecc78deb1a16b244399a2a17efbfc5bc5faed40efc6e2fc2df"),
 (221,230),watch["bodies"]):
 assert row["sha256"]==expected and row["intervals"]==intervals
 clip(id,Path(row["path"]),expected,intervals,"authored ordinary DD standing watch after prior counter",
 {"watchRange":row["watchRange"],"authoredClock":watch["clock"],"nativeRateProved":False})
def edge(label,kind,a,b):
 config["edges"].append({"label":label,"kind":kind,"from":a,"fromEnd":"exit","to":b,"toEnd":"entry"})
for gun in ("gun_player","gun_soldier"):
 edge(gun+"--standing_watch","gun_to_candidate",gun,"watch_a")
 edge(gun+"--receiver_rise","gun_to_candidate",gun,"recover_a")
for a,b in (("watch_a","watch_b"),("watch_b","step_counter"),("recover_a","recover_b"),("recover_b","step_risen")):
 edge(a+"--"+b,"retained_forward_internal",a,b)
edge("step_counter--fall_ready","candidate_to_next_ready","step_counter","fall")
edge("step_risen--counter_ready","candidate_to_next_ready","step_risen","counter")
config["clock"]={"standingChain":["watch_a221","watch_b230","step_counter96"],
 "receiverChain":["recover_a203","recover_b230","step_risen96"],
 "readyReferences":{"counter":"entry0","fall":"entry0"},
 "noNewTimingOrBackwardPlayback":True,
 "historicalReadyJoins":"Old source applies its stored half-turn/mirrored-station frame at ready edges. This comparison applies none of that to the gun bodies and measures invariant local/pelvis posture plus raw roots separately."}
source_pins=[]
for row in closed["copiedSources"]:
 source=Path(row["path"]);data=read(source,row["sha256"]);new(WORK/source.name,data);source_pins.append(info(WORK/source.name))
gun_cs=next(row for row in closed["authored"] if row["path"].endswith("StockGunCounter.cs"))
new(WORK/"StockGunCounter.cs",read(Path(gun_cs["path"]),gun_cs["sha256"]))
new(WORK/"RecoveryEdges.cs",read(CASE/"RecoveryEdges.cs"))
project=read(GUN/"solver/GunCounter.csproj").decode("utf-8-sig")
assert project.count("GunCounterCli")==1 and "PackageReference" not in project
new(WORK/"RecoveryEdges.csproj",project.replace("GunCounterCli","RecoveryEdgeCli").encode("utf-8"))
nuget=read(GUN/"solver/NuGet.Config");assert b"<clear" in nuget and b"http" not in nuget
new(WORK/"NuGet.Config",nuget)
jsave(CASE/"INPUTS.PRIVATE.json",config)
env=dict(os.environ,TEMP=str(TEMP),TMP=str(TEMP),DOTNET_CLI_HOME=str(CASE/"dotnet-home"),
 DOTNET_CLI_TELEMETRY_OPTOUT="1",DOTNET_NOLOGO="1",DOTNET_SKIP_FIRST_TIME_EXPERIENCE="1",
 DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1",MSBUILDDISABLENODEREUSE="1",DOTNET_PROCESSOR_COUNT="1",OMP_NUM_THREADS="1")
commands=[
 (["dotnet","build","RecoveryEdges.csproj","-c","Release","--configfile","NuGet.Config","--disable-build-servers","--nologo","-v","quiet","-p:UseSharedCompilation=false","-m:1"],WORK,"BUILD.log"),
 (["dotnet",str(WORK/"bin/Release/net10.0/RecoveryEdges.dll"),str(CASE/"INPUTS.PRIVATE.json"),info(CASE/"INPUTS.PRIVATE.json")["sha256"]],CASE,"COMPARE.log")]
command_results=[]
for argv,cwd,name in commands:
 with (CASE/name).open("xb") as output:
  result=subprocess.run(argv,cwd=cwd,env=env,stdin=subprocess.DEVNULL,stdout=output,stderr=subprocess.STDOUT,
   timeout=45,creationflags=subprocess.CREATE_NO_WINDOW)
 command_results.append({"argv":argv,"cwd":str(cwd),"exitCode":result.returncode,"log":info(CASE/name)})
 jsave(CASE/("COMMAND-"+str(len(command_results))+".PRIVATE.json"),command_results[-1])
 assert result.returncode==0,(CASE/name).read_text("utf-8-sig",errors="replace")[-5000:]
report=json.loads((OUTPUT/"RECOVERY-EDGE-READBACK.PRIVATE.json").read_bytes())
cache={}
def poses(id,mode,end):
 key=(id,mode)
 if key not in cache:cache[key]=(OUTPUT/(id+"."+mode+".pq.f32")).read_bytes()
 frame=0 if end=="entry" else 1
 return [struct.unpack_from("<7f",cache[key],((frame*96)+bone)*7*4) for bone in range(96)]
outputs=[]
for row in report["clips"]:
 for file in row["files"]:
  assert info(Path(file["path"]))==file and file["bytes"]==2*96*7*4
  outputs.append(file)
# Same two gun endpoints must reproduce the completed packet exactly, not just approximately.
gun_endpoint_checks=[]
for new_id,old_id in (("gun_player","player2.on-dds3"),("gun_soldier","soldier2.on-dds3")):
 previous=read(GUN/"poses"/(old_id+".local.pq.f32"))
 expected=previous[:96*7*4]+previous[135*96*7*4:136*96*7*4]
 actual=(OUTPUT/(new_id+".local.pq.f32")).read_bytes();assert actual==expected
 gun_endpoint_checks.append({"id":new_id,"bothEndpointLocalBuffersBitExact":True})
edge_index={row["label"]:row for row in config["edges"]}
independent=[]
for row in report["edges"]:
 spec=edge_index[row["label"]]
 a=poses(spec["from"],"local","exit");b=poses(spec["to"],"local","entry")
 angle_errors=[]
 for joint in row["jointAndRoot"]["joints"]:
  if joint["unitScaleRotationValid"]:
   measured=qangle(a[joint["bone"]][3:],b[joint["bone"]][3:])
   angle_errors.append(abs(measured-joint["angleDegrees"]))
 assert angle_errors and max(angle_errors)<.01
 am=poses(spec["from"],"model","exit");bm=poses(spec["to"],"model","entry")
 foot_errors=[]
 for foot in row["feetAndHands"]["legIkEffectors"]:
  bone=foot["bone"];assert bone in (15,19)
  def relative(body):
   p=body[0];q=normal(p[3:]);inverse=(-q[0],-q[1],-q[2],q[3])
   return qrotate(inverse,minus(body[bone][:3],p[:3]))
  af=relative(am);bf=relative(bm)
  foot_errors.append(abs(length(minus(af,bf))-foot["pelvisRelativeDisplacementMetres"]))
 assert max(foot_errors)<.00002
 stats=row["jointAndRoot"]["drivenLocalRotationDegrees"]
 independent.append({"label":row["label"],"kind":row["kind"],
  "maxLocalDegrees":stats["maximum"],"rmsLocalDegrees":stats["rms"],"validJoints":stats["valid"],
  "feetPelvisDeltaMm":[1000*f["pelvisRelativeDisplacementMetres"] for f in row["feetAndHands"]["legIkEffectors"]],
  "wristsPelvisDeltaMm":[1000*f["pelvisRelativeDisplacementMetres"] for f in row["feetAndHands"]["wrists"]],
  "rawRootDeltaMetres":row["jointAndRoot"]["rawSourceRootDisplacementMetres"],
  "rawRootDegrees":row["jointAndRoot"]["rawSourceRootAngleDegrees"],
  "independentMaxLocalAngleErrorDegrees":max(angle_errors),"independentMaxFootDistanceErrorM":max(foot_errors)})
jsave(CASE/"INDEPENDENT-EDGE-CHECKS.PRIVATE.json",{"gunEndpointControls":gun_endpoint_checks,"edges":independent})
# Save the real decoded exit templates; no authored recovery/stance/placement.
templates={}
gun_meta=json.loads((GUN/"poses/GUN-COUNTER-RIG-READBACK.PRIVATE.json").read_bytes())
bone_order=next(row for row in gun_meta["clips"] if row["label"]=="player2.on-dds3")["boneOrder"]
for id in ("gun_player","gun_soldier"):
 local=poses(id,"local","exit");model=poses(id,"model","exit")
 templates[id]={"sourceFrame":135,"localPQ":local,"modelPQ":model,
 "boneOrder":bone_order,"qualification":"Observed decoded exit only. This is data, not a new stance or transition."}
jsave(CASE/"GUN-EXIT-POSE-TEMPLATES.PRIVATE.json",templates)
jsave(CASE/"READ-LEDGER.PRIVATE.json",{"inputs":READS,"datMtarOrPackOpens":0,"oneEndpointWorker":True,
 "logicalProcessors":1,"nativeGame":False,"reencodedBodies":0,"placementCorrections":0})
now=datetime.datetime.now(datetime.timezone.utc).isoformat()
brief=[row for row in independent if row["kind"]!="retained_forward_internal"]
handoff=f"""# Retained forward-recovery endpoint comparison

Private, offline, {now}. Two fixed retained chains were considered: standing watch221+230 then step_counter96; and fallen-receiver recover_a203+recover_b230 then step_risen96. Their source clocks and forward direction are retained in INPUTS. These are prior authored/native-source grounded-counter chains, not original synchronized gun-counter timing.

Only fixed entries/exits were decoded on the exact96-bone DDS3 rig with53 direct drives,4 IK jobs and27 helpers. No interior-frame search, body write, backward time, re-encode, guessed stance, station offset or anchor correction occurred. The two gun exits reproduce the completed gun packet's local-pose buffers bit for bit.

Measurements: bone-parent local rotations exclude source/action-root placement; feet and wrists are measured in actual dense pelvis-bone0 coordinates. Leg IK effectors15/19 are bone origins, not shoe soles. Raw roots are quoted separately as source data and are not distances to walk or corrections to apply. Historical recovery ready joins used their own stored half-turn station mapping; none was applied to the gun clips.

{json.dumps(brief,indent=2)}

All53 local-joint comparisons and the pelvis-relative foot distances were independently recomputed from F32 endpoint arrays. Internal chain seams are also retained as controls. Numeric gun exit templates are saved for identifying an actual forward gun-end-to-ready transition. No new transition, placement or timing was created. A small pose gap alone would still need full-character/native blend, foot, prop and contact checks.

No DAT/MTAR/pack was opened and no G/E/native/public file changed. Prior packets remain immutable. Root owns interpretation, any next source request, independent acceptance and canonical updates.
"""
new(CASE/"HANDOFF.md",handoff.encode("utf-8"))
receipt={"schema":"gun-counter-retained-recovery-edges-v1","createdUtc":now,
 "gunPacket":info(GUN/"CLOSED-STOCK-GUN-MOTION.PRIVATE.json"),
 "forwardReadback":info(FWD/"FORWARD-CONTACT-READBACK.PRIVATE.json"),
 "watchClosure":info(WATCH/"CLOSED-WATCH-HANDOFF.PRIVATE.json"),
 "forwardTimeProof":fw["sourceTimeForward"],"sourceClocks":source_clocks,
 "inputs":info(CASE/"INPUTS.PRIVATE.json"),"sourcePins":source_pins,
 "authored":[info(CASE/"RecoveryEdges.cs"),info(CASE/"Compare-Gun-Recoveries.py")],
 "commands":command_results,"readback":info(OUTPUT/"RECOVERY-EDGE-READBACK.PRIVATE.json"),
 "independent":info(CASE/"INDEPENDENT-EDGE-CHECKS.PRIVATE.json"),
 "templates":info(CASE/"GUN-EXIT-POSE-TEMPLATES.PRIVATE.json"),"readLedger":info(CASE/"READ-LEDGER.PRIVATE.json"),
 "outputs":outputs,"handoff":info(CASE/"HANDOFF.md"),
 "fixedEndpointResults":independent,"nativeGame":False,"bodiesAuthored":False,"timingChanged":False,"placementChanged":False}
jsave(CASE/"CLOSED-RECOVERY-EDGES.PRIVATE.json",receipt)
jsave(CASE/"WRITER-ACK.PRIVATE.json",{"createdUtc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
 "closure":info(CASE/"CLOSED-RECOVERY-EDGES.PRIVATE.json"),"writerClosed":True,"noFurtherWrites":True,
 "scope":"This private endpoint packet only; no game/native/parent/guard closure claimed."})
print(json.dumps({"closure":info(CASE/"CLOSED-RECOVERY-EDGES.PRIVATE.json"),
 "writerAck":info(CASE/"WRITER-ACK.PRIVATE.json"),"results":brief},indent=2))

