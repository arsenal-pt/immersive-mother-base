"""Verify and close the bounded stock knife-counter pose readback."""
from pathlib import Path
from collections import Counter
import hashlib
import json
import math

ROOT=Path(__file__).resolve().parent
BASE=Path(r"C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e/motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification")
UPSTREAM=Path(r"C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e/motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification/soldier2-binding/inverse-controls/forward-oracle")
def pin(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def evidence(p):
    return {"path":str(p),"bytes":p.stat().st_size,"sha256":pin(p)}

initial=ROOT/"COUNTER-INPUTS.PRIVATE.json"
readback=ROOT/"COUNTER-READBACK.PRIVATE.json"
assert pin(initial)=="cbdf3b73dad5a3f98de2e8a94e6e109a9cd52c82ffa7d5cacc12e62b34ce3877"
inputs=json.loads(initial.read_bytes())
results=json.loads(readback.read_bytes())["roles"]
s,p=(results[a] for a in ("soldier","player"))
assert (s["rawFrames"],p["rawFrames"],s["rawChannels"],p["rawChannels"])==(182,167,56,56)
meta={x["role"]:x for x in inputs["selected"]}
assert pin(BASE/"dds3_main0_def.fmdl")=="284f02d73a6f8ed4aa51ed28655edbe5e8b1c49f7992dd8bc8d17b3ba2bebcb0"
assert pin(BASE/"DDS3-RIG-JOIN.PRIVATE.json")=="d4f92e666997e888fa4605fa786c456adc8c884e8b89d9189ec5048725b369b6"
for source in meta.values():
    for name in ("body","common","motionPoint"):
        item=source[name]
        path=ROOT/item["file"]
        assert path.stat().st_size==item["bytes"] and pin(path)==item["sha256"],path
for role in ("soldier","player"):
    assert all(row["rawFrames"] == (0 if row["flags"] & 4 else results[role]["rawFrames"]) for row in results[role]["mtp"]["decoded"])
s_ids={row["nameHash"] for row in meta["soldier"]["actualMtpUnits"]}
p_ids={row["nameHash"] for row in meta["player"]["actualMtpUnits"]}
assert not (s_ids&p_ids)
common_parents={r["parentHash"] for r in meta["soldier"]["actualMtpUnits"]}&{r["parentHash"] for r in meta["player"]["actualMtpUnits"]}
assert common_parents=={"5c72aec8"}
bone_json=json.loads((BASE/"DDS3-RIG-JOIN.PRIVATE.json").read_bytes())["fmdlBoneHierarchy"]
bone_map={f'{int(row["nameHash64"],16)&0xffffffff:08x}':row["boneIndex"] for row in bone_json}
pose=s["stockDds3Pose"]
assert pose["drivenBones"]==53 and pose["ikJobs"]==4 and pose["framesInclusive"]==183
assert p["stockDds3Pose"] is None
role_summary={}
for role,item in results.items():
    fmt=item["mtp"]
    points=[]
    for point in meta[role]["actualMtpUnits"]:
        name=point["nameHash"]
        curves=[row for row in fmt["decoded"] if row["nameHash"]==name]
        assert len(curves)==2 and len({x["segmentType"] for x in curves})==2
        entry={"pointHash":name,"parentHash":point["parentHash"],
               "static":bool(point["flags"]&4),
               "keyCounts":{c["segmentType"]: len(c["deltas"]) for c in curves},
               "sampleCoverage":{c["segmentType"]:c["rawFrames"] for c in curves},
               "parentMatchesDds3ReferenceBoneIndex":bone_map.get(point["parentHash"])}
        vec=next(c for c in curves if c["segmentType"]=="Vector3")
        entry["maxLocalTranslationAwayFromFirst"]=max(math.dist(v,vec["values"][0]) for v in vec["values"])
        points.append(entry)
    role_summary[role]={"frames":item["rawFrames"],"decodedBodyChannels":item["rawChannels"],
                        "pointLocal":points,"headerMtpUnitCount":meta[role]["archiveMotionPointUnitCount"],
                        "declaredMtpListRows":len(meta[role]["availableMtpNameParentMap"]),
                        "body":meta[role]["body"],"motionPoint":meta[role]["motionPoint"],
                        "common":meta[role]["common"]}
out={
    "status":"CLOSED_OFFLINE_POSE_READBACK_SINGLE_EXACT_RIG",
    "writer":"CLOSED",
    "sourceFiles":{"inputStage":evidence(initial),"poseReadback":evidence(readback),
                   "priorSourceClosure":evidence(ROOT.parent/"DISARM-SOURCE-CHECK.PRIVATE.json"),
                   "soldierFmdl":evidence(BASE/"dds3_main0_def.fmdl"),
                   "soldierRigJoin":evidence(BASE/"DDS3-RIG-JOIN.PRIVATE.json"),
                   "decoderUpstreamPins":evidence(UPSTREAM/"UPSTREAM-SOURCES.json")},
    "authoredFiles":[evidence(ROOT/n) for n in ("prepare_counter_inputs.py","prepare_counter_inputs_r2.py",
                                             "CounterReadback.cs","CounterReadback.csproj","counter-readback.log")],
    "roles":role_summary,
    "orderedBodyNameAndSegmentTypeLayoutSame":s["slotTypes"]==p["slotTypes"],
    "exactCommonLayoutNodeSame":meta["soldier"]["commonNodes"][0]["sha256"]==meta["player"]["commonNodes"][0]["sha256"],
    "soldierDds3Pose":{"finiteRawFramesIncludingTerminal":pose["framesInclusive"],"drivenBones":pose["drivenBones"],
                      "ikJobs":pose["ikJobs"],"boneCount":pose["modelBoneCount"],"frigSha256":pose["frigSha256"],
                      "maxPrimaryPivotStep":pose["maxPrimaryPivotStep"],"numberOfSavedPoseSamples":len(pose["selectedSamples"])},
    "pointCompare":{"equalNamedTrackIds":[],"sharedActiveParentHash":"5c72aec8",
                  "soldierPointOnSharedParent":"ae572766","playerPointOnSharedParent":"7fde293a",
                  "sharedParentPlayerPointStatic":True},
    "clockBasis":"Each raw source frame index is separate. Both motion-point headers store scale byte 5. No interpretation as a native FPS or cross-clip offset.",
    "synchronizedIntervalVerified":False,"visualPairQualified":False,"matchedStockPropVerified":False,
    "nativeSoldier2PlaybackVerified":False,
    "preciseBlocker":"Matching Player2 character FMDL and applicable FRIG/FRDV were unavailable in the checked retained paths. A correct presentation also requires a validated pair phase and a resolved parent/attachment or comparable contact point. The 18/56 stream shape alone supplies neither.",
    "sourceNotes":{
        "readbackMeaning":"Player2 body channels and light-weight motion-point frames have been decoded on their own Player2 layout. The independently verified full DDS3 skeleton and human_finger rig evaluate the Soldier2 body numerically. No render or runtime proof.",
        "mtpLayoutCorrection":"The archived MTAR header MTP unit count and the CommonInfo MTP list row count are distinct on these bytes. The first staging attempt refused before writing input assets. R2 bounded the list using its own stored count and matched every active point to a named-parent row.",
        "motionPointLocalBasis":"Shared parent hash or stock model bone lookup is a metadata join. A point-to-world conversion and attachments require their matching rig and graph semantics.",
    },
    "references":[
        "https://github.com/kapuragu/FoxEngineTemplates/blob/14e1396e109a81d99f96f6e873663c3a8e28a9ed/mtar.bt#L75-L136",
        "https://github.com/kapuragu/FoxEngineTemplates/blob/14e1396e109a81d99f96f6e873663c3a8e28a9ed/common/anim_common.bt#L241-L322",
        "https://github.com/captainzero93/Fox_Parser/blob/e889474b7aa80a2dacc08e2cca6a997baad2f013/MgsvModBldr.Tools.Anim/AnimBitReader.cs",
        "https://github.com/captainzero93/Fox_Parser/blob/e889474b7aa80a2dacc08e2cca6a997baad2f013/MgsvModBldr.Tools.Anim/AnimSkinner.cs",
    ],
}
path=ROOT/"COUNTER-POSE-CHECK.PRIVATE.json"
with path.open("x",encoding="utf-8",newline="\n") as f:
    json.dump(out,f,indent=2,allow_nan=False)
    f.write("\n")
print(pin(path))
print(json.dumps(out["sourceFiles"]["poseReadback"]))
print("layout",out["orderedBodyNameAndSegmentTypeLayoutSame"],out["exactCommonLayoutNodeSame"])
print(out["soldierDds3Pose"])
for a,v in role_summary.items():
    print(a, v["pointLocal"])
