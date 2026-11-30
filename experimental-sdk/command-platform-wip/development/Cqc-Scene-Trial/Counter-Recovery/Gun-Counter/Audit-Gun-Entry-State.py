"""Audit only the selected Soldier2 gun state's typed resource path; no alias hunting."""
from pathlib import Path
import datetime,hashlib,json,struct
CASE=Path("C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e/imb-gun-entry-leadin-source-20261120")
ROOT=CASE.parent
TRACE=ROOT/"imb-stock-weapon-take-20261120/evidence-r1/GUN-COUNTER-SOURCE-TRACE.PRIVATE.json"
REFS=ROOT/"motherbase-scene-asset-identification-20261118/weapon-handoff-check/stock-counter-clock-binding/STOCK-COUNTER-GRAPH-REFERENCES.PRIVATE.json"
def sha(raw):return hashlib.sha256(raw).hexdigest()
def info(path):
 raw=path.read_bytes();return {"path":str(path),"bytes":len(raw),"sha256":sha(raw)}
def read(path,expected):
 assert path.suffix.lower() not in (".dat",".mtar",".gani",".body"),"No archive/track reads in this source audit"
 raw=path.read_bytes();assert sha(raw)==expected,(str(path),sha(raw),expected)
 return raw
def new(path,raw):
 with path.open("xb") as output:output.write(raw)
def jsave(path,data):new(path,(json.dumps(data,indent=2,ensure_ascii=False)+"\n").encode())
trace=json.loads(read(TRACE,"787649d857e825c4b87df37580f372a4f0f647372e61fc5cb553b0ea4232a6e3"))
refs=json.loads(read(REFS,"251e00269f5386094017c86197c21a2dd27dd0c1acb1a3415dba7110810b9c55"))
reader=ROOT/"imb-stock-weapon-take-20261120/Trace-Gun-Counter.py"
read(reader,"d4f2d6c02b580a95231eb582da4a3698f98c2cbb61b6510808bb408a537c869e")
assert refs["filenameTemplate"]=="https://github.com/kapuragu/FoxEngineTemplates/blob/14e1396e109a81d99f96f6e873663c3a8e28a9ed/mog.bt"
assert refs["templateBlobSha"]=="852efaa9d0613a195ae10eb4939a67615abc5168"
graph=next(row for row in trace["graphs"] if row["role"]=="soldier2")
assert graph["sha256"]=="7a528c923a358f33316b788e5be873ba3a28c9cf34bd2a1d00157ec1fa2194e4"
assert len(graph["targetSelectors"])==1
saved=graph["targetSelectors"][0]
assert (saved["layer"],saved["state"],saved["stateAt"],saved["selector"],saved["selectorAt"])==(0,963,69576,0,230848)
layout=next(row for row in refs["analysis"] if row["role"]=="soldier2")
header=layout["graphHeaders"][0]
assert (header["headerOffset"],header["stateOffset"],header["stateCount"])==(64,240,987)
source=Path(graph["path"]);before=source.stat()
ranges=[]
with source.open("rb") as stream:
 def part(offset,count,label):
  assert count<=72 and 0<=offset<=before.st_size-count
  stream.seek(offset);raw=stream.read(count);assert len(raw)==count
  ranges.append({"label":label,"offset":offset,"bytes":count,"sha256":sha(raw),"hex":raw.hex()})
  return raw
 version=struct.unpack("<I",part(16,4,"format version word"))[0];assert version==6
 gh=part(64,16,"selected graph0 header")
 state_base=64+12+struct.unpack_from("<I",gh,12)[0]
 state_count=struct.unpack_from("<I",gh,8)[0]
 assert state_base==240 and state_count==987 and gh[4]==1
 at=state_base+963*72
 state=part(at,72,"selected state963")
 assert state.hex()==saved["stateRaw72Hex"] and state[21:24]==b"\xa7"*3
 adj_count,adj_rel,blend_count,blend_rel=struct.unpack_from("<IiIi",state)
 assert adj_count==0 and blend_count==1
 selector_at=at+12+blend_rel;assert selector_at==saved["selectorAt"]
 selector=part(selector_at,44,"sole selected blend node0")
 assert selector.hex()==saved["selectorRaw44Hex"] and selector[41:44]==b"\xa7"*3
 node_type=selector[0];link_count=struct.unpack_from("<I",selector,8)[0]
 assert node_type==0 and link_count==0
 descriptor_at=selector_at+4+struct.unpack_from("<i",selector,4)[0]
 assert descriptor_at==saved["descriptorAt"]==230896
 descriptor=part(descriptor_at,4,"known SINGLE resource descriptor relative pointer")
 resource_at=descriptor_at+struct.unpack("<i",descriptor)[0]
 assert resource_at==saved["resourceWordAt"]==310184
 resource=struct.unpack("<Q",part(resource_at,8,"selected pool word187"))[0]
 assert resource==int(trace["codes"]["soldier2"],16)==0xfc5096ff657dc2fe
 tags=[]
 for field,key in ((24,"stateTag"),(68,"secondaryTag")):
  value_at=at+field+struct.unpack_from("<I",state,field)[0]
  assert value_at==saved[key]["valueAt"]
  value=struct.unpack("<Q",part(value_at,8,key))[0]
  assert value==int(saved[key]["rawHash"],16)
  tags.append({"field":at+field,"valueAt":value_at,"valueHex":hex(value)})
after=source.stat()
assert (before.st_size,before.st_mtime_ns)==(after.st_size,after.st_mtime_ns)
finding={
 "status":"KNOWN_TYPED_SUBSET_ENDS_AT_SINGLE_GUN_RESOURCE_NO_PREDECESSOR_PROVED",
 "selectedGraph":{"path":str(source),"priorWholeFileSha256":graph["sha256"],"wholeFileHashedThisAudit":False,
  "statBeforeAfterExact":True,"bytes":before.st_size},
 "source":{"trace":info(TRACE),"graphReferences":info(REFS),"existingReader":info(reader),
  "template":info(CASE/"MOG-TEMPLATE-EXCERPT.PRIVATE.json")},
 "state":{"layer":0,"index":963,"at":at,"UnkAdjCount":adj_count,"UnkAdjOffsetRaw":adj_rel,
  "Maybe_ConnectNodeCount":blend_count,"BlendNodesOffsetRaw":blend_rel,"tags":tags},
 "selector":{"index":0,"at":selector_at,"type":node_type,"typeSourceName":"MOTIONGRAPH_BLEND_NODE_TYPE_SINGLE",
  "LinkDescCount":link_count,"descriptorAt":descriptor_at,"resourceWordAt":resource_at,
  "retainedPoolOrdinal":187,"resourcePathCode":hex(resource),
  "resourcePath":trace["names"]["soldier2"]+".gani"},
 "interpretation":{"typedResourceBindingVerified":True,"temporalPredecessorOrLeadInVerified":False,
  "adjacentStateOrPoolOrderUsedAsTimeOrder":False,"unknownOffsetWordsUsedAsEdges":False,
  "zeroCountQualification":"UnkAdjCount0 and LinkDescCount0 are observed values under partially understood field names. They do not prove no native transition exists.",
  "nativeActionSelection":"The preceding runtime action/weapon-ready context is not decoded by the retained type0/9 resource reader.",
  "sceneCandidate":"No new full scene search or pose matching was performed; no measured normal-speed scene lead-in to this exact entry was established by this audit."},
 "noCandidateToPoseTest":True,"candidateMotionBodiesRead":0,"poseComparisonsRepeated":0,
 "actualMogBytesRead":sum(row["bytes"] for row in ranges),"ranges":ranges,
 "limits":["Only this saved graph0/state963/selector0 and typed pointer chain were inspected",
  "Unknown state fields remain unknown; no universal graph/scene absence or library exhaustion claimed",
  "A selector-to-resource link is not a temporal predecessor link",
  "A suitable new motion must have an evidenced incoming action/edge or a measured complete forward source segment before entrance/exit tests"],
 "nativeOrGameOperation":False}
jsave(CASE/"SELECTED-STATE-LEADIN-BOUNDARY.PRIVATE.json",finding)
handoff=f"""# Soldier2 gun-entry lead-in: source boundary

State963/selector0 is independently range-qualified against the retained typed trace. The known chain is state963 at69576 -> SINGLE blend node0 at230848 -> resource descriptor230896 -> pool187 word310184 -> {finding["selector"]["resourcePathCode"]}, {finding["selector"]["resourcePath"]}.

The actual state has UnkAdjCount0 and Maybe_ConnectNodeCount1; its SINGLE node has LinkDescCount0. These are partially understood template fields. The supported reader therefore establishes this one resource selection, not an original temporal predecessor or forward lead-in. Unknown offset words and numerically adjacent states/resources were not treated as transitions. No guessed neighboring alias was opened or posed.

Only{finding["actualMogBytesRead"]} selected MOG bytes were read. Prior full-file hash is retained as historical identity; fresh whole-file hash is not claimed. Exact saved state72/selector44 bytes, two tags, descriptor and resource word matched; source stat was stable during this bounded read.

No new scene scan, body/MTAR/DAT read, pose comparison, root/handedness change, interpolation, reverse playback, re-encode, native action or G/E write occurred. The completed gun/recovery packets remain immutable.

The next evidentiary seam is the native consumer that enters tags fa472bd9d36b /10d678eb6e42 with its actual weapon-ready/predecessor action, or a complete retained forward source segment with a measured match to gun_soldier frame0. Only then can an evidenced candidate be tested against both standing-return exit96 and gun-entry0. No candidate is asserted here.

Primary field source: {refs["filenameTemplate"]} lines83-170; blend SINGLE enum lines49-60. Existing typed reader/source pins and this audit are in the closed receipt.
"""
new(CASE/"HANDOFF.md",handoff.encode())
close=CASE/"CLOSED-LEADIN-SOURCE-BOUNDARY.PRIVATE.json"
jsave(close,{"createdUtc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
 "status":finding["status"],"finding":info(CASE/"SELECTED-STATE-LEADIN-BOUNDARY.PRIVATE.json"),
 "source":info(CASE/"Audit-Gun-Entry-State.py"),"template":info(CASE/"MOG-TEMPLATE-EXCERPT.PRIVATE.json"),
 "handoff":info(CASE/"HANDOFF.md"),"noProvedLeadIn":True,"poseJobRun":False,
 "globalScanOrArchiveRead":False,"nativeGame":False})
ack=CASE/"WRITER-ACK.PRIVATE.json"
jsave(ack,{"createdUtc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
 "closure":info(close),"writerClosed":True,"noFurtherWrites":True,
 "scope":"This source-only packet; no native/parent/process/guard closure claimed."})
print(json.dumps({"closure":info(close),"writerAck":info(ack),"selected":finding["state"],
 "selector":finding["selector"],"bytesRead":finding["actualMogBytesRead"]},indent=2))

