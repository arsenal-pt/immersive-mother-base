"""Exercise the reviewer on immutable ordinary-controller fixtures and corrupt copies.
This does not invoke the game or pretend that fixture callbacks are native gameplay.
"""
from pathlib import Path
import copy
import hashlib
import json
import runpy

HERE=Path(__file__).resolve().parent
LANE=HERE.parent/"imb-arm-check-native-adapter-20261119"
PINS={
 "closure":"4d2952a0d49e105a4b294eec08101a1ac798b5784c2dc7f907cd140371949d8f",
 "manifest":"7f254b222ad9f7093761574ff9c39ff3eb71a3edc23c3a06ff2b478395d91d9f",
 "ack":"07e454e99e206df0898386fa40f7ec715fb150fcc3743c834b76fdac70a0ccd9",
}
POSITIVE=("normal","moved_actor","delayed_arrivals","independent_pair_delay")
NEGATIVE=("blocked_recovery","missing_setup","missing_full","late_full","cancel",
          "foreign_native","foreign_logical","life_uncontrolled","replaced_actor",
          "stopped_actor","departure")

def sha(path):
 with Path(path).open("rb") as stream:
  return hashlib.file_digest(stream,"sha256").hexdigest()

def load(path):
 assert Path(path).is_file() and Path(path).stat().st_size<=1024*1024
 return json.loads(Path(path).read_bytes())

def pinned_file(pattern,pin):
 candidates=[path for path in LANE.glob(pattern) if path.is_file()]
 assert len(candidates)<=12,(pattern,len(candidates))
 matching=[path for path in candidates if path.stat().st_size<=1024*1024 and sha(path)==pin]
 assert len(matching)==1,(pattern,matching)
 return matching[0]

def hash_records(value,key="",result=None):
 if result is None:result={}
 if isinstance(value,dict):
  digest=value.get("sha256")
  name=value.get("path") or value.get("file") or value.get("name") or key
  if isinstance(digest,str) and isinstance(name,str):
   result.setdefault(Path(name).name,set()).add(digest)
  for child_key,child in value.items():
   if isinstance(child,str) and len(child)==64 and str(child_key).endswith(".json"):
    result.setdefault(Path(child_key).name,set()).add(child)
   hash_records(child,str(child_key),result)
 elif isinstance(value,list):
  for child in value:hash_records(child,key,result)
 return result

def child(fixture,station=0):
 return fixture["last"]["pairSessions"][station]["last"]["armCycle"]

def change_field(value,key,before,after):
 if isinstance(value,dict):
  for field,child_value in value.items():
   if field==key and child_value==before:value[field]=after
   else:change_field(child_value,key,before,after)
 elif isinstance(value,list):
  for child_value in value:change_field(child_value,key,before,after)

def cross_pair_command(fixture):
 first=child(fixture,0)["starts"][0]["commandId"]
 second=child(fixture,1)["starts"][0]["commandId"]
 for key in ("commandId","priorEndCommandId","nextCommandId","setupCommandId"):
  change_field(fixture["last"],key,second,first)

def actor_replacement(fixture):
 identifier=child(fixture)["physicalActors"]["a"]["id"]
 change_field(fixture["last"],"id",identifier,identifier+100000)

def staff_replacement(fixture):
 identifier=child(fixture)["physicalActors"]["a"]["staff"]
 change_field(fixture["last"],"staff",identifier,str(identifier)+"-replacement")

def drop_callback(fixture):
 callbacks=child(fixture)["callbacks"]
 index=next(index for index,row in enumerate(callbacks) if row.get("accepted") is True and row.get("kind")=="full")
 callbacks.pop(index)

def duplicate_callback(fixture):
 callbacks=child(fixture)["callbacks"]
 callbacks.append(copy.deepcopy(next(row for row in callbacks if row.get("accepted") is True)))

def insert_hold(fixture):
 row=copy.deepcopy(child(fixture)["setupHolds"][0]);row["round"]=2
 child(fixture)["setupHolds"].append(row)

def main():
 closure=pinned_file("CLOSED-ARM-ADAPTER*.json",PINS["closure"])
 manifest=pinned_file("SOURCE-MANIFEST*.json",PINS["manifest"])
 ack=pinned_file("*WRITER-ACK*.json",PINS["ack"])
 load(closure);load(ack)
 records=hash_records(load(manifest))
 source=HERE/"Review-Arm-Cycle-Session.py"
 namespace=runpy.run_path(str(source))
 capture,review=namespace["capture_original"],namespace["review"]
 fixtures={};results=[]
 for name in POSITIVE+NEGATIVE:
  path=LANE/("TERMINAL-"+name+".PRIVATE.json")
  digest=sha(path)
  assert records.get(path.name)=={digest},("Fixture not exactly bound in frozen source manifest",path.name)
  fixture=load(path);fixtures[name]=fixture
  active=fixture["initial"]["snapshot"]["active"]
  epoch=active["epoch"]
  try:
   original=capture(active,epoch)
   evidence=review(fixture["last"],epoch,namespace["CONTROLLER_VERSION"],original)
  except ValueError as error:
   assert name in NEGATIVE,(name,str(error))
   results.append(dict(name=name,kind="actual_controller_fixture",expected="reject_incomplete",
                       passed=True,error=str(error),path=str(path),sha256=digest))
  else:
   assert name in POSITIVE,name
   assert evidence["roundsPerPair"]==4 and evidence["cyclesPerPair"]==2
   assert evidence["realFullCallbacks"]==16 and evidence["normalCleanupActors"]==4
   assert evidence["visualAcceptance"]=="PENDING" and evidence["renderedModels"]=="UNKNOWN_NOT_OBSERVED"
   if name=="moved_actor":
    assert sum(row["walkedRecoveries"] for row in evidence["stations"])==1
    assert sorted(row["setupHolds"] for row in evidence["stations"])==[2,3]
    assert sorted(row["directExchanges"] for row in evidence["stations"])==[5,6]
   results.append(dict(name=name,kind="actual_controller_fixture",expected="accept_complete_telemetry",
                       passed=True,evidence=evidence,path=str(path),sha256=digest))
 mutations=[
  ("missing_pair",lambda f:f["last"]["pairSessions"].pop(),False),
  ("wrong_root_epoch",lambda f:f["last"].__setitem__("epoch","other-epoch"),False),
  ("wrong_child_epoch",lambda f:child(f).__setitem__("epoch","other-child"),False),
  ("missing_real_end",lambda f:child(f)["ends"].pop(),False),
  ("missing_accepted_callback",drop_callback,False),
  ("duplicate_accepted_callback",duplicate_callback,False),
  ("reused_round_command",lambda f:child(f)["starts"][1].__setitem__("commandId",child(f)["starts"][0]["commandId"]),False),
  ("coherent_actor_replacement",actor_replacement,False),
  ("coherent_staff_replacement",staff_replacement,False),
  ("wrong_full_asset",lambda f:child(f)["starts"][0].__setitem__("path","/Assets/tpp/motion/other.gani"),False),
  ("wrong_full_body",lambda f:child(f)["starts"][0].__setitem__("bodySha256","0"*64),False),
  ("unacknowledged_setup",lambda f:child(f)["setupHolds"][0].pop("ackedAt"),False),
  ("wrong_prior_end",lambda f:child(f)["continuations"][0].__setitem__("priorEndCommandId",-1),False),
  ("flipped_physical_heading",lambda f:child(f)["starts"][0].__setitem__("requestedHeading",0),False),
  ("wrong_side_role",lambda f:child(f)["starts"][0].__setitem__("role","receiver"),False),
  ("native_owner_not_released",lambda f:child(f)["cleanup"][0].__setitem__("afterNativeOwner","held"),False),
  ("life_control_lost_at_release",lambda f:child(f)["cleanup"][0].__setitem__("lifeControlledAtRelease",False),False),
  ("invented_rendered_model",lambda f:child(f)["physicalActors"]["a"].__setitem__("model","claimed-model"),False),
  ("partial_aggregate_ends",lambda f:f["last"]["sceneEnds"].pop(),False),
  ("setup_inserted_in_direct_exchange",insert_hold,False),
  ("command_reused_across_pairs",cross_pair_command,False),
  ("unsettled_walk",lambda f:child(f)["walkedRecoveries"][0].pop("settledAt"),True),
  ("wrong_bank",lambda f:f["last"].__setitem__("privateBankSHA256","0"*64),False),
  ("incomplete_cycle_count",lambda f:f["last"]["pairSessions"][0]["last"].__setitem__("completedCycles",1),False),
 ]
 for name,mutate,use_moved in mutations:
  fixture=copy.deepcopy(fixtures["moved_actor" if use_moved else "normal"])
  active=fixture["initial"]["snapshot"]["active"];epoch=active["epoch"]
  original=capture(active,epoch)
  mutate(fixture)
  try:review(fixture["last"],epoch,namespace["CONTROLLER_VERSION"],original)
  except ValueError as error:
   results.append(dict(name=name,kind="mutated_copy_of_actual_fixture",expected="reject",passed=True,error=str(error)))
  else:raise AssertionError("Invalid terminal accepted: "+name)
 for name,mutate in (
  ("reused_original_actor",lambda a:a["pairSessions"][0]["active"]["armCycle"]["physicalActors"]["b"].__setitem__("id",a["pairSessions"][0]["active"]["armCycle"]["physicalActors"]["a"]["id"])),
  ("wrong_original_route",lambda a:a["pairSessions"][0]["active"]["armCycle"]["physicalActors"]["a"].__setitem__("route","unknown-route")),
 ):
  active=copy.deepcopy(fixtures["normal"]["initial"]["snapshot"]["active"])
  mutate(active)
  try:capture(active,active["epoch"])
  except ValueError as error:
   results.append(dict(name=name,kind="mutated_original_snapshot",expected="reject",passed=True,error=str(error)))
  else:raise AssertionError("Invalid original cohort accepted: "+name)
 active=fixtures["normal"]["initial"]["snapshot"]["active"];original=capture(active,active["epoch"])
 try:review(fixtures["normal"]["last"],active["epoch"],"old-or-unreviewed-controller",original)
 except ValueError as error:
  results.append(dict(name="wrong_controller_version",kind="version_boundary",expected="reject",passed=True,error=str(error)))
 else:raise AssertionError("Wrong controller version accepted")
 report=dict(status="PASS_OFFLINE_ARM_TERMINAL_REVIEW",reviewer=dict(path=str(source),sha256=sha(source)),
             frozenSourceClosure=dict(path=str(closure),sha256=PINS["closure"]),
             frozenSourceManifest=dict(path=str(manifest),sha256=PINS["manifest"]),
             frozenSourceWriterACK=dict(path=str(ack),sha256=PINS["ack"]),
             actualFixtureCount=15,completeFixtureCount=4,interruptedFixtureCount=11,
             corruptedCopyCount=len(results)-15,checks=results,
             originalSourcesUnchanged=True,gameOrProcessAccess=False,nativeGameplay=False,
             visualAcceptance="PENDING",actualYaw="UNKNOWN_NOT_QUERIED",renderedModels="UNKNOWN_NOT_OBSERVED")
 output=HERE/"ARM-TERMINAL-QA.PRIVATE.json"
 with output.open("x",encoding="utf-8",newline="\n") as stream:
  stream.write(json.dumps(report,indent=2)+"\n")
 data=output.read_bytes()
 print(json.dumps(dict(status=report["status"],checks=len(results),
                       receipt=dict(path=str(output),bytes=len(data),sha256=hashlib.sha256(data).hexdigest()),
                       reviewerSha256=sha(source)),indent=2))

if __name__=="__main__":main()

