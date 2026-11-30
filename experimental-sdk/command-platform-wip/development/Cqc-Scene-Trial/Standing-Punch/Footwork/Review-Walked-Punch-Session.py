"""Review paired punch event receipts from an ordinary Command 1 training session."""
import math

SOURCE_STEM = "/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_"
ROLES = {
    "punch": {"initiator":"010040_dd_punch", "receiver":"010040_dd_recoil"},
    "punch_counter": {"initiator":"010040_dd_stagger", "receiver":"010040_dd_counter"},
    "arm_check": {"initiator":"010060_dd_check", "receiver":"010060_dd_feed"},
}


RETURN_CONTROLLER = "0.3.0-scene-return"
HOLD_CONTROLLER = "0.3.0-scene-hold"
CONTINUOUS_CONTROLLER = "0.3.0-scene-continuous"
WALKED_CONTROLLER = "0.3.0-counter-no-overrides"
CONTINUOUS_ROLES = {"initiator":"010040_dd_drill_lead", "receiver":"010040_dd_drill_partner"}
CONTINUOUS_FRAMES = 304
AUTHORED_FPS = 30
ADAPTER_UPDATE_SECONDS = .25
RETURN_ROLES = {"initiator":"010040_dd_return_stagger", "receiver":"010040_dd_return_counter"}
HOLD_ROLES = {"initiator":"010040_dd_hold_punch", "receiver":"010040_dd_hold_recoil"}
# Recoil root from p51_010040 frame 2096 (PUNCH-PAIR-CONTROLS 2f08e4ec).
RECEIVER_OFFSET = (0.4806535840034485, 0.0004494786262512207, 0.8024905920028687)
HOLD_ARRIVAL_LIMIT = 0.02
RETURN_SEAM_LIMIT = 0.002
GEOMETRY_EPSILON = 1e-6


def verify_transition(before, after, roles, transition_time, command_ids):
    """Join each participant to the next beat at the same station, including both partner times."""
    pending={(r["slot"],r["round"],r["role"]):r for r in after}
    if len(before)!=len(after) or len(pending)!=len(after):
        raise ValueError("A station is missing a motion completion.")
    dispatched={}
    for row in before:
        key=row["slot"],row["round"],row["role"]
        following=pending.pop(key,None)
        if following is None or any(row[k]!=following[k] for k in ("epoch","id","staff","identity")):
            raise ValueError("Two consecutive motions have different actors, roles, stations or epochs.")
        if row["path"]!=SOURCE_STEM+roles[row["role"]]+".gani" or row["commandId"] in command_ids:
            raise ValueError("Duplicated or incorrect motion immediately before a transition.")
        times=[row["sentAt"],row["receivedAt"],row[transition_time],following["sentAt"],following["receivedAt"]]
        if not all(math.isfinite(t) for t in times) or times!=sorted(times):
            raise ValueError("The station started its next beat before the preceding motion ended.")
        if not all(math.isfinite(row["reportedPosition"][axis]) for axis in "xyz"):
            raise ValueError("A motion change has no position evidence.")
        dispatched.setdefault(key[:2],[]).append(row[transition_time])
        command_ids.add(row["commandId"])
    if pending or any(len(times)!=2 or times[0]!=times[1] for times in dispatched.values()):
        raise ValueError("The two station partners advanced on different controller updates.")


def finite_number(value):
    return type(value) in (int, float) and math.isfinite(value)


def point(row, field):
    raw = row.get(field)
    if not isinstance(raw, dict) or not all(finite_number(raw.get(axis)) for axis in "xyz"):
        raise ValueError(f"Missing finite owned hold position: {field}.")
    return raw["x"], raw["y"], raw["z"]


def point_error(a, b):
    return math.hypot(a[0] - b[0], a[2] - b[2]), abs(a[1] - b[1])


def check_walked_marks(first, second, first_heading, second_heading):
    """Repeat the controller's admission geometry using the two positions the soldiers reached."""
    dx, dz = second[0]-first[0], second[2]-first[2]
    local_x, local_y, local_z = RECEIVER_OFFSET
    heading = math.atan2(dx, dz) - math.atan2(local_x, local_z)
    if any(abs(math.remainder(value-heading, math.tau)) > GEOMETRY_EPSILON for value in (first_heading, second_heading)):
        raise ValueError("Walked punch marks do not face the paired movement.")
    c, s = math.cos(heading), math.sin(heading)
    ox, oz = c*local_x+s*local_z, c*local_z-s*local_x
    origin = ((first[0]+second[0]-ox)/2, (first[1]+second[1])/2, (first[2]+second[2]-oz)/2)
    neutral = (origin[0]+ox, origin[1]+local_y, origin[2]+oz)
    for observed, fitted in ((first, origin), (second, neutral)):
        horizontal, vertical = point_error(observed, fitted)
        if horizontal > .005+GEOMETRY_EPSILON or vertical > .010+GEOMETRY_EPSILON:
            raise ValueError("Walked punch marks are outside the controller's assembly geometry.")


def hold_arrivals(returns, trial, rounds, next_starts=None, walked=False):
    """Check the owned hold against its next role and the same actor's prior return."""
    final = {(row["slot"], row["round"], row["id"]): row for row in trial["ends"]}
    following = trial["openingEnds"] if next_starts is None else next_starts
    opening = {(row["slot"], row["round"], row["id"]): row for row in following}
    stations = {}
    maximum_horizontal = maximum_vertical = 0.0
    for row in returns:
        slot, rnd, actor = row["slot"], row["round"], row["id"]
        pair = rounds[slot, rnd]
        identity = actor, row["staff"], row["identity"]
        role = next(role for role, member in pair.items() if member == identity)
        if row.get("holdPath") != SOURCE_STEM + HOLD_ROLES[role] + ".gani":
            raise ValueError("Preparation did not use this actor's next opening pose.")
        heading = row.get("holdHeading")
        if not finite_number(heading):
            raise ValueError("Missing finite hold heading.")

        target = point(row, "requested")
        anchor = point(row, "holdAnchor")
        previous = point(row, "previousAnimatedEnd")
        prior_role_end = final[slot, rnd - 1, actor]
        if max(point_error(previous, point(prior_role_end, "sourceTerminal"))) > GEOMETRY_EPSILON:
            raise ValueError("The hold does not join the same actor's prior authored return.")
        if max(point_error(previous, target)) > RETURN_SEAM_LIMIT:
            raise ValueError("The authored return ended away from the next physical role mark.")
        times = (prior_role_end["receivedAt"], row.get("arrivedAt"), opening[slot, rnd, actor]["sentAt"])
        if not all(finite_number(t) for t in times) or times != tuple(sorted(times)):
            raise ValueError("Owned hold receipt was outside its return-to-opening interval.")

        horizontal, vertical = point_error(point(row, "arrived"), target)
        if horizontal > HOLD_ARRIVAL_LIMIT or vertical > HOLD_ARRIVAL_LIMIT:
            raise ValueError("Owned hold arrival exceeded the two-centimetre station bound.")
        maximum_horizontal = max(maximum_horizontal, horizontal)
        maximum_vertical = max(maximum_vertical, vertical)
        stations.setdefault((slot, rnd), {})[role] = (anchor, target, heading)

    local_x, local_y, local_z = RECEIVER_OFFSET
    for pair in stations.values():
        common, first_target, first_heading = pair["initiator"]
        neutral, second_target, second_heading = pair["receiver"]
        if walked:
            check_walked_marks(first_target, second_target, first_heading, second_heading)
            if any(max(point_error(anchor, target)) > GEOMETRY_EPSILON
                   for anchor, target in ((common, first_target), (neutral, second_target))):
                raise ValueError("The hold moved away from the station the soldier reached.")
            continue
        # Derive the shared heading from the two physical marks, not a second copy of holdHeading.
        dx, dz = second_target[0] - first_target[0], second_target[2] - first_target[2]
        if abs(math.hypot(dx, dz) - math.hypot(local_x, local_z)) > GEOMETRY_EPSILON:
            raise ValueError("The two held marks do not match the original opening geometry.")
        expected_heading = math.atan2(dx, dz) - math.atan2(local_x, local_z)
        if any(abs(math.remainder(heading - expected_heading, math.tau)) > GEOMETRY_EPSILON
               for heading in (first_heading, second_heading)):
            raise ValueError("The two holds do not face the shared opening heading.")
        receiver_mark = (neutral[0], common[1] + local_y, neutral[2])
        if (abs(neutral[1] - common[1]) > GEOMETRY_EPSILON
                or max(point_error(common, first_target)) > GEOMETRY_EPSILON
                or max(point_error(receiver_mark, second_target)) > GEOMETRY_EPSILON):
            raise ValueError("The holds change the common ground anchor or the source root height.")

    return dict(verifiedPoseMatchedHolds=len(returns), maximumHoldArrivalHorizontalMetres=maximum_horizontal,
                maximumHoldArrivalVerticalMetres=maximum_vertical)


def continuous_evidence(trial, returns, walked=False):
    starts = trial.get("continuousStarts") or []
    if trial.get("openingEnds") or trial.get("replyEnds") or len(starts) != len(trial["ends"]):
        raise ValueError("Expected one continuous start for each role completion.")
    ends = {(r["slot"], r["round"], r["role"]): r for r in trial["ends"]}
    swaps = {(r["slot"], r["round"], r["id"]): r for r in returns}
    seen_starts, seen_holds, sites = set(), set(), {}
    motion_ids = {r["commandId"] for r in trial["ends"]}
    durations = []
    staff_marks = {}
    local_x, local_y, local_z = RECEIVER_OFFSET

    for start in starts:
        slot, rnd, role = start["slot"], start["round"], start["role"]
        key = slot, rnd, role
        end = ends.get(key)
        if (key in seen_starts or end is None or any(start[k] != end[k] for k in
                ("id", "staff", "identity", "epoch", "path", "commandId", "sentAt"))):
            raise ValueError("Continuous motion start and completion do not belong to the same actor and command.")
        seen_starts.add(key)
        if start["frames"] != CONTINUOUS_FRAMES or start["startFrame"] != 0 or start["interpFrame"] != 0:
            raise ValueError("Expected to play every frame of the continuous role with zero in-clip blend.")
        hold_id = start["holdCommandId"]
        if (type(hold_id) is not int or not 0 <= hold_id <= 0xffffffff or hold_id in seen_holds or hold_id in motion_ids
                or start["holdPath"] != SOURCE_STEM + HOLD_ROLES[role] + ".gani"):
            raise ValueError("Continuous motion did not begin from its distinct matched role hold.")
        seen_holds.add(hold_id)
        serial = start["motionRequests"]
        if type(serial) is not int or serial <= 0 or serial != end.get("motionRequests"):
            raise ValueError("An intervening controller motion request was recorded inside continuous playback.")
        if rnd > 1:
            previous_end = ends[slot, rnd-1, "receiver" if role=="initiator" else "initiator"]
            if serial != previous_end["motionRequests"] + 2:
                raise ValueError("Role swap issued more than one hold and one continuous start.")
        sent, received, deadline = start["sentAt"], end["receivedAt"], start["phaseDeadline"]
        if not all(finite_number(t) for t in (sent, received, deadline)):
            raise ValueError("Continuous motion timing is not finite.")
        elapsed = received - sent
        if not (CONTINUOUS_FRAMES / AUTHORED_FPS - ADAPTER_UPDATE_SECONDS <= elapsed
                and sent < received < deadline <= sent + 12 + GEOMETRY_EPSILON):
            raise ValueError("Continuous completion did not fit the authored duration and owned play deadline.")
        durations.append(elapsed)

        anchor, heading = point(start, "anchor"), start["heading"]
        if not finite_number(heading):
            raise ValueError("Missing finite continuous heading.")
        c, s = math.cos(heading), math.sin(heading)
        x, y, z = anchor
        neutral_x, neutral_z = x + c * local_x + s * local_z, z - s * local_x + c * local_z
        expected = (x, y + local_y, z) if role == "initiator" else (neutral_x, y, neutral_z)
        if max(point_error(expected, point(end, "sourceTerminal"))) > GEOMETRY_EPSILON:
            raise ValueError("Continuous terminal does not match the registered source end at this anchor and heading.")
        if rnd > 1:
            swap = swaps[slot, rnd, start["id"]]
            actor_anchor = anchor if role == "initiator" else (neutral_x, y, neutral_z)
            if (swap["commandId"] != hold_id
                    or abs(math.remainder(swap["holdHeading"] - heading, math.tau)) > GEOMETRY_EPSILON
                    or max(point_error(actor_anchor, point(swap, "holdAnchor"))) > GEOMETRY_EPSILON):
                raise ValueError("Continuous motion moved or turned away from the actor's matched hold.")
        authored_mark = anchor if role == "initiator" else (neutral_x, y, neutral_z)
        if walked:
            # Physical staff stay on their original side while exchanging roles.
            original = staff_marks.setdefault((slot, start["id"]), authored_mark)
            if max(point_error(original, authored_mark)) > GEOMETRY_EPSILON:
                raise ValueError("A returning soldier's physical station changed at the role swap.")
        sites.setdefault((slot, rnd), []).append((anchor, heading, sent, deadline, role, authored_mark))

    for a, b in sites.values():
        if walked:
            first, second = (a, b) if a[4] == "initiator" else (b, a)
            check_walked_marks(first[5], second[5], first[1], second[1])
        elif max(point_error(a[0], b[0])) > GEOMETRY_EPSILON:
            raise ValueError("The two continuous partners require one common origin.")
        if (abs(math.remainder(a[1] - b[1], math.tau)) > GEOMETRY_EPSILON
                or abs(a[2] - b[2]) > ADAPTER_UPDATE_SECONDS or a[3] != b[3]):
            raise ValueError("The two continuous partners did not start on one station basis and deadline.")
    return dict(continuousRoleStarts=len(starts), continuousRoleEnds=len(ends), framesPerRole=CONTINUOUS_FRAMES,
                minimumObservedPlaySeconds=min(durations), maximumObservedPlaySeconds=max(durations),
                verifiedUnchangedControllerRequests=len(starts))


def terminal_evidence(last, technique, epoch, controller=None):
    walked = technique == "punch_counter" and controller == WALKED_CONTROLLER
    continuous = technique=="punch_counter" and (controller==CONTINUOUS_CONTROLLER or walked)
    owned_holds = technique=="punch_counter" and (controller in (HOLD_CONTROLLER,CONTINUOUS_CONTROLLER) or walked)
    returning = technique=="punch_counter" and controller in (RETURN_CONTROLLER,HOLD_CONTROLLER)
    final_roles = CONTINUOUS_ROLES if continuous else RETURN_ROLES if returning else ROLES[technique]
    count = 1 if technique == "arm_check" else 4
    cycles = count // 2
    if not (epoch and last.get("state") == "FINISHED" and last.get("cleanupComplete") is True
            and last.get("reason") == "rehearsal complete" and last.get("completedRounds") == count
            and last.get("completedCycles") == cycles):
        raise ValueError("The owned session did not finish and release all four soldiers.")
    trial = last["rehearsal"]
    if trial["technique"] != technique or not trial["finished"] or len(trial["ends"]) != count*4:
        raise ValueError("The terminal role receipts are incomplete.")
    rounds, personnel, command_ids = {}, {}, set()
    for row in trial["ends"]:
        slot, rnd, role = row["slot"], row["round"], row["role"]
        pair = rounds.setdefault((slot,rnd),{})
        actor = (row["id"], row["staff"], row["identity"])
        if not (slot in (1,2) and rnd in range(1,count+1) and role in final_roles
                and role not in pair and row["epoch"] == epoch and row["commandId"] not in command_ids
                and row["path"] == SOURCE_STEM+final_roles[role]+".gani"
                and row["receivedAt"] >= row["sentAt"]):
            raise ValueError("Stale, duplicate or mismatched actor or role completion.")
        if row["id"] in personnel and personnel[row["id"]] != actor:
            raise ValueError("The role changed staff identity.")
        if technique in ("punch","punch_counter"):
            if row.get("positionBasis") not in {"source_terminal","role_entry","common_origin"} or not 0 <= row["horizontalError"] <= .200001:
                raise ValueError("Missing bounded end-position observation.")
            if not all(math.isfinite(row[field][ax]) for field in ("sourceTerminal","reportedPosition") for ax in "xyz"):
                raise ValueError("Invalid position observation.")
        personnel[row["id"]] = actor
        pair[role] = actor
        command_ids.add(row["commandId"])
    if technique=="punch_counter" and not continuous:
        next_beat=trial["ends"]
        if returning:
            replies=trial.get("replyEnds") or []
            verify_transition(replies,next_beat,ROLES["punch_counter"],"returnSentAt",command_ids)
            next_beat=replies
        verify_transition(trial.get("openingEnds") or [],next_beat,ROLES["punch"],"replySentAt",command_ids)
    for n in range(3):
        if len({a[n] for a in personnel.values()}) != 4:
            raise ValueError("Four independent staff identities are required.")
    for rnd in range(1,count+1):
        unique = set()
        for slot in (1,2):
            pair = rounds[slot,rnd]
            unique.update((pair["initiator"],pair["receiver"]))
            if rnd > 1 and (pair["initiator"] != rounds[slot,rnd-1]["receiver"]
                            or pair["receiver"] != rounds[slot,rnd-1]["initiator"]):
                raise ValueError("Partners, station or role rotation changed.")
        if len(unique) != 4:
            raise ValueError("The stations shared a participant.")
    returns = trial.get("returns") or []
    expected = {(rnd,slot,actor) for (slot,rnd),pair in rounds.items()
                if rnd>1 for actor in pair.values()}
    for row in returns:
        key = row["round"],row["slot"],(row["id"],row["staff"],row["identity"])
        if key not in expected or row["commandId"] in command_ids or not isinstance(row.get("arrivedAt"),(int,float)):
            raise ValueError("Missing or duplicate role-swap preparation.")
        actual, wanted = row["arrived"], row["requested"]
        if not (math.hypot(actual["x"]-wanted["x"],actual["z"]-wanted["z"])<.5 and abs(actual["y"]-wanted["y"])<.25):
            raise ValueError("Staff did not regain the next mark.")
        expected.remove(key)
        command_ids.add(row["commandId"])
    if expected:
        raise ValueError("A role swap has no independent arrival receipt.")
    evidence = dict(people=4,stations=2,rounds=count,cycles=cycles,distinctRoleEnds=len(trial["ends"]),
                verifiedSwapArrivals=len(returns),openingRoleEnds=len(trial.get("openingEnds") or []),visualReview="pending")
    if returning:
        evidence.update(replyRoleEnds=len(trial["replyEnds"]),standingReturnEnds=len(trial["ends"]))
    if owned_holds:
        evidence.update(hold_arrivals(returns, trial, rounds, (trial.get("continuousStarts") or []) if continuous else None, walked))
    if continuous:
        evidence.update(continuous_evidence(trial, returns, walked))
    return evidence
