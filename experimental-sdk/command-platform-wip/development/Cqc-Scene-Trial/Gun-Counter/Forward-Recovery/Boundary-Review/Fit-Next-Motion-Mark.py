"""Fit an optional intermediate landing mark to the two shoes that are still moving at the cut."""
from pathlib import Path
import hashlib
import json
import math
import struct
import sys


def xymean(points, indices):
    return [sum(points[i][axis] for i in indices)/len(indices) for axis in (0, 2)]


def rotate(p, angle):
    c, s = math.cos(angle), math.sin(angle)
    return [p[0]*c+p[1]*s,-p[0]*s+p[1]*c]


def fit(source, dest):
    name = "gun_soldier"
    shoe_file = source/"bridge-r1"/(name+".quarter.soles.f32")
    spec = json.loads((source/"BRIDGE-INPUTS.PRIVATE.json").read_bytes())
    weight_ref = spec["inputs"]["weights"]
    weight_data = Path(weight_ref["path"]).read_bytes()
    assert hashlib.sha256(weight_data).hexdigest() == weight_ref["sha256"]
    weights = json.loads(weight_data)["feet"]
    counts = [len(weights[which]) for which in ("left","right")]
    span = sum(counts)*12
    assert counts == [142,142] and shoe_file.stat().st_size == span*2369
    def sample(stream, t):
        stream.seek(round(t*4)*span)
        record = list(struct.iter_unpack("<fff",stream.read(span)))
        return [record[:counts[0]],record[counts[0]:]]
    with shoe_file.open("rb") as stream:
        before = sample(stream,134.75)
        last = sample(stream,135)
        recovery = sample(stream,159)
    old_marks = []
    desired = []
    departing = []
    for foot in range(2):
        sole = last[foot]
        floor = min(v[1] for v in sole)
        keep = [i for i,v in enumerate(sole) if v[1] <= floor+.003]
        a = xymean(before[foot],keep)
        b = xymean(sole,keep)
        depart = [(y-x)*4 for x,y in zip(a,b)]
        # The three-frame decay in RecoveryBoundary carries two frame-equivalents of initial motion.
        desired.append([x+2*v for x,v in zip(b,depart)])
        old_marks.append(xymean(recovery[foot],keep))
        departing.append(depart)
    def delta(u,v): return [x-y for x,y in zip(u,v)]
    def middle(x): return [(a+b)*.5 for a,b in zip(*x)]
    old_direction = delta(old_marks[1],old_marks[0])
    desired_direction = delta(desired[1],desired[0])
    yaw = math.atan2(old_direction[1]*desired_direction[0]-old_direction[0]*desired_direction[1],
                     sum(a*b for a,b in zip(old_direction,desired_direction)))
    shift = delta(middle(desired),rotate(middle(old_marks),yaw))
    actual = [[x+t for x,t in zip(rotate(p,yaw),shift)] for p in old_marks]
    report = dict(role=name,scope="Proposed fixed registration of a private intermediate recovery. Current Command station placement remains the reference. No native placement or physical floor observed.",
                  source="Original frame 135 and R1 registered recovery frame 0. Fixed lowest 3 mm material band per shoe.",
                  sourcePose=135,sourceQuarterBefore=134.75,oldRegisteredRecoveryPose=159,
                  lowerBandVelocityXZMetresPerFrame=departing,oldLandingXZ=old_marks,proposedLandingXZ=actual,
                  desiredLandingXZ=desired,fitResidualMm=[1000*math.dist(x,y) for x,y in zip(actual,desired)],
                  unchangedMarkResidualMm=[1000*math.dist(x,y) for x,y in zip(old_marks,desired)],
                  yawDegrees=math.degrees(yaw),deltaWorldXZ=shift,verticalShift=0,
                  maximumShoeMarkDisplacementMm=max(1000*math.dist(x,y) for x,y in zip(old_marks,actual)),
                  soleBufferSha256=hashlib.sha256(shoe_file.read_bytes()).hexdigest(),weightSha256=weight_ref["sha256"])
    data=(json.dumps(report,indent=2)+"\n").encode()
    if not dest.exists():
        with dest.open("xb") as out:out.write(data)
    assert dest.read_bytes()==data
    print("yaw degrees",report["yawDegrees"],"old/new sole residual mm",report["unchangedMarkResidualMm"],report["fitResidualMm"],"max moved mm",report["maximumShoeMarkDisplacementMm"])


if __name__ == "__main__":
    fit(Path(sys.argv[1]),Path(sys.argv[2]))
