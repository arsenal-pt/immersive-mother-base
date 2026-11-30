"""Measure actual boot backtracking and join errors from the reopened private DD clips."""
from pathlib import Path
import hashlib
import json
import math
import sys


def read(p):
    return json.loads(p.read_bytes())


def checked_output(fixture):
    receipt=read(fixture/"fixture.json")
    path=fixture/"result/RECOVERY-BOUNDARY-READBACK.PRIVATE.json"
    assert hashlib.sha256(path.read_bytes()).hexdigest()==receipt["readbackSha256"]
    return read(path)["records"]


def foot_path(samples, initial_velocity):
    points=[(s["lowerBandDeltaXmm"],s["lowerBandDeltaZmm"]) for s in samples]
    assert len(points)==97 and points[0]==(0,0)
    speed=math.hypot(*initial_velocity)
    axis=[v/speed for v in initial_velocity]
    projected=[x*axis[0]+z*axis[1] for x,z in points]
    reverse=max(max(projected[:i+1])-v for i,v in enumerate(projected))
    lateral=max(abs(x*axis[1]-z*axis[0]) for x,z in points)
    remaining=[math.dist(p,points[-1]) for p in points]
    away=max(v-min(remaining[:i+1]) for i,v in enumerate(remaining))
    return dict(netTravelMm=math.dist(points[0],points[-1]),pathLengthMm=sum(map(math.dist,points,points[1:])),
                furthestBackwardsAlongStockHeadingMm=reverse,largestAdditionalDistanceFromLandingMm=away,
                maximumLateralFromStockHeadingMm=lateral)


def review(folder):
    fixed=checked_output(folder/"fixture-1")
    marked=checked_output(folder/"marked-1")[0]
    fit=read(folder/"INTERMEDIATE-MARK-FIT.json")
    old_support=next(r for r in read(folder/"support-1/SHOE-CONTACT-READBACK.PRIVATE.json")["records"] if r["role"]=="gun_soldier")
    feet=[]
    for n,(old,updated) in enumerate(zip(old_support["candidate"],marked["candidate"]["support"])):
        assert old["side"]==updated["side"]==n
        samples=old["samples"]
        old_minimum_return=max(s["initialLowerBandTravelMm"] for s in samples)-samples[-1]["initialLowerBandTravelMm"]
        feet.append(dict(side=n,fixedMarkMinimumReturnMm=old_minimum_return,
                         newMark=foot_path(updated["samples"],fit["lowerBandVelocityXZMetresPerFrame"][n])))
    errors=[marked[k]["fullPoseRegistrationError"] for k in ("movedRecoveryA","movedRecoveryB")]
    intervals=[marked[k]["intervals"] for k in ("movedRecoveryA","movedRecoveryB")]
    assert sum(intervals)==433 and marked["bridgeIntervals"]==24 and marked["sourceIntervals"]==135
    for row in (marked["body"],marked["movedRecoveryA"]["registeredBody"],marked["movedRecoveryB"]["registeredBody"]):
        p=Path(row["path"])
        assert hashlib.sha256(p.read_bytes()).hexdigest()==row["sha256"] and p.stat().st_size==row["bytes"]
    def speeds(r):
        return {which: r["candidate"]["speeds"][0][which]["maxTranslation"]["changeMmPerFrame"] for which in ("atSource","atRecovery")}
    joined=marked["candidate"]["seam"]
    middle=marked["internalJoin"]
    result=dict(sourceIntervals=135,bridgeIntervals=24,riseIntervals=intervals,feet=feet,
                intermediateMarkDegrees=fit["yawDegrees"],maximumShoeMarkDisplacementMm=fit["maximumShoeMarkDisplacementMm"],
                all96Seams=[joined,middle],wholeRecoveryMaxRigidErrorMetres=max(e["MaxMetres"] for e in errors),
                wholeRecoveryMaxRigidErrorDegrees=max(e["MaxDegrees"] for e in errors),fallenCornerSpeedChangeMmPerFrame=speeds(marked),
                standingCornerSpeedChangeMmPerFrame=speeds(next(r for r in fixed if r["role"]=="gun_player")),
                nativeDeckContact="unverified",oppositeRoleEntry="requires recheck against moved endpoint",
                rangeOrPropChange=False,installedInGame=False)
    raw=(json.dumps(result,indent=2)+"\n").encode()
    path=folder/"GUN-RECOVERY-LANDING-REVIEW.json"
    if not path.exists():
        with path.open("xb") as out:out.write(raw)
    assert path.read_bytes()==raw
    print(json.dumps(result))


if __name__=="__main__":
    review(Path(sys.argv[1]))
