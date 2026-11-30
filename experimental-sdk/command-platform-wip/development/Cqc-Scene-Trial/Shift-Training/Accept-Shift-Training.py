"""Accept the observed shift and bind the exact staged Lua sources to their integration evidence."""
from pathlib import Path
import hashlib
import json
import sys

root=Path(sys.argv[1]).resolve()
fixtures=Path(sys.argv[2]).resolve()
out=root/"SHIFT-ACCEPTANCE.PRIVATE.json"
def sha(path):
    return hashlib.file_digest(path.open("rb"),"sha256").hexdigest()
def read(path):
    return json.loads(path.read_bytes())
def ref(path):
    return {"path":path.as_posix(),"sha256":sha(path)}
order=["arm_check_cycle","punch_counter","kick_cycle","grounded_counter"]
integration=fixtures/"CANDIDATE-INTEGRATION-R5.PRIVATE.json"
measurement=fixtures/"COMMAND-ANCHOR-R5.PRIVATE.json"
closed=fixtures/"CLOSED-SHIFT-INTEGRATION.PRIVATE.json"
assert sha(integration)=="9894a0ff9f5d8864de90947ff8ae3da7f96e25ea309155d40eebc6dd54229797"
assert sha(measurement)=="0ee693f41144ccb6606d689cb6bf17974f05b12955419ee1eed94d73ad06632f"
assert sha(closed)=="051eefbfb3a56321ced593bed748e30d6dc33d46d2d879aefb566b8a5d333e19"
x=read(integration); m=read(measurement)
assert not x["errors"] and x["native"] is False and x["perClassDirectStartCalls"]==0 and len(x["cases"])==8
normal=x["cases"]["normal"]
assert normal["holdCommands"]==52 and normal["fullCommands"]==160 and normal["callbacks"]==212
assert normal["shift"]["completedClasses"]==4 and normal["shift"]["mode"]=="off" and normal["shift"]["nativeScheduleAccepted"] is False
assert not any(row["prepareActivityCalls"] for row in x["cases"].values())
assert not any(row["fixtureDirectPerClassStartCalls"] for row in x["cases"].values())
assert [a["scene"] for a in normal["classes"]]==order
for i,row in enumerate(normal["classes"]):
    assert row["rounds"]==4 and row["cycles"]==2 and row["state"]=="FINISHED" and row["cleanup"] is True
    assert len({p["identity"] for p in row["participants"]})==4
    if i:
        assert abs(row["at"]-normal["classes"][i-1]["endedAt"]-1200)<.26
assert not m["explicitSetterWarpCommands"] and not m["negativeRecordedSpeedCommands"]
assert m["prepareActivityCalls"]==0
max_punch=m["groups"]["punch_counter/opening_full"]["maxHorizontalMetres"]
assert .93<max_punch<.94
existing=root/"regressions/EXISTING-TRAINING-COMMANDS.PRIVATE.json"
manual_arm=root/"arm-manual.json"
bridge=root/"normal-command-bridge.json"
release=root/"release-controls.json"
assert sorted(c["cases"] for c in read(existing)["cases"].values())==[3,7,15,24]
assert not read(manual_arm)["failures"] and len(read(manual_arm)["cases"])==15
assert read(bridge)["armed"]=="trial" and read(bridge)["cancelled"]=="off" and not read(bridge)["unqualifiedReleaseAllowed"]
assert read(release)["productionClassesCompleted"]==5 and read(release)["syntheticProofOnly"] is True
mod=root/"packed-candidate/core/GameDir/mod"
digests={"mod/"+p:sha(mod/p) for p in ("nlab/NativeCqcTraining.lua","modules/NpcLife.lua")}
for rel in x["actualSource"]:
    assert sha(mod/rel)==x["actualSource"][rel]
assert len(x["actualSource"])==21
if out.exists():
    raise FileExistsError(out)
record={"status":"ORDINARY_SHIFT_ROTATION_CHECKED","classes":order,"roundsPerPair":4,"cyclesPerPair":2,
        "manualPreparationCalls":0,"directWarpOrReverseCommands":0,"ordinaryIntegrationCases":8,
        "manualRegressionCases":64,"punchSharedOriginXZMetres":max_punch,
        "shiftNativeVisualAcceptance":False,"nativeGameplay":False,"changedLua":digests,
        "evidence":[ref(p) for p in (integration,measurement,closed,existing,manual_arm,bridge,release)]}
out.write_text(json.dumps(record,indent=2),encoding="utf-8")
print(ref(out))
