"""Independently verify the packed constant translation, then close the private candidate."""
from pathlib import Path
import datetime,hashlib,json,math,struct,sys
sys.stdout.reconfigure(encoding="utf-8")
H=Path(__file__).resolve().parent;N=H.parent;R=H/"diagnostic-r2"
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def info(p):return {"path":str(p),"bytes":p.stat().st_size,"sha256":digest(p)}
def save(p,v):
    with p.open("x",encoding="utf-8") as f:json.dump(v,f,indent=2);f.write("\n")
def f32(v):return struct.unpack("<f",struct.pack("<f",v))[0]
def payload(data,slot):
    # Exact retained AlignCounterChannels.cs: offset is relative to its own table row.
    t=28+slot*4
    return t+int.from_bytes(data[t+1:t+4],"little")
config=json.loads((H/"INPUTS.PRIVATE.json").read_bytes())
report_path=R/"readback/RECEIVER-ORIGIN-READBACK.PRIVATE.json"
assert digest(report_path)=="4d3a119d5fa71b195282fa1aff23fe86f6e9ca3bf8c0c60620e5f90b4e5b17de"
d=json.loads(report_path.read_bytes())
assert d["status"]=="DIAGNOSTIC_ONLY_NOT_YET_ACCEPTED"
source_path=Path(config["drill_partner"]["path"]);source=source_path.read_bytes()
assert hashlib.sha256(source).hexdigest()=="18125907a791fa3022fb90cd5f51e930334be7b73819da5ac257b4e416f61ed4"
p=payload(source,1);opening=struct.unpack_from("<3f",source,p)
offset=(opening[0],0.0,opening[2])
assert offset==(0.4806535840034485,0.0,0.8024905920028687)
assert opening[1]==0.0004494786262512207
expected_body="7b7b03d12823b734fc9031ccac7326284551368af1e00935c59bb4ee2d880837"
successful=d["results"][1];candidate=Path(successful["file"]);changed=candidate.read_bytes()
assert digest(candidate)==expected_body and len(changed)==len(source)==113648
assert successful["changedAbsoluteVectorSlots"]==[1,9,13,16,19]
allowed=set();max_restored=0;max_relative=0
raw_rows=[]
for slot in (1,9,13,16,19):
    at=payload(source,slot);assert source[28+4*slot]==32 and payload(changed,slot)==at
    for frame in range(305):
        address=at+13*frame
        old=struct.unpack_from("<3f",source,address);new=struct.unpack_from("<3f",changed,address)
        assert changed[address:address+4]==struct.pack("<f",old[0]-offset[0])
        assert changed[address+4:address+8]==source[address+4:address+8]
        assert changed[address+8:address+12]==struct.pack("<f",old[2]-offset[2])
        assert changed[address+12]==source[address+12]
        allowed.update(range(address,address+4));allowed.update(range(address+8,address+12))
        max_restored=max(max_restored,math.dist(old,tuple(new[i]+offset[i] for i in range(3)))*1000)
        if slot!=1:
            oldroot=struct.unpack_from("<3f",source,p+frame*13)
            newroot=struct.unpack_from("<3f",changed,p+frame*13)
            max_relative=max(max_relative,math.dist(tuple(old[i]-oldroot[i] for i in range(3)),
                tuple(new[i]-newroot[i] for i in range(3)))*1000)
    raw_rows.append({"slot":slot,"relativePayloadByteOffset":at,"codec":32,"keys":305,
        "firstSourceXYZ":list(struct.unpack_from("<3f",source,at)),
        "lastSourceXYZ":list(struct.unpack_from("<3f",source,at+304*13)),
        "firstCandidateXYZ":list(struct.unpack_from("<3f",changed,at)),
        "lastCandidateXYZ":list(struct.unpack_from("<3f",changed,at+304*13))})
assert all(a==b for i,(a,b) in enumerate(zip(source,changed)) if i not in allowed)
changed_bytes=sum(a!=b for a,b in zip(source,changed));assert changed_bytes==11517
assert source[:252]==changed[:252]
source_bodies={}
for role in ("drill_lead","drill_partner","hold_punch","hold_recoil"):
    row=config[role];path=Path(row["path"]);data=path.read_bytes();assert digest(path)==row["sha256"]
    frames=d["sourceBodies"][role]["root"]["intervals"];at=payload(data,1);assert data[32]==32
    root={"firstXYZ":list(struct.unpack_from("<3f",data,at)),
          "lastXYZ":list(struct.unpack_from("<3f",data,at+13*frames))}
    source_bodies[role]={"virtualPath":"/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_"+role+".gani",
        "file":info(path),"intervals":frames,"root":root}
first_candidate=list(struct.unpack_from("<3f",changed,p));last_candidate=list(struct.unpack_from("<3f",changed,p+304*13))
assert first_candidate==[0.0,opening[1],0.0] and last_candidate==[0.0,0.0,0.0]
for key in ("soldierCommon","ddRig","frig","ddHelpers","weights"):
    row=config[key];assert info(Path(row["path"]))==row
for case in (H/"readback",R/"readback"):
    assert digest(case/"absolute-positions"/candidate.name)==expected_body
    assert digest(case/"root-only-diagnostic"/candidate.name)=="20355aa0843789eed6139784c784e840c23dfab01b5b08a3fadc7319ab775d12"
endpoint_rows=[dict(station=place["station"],yawRadians=place["yawRadians"],**row)
    for place in successful["perPlacement"] for row in place["endpoints"]]
independent={"status":"EXACT_PACKED_CONSTANT_TRANSLATION_RULE_VERIFIED","source":info(source_path),"candidate":info(candidate),
    "codecFunction":"AlignCounterChannels.cs:9 Payload = table_row + little_endian_u24(table_row+1)",
    "codecSource":info(N/"imbfoot9/paired2/solver/AlignCounterChannels.cs"),
    "changedSlots":[1,9,13,16,19],"offsetXYZ":list(offset),"changedByteCount":changed_bytes,
    "headerAndDescriptorsExact":True,"allOtherPackedBytesExact":True,"allYAndDurationBytesExact":True,
    "allKeyCountAndTimingUnchanged":True,"independentFloat32RuleChecks":1525,
    "maximumDoublePrecisionRestoredVectorErrorMm":max_restored,
    "maximumDoublePrecisionRelativeGoalErrorMm":max_relative,"rawControls":raw_rows,
    "rootFirstXYZ":first_candidate,"rootLastXYZ":last_candidate,"sourceBodies":source_bodies}
save(H/"INDEPENDENT-PACKED-BASIS.PRIVATE.json",independent)
closure={"status":"CLOSED_MEASURED_RIGID_BASIS_CANDIDATE_ROOT_ACCEPTANCE_PENDING",
    "utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"candidate":info(candidate),
    "virtualPath":source_bodies["drill_partner"]["virtualPath"],"sourceSHA256":source_bodies["drill_partner"]["file"]["sha256"],
    "intervals":304,"inclusivePoses":305,"offsetXYZ":list(offset),"offsetHorizontalMetres":math.hypot(offset[0],offset[2]),
    "candidateFirstRootXYZ":first_candidate,"candidateLastRootXYZ":last_candidate,
    "sourceBodies":source_bodies,"unchangedLeadAndHolds":True,"changedAbsoluteSlots":[1,9,13,16,19],
    "unchangedOtherControls":51,"allYBytesPreserved":True,"rotationsTimingHeaderAndOffsetsPreserved":True,
    "readback":info(report_path),"independentPackedVerification":info(H/"INDEPENDENT-PACKED-BASIS.PRIVATE.json"),
    "metricSummary":{k:successful[k] for k in ("maximumRestoredTargetMm","maximumRelativeGoalMm","maximumModelBoneMm",
        "maximumPerFrameRootTravelDifferenceMm","maximumBoneMm","maximumRotationDegrees","maximumWeightedSoleMm","maximumSoleHeightMm")},
    "endpointChecks":endpoint_rows,"commandFrames":d["placements"],
    "diagnostic":{"rootOnly":d["results"][0],"initialStrictAssertion":{"rotationLimitDegrees":0.001,
        "measuredDegrees":successful["maximumRotationDegrees"],"result":"FAILED_PROVISIONAL_ANGLE_THRESHOLD",
        "otherStrictBoundsPassed":True,"thresholdWasNotChangedToClaimPass":True},
        "reportingOnlyRevision":info(R/"REPORTING-ONLY-REVISION.PRIVATE.json"),
        "firstWorkerCommand":info(H/"COMMAND-2.PRIVATE.json"),"reportingWorkerCommand":info(R/"COMMAND-2.PRIVATE.json"),
        "bothBodyHashesUnchangedAcrossReportingRevision":True},
    "semantics":info(H/"CODEC-AND-GOAL-SEMANTICS.PRIVATE.json"),
    "authoredSources":[info(H/"ReceiverOrigin.cs"),info(H/"Check-Receiver-Origin.py"),
        info(R/"ReceiverOrigin-Diagnostic-r2.cs"),info(H/"Diagnose-Receiver-Origin-r2.py"),info(Path(__file__))],
    "limits":["Re-expression changes five absolute position controls by the identical horizontal constant; no individual effector fitting.",
        "World FK is numerically equivalent with the measured float32 residuals, not bit-identical. Root owns independent acceptance.",
        "Original hold_recoil is already actor-local in root X/Z. Holds are unchanged. Controller must bind the receiver to the role's actual origin.",
        "No physical archive, controller, installed game, native actor, canonical records or public assets were modified.",
        "Offline standing/root/boot fidelity is not native navigation, visual blending or repeated-cycle acceptance."],
    "activeWorkers":0,"archiveReads":0,"oneWorkerAtATime":True,"logicalProcessors":1,
    "nativeGame":False,"rootOwnsPackageAndNativeAcceptance":True}
save(H/"CLOSED-RECEIVER-ORIGIN.PRIVATE.json",closure)
handoff=f"""# Standing-punch receiver origin

Private body candidate only. Receiver alias: {closure['virtualPath']}.

Candidate: {candidate}
SHA256 {expected_body};113648B;304 intervals/305 inclusive poses.
Source SHA256 {closure['sourceSHA256']}.
Subtract one horizontal constant {offset} from each raw absolute position control in slots1,9,13,16,19. The other51 controls, all root/local rotations, Y bytes, durations, descriptors and offsets are exact. First receiver root is {first_candidate}; last is {last_candidate}. Lead and both holds are unchanged. Original hold_recoil root X/Z is already zero.

Original vs recomposed receiver, all305 poses across retained command frames for both stations: bones <= {successful['maximumBoneMm']:.9f}mm; weighted dressed soles <= {successful['maximumWeightedSoleMm']:.9f}mm; sole Y <= {successful['maximumSoleHeightMm']:.9f}mm; orientation <= {successful['maximumRotationDegrees']:.9f}deg. Root travel difference is zero. Original receiver endpoints and all four originals are in the closing JSON. Endpoint frame0/304 checks are explicit.

Root-only subtraction is invalid: bone difference {d['results'][0]['maximumBoneMm']:.6f}mm and sole difference {d['results'][0]['maximumWeightedSoleMm']:.6f}mm. The solver's actual inverse-root IK semantics require all four independent absolute goals to share the same translated frame. The first worker stopped because its provisional0.001degree bound was exceeded by0.001328degree. A reporting-only rerun retained actual metrics and reproduced both candidate hashes exactly. No threshold was changed to declare success; root independent acceptance remains pending.

Build recipe: Check-Receiver-Origin.py + ReceiverOrigin.cs preserve the first failing assertion. Diagnose-Receiver-Origin-r2.py derives the reporting-only C# copy under diagnostic-r2 and preserves both candidate hashes. Close-Receiver-Origin.py independently checks every packed X/Z change, every Y/timing byte and all other packed bytes without invoking FK or reading any DAT/MTAR.

For corresponding old frame(C,Y), the receiver's new frame is(C+Y*offset,Y). Apply the decoded action root once, then yaw/origin once. Root must combine this with the existing already-localized holds and verify the actual package/commands. No controller, archive, game or canonical changes were made here. Native cycles and visual joins remain unproved.
"""
with (H/"HANDOFF.md").open("x",encoding="utf-8") as f:f.write(handoff)
save(H/"WRITER-ACK.PRIVATE.json",{"scope":"This private body-candidate case only","writerClosed":True,"offlineWorkersExited":True,
    "noFurtherWrites":True,"closure":info(H/"CLOSED-RECEIVER-ORIGIN.PRIVATE.json"),"handoff":info(H/"HANDOFF.md"),
    "doesNotCloseAnyGameOrAnimationLibraryWorker":True,"nativeGame":False})
print(json.dumps({"closure":info(H/"CLOSED-RECEIVER-ORIGIN.PRIVATE.json"),"ack":info(H/"WRITER-ACK.PRIVATE.json"),
    "handoff":info(H/"HANDOFF.md"),"candidate":info(candidate),"independent":info(H/"INDEPENDENT-PACKED-BASIS.PRIVATE.json"),
    "offset":list(offset),"metricSummary":closure["metricSummary"]},indent=2))
