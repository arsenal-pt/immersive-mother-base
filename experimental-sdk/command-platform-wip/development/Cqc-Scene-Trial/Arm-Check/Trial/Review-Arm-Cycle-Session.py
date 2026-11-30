"""Validate ordinary arm-cycle telemetry. This is never visual gameplay acceptance."""
from __future__ import annotations
import math
import copy

CONTROLLER_VERSION = "0.3.0-counter-no-overrides"

PREFIX = "/Assets/tpp/motion/SI_game/fani/bodies/nlab/"
PROFILE_VERSION = "0.1.0-arm-check-cycle"
PROVENANCE = {
    "r2SHA256":"17eb172c92c52ad6241aa1163629a0feb1c9343bdba23371c503c42d9b4517d8",
    "holdReviewSHA256":"82ec3bd1f0848051ea5e9baa5e845c9a92aaa4914755c71a2b6dfdfbe506921a",
    "bankBuildSHA256":"b9bbf91b6dd244e6e700b9cd3dd34df5d6dd11ce6e661d952a4cc559ca694038",
    "privateBankSHA256":"e7bfd534818efda5476ec55e254069d7cb1e2c9cac0e2f66099878fae4534f8d",
    "routeFPKSHA256":"ba6be74e5aa70609441b708860910ab4ce8b0a94374c22adf708dc61fd28300f",
    "routeReceiptSHA256":"9b1ef41fc8f640d1ac5d78a89f5d7ce3c79b82b422a19592623a91dd97a9aad6",
}
HASHES = {
    (1,"a"):("768cc8b432c21ed3b2fe90cb2635421c30bab831e7e714056ef70fdd5d4e3f42","0d5ceaa69eecf54ed6368029a7e9fea52f820df3f41f6f4e2c7c713d30851c9f"),
    (1,"b"):("11483c3a6110df2f1dc571ba4431e2627e71ee1cea3826736f17642a1991c300","fa746c8491e814951f3f5097ee71ccb36a401ef20da6ec64170edeaa9406e59b"),
    (2,"a"):("8e5545b97eabe05c99c6ceca20d9b1303f49a4fb5ef5fc9937a7d9683d677a3b","b2db329a6c6cfb3060e3a7273aed2d32b14756c7708f9ce493a97a707a17cec3"),
    (2,"b"):("0bc69a7d5b4904390f69b03fd1177434bb8474bdbec1bb8b3cedb1f8da8d06c6","3c5f11d5b91578f4b09a2bf8666569ddd6e0ad6263d80740938b3b8378f019d2"),
}
MARKS = {
    (1,"a"):("nlab_arm_check_20383939",(10.0046778,0,-20.1792679),-0.7534836854981972),
    (1,"b"):("nlab_arm_check_22062825",(9.821696,0,-19.0343838),2.720172938663298),
    (2,"a"):("nlab_arm_check_26843717",(14.8120508,0,-20.23679),-0.7534836854981972),
    (2,"b"):("nlab_arm_check_61455402",(14.6290693,0,-19.0919075),2.720172938663298),
}

def need(condition, message):
    if not condition:
        raise ValueError(message)

def number(value, label):
    need(isinstance(value,(int,float)) and not isinstance(value,bool) and math.isfinite(value),
         "Finite telemetry time or coordinate: " + label)
    return value

def same_actor(row, actor, label, station=None):
    need(isinstance(row,dict), "Missing actor record: " + label)
    for key in ("id","staff","identity"):
        need(row.get(key) == actor[key], "Original actor binding differs: " + label + "/" + key)
    if "side" in row:
        need(row["side"] == actor["side"], "Physical side differs: " + label)
    if station is not None and "station" in row:
        need(row["station"] == station, "Station differs: " + label)

def near(point, xyz, label, horizontal=.02, vertical=.025):
    need(isinstance(point,dict) and all(axis in point for axis in ("x","y","z")),
         "Missing observed point: " + label)
    x,y,z=(number(point[axis],label+"/"+axis) for axis in ("x","y","z"))
    need((x-xyz[0])**2+(z-xyz[2])**2 <= horizontal**2+1e-12
         and abs(y-xyz[1]) <= vertical+1e-12, "Own walked mark differs: " + label)

def resource(round_number, side):
    cycle=((round_number-1)%2)+1
    body,hold=HASHES[cycle,side]
    return dict(path=PREFIX+f"nlab_p51_010060_arm_round{cycle}_{side}.gani",
                bodySha256=body,holdPath=PREFIX+f"nlab_p51_010060_arm_hold_round{cycle}_{side}.gani",
                holdSha256=hold)

def indexed(rows, label, key):
    # The actual Lua JSON exporter represents an empty array as an empty object.
    if rows == {}:
        rows = []
    need(isinstance(rows,list), "Missing telemetry list: " + label)
    result={}
    for row in rows:
        need(isinstance(row,dict), "Malformed telemetry row: " + label)
        identity=key(row)
        need(identity not in result, "Duplicate telemetry identity: " + label)
        result[identity]=row
    return result

def previous_end(nested, previous, label):
    need(isinstance(nested,dict), "Missing previous real end: " + label)
    for key in ("id","staff","identity","epoch","round","path","bodySha256","commandId","receivedAt"):
        need(nested.get(key) == previous[key], "Previous end differs: " + label + "/" + key)

def validate_station(evidence, original):
    """Validate the actual emitted station record against a previously captured cohort."""
    need(isinstance(evidence,dict) and evidence.get("schema")=="arm-cycle-native-v1"
         and evidence.get("version")==PROFILE_VERSION, "Reviewed arm-cycle telemetry schema")
    station=original["station"]
    epoch=original["epoch"]
    need(evidence.get("station")==station and evidence.get("epoch")==epoch, "Arm station epoch differs")
    profile=evidence.get("profile")
    need(isinstance(profile,dict) and all(profile.get(key)==value for key,value in PROVENANCE.items()),
         "Arm motion and route provenance differs")
    need(not evidence.get("droppedCallbacks",0), "Arm callback evidence was truncated")
    actors=original["physicalActors"]
    need(set(actors)=={"a","b"} and set(evidence.get("physicalActors",{}))=={"a","b"},
         "Two original physical sides required")
    for side,actor in actors.items():
        need(actor["side"]==side, "Original physical side label differs")
        current=evidence["physicalActors"][side]
        same_actor(current,actor,"physical actor",station)
        need(current.get("station")==station and current.get("epoch")==epoch
             and current.get("model")==actor["model"],"Current physical actor metadata differs from original capture")
        route,xyz,heading=MARKS[station,side]
        need(current.get("route")==route and current.get("routePoint")==0
             and current.get("standingNode")==1, "Registered station approach differs")
        near(current.get("registeredMark"),xyz,"registered mark",1e-6,1e-6)
        need(abs(number(current.get("requestedHeading"),"requested heading")-heading)<1e-9,
             "Requested physical heading differs")
    starts=indexed(evidence.get("starts"),"full starts",lambda row:(row.get("round"),row.get("side")))
    ends=indexed(evidence.get("ends"),"full ends",lambda row:(row.get("round"),row.get("side")))
    expected={(round_number,side) for round_number in range(1,5) for side in ("a","b")}
    need(set(starts)==expected and set(ends)==expected,"Both sides require four complete real rounds")
    holds=indexed(evidence.get("setupHolds"),"setup holds",lambda row:(row.get("round"),row.get("side")))
    walks=indexed(evidence.get("walkedRecoveries"),"walked recoveries",lambda row:(row.get("round"),row.get("side")))
    continuations=indexed(evidence.get("continuations"),"direct continuations",lambda row:(row.get("round"),row.get("side")))
    need(set(holds)<=expected and set(walks)<=expected and set(continuations)<=expected,
         "Out-of-round setup, walk or continuation evidence")
    issued={}
    for key,start in starts.items():
        round_number,side=key
        need(type(round_number) is int,"Round serial must be an actual integer")
        actor=actors[side]
        same_actor(start,actor,"full start",station)
        same_actor(ends[key],actor,"full end",station)
        need(start.get("epoch")==epoch and ends[key].get("epoch")==epoch,"Full motion epoch differs")
        need(start.get("kind")=="full" and start.get("frames")==290,"Full arm motion kind/duration differs")
        need(start.get("interpFrame")==0 and start.get("startFrame")==0,"Full arm motion must continue without a static setup interpolation")
        expected_resource=resource(round_number,side)
        for field,value in expected_resource.items():
            need(start.get(field)==value,"Wrong arm role motion or setup asset: "+field)
        expected_role="initiator" if ((round_number%2==1)==(side=="a")) else "receiver"
        need(start.get("role")==expected_role and ends[key].get("role")==expected_role,
             "Physical actor did not swap the correct role")
        route,xyz,heading=MARKS[station,side]
        near(start.get("registeredMark"),xyz,"start registered mark",1e-6,1e-6)
        near(start.get("anchor"),xyz,"actual issued full anchor")
        need(abs(number(start.get("requestedHeading"),"full heading")-heading)<1e-9,"Round flips physical heading")
        need(start.get("heading")==start["requestedHeading"],"Issued full heading differs from its request")
        command=start.get("commandId")
        need(isinstance(command,int) and not isinstance(command,bool) and 0<=command<=0xffffffff
             and command not in issued,"Round command ID reused or malformed")
        issued[command]=start
        end=ends[key]
        for field in ("commandId","path","bodySha256","sentAt"):
            need(end.get(field)==start.get(field),"Real end differs from issued full motion: "+field)
        sent=number(start.get("sentAt"),"full sentAt")
        received=number(end.get("receivedAt"),"full receivedAt")
        need(start.get("acceptedAt")==received and end.get("motionRequests")==start.get("motionRequests")
             and isinstance(start.get("motionRequests"),int),"Full callback lost its actual request serial")
        need(sent<=received<number(start.get("phaseDeadline"),"phase deadline"),"Full end outside its real request/deadline")
        need(start.get("nextSentAt")==sent,"Full dispatch timestamp differs")
        admission=start.get("admission")
        need(isinstance(admission,dict),"Missing observed playback admission")
        near(admission.get("position"),xyz,"admitted actual position")
        need(number(admission.get("observedAt"),"admission time")<=sent,"Playback predates observed admission")
        if round_number==1:
            need(admission.get("kind")=="real_setup_hold_end","First arrival lacks real matched setup hold")
        else:
            prior=ends[round_number-1,side]
            previous_end(admission.get("previousEnd"),prior,"round handoff")
            need(start.get("priorEndCommandId")==prior["commandId"]
                 and start.get("priorEndReceivedAt")==prior["receivedAt"],"Full handoff did not bind its own prior end")
            need(sent>=max(ends[round_number-1,s]["receivedAt"] for s in ("a","b")),
                 "Next round started before both real partner callbacks")
        if admission.get("kind")=="completed_round_at_own_mark":
            need(round_number>1 and key in continuations and key not in holds and key not in walks,
                 "Direct exchange inserted setup/walk or lacks continuation trace")
            row=continuations[key];same_actor(row,actor,"direct continuation",station)
            for field,value in (("nextCommandId",command),("nextSentAt",sent),("path",start["path"]),
                                ("priorEndCommandId",start["priorEndCommandId"]),
                                ("priorEndReceivedAt",start["priorEndReceivedAt"])):
                need(row.get(field)==value,"Direct continuation differs: "+field)
        elif admission.get("kind")=="real_setup_hold_end":
            need(key in holds and key not in continuations,"Setup exchange trace differs")
            hold=holds[key];same_actor(hold,actor,"setup hold",station)
            need(hold.get("kind")=="setup" and hold.get("frames")==6
                 and hold.get("path")==expected_resource["holdPath"]
                 and hold.get("bodySha256")==expected_resource["holdSha256"],"Wrong first-pose setup hold")
            need(hold.get("interpFrame")==6 and hold.get("startFrame")==0
                 and hold.get("heading")==heading,"Setup hold request changed physical frame")
            near(hold.get("anchor"),xyz,"actual issued hold anchor")
            hold_command=hold.get("commandId")
            need(isinstance(hold_command,int) and not isinstance(hold_command,bool)
                 and 0<=hold_command<=0xffffffff and hold_command not in issued,"Setup command ID reused")
            issued[hold_command]=hold
            need(number(hold.get("sentAt"),"hold sentAt")<=number(hold.get("ackedAt"),"hold callback")<=sent
                 and hold.get("acceptedAt")==hold["ackedAt"]
                 and admission.get("setupCommandId")==hold_command
                 and admission.get("setupReceivedAt")==hold["ackedAt"],"Full motion lacks the real setup end")
            if round_number>1:
                need(key in walks,"Post-round setup lacks an ordinary walked recovery")
                walk=walks[key];same_actor(walk,actor,"walked recovery",station)
                prior=ends[round_number-1,side]
                need(walk.get("route")==route and walk.get("routePoint")==0 and walk.get("standingNode")==1
                     and walk.get("priorEndCommandId")==prior["commandId"]
                     and walk.get("priorEndReceivedAt")==prior["receivedAt"],"Walk did not bind its route and own prior end")
                need(prior["receivedAt"]<=number(walk.get("issuedAt"),"walk issue")
                     <=number(walk.get("settledAt"),"walk settled")<=hold["sentAt"],"Walk did not settle before setup")
                near(walk.get("arrived"),xyz,"walked arrival")
                nested=admission.get("walkedRecovery")
                need(isinstance(nested,dict) and all(nested.get(field)==walk[field]
                     for field in ("id","staff","identity","side","round","route","issuedAt","settledAt")),
                     "Playback admission differs from actual completed walk")
            else:
                need(key not in walks,"First assembly mislabeled as a role-swap recovery")
        else:
            raise ValueError("Unsupported arm admission kind")
    callback_rows=evidence.get("callbacks")
    need(isinstance(callback_rows,list) and all(isinstance(row,dict) for row in callback_rows),
         "Missing actual callback ledger")
    accepted=[row for row in callback_rows if row.get("accepted") is True]
    callbacks=indexed(accepted,"accepted callbacks",lambda row:row.get("commandId"))
    need(set(callbacks)==set(issued),"Each setup/full request needs exactly one real accepted callback")
    for command,record in issued.items():
        callback=callbacks[command]
        same_actor(callback,actors[record["side"]],"accepted callback",station)
        for field in ("path","kind","round"):
            need(callback.get(field)==record.get(field),"Accepted callback differs: "+field)
        need(callback.get("issuedRound")==record["round"],"Accepted stale-round callback")
        endpoint=ends[record["round"],record["side"]]["receivedAt"] if record["kind"]=="full" else record["ackedAt"]
        need(callback.get("receivedAt")==endpoint,"Callback time differs from completed request")
    need(set(continuations)=={key for key,row in starts.items() if row["admission"]["kind"]=="completed_round_at_own_mark"},
         "Unbound direct continuation")
    need(set(walks)=={key for key in holds if key[0]>1},"Unbound walked recovery")
    return dict(station=station,epoch=epoch,completedRounds=4,completedCycles=2,
                fullStarts=8,realFullEnds=8,acceptedCallbacks=len(callbacks),
                setupHolds=len(holds),directExchanges=len(continuations),walkedRecoveries=len(walks),
                commandIds=sorted(issued),nativeContinuityAccepted=False,
                actualYaw="UNKNOWN_NOT_QUERIED",renderedModels="UNKNOWN_NOT_OBSERVED")

def capture_original(active, epoch):
    need(isinstance(active,dict) and epoch and active.get("epoch")==epoch
         and active.get("version")==CONTROLLER_VERSION
         and active.get("rehearsal")=="arm_check_cycle"
         and active.get("motionProfile")=="arm-cycle-fixed-physical-frames"
         and active.get("privateBankSHA256")==PROVENANCE["privateBankSHA256"],
         "Original active arm cohort or epoch differs")
    pairs=active.get("pairSessions")
    need(isinstance(pairs,list) and len(pairs)==2,"Capture both original active child stations")
    stations=[]
    for pair in pairs:
        need(isinstance(pair,dict) and pair.get("version")==CONTROLLER_VERSION,
             "Original ordinary child controller differs")
        child=pair.get("active")
        need(isinstance(child,dict) and child.get("rehearsal")=="arm_check_cycle",
             "Original station is no longer active")
        arm=child.get("armCycle")
        need(isinstance(arm,dict) and child.get("epoch")==arm.get("epoch"),
             "Original child epoch differs from arm evidence")
        stations.append(copy.deepcopy({key:arm.get(key) for key in ("station","epoch","physicalActors")}))
    participants=active.get("participants")
    need(isinstance(participants,list) and len(participants)==4 and all(isinstance(row,dict) for row in participants),"Original four-participant snapshot required")
    original=dict(schema="arm-original-cohort-v1",epoch=epoch,controllerVersion=CONTROLLER_VERSION,
                  stations=stations,participants=[{key:row.get(key) for key in ("id","identity")} for row in participants],
                  renderedModels="UNKNOWN_NOT_OBSERVED")
    original_stations(original,epoch)
    return original

def original_stations(original, epoch):
    need(isinstance(original,dict) and original.get("schema")=="arm-original-cohort-v1"
         and original.get("epoch")==epoch and original.get("controllerVersion")==CONTROLLER_VERSION,
         "Missing the original captured arm cohort")
    rows=original.get("stations")
    need(isinstance(rows,list) and len(rows)==2,"Two original stations required")
    result=indexed(rows,"original stations",lambda row:row.get("station"))
    need(set(result)=={1,2},"Original Command 1 station IDs differ")
    ids=set();staff_ids=set();names=set();epochs=set()
    for station,row in result.items():
        need(isinstance(station,int) and not isinstance(station,bool)
             and isinstance(row.get("epoch"),str) and row["epoch"]
             and row["epoch"] not in epochs,"Original station/child epoch reused")
        epochs.add(row["epoch"])
        actors=row.get("physicalActors")
        need(isinstance(actors,dict) and set(actors)=={"a","b"},"Original physical actor pair missing")
        for side,actor in actors.items():
            need(isinstance(actor,dict) and actor.get("side")==side
                 and actor.get("station")==station and actor.get("epoch")==row["epoch"],
                 "Original actor station/side/epoch differs")
            identifier=actor.get("id");staff=actor.get("staff");name=actor.get("identity")
            need(isinstance(identifier,int) and not isinstance(identifier,bool) and 0<=identifier<=0xffffffff
                 and identifier not in ids,"Original actor ID reused or malformed")
            need(isinstance(staff,(int,str)) and not isinstance(staff,bool) and staff!=""
                 and staff not in staff_ids,"Original staff identity reused or missing")
            need(isinstance(name,str) and name and name not in names,"Original game-object name reused or missing")
            need(actor.get("model")=="UNKNOWN_NOT_OBSERVED","Unqualified rendered-model claim in original capture")
            route,xyz,heading=MARKS[station,side]
            need(actor.get("route")==route and actor.get("routePoint")==0 and actor.get("standingNode")==1,
                 "Original actor route differs")
            near(actor.get("registeredMark"),xyz,"original registered mark",1e-6,1e-6)
            need(abs(number(actor.get("requestedHeading"),"original requested heading")-heading)<1e-9,
                 "Original requested heading differs")
            ids.add(identifier);staff_ids.add(staff);names.add(name)
    participants=original.get("participants")
    need(isinstance(participants,list) and len(participants)==4
         and all(isinstance(row,dict) for row in participants)
         and len({row.get("id") for row in participants})==4
         and {(row.get("id"),row.get("identity")) for row in participants}
             =={(actor["id"],actor["identity"]) for row in result.values() for actor in row["physicalActors"].values()},
         "Original aggregate participants differ from their child bindings")
    return result

def review(last, epoch, controller, original):
    need(controller==CONTROLLER_VERSION and isinstance(last,dict) and epoch
         and last.get("version")==controller and last.get("epoch")==epoch
         and last.get("rehearsal")=="arm_check_cycle"
         and last.get("motionProfile")=="arm-cycle-fixed-physical-frames"
         and last.get("privateBankSHA256")==PROVENANCE["privateBankSHA256"],
         "Arm aggregate controller, cohort epoch or motion bank differs")
    need(last.get("state")=="FINISHED" and last.get("cleanupComplete") is True
         and last.get("completedRounds")==4 and last.get("completedCycles")==2,
         "Both arm stations have not finished four rounds and two cycles")
    originals=original_stations(original,epoch)
    sessions=last.get("pairSessions")
    need(isinstance(sessions,list) and len(sessions)==2,"Missing one completed arm pair")
    checked=[];commands=set();full_starts=[];full_ends=[];seen=set()
    for wrapper in sessions:
        need(isinstance(wrapper,dict) and wrapper.get("version")==controller
             and not wrapper.get("active"),"An ordinary child is still active or changed controller")
        child=wrapper.get("last")
        need(isinstance(child,dict),"Missing ordinary child terminal")
        arm=child.get("armCycle")
        need(isinstance(arm,dict) and arm.get("station") in originals
             and arm["station"] not in seen,"Completed station repeated or missing")
        station=arm["station"];seen.add(station)
        need(child.get("state")==arm.get("state")=="FINISHED"
             and child.get("cleanupComplete") is True and arm.get("cleanupComplete") is True
             and child.get("reason")==arm.get("reason")=="rehearsal complete"
             and child.get("completedRounds")==arm.get("completedRounds")==4
             and child.get("completedCycles")==arm.get("completedCycles")==2
             and child.get("validationOnly") is False and child.get("fixedPartners") is True,
             "Ordinary child did not complete and clean up normally")
        result=validate_station(arm,originals[station])
        need(not commands.intersection(result["commandIds"]),"Command ID reused across independent pairs")
        commands.update(result["commandIds"])
        actors=originals[station]["physicalActors"]
        cleanup=indexed(arm.get("cleanup"),"ordinary actor cleanup",lambda row:row.get("side"))
        need(set(cleanup)=={"a","b"},"Both original actors need normal cleanup")
        for side,row in cleanup.items():
            same_actor(row,actors[side],"ordinary cleanup",station)
            need(row.get("epoch")==originals[station]["epoch"]
                 and row.get("beforeLogicalOwner")==row["epoch"]
                 and row.get("beforeNativeOwner")==row["epoch"]
                 and row.get("afterLogicalOwner")=="NONE" and row.get("afterNativeOwner")=="NONE"
                 and row.get("returnValue") is True and row.get("returnedWithoutError") is True
                 and row.get("lifeControlledAtRelease") is True
                 and row.get("reason")=="rehearsal complete","Normal actor release differs")
            last_end=next(end for end in arm["ends"] if end["round"]==4 and end["side"]==side)
            need(last_end["receivedAt"]<=number(row.get("startedAt"),"cleanup started")
                 <=number(row.get("endedAt"),"cleanup ended"),"Cleanup predates the last real callback")
        result["normalCleanupActors"]=2
        checked.append(result);full_starts.extend(arm["starts"]);full_ends.extend(arm["ends"])
    need(seen=={1,2},"Both actual stations must complete")
    for field,expected in (("actionStarts",full_starts),("sceneEnds",full_ends)):
        combined=indexed(last.get(field),"aggregate "+field,lambda row:row.get("commandId"))
        need(set(combined)=={row["commandId"] for row in expected},"Aggregate callback/motion ledger differs")
        for row in expected:
            actual=combined[row["commandId"]]
            for key in ("id","identity","staff","epoch","round","side","role","path","bodySha256","commandId","sentAt"):
                need(actual.get(key)==row.get(key),"Aggregate role evidence differs: "+key)
    return dict(status="ARM_CYCLE_TELEMETRY_COMPLETE_VISUAL_REVIEW_PENDING",epoch=epoch,
                controllerVersion=controller,participants=copy.deepcopy(original["participants"]),
                stations=checked,roundsPerPair=4,cyclesPerPair=2,realFullCallbacks=16,
                normalCleanupActors=4,exactMotionNamesAndHashesVerified=True,
                nativeContinuityAccepted=False,visualAcceptance="PENDING",
                actualYaw="UNKNOWN_NOT_QUERIED",renderedModels="UNKNOWN_NOT_OBSERVED")

