"""Join the actual ordinary provider tests and terminal events to the physically reopened motion registrations."""
from pathlib import Path
import argparse
import hashlib
import json

PARENT = "c5ba5643795efdee0d78464fa0b9b9a3bccab9356ea1de50c7a5c9debf3e5444"
BANK = "fc9ba10a7c213c552a19dda71a422c706f818ecf3d0cb332fd4fa07652ab6b50"
SESSION = "0668b8991e4ea4b75579d9b8b38329f78c4e7adf7f5e71e5e9eb02b99538e232"
COMMAND = "cqc_arm_check_cycle"
TARGETS = ("mod/nlab/NativeCqcTraining.lua", "mod/nlab/CqcDrillSession.lua", "mod/modules/NpcLife.lua")

def read(path):
    return json.loads(path.read_bytes())

def row(path):
    data = path.read_bytes()
    return {"path":path.as_posix(),"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}

def need(ok, question):
    if not ok:
        raise ValueError(question)

def phys_equal_xy(first, second):
    return all(abs(first[axis]-second[axis]) < 1e-7 for axis in ("x","y","z"))

def accept(candidate, suite_path, nominal_path, previous_path, bank_path, output):
    need(row(bank_path)["sha256"] == BANK, "Wrong physical motion bank")
    bank=read(bank_path)
    motions={m["path"]:m for m in bank["appendedNames"]}
    suite, terminal, previous = map(read,(suite_path, nominal_path, previous_path))
    code={name:row(candidate/"core/GameDir"/name) for name in TARGETS}
    need(suite["sourceSHA256"]["NativeCqcTraining.lua"] == code[TARGETS[0]]["sha256"] and
         suite["sourceSHA256"]["CqcDrillSession.lua"] == code[TARGETS[1]]["sha256"] == SESSION and
         suite["normalCommandSHA256"] == code[TARGETS[2]]["sha256"], "The tests must use all three packaged Lua files")
    need(previous["status"] == "EXISTING_TRAINING_COMMANDS_PASSED" and previous["nativeGameplay"] is False and
         [previous[k] for k in ("controllerSHA256","sessionSHA256","ordinaryProviderSHA256")] ==
         [code[k]["sha256"] for k in TARGETS], "Previous commands must pass with the same candidate")
    cases = suite["cases"]
    need(not suite["failures"] and not suite["native"] and len(cases)==15, "All ordinary arm-cycle scenarios must pass")
    nom=cases["normal"]
    need(nom["cleanup"] and nom["maximumCleanHandoffSeconds"]==0 and nom["maximumPlacementDisplacementMetres"]==0 and
         nom["starts"]==nom["ends"]==16 and nom["moves"]==4 and nom["holds"]==4 and nom["foreignWrites"]==0 and
         len(nom["pairs"])==2, "Uninterrupted two-station training")
    walked = {name:v for name,v in cases.items() if v.get("state")=="FINISHED" and
              any((p.get("walked") or 0)>0 for p in v.get("pairs",[]))}
    need(bool(walked) and all(v["maximumPlacementDisplacementMetres"]==0 and not v["foreignWrites"] for v in walked.values()),
         "Genuine walked reentry with no forced placement")
    need(any(v.get("state")!="FINISHED" for v in cases.values()) and
         not any(v.get("foreignWrites",0)>0 for v in cases.values()), "Interrupted exercises must leave other soldiers alone")
    need("moved_actor" in walked and sum(p["walked"] for p in walked["moved_actor"]["pairs"])==1 and
         sum(p["holds"] for p in walked["moved_actor"]["pairs"])==5 and
         all(k in cases and cases[k]["state"]!="FINISHED" for k in
             ("blocked_recovery","missing_setup","missing_full","late_full","cancel","foreign_native","foreign_logical",
              "life_uncontrolled","replaced_actor","stopped_actor","departure")),
         "A single realignment must affect one soldier only, with interruptions preserved")
    live = terminal["initial"]["snapshot"]
    last = terminal["last"]
    need(live["version"] == last["version"] and last["state"]=="FINISHED" and last["cleanupComplete"] and
         last["nativeContinuityVerified"] is False and last["privateBankSHA256"]==bank["candidateFPK"]["sha256"] and
         last["motionProfile"]=="arm-cycle-fixed-physical-frames", "Controller version and terminal outcome")
    stations = []
    distinct = set()
    for pair in last["pairSessions"]:
        evidence = pair["last"]["armCycle"]
        need(evidence["completedRounds"]==4 and evidence["completedCycles"]==2 and evidence["cleanupComplete"] and
             len(evidence["starts"])==len(evidence["ends"])==8 and len(evidence["setupHolds"])==2 and
             len(evidence["continuations"])==6, "Each pair completes both alternating role cycles")
        ends={(e["id"],e["commandId"],e["round"]):e for e in evidence["ends"]}
        need(len(ends)==8, "Unique actor and completion identifiers")
        actors = {}
        for event in evidence["starts"]:
            registered=motions[event["path"]]
            end=ends[(event["id"],event["commandId"],event["round"])]
            need(registered["kind"]=="fullRound" and registered["frames"]==290 and
                 event["bodySha256"]==end["bodySha256"]==registered["sha256"] and
                 event["path"]==end["path"] and event["startFrame"]==0 and event["side"]==end["side"] and
                 event["epoch"]==end["epoch"]==evidence["epoch"] and end["receivedAt"]>=event["sentAt"],
                 "The same registered forward motion must start and finish on the same actor")
            actor=(event["id"],event["staff"],event["identity"],event["side"])
            physical=evidence["physicalActors"][event["side"]]
            need(physical["id"]==event["id"] and physical["staff"]==event["staff"] and
                 physical["identity"]==event["identity"] and physical["epoch"]==event["epoch"] and
                 physical["standingNode"]==1 and physical["requestedHeading"]==event["requestedHeading"] and
                 phys_equal_xy(physical["registeredMark"],event["registeredMark"]),
                 "The original actor, route end and heading must stay with the physical frame")
            actors.setdefault(actor,[]).append((event["round"],event["role"],event["path"]))
        need(len(actors)==2 and len({a[3] for a in actors})==2, "Two fixed physical sides")
        for actor, rounds in actors.items():
            rounds.sort()
            roles=[t[1] for t in rounds]; paths=[t[2] for t in rounds]
            need([t[0] for t in rounds]==[1,2,3,4] and roles[0]!=roles[1] and roles[:2]==roles[2:] and
                 paths[0]!=paths[1] and paths[:2]==paths[2:], "Each soldier changes role on his own physical side")
            need(actor[0] not in distinct,"A soldier cannot work both stations")
            distinct.add(actor[0])
        for h in evidence["setupHolds"]:
            registered=motions[h["path"]]
            need(h["startFrame"]==0 and h["interpFrame"]==6 and h["round"]==1 and registered["kind"]=="setupHold" and registered["frames"]==6 and
                 h["bodySha256"]==registered["sha256"], "Only matched first-arrival holds on a clean loop")
        stations.append({"station":evidence["station"],"rounds":evidence["completedRounds"],"cycles":evidence["completedCycles"],
                         "starts":len(ends),"ordinaryEnds":len(ends),"directContinuations":len(evidence["continuations"])})
    need(len(distinct)==4 and {s["station"] for s in stations}=={1,2},"Four soldiers across two distinct stations")
    result={"status":"ACCEPTED_ORDINARY_ARM_CHECK_ADAPTER","command":COMMAND,"parentManifest":PARENT,
            "nativeControllerVersion":last["version"],"normalCommandsPreserved":True,"directRoundDispatch":True,
            "walkedReentry":True,"roundsPerPair":[s["rounds"] for s in stations],"cyclesPerPair":[s["cycles"] for s in stations],
            "ordinaryProviderChecked":True,"changedLua":code,"nativeGameplay":False,"stations":stations,
            "recoveryCases":sorted(walked),"checkedScenarios":list(cases),"suite":row(suite_path),
            "nominalTerminal":row(nominal_path),"previousDrills":row(previous_path),"bankClosure":row(bank_path)}
    data=(json.dumps(result,indent=2,ensure_ascii=False)+"\n").encode("utf-8")
    with output.open("xb") as stream:
        stream.write(data)
    print(output.name,hashlib.sha256(data).hexdigest())

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("candidate","suite_path","nominal_path","previous_path","bank_path","output"):
        parser.add_argument(name,type=Path)
    accept(**{key:value.resolve() for key,value in vars(parser.parse_args()).items()})
