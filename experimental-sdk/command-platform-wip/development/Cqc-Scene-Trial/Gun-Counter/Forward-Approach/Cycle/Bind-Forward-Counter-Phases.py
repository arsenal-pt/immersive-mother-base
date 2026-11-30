"""Bind both physical soldiers' ten forward phases to their original actor frames."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct


POSE = struct.Struct("<7f")
STRIDE = POSE.size * 96
PHASES = ("original_action", "bridge", "recovery_a", "recovery_b", "opposite_role_step")
INTERVALS = (135, 24, 203, 230, 96)
ACTOR_ROLES = {"A": ("gun_player", "gun_soldier"), "B": ("gun_soldier", "gun_player")}


def verified(path, expected, size=None):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected or (size is not None and len(raw) != size):
        raise ValueError(f"Unexpected motion evidence at {path}")
    return raw


def rot(xyz, angle):
    x, y, z = xyz
    c, s = math.cos(angle), math.sin(angle)
    return (c*x+s*z, y, -s*x+c*z)


def rotate_quaternion(q, yaw):
    x, y, z, w = q
    c, s = math.cos(yaw/2), math.sin(yaw/2)
    return (c*x+s*z, c*y+s*w, c*z-s*x, c*w-s*y)


def move(xyz, angle, offset):
    return tuple(v+t for v,t in zip(rot(xyz,angle),offset))


def quaternion_distance(a,b):
    a = tuple(v/math.hypot(*a) for v in a)
    b = tuple(v/math.hypot(*b) for v in b)
    if sum(x*y for x,y in zip(a,b)) < 0:
        b = tuple(-v for v in b)
    return math.degrees(4*math.atan2(math.dist(a,b), math.hypot(*(x+y for x,y in zip(a,b)))))


def check_samples(source, filmed, sample_pairs, local_yaw, local_offset, origin, actor_yaw):
    worst_position = worst_angle = 0.0
    for source_index, timeline_index in sample_pairs:
        for joint in range(96):
            key = POSE.unpack_from(source, source_index*STRIDE+joint*POSE.size)
            observed = POSE.unpack_from(filmed, (timeline_index%1376)*STRIDE+joint*POSE.size)
            local = move(key[:3], local_yaw, local_offset)
            pos = move(local, actor_yaw, origin)
            quat = rotate_quaternion(rotate_quaternion(key[3:],local_yaw), actor_yaw)
            worst_position = max(worst_position,1000*math.dist(pos,observed[:3]))
            worst_angle = max(worst_angle,quaternion_distance(quat,observed[3:]))
    if worst_position > .001 or worst_angle > .0002:
        raise ValueError(f"Fixed-frame phase disagrees with its decoded timeline: {worst_position} mm, {worst_angle} degrees")
    return {"worstPositionMm":worst_position, "worstRotationDegrees":worst_angle}


def build(native, work, output):
    cycle = work/"recovery-film/corrected-cycle-r6"
    recovery = work/"tangent-bridge/recovery-pair"
    review = native/"imb-gun-counter-forward-recovery-20261120"
    approaches = review/"approach-corrected-r6-20261124/fk-check-r1/output"
    ledger = json.loads(verified(cycle/"TWO-ROUND-CONTINUITY.PRIVATE.json",
        "cae0ac45f2be9196c918242d6beeb94fca949b2a2fe31fec26995d3571f17288"))
    bodies = json.loads(verified(recovery/"PAIR-MANIFEST.PRIVATE.json",
        "de799cfc28ec54d8ecc8f03fe187b8752476a1510bbdd9c75948fbfaad4170f2"))["roles"]
    checked = json.loads(verified(approaches/"MARKED-APPROACH-FK.PRIVATE.json",
        "fb66d8a4aa7aebfa4a8c5d35001751137e70f43ee80b4a3712f332f3392e7e95"))["results"]
    step = {r["name"]:r for r in checked}
    marks = json.loads(verified(work/"recovery-film/GUN-STANDING-MARKS.PRIVATE.json",
        "333faa8c49b3baaa8d53e12286205aaabcc5701490ebb40c657a4b0864d3ca0c"))
    endpoints = json.loads(verified(review/"resume-20261124/NEXT-FORWARD-APPROACH-R2.PRIVATE.json",
        "25c6d06bef8ae43edcbc63bcf6ad75a93907364298355a0be55ae89ef9f78bc4"))["edges"]
    edge = {(e["physicalActor"],e["cut"]):e["ownedTarget"] for e in endpoints}

    cached = {}
    def frames(path):
        if path not in cached:
            row = ledger["inputs"][path.name]
            cached[path] = verified(path, row["sha256"], row["bytes"])
        return cached[path]

    actions = []
    for actor,roles in ACTOR_ROLES.items():
        start = edge[actor,"round2_to_round3"]
        origin = start["rootXYZ"]
        q = start["rootQuaternionXYZW"]
        actor_yaw = math.atan2(2*q[1]*q[3],1-2*q[1]**2)
        for st in marks["placements"]:
            route = st["actorOriginsByRound"][0][actor]
            in_bank = (route["actorYawDegrees"]-st["yawDegrees"]+180) % 360-180
            if abs((in_bank-math.degrees(actor_yaw)+180) % 360-180) > .0001:
                raise ValueError("Recorded actor opening and registered motion basis differ")
        other_start = edge["B" if actor=="A" else "A","round2_to_round3"]["rootXYZ"]
        alternate = edge[actor,"round1_to_round2"]["rootXYZ"]
        halfturn_shift = tuple(v-w for v,w in zip(alternate,rot(other_start,math.pi)))
        if math.dist(origin,alternate) < 1.53:
            raise ValueError("The separate moving second opening disappeared")
        film_record = ledger["outputs"][actor]
        filmed = verified(cycle/film_record["file"], film_record["sha256"], 1376*STRIDE)
        timeline = 0
        for r,role in enumerate(roles):
            approach = step[f"round{r+1}_{actor}"]
            if (approach["previousRole"],approach["nextRole"]) != (role,roles[1-r]):
                raise ValueError("Physical soldier changes identity")
            for index,(name,length) in enumerate(zip(PHASES,INTERVALS)):
                embodied = index == 4
                if embodied:
                    body = approach["body"]
                    body_path = Path(body["path"])
                    key_start, multiplier = 0,4
                    sampled = frames(approaches/f"round{r+1}_{actor}.quarter.world.f32")
                else:
                    body = bodies[role][index]
                    if (body["phase"],body["intervals"]) != (name,length):
                        raise ValueError("Unexpected packed phase length")
                    body_path = Path(body["existingPrivateBody"]) if "existingPrivateBody" in body else recovery/body["file"]
                    key_start, multiplier = sum(INTERVALS[:index]),1
                    sampled = frames(work/"recovery-film/replay-1/bridge-r1"/(role+".cycle.world.f32"))
                verified(body_path,body["sha256"],body.get("bytes"))
                opposite_layout = r==1 and not embodied
                layout_yaw = math.pi if opposite_layout else 0.0
                translation = halfturn_shift if opposite_layout else (0,0,0)
                # Both SpecialAction calls use the common station heading. The
                # source body supplies each actor's own rotation within it.
                local_yaw = layout_yaw
                offset = tuple(v-w for v,w in zip(translation,origin))
                keys = [(key_start+k*multiplier,timeline+k) for k in (0,length//2,length)]
                errors = check_samples(sampled,filmed,keys,local_yaw,offset,origin,0.0)
                actions.append({"actor":actor,"sourceRound":r+1,"role":role,"actionIndex":r*5+index+1,
                    "phase":name,"intervals":length,"startInterval":timeline,"endInterval":timeline+length,
                    "sourceBody":str(body_path),"sourceSha256":body["sha256"],"sourceToFixedActorYawDegrees":math.degrees(local_yaw),
                    "sourceToFixedActorOffsetXYZ":offset,"sourceSampleIndices":[a for a,_ in keys],"referenceCheck":errors})
                timeline += length
        if timeline != 1376:
            raise ValueError("Both full rounds are required")
    result = {"sourceRoundEndActions":[5,10],"actionIntervalsPerRound":INTERVALS,"actions":actions,
        "fixedActorReferences":[{"station":st["station"], "commonDispatchYawDegrees":st["yawDegrees"],
            "fixedOriginsXYZ":{a:[st["actorOriginsByRound"][0][a][k] for k in "xyz"] for a in "AB"},
            "nextOpeningAfterWalk":st["actorOriginsByRound"][1]} for st in marks["placements"]],
        "physicalChecks":"20 phase bindings, start/midpoint/end on each phase and all 96 bones. The last endpoint wraps to frame zero.",
        "scope":"Actor-local packing reference for common-heading dispatch. Preserve each physical actor's opening orientation in the motion. Engine application of external root motion, paired command completion, equipment and native playback require separate evidence."}
    with output.open("x",encoding="utf-8") as target:
        json.dump(result,target,indent=2,allow_nan=False)
    print(len(actions),"actor-phase bindings, maximum sampled positional and angular errors",
          max(a["referenceCheck"]["worstPositionMm"] for a in actions),
          max(a["referenceCheck"]["worstRotationDegrees"] for a in actions))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("native","work","output"):
        parser.add_argument(key,type=Path)
    args = parser.parse_args()
    build(args.native,args.work,args.output)
