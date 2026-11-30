"""Review the per-soldier callback history of a completed two-pair counter session."""
from collections import Counter
from pathlib import Path
import argparse
import json
import math

PHASES = (
    ("counter", "fall", 185), ("watch_a", "recover_a", 203),
    ("watch_b", "recover_b", 230), ("step_lead", "step_partner", 96),
)
PREFIX = "/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddwalk_"


def require(test, message):
    if not test:
        raise ValueError(message)


def section_list(run, name, fallback):
    rows = run.get(name)
    if rows is None and isinstance(run.get("rehearsal"), dict):
        rows = run["rehearsal"].get(fallback)
    require(isinstance(rows, list), "Missing event list " + name)
    return rows


def review(snapshot):
    tree = snapshot.get("cqcTraining", snapshot)
    run = tree.get("last", tree)
    require(run.get("counterDiagnostic") and run.get("motionProfile") == "counter-phase-local-no-overrides",
            "Expected the Command two-pair counter record")
    require(run.get("state") == "FINISHED" and run.get("cleanupComplete") is True, "Incomplete session or cleanup")
    require(run["completedRounds"] == 4 and run["completedCycles"] == 2, "Incomplete group rounds")
    require(run.get("transformOverridesOmitted") is True, "Session did not omit placement overrides")
    sessions = run["pairSessions"]
    require(isinstance(sessions, list) and len(sessions) == 2, "Expected two pair sessions")
    result = []
    identities = set()
    all_commands = set()
    all_keys = set()
    for slot, session in enumerate(sessions, start=1):
        child = session["last"]
        require(child.get("state") == "FINISHED" and child.get("cleanupComplete") is True, "Unfinished pair")
        require(child.get("completedRounds") == 4 and child.get("completedCycles") == 2, "Incomplete pair rounds")
        starts = section_list(child, "actionStarts", "actionStarts")
        ends = section_list(child, "sceneEnds", "ends")
        require(len(starts) == len(ends) == 32, "Expected two soldiers in four phases over four rounds")
        start_by_id = {e["commandId"]: e for e in starts}
        require(len(start_by_id) == 32, "Duplicate start")
        actor_roles = {}
        actor_ids = {}
        maximum_partner_start_skew = 0.0
        maximum_callback_wait = 0.0
        callbacks = {}
        positions = Counter()
        watch_footage = []
        for event in ends:
            command = event["commandId"]
            require(command in start_by_id and command not in all_commands, "Foreign or repeated callback")
            start = start_by_id[command]
            fields = ("epoch", "id", "identity", "role", "round", "actionIndex", "path")
            require(all(event[k] == start[k] for k in fields), "End belongs to a different start")
            person, role, phase, round_ = event["identity"], event["role"], event["actionIndex"], event["round"]
            require(role in ("initiator", "receiver") and phase in (1, 2, 3, 4) and round_ in (1, 2, 3, 4),
                    "Invalid role, phase or round")
            lead, partner, intervals = PHASES[phase - 1]
            path = PREFIX + (lead if role == "initiator" else partner) + ".gani"
            require(event["path"] == path and start["frames"] == intervals, "Incorrect action or duration")
            require(event.get("transformOverridesOmitted") is True, "Native motion used a placement override")
            sent, ended, deadline = event["sentAt"], event["receivedAt"], start["phaseDeadline"]
            require(all(math.isfinite(t) for t in (sent, ended, deadline)) and sent <= ended < deadline,
                    "Animation callback outside its active phase")
            basis = event.get("positionBasis")
            require(basis in ("role_entry", "source_terminal", "section_entry"), "Unrecognized position basis")
            error = event["horizontalError"]
            require(math.isfinite(error) and 0 <= error <= .02000001, "Actor ended away from the accepted mark")
            reported, expected = event["reportedPosition"], event["sourceTerminal"]
            offset = math.hypot(reported["x"] - expected["x"], reported["z"] - expected["z"])
            require(math.isfinite(offset), "Invalid reported root position")
            if offset > .02:
                watch_footage.append({"actor": person, "round": round_, "phase": phase,
                                      "reportedBasis": basis, "metresFromAnimatedEnd": offset,
                                      "callbackTime": ended})
            key = (person, round_, phase)
            require(key not in callbacks, "Repeated phase for an actor")
            callbacks[key] = (command, start["fromCommand"], sent, ended)
            actor_id = (event["epoch"], event["id"], event["staff"])
            require(actor_ids.setdefault(person, actor_id) == actor_id, "Actor or employment identity changed")
            roles = actor_roles.setdefault(person, {})
            require(roles.setdefault(round_, role) == role, "Actor changed role within a round")
            positions[event["positionBasis"]] += 1
            all_commands.add(command)
            all_keys.add((event["epoch"], event["id"], command))
        require(len(actor_roles) == 2 and not identities.intersection(actor_roles), "Actor belongs to both pairs")
        identities.update(actor_roles)
        for round_ in (1, 2, 3, 4):
            require({entry[round_] for entry in actor_roles.values()} == {"initiator", "receiver"},
                    "Two distinct roles required")
            people = list(actor_roles)
            for phase in (1, 2, 3, 4):
                issued = [callbacks[(person, round_, phase)][2] for person in people]
                maximum_partner_start_skew = max(maximum_partner_start_skew, max(issued) - min(issued))
                if phase > 1:
                    last_end = max(callbacks[(person, round_, phase - 1)][3] for person in people)
                    require(min(issued) >= last_end, "One partner advanced before the other finished")
                    maximum_callback_wait = max(maximum_callback_wait, max(issued) - last_end)
            for person, roles in actor_roles.items():
                if round_ > 1:
                    require(roles[round_] != roles[round_ - 1], "Actor failed to exchange roles")
                for phase in (2, 3, 4):
                    current = callbacks[(person, round_, phase)]
                    prev = callbacks[(person, round_, phase - 1)]
                    require(current[1] == prev[0] and current[2] >= prev[3],
                            "Next action began before its own preceding callback")
        result.append({"pair": slot, "rolesByActor": actor_roles, "completeRounds": 4,
                       "completeCycles": 2, "pairedActionEnds": len(callbacks),
                       "positionReports": dict(sorted(positions.items())),
                       "maximumPartnerStartSkewSeconds": maximum_partner_start_skew,
                       "maximumWaitAfterBothEndsSeconds": maximum_callback_wait,
                       "endsRequiringFootage": watch_footage})
    group_ends = section_list(run, "sceneEnds", "ends")
    actual = {(e["epoch"], e["id"], e["commandId"]) for e in group_ends}
    require(len(group_ends) == len(all_commands) == 64 and actual == all_keys, "Group and pair end lists differ")
    return {"pairs": result, "distinctActors": len(identities), "matchedActionEnds": len(all_commands),
            "visibleContinuity": "Requires synchronized in-game footage of both soldiers",
            "nativeYaw": "Not reported for ordinary DD soldiers"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    result = review(json.loads(args.snapshot.read_bytes()))
    with args.out.open("x", encoding="utf8") as f:
        json.dump(result, f, indent=2)
