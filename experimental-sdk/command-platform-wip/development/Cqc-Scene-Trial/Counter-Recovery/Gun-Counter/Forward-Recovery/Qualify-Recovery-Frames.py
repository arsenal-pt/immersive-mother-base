"""Preserve raw R1, qualify exact frames, and compare step exits to actual new gun entries."""
from pathlib import Path
import copy,csv,datetime,hashlib,io,json,math,struct,sys
CASE=Path("C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e/imb-gun-counter-recovery-edges-qualification-20261120")
BASE=CASE.parent/"imb-gun-counter-recovery-edges-20261120"
def sha(data):return hashlib.sha256(data).hexdigest()
def info(path):
 data=path.read_bytes();return {"path":str(path),"bytes":len(data),"sha256":sha(data)}
def new(path,data):
 with path.open("xb") as output:output.write(data)
def jsave(path,value):new(path,(json.dumps(value,indent=2,ensure_ascii=False)+"\n").encode())
def norm(q):
 size=math.sqrt(sum(v*v for v in q));return tuple(v/size for v in q)
def inv(q):
 q=norm(q);return (-q[0],-q[1],-q[2],q[3])
def mul(a,b):
 ax,ay,az,aw=norm(a);bx,by,bz,bw=norm(b)
 return norm((aw*bx+ax*bw+ay*bz-az*by,aw*by-ax*bz+ay*bw+az*bx,
  aw*bz+ax*by-ay*bx+az*bw,aw*bw-ax*bx-ay*by-az*bz))
def angle(a,b):
 a=norm(a);b=norm(b);return math.degrees(2*math.acos(min(1.0,abs(sum(x*y for x,y in zip(a,b))))))
def minus(a,b):return tuple(x-y for x,y in zip(a,b))
def length(v):return math.sqrt(sum(x*x for x in v))
def rotate(q,v):
 x,y,z,w=norm(q);vx,vy,vz=v
 tx=2*(y*vz-z*vy);ty=2*(z*vx-x*vz);tz=2*(x*vy-y*vx)
 return (vx+w*tx+y*tz-z*ty,vy+w*ty+z*tx-x*tz,vz+w*tz+x*ty-y*tx)
assert len(sys.argv)==2,"Expected the closed raw packet SHA256"
base_close=BASE/"CLOSED-RECOVERY-EDGES.PRIVATE.json"
assert info(base_close)["sha256"]==sys.argv[1]
packet=json.loads(base_close.read_bytes())
ack_path=BASE/"WRITER-ACK.PRIVATE.json";ack=json.loads(ack_path.read_bytes())
assert ack["closure"]==info(base_close) and ack["writerClosed"] and ack["noFurtherWrites"]
inputs_path=Path(packet["inputs"]["path"]);assert info(inputs_path)==packet["inputs"]
config=json.loads(inputs_path.read_bytes())
raw_path=Path(packet["readback"]["path"]);assert info(raw_path)==packet["readback"]
raw=json.loads(raw_path.read_bytes())
qualified=copy.deepcopy(raw)
clips={row["id"]:row for row in raw["clips"]}
specs={row["label"]:row for row in config["edges"]}
for edge in qualified["edges"]:
 spec=specs[edge["label"]]
 frame={"fromClip":spec["from"],"fromEndpoint":spec["fromEnd"],
  "fromRawFrame":0 if spec["fromEnd"]=="entry" else clips[spec["from"]]["intervals"],
  "toClip":spec["to"],"toEndpoint":spec["toEnd"],
  "toRawFrame":0 if spec["toEnd"]=="entry" else clips[spec["to"]]["intervals"]}
 edge["comparisonEndpoints"]=frame
 edge["jointAndRoot"]["qualification"]=(
  f"Actual endpoints: {frame['fromClip']} {frame['fromEndpoint']} frame{frame['fromRawFrame']} to "
  f"{frame['toClip']} {frame['toEndpoint']} frame{frame['toRawFrame']}. Same DDS3 bone-parent basis; "
  "action-root placement is excluded from local joints and quoted separately. No fit, placement, timing or native proof.")
restored=copy.deepcopy(qualified)
for original,derived in zip(raw["edges"],restored["edges"]):
 derived.pop("comparisonEndpoints")
 derived["jointAndRoot"]["qualification"]=original["jointAndRoot"]["qualification"]
assert restored==raw,"Every original numeric value and all other fields must remain exact"
# Scale/basis qualifications already cover both new gun entries and both retained step exits.
gun_packet_path=Path(packet["gunPacket"]["path"]);assert info(gun_packet_path)==packet["gunPacket"]
gun_packet=json.loads(gun_packet_path.read_bytes())
assert all(row["validDrivenJoints"]==53 for row in gun_packet["seams"])
assert all(row["jointAndRoot"]["drivenLocalRotationDegrees"]["invalid"]==0 for row in raw["edges"])
cache={};f32_sources={}
def pose(id,mode,endpoint):
 key=(id,mode)
 if key not in cache:
  wanted=id+"."+mode+".pq.f32"
  record=next(row for row in clips[id]["files"] if Path(row["path"]).name==wanted)
  path=Path(record["path"]);assert info(path)==record and record["bytes"]==2*96*7*4
  cache[key]=path.read_bytes();f32_sources[str(path)]=record
 index=0 if endpoint=="entry" else 1
 return [struct.unpack_from("<7f",cache[key],((index*96)+bone)*7*4) for bone in range(96)]
joint_template={row["bone"]:row for row in raw["edges"][0]["jointAndRoot"]["joints"]}
assert len(joint_template)==53
def extra_edge(label,source,target):
 a=pose(source,"local","exit");b=pose(target,"local","entry")
 am=pose(source,"model","exit");bm=pose(target,"model","entry")
 rows=[]
 for bone,template in joint_template.items():
  rows.append({"bone":bone,"hash64":template["hash64"],"angleDegrees":angle(a[bone][3:],b[bone][3:]),
   "translationMetres":length(minus(a[bone][:3],b[bone][:3])),"unitScaleRotationValid":True})
 rows.sort(key=lambda row:row["angleDegrees"],reverse=True)
 angles=[row["angleDegrees"] for row in rows]
 def relative(body,bone):
  return rotate(inv(body[0][3:]),minus(body[bone][:3],body[0][:3]))
 def relq(body,bone):return mul(inv(body[0][3:]),body[bone][3:])
 def effect(bone):
  x=relative(am,bone);y=relative(bm,bone)
  return {"bone":bone,"fromPelvisXYZ":x,"toPelvisXYZ":y,
   "pelvisRelativeDisplacementMetres":length(minus(x,y)),
   "pelvisRelativeOrientationDegrees":angle(relq(am,bone),relq(bm,bone))}
 fr=clips[source]["exitRoot"];to=clips[target]["entryRoot"]
 endpoints={"fromClip":source,"fromEndpoint":"exit","fromRawFrame":clips[source]["intervals"],
  "toClip":target,"toEndpoint":"entry","toRawFrame":0}
 return {"label":label,"kind":"candidate_to_new_gun_entry_from_retained_f32",
  "comparisonEndpoints":endpoints,
  "jointAndRoot":{"label":label,"from":fr,"to":to,
   "rawSourceRootDisplacementMetres":length(minus(fr["translation"],to["translation"])),
   "rawSourceRootAngleDegrees":angle(fr["quaternionXYZW"],to["quaternionXYZW"]),
   "drivenLocalRotationDegrees":{"valid":53,"invalid":0,"maximum":max(angles),"rms":math.sqrt(sum(v*v for v in angles)/53)},
   "maximumDrivenLocalTranslationMetres":max(row["translationMetres"] for row in rows),"joints":rows,
   "qualification":"Exact step exit96 to the opposite NEW gun body entry0 on DDS3, calculated from immutable R1 endpoint buffers. No old-ready substitution, FK rerun, station transform or fit."},
  "feetAndHands":{"pelvisBone":0,"legIkEffectors":[effect(15),effect(19)],"wrists":[effect(8),effect(12)],
   "footSeparationFromMetres":length(minus(am[15][:3],am[19][:3])),
   "footSeparationToMetres":length(minus(bm[15][:3],bm[19][:3])),
   "qualification":"Actual pelvis-frame bone origins and orientations, not boot sole/deck contact."}}
additional=[
 extra_edge("step_counter96--new_gun_soldier_entry0","step_counter","gun_soldier"),
 extra_edge("step_risen96--new_gun_player_entry0","step_risen","gun_player")]
qualified["additionalGunEntryComparisons"]=additional
qualified["frameQualification"]={
 "reason":"The reused helper's static exit135 sentence was explanatory only; raw endpoint arguments and measurements used actual clip frames.",
 "originalNumbersAndOtherFieldsExact":True,"bodyBytesChanged":False,
 "distinctAdditionalComparisons":"Two step96 exits to the actual opposite new gun entry0 from retained F32; no FK rerun or coordinate fit."}
out=CASE/"QUALIFIED-RECOVERY-EDGES.PRIVATE.json";jsave(out,qualified)
summary=[]
for edge in qualified["edges"]+additional:
 stats=edge["jointAndRoot"]["drivenLocalRotationDegrees"];joints=edge["jointAndRoot"]["joints"]
 nonroot=[j["angleDegrees"] for j in joints if j["bone"]!=0 and j["unitScaleRotationValid"]]
 pelvis=next((j["angleDegrees"] for j in joints if j["bone"]==0 and j["unitScaleRotationValid"]),None)
 summary.append({"label":edge["label"],"kind":edge["kind"],"frames":edge["comparisonEndpoints"],
  "maxLocalDegrees":stats["maximum"],"rmsLocalDegrees":stats["rms"],"pelvisBone0LocalDegrees":pelvis,
  "nonRootLocal":{"joints":len(nonroot),"maximumDegrees":max(nonroot),"rmsDegrees":math.sqrt(sum(v*v for v in nonroot)/len(nonroot))},
  "largestNonRootJoints":[j for j in joints if j["bone"]!=0][:8],
  "feetPelvisDeltaMm":[1000*f["pelvisRelativeDisplacementMetres"] for f in edge["feetAndHands"]["legIkEffectors"]],
  "feetPelvisOrientationDegrees":[f["pelvisRelativeOrientationDegrees"] for f in edge["feetAndHands"]["legIkEffectors"]],
  "wristsPelvisDeltaMm":[1000*f["pelvisRelativeDisplacementMetres"] for f in edge["feetAndHands"]["wrists"]],
  "wristsPelvisOrientationDegrees":[f["pelvisRelativeOrientationDegrees"] for f in edge["feetAndHands"]["wrists"]],
  "rawRootDeltaMetres":edge["jointAndRoot"]["rawSourceRootDisplacementMetres"],
  "rawRootDegrees":edge["jointAndRoot"]["rawSourceRootAngleDegrees"]})
jsave(CASE/"ENDPOINT-SUMMARY.PRIVATE.json",{"edges":summary})
csv_buffer=io.StringIO(newline="")
fields=["label","kind","fromClip","fromRawFrame","toClip","toRawFrame","maxLocal53Degrees","rmsLocal53Degrees",
 "pelvis0Degrees","maxInternal52Degrees","rmsInternal52Degrees","foot15DeltaMm","foot19DeltaMm",
 "wrist8DeltaMm","wrist12DeltaMm","rawRootDeltaM","rawRootDegrees"]
writer=csv.DictWriter(csv_buffer,fieldnames=fields);writer.writeheader()
for row in summary:
 writer.writerow({"label":row["label"],"kind":row["kind"],**{k:row["frames"][k] for k in ("fromClip","fromRawFrame","toClip","toRawFrame")},
  "maxLocal53Degrees":row["maxLocalDegrees"],"rmsLocal53Degrees":row["rmsLocalDegrees"],"pelvis0Degrees":row["pelvisBone0LocalDegrees"],
  "maxInternal52Degrees":row["nonRootLocal"]["maximumDegrees"],"rmsInternal52Degrees":row["nonRootLocal"]["rmsDegrees"],
  "foot15DeltaMm":row["feetPelvisDeltaMm"][0],"foot19DeltaMm":row["feetPelvisDeltaMm"][1],
  "wrist8DeltaMm":row["wristsPelvisDeltaMm"][0],"wrist12DeltaMm":row["wristsPelvisDeltaMm"][1],
  "rawRootDeltaM":row["rawRootDeltaMetres"],"rawRootDegrees":row["rawRootDegrees"]})
new(CASE/"ENDPOINT-SUMMARY.PRIVATE.csv",csv_buffer.getvalue().encode())
handoff="""# Exact recovery frames and actual next-gun-entry comparisons

The first ten raw comparisons are preserved numerically and structurally; only the inherited exit135 descriptive sentence is qualified by each actual endpoint. Two DISTINCT added edges compare step_counter96 to new gun_soldier0 and step_risen96 to new gun_player0. These were calculated only from the already saved, hash-checked R1 DDS3 F32 endpoints. They are not the earlier grounded ready targets.

No FK/body worker was rerun. No motion, station transform, origin fit, timing, raw packet, existing CSV, installed file or native state was changed. This directory's CSV is new and includes explicit clip IDs/frames. Raw roots are separate source data and are not walking distances or corrections.

The summary retains all53 driven-joint metrics, separates pelvis bone0 from the other52 internal joints, and quotes actual leg IK effectors15/19 and wrists8/12 in the pelvis frame. These bone origins are not shoe-sole contact. The first packet's source clocks and forward direction still govern. The raw case and completed gun case remain immutable.

Full-character/native blending, continuous feet, prop state/ownership and physical placement need separate evidence. Candidate exits matching earlier grounded ready poses does not prove their exit matches new gun entries; read the two added rows explicitly.
"""
new(CASE/"HANDOFF.md",handoff.encode())
close=CASE/"CLOSED-QUALIFIED-RECOVERY-EDGES.PRIVATE.json"
jsave(close,{"schema":"qualified-recovery-and-new-gun-entry-edges-v2","createdUtc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
 "rawPacket":info(base_close),"rawWriterAck":info(ack_path),"rawReadback":info(raw_path),
 "qualifiedReadback":info(out),"summary":info(CASE/"ENDPOINT-SUMMARY.PRIVATE.json"),"csv":info(CASE/"ENDPOINT-SUMMARY.PRIVATE.csv"),
 "source":info(CASE/"Qualify-Recovery-Frames.py"),"handoff":info(CASE/"HANDOFF.md"),
 "changedScope":"Actual-frame labels, joint aggregates and two distinct new-gun-entry endpoint comparisons from existing buffers",
 "allExistingNumbersAndOtherFieldsExact":True,"additionalComparisonCount":2,"f32Sources":list(f32_sources.values()),
 "bodyOrPoseBytesChanged":False,"fkWorkerRerun":False,"nativeGame":False})
assert info(base_close)["sha256"]==sys.argv[1] and info(raw_path)==packet["readback"]
ack2=CASE/"WRITER-ACK.PRIVATE.json"
jsave(ack2,{"createdUtc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
 "closure":info(close),"writerClosed":True,"noFurtherWrites":True,"scope":"This derived comparison packet only; no native ownership/guard claim."})
brief=[{k:v for k,v in row.items() if k!="largestNonRootJoints"} for row in summary if row["kind"]!="retained_forward_internal"]
print(json.dumps({"closure":info(close),"writerAck":info(ack2),"summary":brief},indent=2))

