"""Collect source, solver and independent shoe evidence for the private test bank."""
from pathlib import Path
import hashlib
import json
import sys


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())


def main(out):
    source=out/"FORWARD-CONTACT-READBACK.PRIVATE.json"
    independent=out/"mesh-review/INDEPENDENT-SOLE-READBACK.PRIVATE.json"
    material=read(independent);r=read(source)
    previous=read(out.parent/"GROUND-FIT-READBACK.PRIVATE.json")
    alternatives=read(out.parent/"takeoff-curve/TAKEOFF-CURVES.PRIVATE.json")
    names=("counter","fall","recover_a","recover_b","step_counter","step_risen")
    if set(r["outputs"])!=set(names) or set(material["roles"])!=set(names):raise ValueError("Missing phase")
    source_count=0;count=0;trials=0
    for name in names:
        rec=r["outputs"][name];times=rec["sourceTimes"]
        if len(times)!=rec["authoredIntervals"]+1 or not all(a<b for a,b in zip(times,times[1:])):
            raise ValueError(("Invalid forward source time",name))
        if not set(range(rec["sourceIntervals"]+1)).issubset(times):raise ValueError(("A source sample was dropped",name))
        if sha(out/("dd-contact-"+name+".gani.body"))!=rec["bodySha"]:raise ValueError(("Changed body",name))
        # The independent FMDL pass must agree with the solver and integer source control totals.
        check=material["roles"][name]
        if any(a < b*1000-.02 for a,b in zip(check["integerFloorMm"],rec["floorAfter"])):raise ValueError(("Shoe geometry",name))
        source_count+=rec["sourceIntervals"];count+=rec["authoredIntervals"];trials+=rec["sixteenths"]
    motions=r["outputs"]
    trained=[phase for name in ("step_counter","step_risen") for phase in motions[name]["supportSides"]]
    if len(trained)!=12:raise ValueError("Twelve actual supporting steps")
    before=1000*min(min(row["floorBefore"]) for row in motions.values())
    after=1000*min(min(row["floorAfter"]) for row in motions.values())
    old_hover=1000*previous["outputs"]["fall"]["maxHover"]
    new_hover=1000*motions["fall"]["maxHover"]
    bearing=1000*max(x["drift"] for x in trained);vertical=1000*max(x["vertical"] for x in trained)
    lateral=1000*max(max(x["maxLateral"]) for x in motions.values())
    maxJoin=1000*max(p["MaxMetres"] for p in r["joins"].values())
    alternativeLateral=min(1000*v["nearXZ"] for k,v in alternatives["outcomes"].items() if k!="linear")
    if not(after>before and new_hover<old_hover and bearing<2 and lateral<1 and maxJoin<2):raise ValueError("Private study contact checks")
    metrics=dict(deepestSourceMm=before,deepestCandidateMm=after,originalLinearFitFallHoverMm=old_hover,
                 forwardFitFallHoverMm=new_hover,maximumStanceSoleDriftMm=bearing,maximumStanceSoleHeightChangeMm=vertical,
                 maxChangedLowSoleXZMm=lateral,maxSeamMm=maxJoin,minRejectedCubicContactShiftMm=alternativeLateral,
                 upperBodyApproximationMm=1000*r["maxUpper"]["MaxMetres"],authoredIntervals=count,originalIntervals=source_count,
                 sampleTimesChecked=trials,extraForwardTimes={k:v["addedForwardSamples"] for k,v in motions.items() if v["addedForwardSamples"]})
    stats=dict(archiveMode="PRIVATE_MOTION_TEST",nativeGameplay=False,originalPairedClockProven=False,visiblePropHandoffProven=False,
               bodyReadbackSha=sha(source),independentShoeReadbackSha=sha(independent),
               comparisonSha=sha(out.parent/"takeoff-curve/TAKEOFF-CURVES.PRIVATE.json"),
               markerSource="Exact original Soldier2 and player stock bodies, the owned DDS3 model and stock Soldier2 recovery member 42.",
               changedMotion="Vertical ankle targets on a fixed deck plus four additional ordered poses sampled from the same stock movement. All source sample positions survive the retime.",
               metrics=metrics)
    with (out/"CONTACT-CANDIDATE.PRIVATE.json").open("x",encoding="utf8") as stream:json.dump(stats,stream,indent=2,allow_nan=False)
    print(metrics)


if __name__=="__main__":main(Path(sys.argv[1]).resolve())
