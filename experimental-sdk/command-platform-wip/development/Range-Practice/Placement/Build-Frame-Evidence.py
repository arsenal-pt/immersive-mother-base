"""Close retained-frame evidence and a tested but unexecuted opt-in native sampler."""
from pathlib import Path
import datetime,hashlib,json,struct
H=Path(__file__).resolve().parent
N=H.parent
P=Path(r"G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/motherbase-native")
reads=[]
def sha(b):return hashlib.sha256(b).hexdigest()
def info(p):return {"path":str(p),"bytes":p.stat().st_size,"sha256":sha(p.read_bytes())}
def read(p,pin=None):
 b=p.read_bytes()
 if pin:assert sha(b)==pin,(str(p),sha(b),pin)
 reads.append({"path":str(p),"bytes":len(b),"sha256":sha(b)})
 return b
def save(p,v):
 with p.open("x",encoding="utf-8",newline="\n") as f:json.dump(v,f,indent=2,ensure_ascii=False);f.write("\n")
frame=json.loads(read(N/"imb-arm-planner-frame-20261119/ARM-PLANNER-FRAME.PRIVATE.json"))
g=json.loads(read(N/"motherbase-floorplanner-20261103/geometry/planner-geometry.json","fc2c688b5c5d9d73c44402699113864a0b6d90a9188b1774d9cf310095756b79"))
refs=json.loads(read(N/"motherbase-floorplanner-20261110/source/workspace-references.json","6d35d5fc9e7d2825ee2793b3ac7407b1b1b6196b4a149c15db7f8e43759ea20d"))
layout=next(l for l in g["layouts"] if str(l["id"])=="3")
platform=next(p for p in layout["platforms"] if p["id"]=="ly003:0")
assert platform["nativeTransform"]["translation"]=={"x":0,"y":0,"z":0,"w":0}
assert platform["nativeTransform"]["rotation_quat"]=={"x":0,"y":0,"z":0,"w":1}
assert platform["matrix"]==[1,0,0,1,0,0]
deckrows=[]
for d in refs["decks"]["ly003:0"]:
 if d.get("label") in ("Main floor","2nd floor"):
  f=next(f for f in platform["floors"] if f["id"]==d["floorId"])
  deckrows.append({"name":d["label"],"floorId":f["id"],"navWorldY":f["worldY"],"evidence":d["source"],"status":f["status"],"newRuntimeStandabilityObserved":False})
assert len(deckrows)==2
donor=N/"imb-command-range-board-donor-20261120"
read(donor/"ONE-BOARD-DONOR.PRIVATE.json","e6a67dba97830fdaa97ed29de04299145d00c20ec2af279c9cbdb2b98cb52559")
lba=read(donor/"donor/Assets/tpp/level/mission2/quest/mtbs/Command/lba/nlab_range_board01.lba","482ff4bd255d22cf9e52904e4778d80415c812d669108f663263d0e38b6af1a5")
assert len(lba)==56 and struct.unpack_from("<II",lba)==(1,2)
pos=struct.unpack_from("<3f",lba,16);quat=struct.unpack_from("<4f",lba,32)
lib=P/"private/outdoor-rest/refine_check/00_dat/Assets/tpp/script/lib"
callers=[]
for name,pin,a,b in [("TppGimmick.lua","980ac9d52a9ada62fe54112f7fcb9073e1c26c0cb3193de579ab488a0725c1f6",841,847),("TppMbFreeDemo.lua",None,795,806),("TppMission.lua",None,3161,3171)]:
 p=lib/name;data=read(p,pin);lines=data.decode("utf-8-sig").splitlines()
 text="\n".join(f"{i}: {lines[i-1]}" for i in range(a,b+1))+"\n"
 out=H/(name+f".lines{a}-{b}.txt")
 with out.open("x",encoding="utf-8",newline="\n") as f:f.write(text)
 callers.append({"source":info(p),"lines":[a,b],"excerpt":info(out),"qualification":"Owned extracted IH-patched source; no claim this is an unmodified executable implementation."})
assert 'GetDemoCenter(questTable.gimmickOffsetType,"plnt0")' in (H/"TppGimmick.lua.lines841-847.txt").read_text()
assert "SetOffsetPosition(position,rotation)" in (H/"TppGimmick.lua.lines841-847.txt").read_text()
assert "pos,rotQuat=mtbs_cluster.GetDemoCenter(cluster,plant)" in (H/"TppMbFreeDemo.lua.lines795-806.txt").read_text()
report=json.loads(read(H/"SAMPLER-OFFLINE-TESTS.PRIVATE.json"))
assert report["status"]=="PASSED_PRIVATE_READONLY_CENTER_SAMPLER_LUA51" and report["caseCount"]==16
assert info(H/"Read-Command-Center-Once.lua")["sha256"]==report["source"]["sha256"]=="5ad50f3cb817d9456bc77a626963d0668d00e8713ac53b48c2295593b6476629"
result={
 "status":"RETAINED_COMMAND_FRAME_VERIFIED_DEMO_CENTER_NATIVE_CAPTURE_OPEN",
 "retainedStage":{"missionCode":30050,"layoutId":"3","platformId":"ly003:0","cluster0":0,"plant0":0,"platformLabel":"Command 1","currentNativeStageObserved":False},
 "platformFrame":{"nativeTransform":platform["nativeTransform"],"plannerLocalToWorldMatrix":platform["matrix"],"coordinateContract":g["coordinates"],"proof":reads[0],"qualification":frame["anchorQualification"]},
 "namedDecks":deckrows,
 "donor":{"positionXYZ":list(pos),"rotationQuaternionXYZW":list(quat),"positionWUsedForPlacement":False,"space":"Quest-LBA values before the stock GetDemoCenter(Command,plnt0) offset. Their independent-freeplay native interpretation is not observed.","locator":"nlab_range_board01_gim_n0000|srt_nlab_range_board01","dataset":"/Assets/tpp/level/mission2/quest/mtbs/Command/nlab_range_board01.fox2"},
 "stockCallers":callers,
 "wikiReportedCommandPlnt0Layout3Center":{"position":[0,0,0],"rotationQuaternion":"NOT_GIVEN_IN_CITED_WIKI","qualification":"Documented reference, not a fresh native sample or proof of equivalence to the retained platform quaternion."},
 "worldPlacementResolved":False,
 "newStandableBoardMarkVerified":False,
 "boardDeckAssigned":False,
 "missingEvidence":["Actual current GetDemoCenter(Command,plnt0) position AND rotation","Current independent-freeplay locator/instance coordinate application, including coexistence with stock global offset use","Native material, board footprint/floor clearance and lifecycle"],
 "sampler":{"source":info(H/"Read-Command-Center-Once.lua"),"offlineTests":info(H/"SAMPLER-OFFLINE-TESTS.PRIVATE.json"),"entryPoint":"SampleOnce({enableReadOnlyCenterSample=true})","ordinaryContextGuard":"vars.missionCode == 30050 and vars.mbLayoutCode == 3","queryTarget":{"cluster":"Command","plant":"plnt0"},"nativeCallBudget":1,"attemptConsumedBeforeContextAndNativeRead":True,"errorsNeverAutoRetry":True,"positionComponents":["x","y","z"],"rotationComponents":["x","y","z","w"],"rawQuaternionNoNormalization":True,"nonzeroFiniteQuaternionOnly":True,"normErrorReportedWithoutAutomaticPlacementAcceptance":True,"registeredOrInstalled":False,"nativeExecuted":False},
 "knownSourceBoundary":"No mtbs_cluster implementation was located in the specifically inspected retained source/cache subset. That bounded source search is not proof of absence from the game or the complete upstream tree.",
 "noGlobalGimmickOffsetChange":True,"oldBoardsUnchanged":True,"gameOrDesktopAccess":False,"archiveReadOrChanged":False,"canonicalOrGitEdits":False,
 "readBook":reads,"primarySources":info(H/"PRIMARY-SOURCES.PRIVATE.json"),
 "nextAction":"Root may integrate the opt-in sampler into its already owned read-only ordinary observation path, invoke it once after mission30050/layout3 and mtbs_cluster are ready, and retain the real raw Vector3/quaternion output with the current trial identity. Do not infer a board deck, global offset isolation or world transform from the offline fixture."
}
save(H/"COMMAND-FRAME-AND-SAMPLER.PRIVATE.json",result)
handoff="""# Command practice board: frame and one-shot sampler
The retained layout3 Command1 platform transform is identity: translation (0,0,0), quaternion (0,0,0,1). Planner local X/Z therefore equals the retained mission-world X/Z. Its saved Main floor NAV plane is Y -0.05065632; 2nd floor is Y 3.949344. Those are saved geometry/deck labels, not newly observed standability.

This does not establish the quest offset frame. The board donor still carries source LBA XYZ (20.097156524658203,4,-12.047110557556152) and quaternion (0,1,0,0). Stock TppGimmick obtains BOTH outputs of mtbs_cluster.GetDemoCenter(Command,plnt0) and passes them to a global Gimmick offset. Stock TppMbFreeDemo calls the same helper and passes pos/rotQuat to the demo transform. The Wiki lists the layout3 Command plnt0 center position as (0,0,0), but supplies no orientation. No live center or independent-freeplay board transform was observed here. The donor has not been assigned to either named deck.

Read-Command-Center-Once.lua is an unregistered, uninstalled module returning SampleOnce(options). It performs no read at module load. A caller can explicitly pass {enableReadOnlyCenterSample=true} once, after the ordinary observer already confirms mission30050/layout3 and the cluster helper is available. It reads only the mission/layout context and the exact stock-shaped center query for Command/plnt0. It does not claim the player is physically on that plant. It returns raw Vector3 XYZ and quaternion XYZW through documented getters. Finite required components and a nonzero quaternion are checked; norm error is reported. A nonunit raw quaternion is preserved, never normalized or automatically accepted as a world placement.

Every enabled attempt is consumed before context checks and native reading. Errors do not retry. There is no reset function, callback registration, actor query, setter, global write, camera operation, filesystem write or global Gimmick offset call. Caller code owns recording the returned table through its existing observer. Do not invoke automatically at title/load or loop on a failure.

Test-Read-Command-Center.py exercised 16 instrumented Lua5.1 cases, including a no-read module load, disabled opt-in, wrong context, one-shot repeated invocation, native failure, missing/nil components, nonfinite vectors/quaternions and nonunit preservation. These are offline fakes, not gameplay or a measured center.

Next: capture the real center position AND quaternion once, bind them to the current ordinary stage/trial, then qualify the independent board's coordinate application and footprint without changing the global offset. Keep the stock quest and both original board IDs untouched. Root owns runtime integration and native acceptance. The prior closed board package was read only.
"""
with (H/"HANDOFF.md").open("x",encoding="utf-8",newline="\n") as f:f.write(handoff)
closed={"status":"CLOSED_PRIVATE_COMMAND_FRAME_AND_READONLY_SAMPLER","utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"evidence":info(H/"COMMAND-FRAME-AND-SAMPLER.PRIVATE.json"),"source":info(H/"Read-Command-Center-Once.lua"),"tests":info(H/"SAMPLER-OFFLINE-TESTS.PRIVATE.json"),"testRunner":info(H/"Test-Read-Command-Center.py"),"evidenceBuilder":info(H/"Build-Frame-Evidence.py"),"primarySources":info(H/"PRIMARY-SOURCES.PRIVATE.json"),"handoff":info(H/"HANDOFF.md"),"nativeExecuted":False,"worldPlacementResolved":False,"newBoardOrArchiveBuilt":False,"gameOrDesktopAccess":False,"canonicalOrGitEdits":False,"priorCasesUnchanged":True,"writerClosed":True}
save(H/"CLOSED-FRAME-SAMPLER.PRIVATE.json",closed)
save(H/"WRITER-ACK.PRIVATE.json",{"status":"WRITER_CLOSED","receipt":info(H/"CLOSED-FRAME-SAMPLER.PRIVATE.json"),"noFurtherWrites":True,"scope":"This new private frame/source/sampler case only. No native sampler invocation, board binding or deployment is claimed."})
print(json.dumps({"closed":info(H/"CLOSED-FRAME-SAMPLER.PRIVATE.json"),"ack":info(H/"WRITER-ACK.PRIVATE.json"),"evidence":info(H/"COMMAND-FRAME-AND-SAMPLER.PRIVATE.json"),"source":closed["source"],"handoff":closed["handoff"]}))
