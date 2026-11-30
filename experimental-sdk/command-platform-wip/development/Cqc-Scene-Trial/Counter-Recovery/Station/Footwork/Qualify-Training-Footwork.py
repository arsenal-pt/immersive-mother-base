"""Compare both participants against the physical parent package, including untreated stock floor contact."""
import hashlib
import json
from pathlib import Path
import runpy
import sys

import numpy as np


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def main(before, after, recipe, result_file):
    screen = runpy.run_path(str(Path(__file__).with_name("Review-Packed-Sole-Contacts.py")))
    actions = load(recipe)["actions"]
    tables = [{row["name"]:row for row in load(folder/"positions/PACKED-SHOE-SAMPLES.PRIVATE.json")["records"]}
              for folder in (before,after)]
    if any(set(table)!=set(tables[0]) for table in tables[1:]) or len(tables[0])!=10:
        raise ValueError("Compare the same ten animation aliases")
    cases = {}
    failures = []
    untouched = []
    for name,row in tables[0].items():
        new = tables[1][name]
        if name not in actions:
            if (row["sourceSha256"],row["sampleSha256"]) != (new["sourceSha256"],new["sampleSha256"]):
                failures.append(name+" unrelated body changed")
            untouched.append(name)
            continue
        spec = actions[name]
        first,last = spec.get("first",0),spec.get("last",row["frames"])
        new_dir = after/"positions"
        if name!="ddwalk_counter":
            new_dir = new_dir/name
        fit = load(new_dir/"STANDING-FOOTWORK-FIT.PRIVATE.json")
        if sha(new_dir/(name+".gani.body"))!=fit["toSha"] or fit["toSha"]!=new["sourceSha256"] or fit["fromSha"]!=row["sourceSha256"]:
            raise ValueError("Changed packed motion "+name)
        data = [screen["fixed_samples"](folder/"positions",info) for folder,info in ((before,row),(after,new))]
        exact_outside = np.array_equal(data[0][:4*first+1],data[1][:4*first+1]) and np.array_equal(data[0][4*last:],data[1][4*last:])
        if not exact_outside or fit["upperMm"]>.05 or fit["upperDegrees"]>.02 or fit["bodyEndMm"]>.001:
            failures.append(name+" body, entry or exit changed outside the two ankle controls")
        standing = data[1][first*4:last*4+1]
        higher_of_the_two_contacts = float(1000 * standing[:,:,:,1].min(axis=(1,2)).max())
        minimum_y = float(1000 * standing[:,:,:,1].min())
        feet = {}
        for j,side in enumerate(("left","right")):
            readings = []
            for material in data:
                observations = screen["scan"](material[:,j])[1]
                inside = [e for e in observations if e[0] >= first and e[1] <= last]
                others = [e for e in observations if not(e[0] >= first and e[1] <= last)]
                readings.append(dict(inside=len(inside), peakInsideMm=max((e[2]*1000 for e in inside),default=0),
                                     outsideOrCrossing=len(others), episodes=screen["episodes"](inside)))
            if readings[1]["inside"]:
                failures.append(f"{name} {side} retained a flat translating support patch")
            stances=[]
            for plant in spec["sides"][side]["planted"]:
                a,b,k = plant["first"],plant["last"],plant["vertex"]
                dis = []
                for material in data:
                    points = material[a*4:b*4+1,j,k][:,[0,2]].astype(float)
                    dis.append(float(1000*np.linalg.norm(points-plant["xz"],axis=1).max()))
                stances.append(dict(first=a,last=b,vertex=k,beforeAnchorErrorMm=dis[0],afterAnchorErrorMm=dis[1]))
            swing=[]
            for foot in spec["sides"][side]["swing"]:
                a,b=foot["first"]*4,foot["last"]*4
                peaks=[float(1000*v[a:b+1,j,:,1].min(axis=1).max()) for v in data]
                swing.append(dict(first=a//4,last=b//4,oldPeakMm=peaks[0],newPeakMm=peaks[1]))
            if max(p["afterAnchorErrorMm"] for p in stances)>3:
                failures.append(f"{name} {side} contact material wandered during stance")
            feet[side]=dict(before=readings[0],after=readings[1],stances=stances,swings=swing)
        if higher_of_the_two_contacts>20 or minimum_y < -16:
            failures.append(name+" standing contact requires further deck review")
        cases[name]=dict(first=first,last=last,intervals=row["frames"],newBodySha256=new["sourceSha256"],
                         oldBodySha256=row["sourceSha256"],bodyPath=str(new_dir/(name+".gani.body")),unchangedChannels=fit["unchangedChannels"],
                         completeSourcePoseAtBoundaries=exact_outside,upperBodyMm=fit["upperMm"],upperBodyDegrees=fit["upperDegrees"],
                         physicalResidualMm=max(fit["physicalResidualM"])*1000, highestLowerBootMm=higher_of_the_two_contacts,
                         minimumStandingBootMm=minimum_y,sourceChangedJointIndices=fit["changedJoints"],feet=feet)
    review=load(after/"GROUND-CONTACT-REVIEW.PRIVATE.json")
    reset=max(c["travelMm"] for role in review["namedSupportIntervals"].values() for c in role)
    seams=max(b["seamMaterialMm"] for b in review["boundaries"])
    if reset>=2 or seams>2: failures.append("Changed walking return or phase join")
    report=dict(status="QUALIFIED_PRIVATE_FOOTWORK" if not failures else "FOOTWORK_REQUIRES_REVIEW",
                originalManifestSha256=sha(before/"positions/PACKED-SHOE-SAMPLES.PRIVATE.json"),
                newManifestSha256=sha(after/"positions/PACKED-SHOE-SAMPLES.PRIVATE.json"),recipeSha256=sha(recipe),
                unchangedOtherPhases=untouched,changedActions=cases,plantedReturnMaxMm=reset,largestMaterialSeamMm=seams,
                detectorControls=screen["controls"](),failureReasons=failures,nativeGameplay=False,thirdPartyMotion=False)
    with result_file.open("x",encoding="utf8") as stream: json.dump(report,stream,indent=2,allow_nan=False)
    print(report["status"],failures)
    for name,case in cases.items():
        print(name, [(s,v["before"]["inside"],v["after"]["inside"]) for s,v in case["feet"].items()],
              "contact",round(case["highestLowerBootMm"],2),"minY",round(case["minimumStandingBootMm"],2),
              "peak fit residual (mm)",round(case["physicalResidualMm"],2))


if __name__=="__main__":
    main(*(Path(s).resolve() for s in sys.argv[1:]))
