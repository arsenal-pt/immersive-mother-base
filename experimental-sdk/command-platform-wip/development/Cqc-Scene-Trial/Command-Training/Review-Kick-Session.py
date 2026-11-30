"""Check four ordinary soldiers' kick callbacks and locate movements that need a game-window review."""
import math


PREFIX = "/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_"
PHASES = (("strike", 318), ("watch", 256), ("rise", 145), ("return", 247))
TRACKS = {"initiator": "kick", "receiver": "fall"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def vector(position):
    values = tuple(position[axis] for axis in "xyz")
    require(all(math.isfinite(value) for value in values), "A world coordinate is invalid")
    return values


def world(mark, heading, local):
    x, y, z = local
    c, s = math.cos(heading), math.sin(heading)
    return mark[0]+c*x+s*z, mark[1]+y, mark[2]-s*x+c*z


def near_mark(a, b):
    return math.hypot(a[0]-b[0], a[2]-b[2]) <= .020001 and abs(a[1]-b[1]) < .025001


def review(last, epoch, profile):
    require(bool(epoch) and last.get("epoch", epoch) == epoch, "The active session ID differs")
    trial = last["rehearsal"]
    require(isinstance(trial, dict) and trial["technique"] == "kick_cycle" and trial["finished"]
            and last["state"] == "FINISHED" and last["reason"] == "rehearsal complete"
            and last["cleanupComplete"] and last["completedRounds"] == 4 and last["completedCycles"] == 2,
            "The complete four-round kick and release are required")
    starts, ends, returns = trial["actionStarts"], trial["ends"], trial["returns"]
    require(len(starts) == len(ends) == 64 and len(returns) == 12,
            "Expected eight partner actions per pair per round and twelve role swaps")
    start_by = {row["commandId"]: row for row in starts}
    hold_by = {row["commandId"]: row for row in returns}
    require(len(start_by) == 64 and len(hold_by) == 12 and not start_by.keys() & hold_by.keys(),
            "Action or return commands were reused")
    vectors = {(row["role"], row["action"]): row for row in profile["cuts"]}
    require(len(vectors) == 8 and profile["intervalsPerRound"] == 966, "Kick motion profile differs")
    events = {}
    commands = set()
    staff = {}
    watched = []
    first_action_at = min(row["sentAt"] for row in starts)
    for end in ends:
        command = end["commandId"]
        require(command in start_by and command not in commands, "A callback is foreign or repeated")
        commands.add(command)
        start = start_by[command]
        fields = ("id", "staff", "identity", "epoch", "slot", "round", "role", "actionIndex", "action", "path", "sentAt", "motionRequests")
        require(all(start[key] == end[key] for key in fields) and end["epoch"] == epoch, "The completed action changed owner")
        slot, rnd, role, phase = (end[key] for key in ("slot", "round", "role", "actionIndex"))
        key = slot, rnd, role, phase
        require(slot in (1, 2) and rnd in range(1, 5) and role in TRACKS and phase in range(1, 5) and key not in events,
                "A role or phase is missing or repeated")
        name, intervals = PHASES[phase-1]
        record = vectors[TRACKS[role], name]
        require(start["action"] == name and start["path"] == PREFIX+record["filename"] and start["frames"] == intervals
                and start["startFrame"] == 0 and start["interpFrame"] == 0, "The animation path, direction or phase differs")
        sent, finished, deadline = start["sentAt"], end["receivedAt"], start["phaseDeadline"]
        require(all(math.isfinite(t) for t in (sent, finished, deadline)) and sent <= finished < deadline, "Callback outside the action")
        sid = end["id"]
        identity = end["staff"], end["identity"], slot
        mark, heading = vector(start["anchor"]), start["heading"]
        require(math.isfinite(heading), "Nonfinite station facing")
        if sid in staff:
            prior_identity, prior_mark = staff[sid]
            require(prior_identity == identity and near_mark(prior_mark, mark), "A soldier or walked mark changed")
        else:
            staff[sid] = identity, mark
        expected = world(mark, heading, record["sectionEndRelativeToWalkedMark"])
        reported = vector(end["reportedPosition"])
        require(math.dist(vector(end["sourceTerminal"]), expected) < .002, "A reported curve endpoint differs from the packed motion")
        possible = {"source_terminal": expected, "role_entry": mark,
                    "section_entry": world(mark, heading, record["sectionStartRelativeToWalkedMark"])}
        errors = {name: math.hypot(reported[0]-point[0], reported[2]-point[2]) for name, point in possible.items()
                  if abs(reported[1]-point[1]) < .025001}
        basis = end["positionBasis"]
        require(basis in errors and math.isfinite(end["horizontalError"]) and 0 <= end["horizontalError"] <= .020001
                and errors[basis] <= .020001 and abs(errors[basis]-end["horizontalError"]) < .0002
                and errors[basis]-min(errors.values()) < .0002, "The motion finished outside its registered station positions")
        error = math.hypot(reported[0]-expected[0], reported[2]-expected[2])
        if error > .02:
            watched.append(dict(actor=end["identity"], slot=slot, round=rnd, action=name, observedAs=end["positionBasis"],
                                secondsFromFirstAction=finished-first_action_at, metresFromSourceEndpoint=error))
        events[key] = start, end
    require(len(staff) == 4 and len({v[0][0] for v in staff.values()}) == 4
            and len({v[0][1] for v in staff.values()}) == 4, "Four distinct ordinary staff are required")
    participants = {(p["id"], p["identity"]) for p in last["participants"]}
    require(len(last["participants"]) == 4 and participants == {(actor, info[0][1]) for actor, info in staff.items()},
            "Released participants differ from the moving staff")
    consumed_holds = set()
    handoffs = []
    maximum_wait = 0
    for slot in (1, 2):
        for rnd in range(1, 5):
            for phase in range(1, 5):
                pair = [events[slot, rnd, role, phase] for role in TRACKS]
                s1, s2 = (item[0] for item in pair)
                require(s1["id"] != s2["id"] and abs(math.remainder(s1["heading"]-s2["heading"], 2*math.pi)) < 1e-5,
                        "Both partners must share the same authored station basis")
                a, b = vector(s1["anchor"]), vector(s2["anchor"])
                dx, _, dz = profile["receiverMinusInitiatorAtOpening"]
                expected_heading = math.atan2(b[0]-a[0], b[2]-a[2])-math.atan2(dx,dz)
                require(abs(math.remainder(s1["heading"]-expected_heading, 2*math.pi)) < 1e-5,
                        "The two walked marks imply a different facing")
                for start, finish in pair:
                    role = start["role"]
                    if phase > 1:
                        previous = events[slot, rnd, role, phase-1][1]
                        require(previous["id"] == start["id"] and previous["commandId"] == start["fromCommand"],
                                "A phase began from another soldier's motion")
                        if role == "receiver":
                            cut = vectors["fall", start["action"]]
                            handoffs.append(dict(slot=slot, round=rnd, actor=start["identity"], entering=start["action"],
                                                 previousGameClock=previous["receivedAt"], nextGameClock=start["sentAt"],
                                                 secondsFromFirstAction=start["sentAt"]-first_action_at,
                                                 conditionalResetMetres=cut["distanceIfSkeletonSnappedToMarkMetres"],
                                                 conditionalOpeningRotationDegrees=cut["angleIfSkeletonReturnedToOpeningDegrees"]))
                    elif rnd > 1:
                        other = "receiver" if role == "initiator" else "initiator"
                        prior = events[slot, rnd-1, other, 4][1]
                        hold = hold_by[start["fromCommand"]]
                        require(hold["commandId"] not in consumed_holds and prior["id"] == hold["id"] == start["id"]
                                and hold["identity"] == start["identity"] and hold["staff"] == start["staff"]
                                and hold["slot"] == slot and hold["round"] == rnd
                                and hold["holdPath"] == PREFIX+TRACKS[role]+"_hold.gani"
                                and prior["receivedAt"] <= hold["arrivedAt"] <= start["sentAt"],
                                "Role swap did not pass through the correct actor's ready pose")
                        for field in ("requested","arrived","holdAnchor","previousAnimatedEnd"):
                            require(near_mark(vector(hold[field]), vector(start["anchor"])),
                                    "Soldier changed mark between return and ready pose")
                        require(abs(math.remainder(hold["holdHeading"]-start["heading"],2*math.pi)) < 1e-5,
                                "Ready pose changed facing before the exchange")
                        consumed_holds.add(hold["commandId"])
                if phase > 1 or rnd > 1:
                    old_round, old_phase = (rnd, phase-1) if phase > 1 else (rnd-1, 4)
                    last_finish = max(events[slot, old_round, role, old_phase][1]["receivedAt"] for role in TRACKS)
                    earliest = min(start["sentAt"] for start, _ in pair)
                    require(earliest >= last_finish, "The next action began before both soldiers finished")
                    maximum_wait = max(maximum_wait, max(start["sentAt"] for start, _ in pair) - last_finish)
    require(consumed_holds == set(hold_by), "Unmatched reset holds")
    return dict(actors=4, stations=2, roundsPerPair=4, cyclesPerPair=2, distinctActionEnds=len(commands),
                matchedSwapHolds=len(consumed_holds), maximumWaitAfterBothPartnersSeconds=maximum_wait,
                receiverHandoffsForVisualReview=sorted(handoffs, key=lambda row: row["nextGameClock"]),
                endpointReportsRequiringFootage=sorted(watched, key=lambda row: row["secondsFromFirstAction"]),
                visibleContinuity="Requires native footage of the two soldiers at each callback")
