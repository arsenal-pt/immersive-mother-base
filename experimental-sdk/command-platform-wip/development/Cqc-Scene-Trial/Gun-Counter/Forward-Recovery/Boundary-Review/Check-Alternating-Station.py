"""Verify both physical actors return to the fixed station after the two proposed role changes."""
from pathlib import Path
import hashlib
import json
import math
import sys


def yaw(q):
    x, y, z, w = q
    return math.atan2(2 * (w*y + x*z), 1 - 2 * (y*y + z*z))


def wrap(angle):
    return math.atan2(math.sin(angle), math.cos(angle))


def rotation(theta, v):
    x, y, z = v
    c, s = math.cos(theta), math.sin(theta)
    return (c*x+s*z, y, -s*x+c*z)


def xyz(d):
    return tuple(d[k] for k in "XYZ")


def root_yaw(frame):
    return yaw([frame["rootQ"][k] for k in "XYZW"])


def station_from_recovery(edge, last):
    theta = wrap(yaw(edge["ownedStart"]["rootQuaternionXYZW"]) - root_yaw(last))
    offset = tuple(a-b for a,b in zip(edge["ownedStart"]["rootXYZ"], rotation(theta, xyz(last["rootP"]))))
    def placed(local):
        return tuple(a+b for a,b in zip(offset, rotation(theta,local)))
    return theta, placed


def audit(source):
    proposal = source / "NEXT-FORWARD-APPROACH-R2.PRIVATE.json"
    proposal_bytes = proposal.read_bytes()
    assert hashlib.sha256(proposal_bytes).hexdigest() == "25c6d06bef8ae43edcbc63bcf6ad75a93907364298355a0be55ae89ef9f78bc4"
    edges = json.loads(proposal_bytes)["edges"]
    clips = {}
    input_digests = {}
    for role in ("gun_player", "gun_soldier"):
        data = (source / "bridge-r1" / (role + ".LANDMARKS.PRIVATE.json")).read_bytes()
        frames = json.loads(data)
        assert [frames[i]["frame"] for i in (0,4,-1)] == [0,1,592]
        clips[role] = (frames[0], frames[4], frames[-1])
        input_digests[role] = hashlib.sha256(data).hexdigest()

    results = []
    for actor in ("A","B"):
        rounds = {e["cut"]:e for e in edges if e["physicalActor"] == actor}
        assert len(rounds) == 2 and "round1_to_round2" in rounds
        a = rounds.pop("round1_to_round2")
        b = next(iter(rounds.values()))
        assert a["nextRole"] == b["previousRole"] and b["nextRole"] == a["previousRole"]
        for current, following in ((a,b),(b,a)):
            first, _, last = clips[following["previousRole"]]
            angle, placed = station_from_recovery(following, last)
            target = current["ownedTarget"]
            pos_error = math.dist(placed(xyz(first["rootP"])), target["rootXYZ"])
            angle_error = abs(wrap(root_yaw(first)+angle-yaw(target["rootQuaternionXYZW"])))
            bones = {b["dense"]:xyz(b["p"]) for b in first["bones"]}
            markers = [(8, target["handDense8_12"][0]),(12,target["handDense8_12"][1]),
                       (15,target["ankleDense15_19"][0]),(19,target["ankleDense15_19"][1])]
            residuals = {str(k):math.dist(placed(bones[k]), v[:3])*1000 for k,v in markers}
            results.append(dict(physicalActor=actor,cut=current["cut"],nextRole=current["nextRole"],
                                placementResidualMm=1000*pos_error,headingResidualDegrees=math.degrees(angle_error),
                                wristAnkleResidualsMm=residuals))
    return dict(scope="Decoded opening placed by the following round's recovery end, independently compared to the proposed incoming opening. Offline layout only.", inputs=input_digests, proposalSha256=hashlib.sha256(proposal_bytes).hexdigest(), edges=results)


if __name__ == "__main__":
    result = audit(Path(sys.argv[1]))
    raw = (json.dumps(result, indent=2)+"\n").encode()
    receipt = Path(sys.argv[2])
    if not receipt.exists():
        with receipt.open("xb") as out: out.write(raw)
    assert receipt.read_bytes() == raw
    for e in result["edges"]:
        print(e["physicalActor"],e["cut"],"root mm",round(e["placementResidualMm"],6),
              "heading deg",round(e["headingResidualDegrees"],6),
              "max wrists/ankles mm",round(max(e["wristAnkleResidualsMm"].values()),6))
