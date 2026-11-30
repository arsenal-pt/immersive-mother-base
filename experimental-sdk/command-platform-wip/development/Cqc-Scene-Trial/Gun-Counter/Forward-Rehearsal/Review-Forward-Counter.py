"""Review the two actual counter sessions and their walked starts. Visible foot contact is reviewed on film."""
import hashlib
import math
from pathlib import Path
import sys

PROFILE_SHA="212189dfb3ad3cf99d406b513e0a3a2d517285db0a540fb9d3225707e7f671c8"


def need(ok,text):
    if not ok:
        raise ValueError(text)


def plain(x):
    if not hasattr(x,"items"):
        return x
    v=dict(x.items())
    if v and set(v)==set(range(1,len(v)+1)):
        return [plain(v[i]) for i in range(1,len(v)+1)]
    return {k:plain(item) for k,item in v.items()}


def xyz(p):
    v=tuple(float(p[k]) for k in ("x","y","z"))
    need(all(math.isfinite(a) for a in v),"Invalid observed position")
    return v


def near(p,q,horiz,vertical):
    x,y,z=xyz(p);xx,yy,zz=xyz(q)
    return math.hypot(x-xx,z-zz)<=horiz and abs(y-yy)<=vertical


def placed(anchor,heading,delta):
    x,y,z=xyz(anchor);dx,dy,dz=xyz(delta)
    c,s=math.cos(heading),math.sin(heading)
    return {"x":x+c*dx+s*dz,"y":y+dy,"z":z-s*dx+c*dz}


def bind(profile_path,project):
    data=Path(profile_path).read_bytes()
    need(hashlib.sha256(data).hexdigest()==PROFILE_SHA,"Forward-counter profile changed")
    sys.path.insert(0,str(Path(project).parent/"python-libs"))
    from lupa.lua51 import LuaRuntime
    profile=plain(LuaRuntime(unpack_returned_tuples=True).execute(data))

    def capture_original(active,epoch):
        need(active["epoch"]==epoch and active["rehearsal"]=="gun_counter","Different observed class")
        people=active["participants"]
        unique={p["id"]:p["identity"] for p in people}
        need(len(people)==len(unique)==len(set(unique.values()))==4,"Four distinct original participants required")
        return unique

    def review(last,epoch,original=None):
        need(last["epoch"]==epoch and last["rehearsal"]=="gun_counter" and last["state"]=="FINISHED" and
             last["cleanupComplete"] is True and (last["completedRounds"],last["completedCycles"])==(4,2),"Incomplete counter class")
        need(last["privateBankSHA256"]==profile["bankSHA256"] and len(last["pairSessions"])==2,"Wrong motion bank or station count")
        people,staff,commands,station_ids={},{},set(),set()
        maximum_delay=0;maximum_anchor_error=0;basis_counts={}
        for result in last["pairSessions"]:
            leaf=result["last"];ev=leaf["forwardGun"]
            number=ev["station"];need(number in (1,2) and number not in station_ids,"Duplicate or unknown station")
            station_ids.add(number);station=profile["stations"][number-1]
            need(ev["epoch"]==leaf["epoch"] and ev["profile"]==profile["version"] and leaf["state"]=="FINISHED" and
                 leaf["cleanupComplete"] is True and (leaf["completedRounds"],leaf["completedCycles"])==(4,2) and
                 abs(ev["fixedHeading"]-station["heading"])<.00001,"Station or motion-basis mismatch")
            need(len(ev["starts"])==len(ev["ends"])==40,"Incomplete station motion inventory")
            ends={end["commandId"]:end for end in ev["ends"]}
            need(len(ends)==40,"Reused end identifier")
            times={"A":[],"B":[]}
            for side in ("A","B"):
                who=ev["routes"][side];spot=station[side];walk=who["observedInwardWalk"]
                actor=who["id"];identity=who["identity"]
                need(actor not in people and identity not in people.values() and who["staff"] not in staff,"Actor bound twice")
                people[actor]=identity;staff[who["staff"]]=actor
                need((who["route"],who["routePoint"],who["standingNode"])==(spot["route"],spot["routePoint"],spot["terminalPoint"])
                     and abs(who["intendedHeading"]-spot["walkHeading"])<.00001 and near(who["registeredMark"],spot["mark"],.00003,.00003)
                     and near(who["observedArrival"],spot["mark"],.0201,.0251),"Incorrect route or walked arrival")
                prior_sample,via=xyz(walk["from"]),xyz(walk["via"])
                hx,hz=math.sin(spot["walkHeading"]),math.cos(spot["walkHeading"])
                progress=(via[0]-prior_sample[0])*hx+(via[2]-prior_sample[2])*hz
                need(progress>=.0599 and abs(progress-walk["progress"])<.0001 and
                     walk["fromAt"]<walk["viaAt"]<=who["observedAt"],"Missing inward walk samples")
                seq=[row for row in ev["starts"] if row["side"]==side]
                need(len(seq)==20,"Each soldier must perform 20 actions")
                previous=None
                for ordinal,row in enumerate(seq):
                    idx=ordinal%10
                    action=profile["actions"][idx];clip=action[side]
                    command=row["commandId"];end=ends.get(command)
                    need(command not in commands and end is not None,"Reused command or missing owned end")
                    commands.add(command)
                    need(row["startFrame"]==0 and row["interpFrame"]==(6 if ordinal==0 else 0) and
                         row["actionIndex"]==idx+1 and row["round"]==1+ordinal//10 and row["frames"]==action["frames"] and
                         row["sourceRole"]==clip["sourceRole"] and row["sourceRound"]==action["sourceRound"] and
                         row["path"]==clip["path"] and row["bodySHA256"]==clip["bodySHA256"],"Wrong action, role, frame or body")
                    need(row["id"]==actor and row["identity"]==identity and row["staff"]==who["staff"] and row["epoch"]==leaf["epoch"] and
                         row["role"]==("initiator" if side=="A" else "receiver") and abs(row["heading"]-station["heading"])<.00001 and
                         near(row["anchor"],who["observedArrival"],.0001,.0001),"Actor, physical reference or heading changed")
                    maximum_anchor_error=max(maximum_anchor_error,math.dist(xyz(row["anchor"]),xyz(who["observedArrival"])))
                    need(all(row[k]==end[k] for k in ("commandId","id","identity","staff","epoch","path","role","side","round",
                                                       "sourceRole","actionIndex","motionRequests")) and
                         abs(end["sentAt"]-row["sentAt"])<.001 and abs(end["receivedAt"]-row["receivedAt"])<.001 and
                         0<=end["receivedAt"]-row["sentAt"]<12.001,"Mismatched or late motion end")
                    finish=placed(row["anchor"],station["heading"],clip["finish"])
                    entry=placed(row["anchor"],station["heading"],clip["entry"])
                    bases={"animated_finish":finish,"animated_entry":entry,"navigation_anchor":row["anchor"]}
                    basis=end["positionBasis"]
                    need(basis in bases and near(end["reportedPosition"],bases[basis],.0201,.0251) and
                         near(end["sourceTerminal"],finish,.0001,.0001),"Position inconsistent with accepted motion")
                    basis_counts[basis]=basis_counts.get(basis,0)+1
                    if previous:
                        need(row["priorCommand"]==previous["commandId"] and abs(row["priorEndReceivedAt"]-previous["receivedAt"])<.001 and
                             row["motionRequests"]==previous["motionRequests"]+1,"Broken role-swap or repetition evidence")
                    else:
                        need(row.get("priorCommand") is None and row["sentAt"]+.001>=who["observedAt"],"Counter preceded walked start")
                    times[side].append((row["sentAt"],end["receivedAt"]))
                    previous=end
            for k in range(1,20):
                ended=max(times[s][k-1][1] for s in ("A","B"))
                for side in ("A","B"):
                    delay=times[side][k][0]-ended
                    need(delay>=-.001,"New phase started before both actual ends")
                    maximum_delay=max(maximum_delay,delay)
        need(len(people)==len(staff)==4 and len(commands)==80,"Incomplete four-person role history")
        if original is not None:
            need({str(k):v for k,v in people.items()}=={str(k):v for k,v in original.items()},"Original participants changed")
        return {"stationCount":2,"soldiers":4,"actions":80,"ownedEnds":80,"roundsPerPair":4,"cyclesPerPair":2,
                "maxHandoffSeconds":maximum_delay,"maxFixedOriginDeltaMetres":maximum_anchor_error,"positionReports":basis_counts,
                "visualReviewRequired":True,"weaponHandlingVerified":False}
    review.capture_original=capture_original
    return review
