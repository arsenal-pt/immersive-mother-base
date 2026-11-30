"""Read the two original fighters' decoded positions after the counter and compare them with their next marks."""
from bisect import bisect_right
from pathlib import Path
import argparse
import hashlib
import json
import math

SOURCE="70facc97104b62c24264e65565a07ba4827bf10901a2a55c7fee544499400fcd"
TRACKS=(25,28)
MARK=2096
LAST=2304

def horizontal(a,b):
    return math.hypot(a[0]-b[0],a[2]-b[2])

def positions(packet,track):
    item=next(r for r in packet["moves"] if r["moveTrack"]==track)
    curve=item["channels"]["position"]
    if not curve["keys"]:
        return {}
    offset=packet["globalBase"] if curve["flags"]&4 else (0,0,0)
    keys=curve["keys"]
    times=[r[0] for r in keys]
    assert times==sorted(set(times)) and times[0]==0
    xyz=[[a+b for a,b in zip(row[1:],offset)] for row in keys]
    samples={}
    for frame in range(packet["frames"]):
        idx=bisect_right(times,frame)-1
        if idx+1==len(keys):pt=xyz[idx]
        else:
            t=(frame-times[idx])/(times[idx+1]-times[idx])
            pt=[a+(b-a)*t for a,b in zip(xyz[idx],xyz[idx+1])]
        samples[packet["start"]+frame]=pt
    return samples

def zones(frames):
    out=[]
    for x in frames:
        if out and out[-1][-1]==x-1:out[-1][1]=x
        else:out.append([x,x])
    return out

def survey(source,out):
    data=source.read_bytes()
    if hashlib.sha256(data).hexdigest()!=SOURCE:raise ValueError("Unrecognized cinematic motion source")
    scene=json.loads(data)
    tracks={row["moveTrack"]:(row["skelTrack"],row["name"]) for row in scene["actors"]}
    assert [tracks[i] for i in TRACKS]==[(23,"HM_dds3_main0_demo1"),(26,"HM_dds3_main0_demo10")]
    values=[{} for _ in TRACKS]
    for p in scene["packets"]:
        for dest,idx in zip(values,TRACKS):
            sample=positions(p,idx)
            assert not set(dest)&set(sample)
            dest.update(sample)
    marks=[r[MARK] for r in values]
    frames=sorted(f for f in values[0].keys()&values[1].keys() if f>=LAST)
    assert frames[0]==LAST
    measures={}
    jumps=[]
    for f in frames:
        points=[t[f] for t in values]
        distances=[horizontal(pt,mark) for pt,mark in zip(points,marks)]
        step=[horizontal(t[f],t[f-1]) for t in values] if all(f-1 in t for t in values) else None
        measures[f]={"distance":distances,"heightDifference":[p[1]-m[1] for p,m in zip(points,marks)],"step":step,"positions":points}
        if step and max(step)>.75:jumps.append({"frame":f,"distance":step})
    cuts=[f for f,g in zip(frames,frames[1:]) if g>f+1]
    first_break=min([r["frame"]-1 for r in jumps]+cuts+[frames[-1]])
    next_kick=2386
    def limits(start,end):
        span=[f for f in frames if start<=f<=end]
        if not span:return None
        closest=min(span,key=lambda f:max(measures[f]["distance"]))
        return dict(range=[start,end],count=len(span),closestFrame=closest,distances=measures[closest]["distance"],
                    within20cm=zones(f for f in span if max(measures[f]["distance"])<=.2),
                    within50cm=zones(f for f in span if max(measures[f]["distance"])<=.5))
    sampleframes=sorted(set([LAST,2310,2320,2330,2340,2350,2360,2370,2380,2386,2400,2458,2510,2900,3121,first_break]))
    report=dict(scene=scene["scene"],sourceSha256=SOURCE,roles=tracks[25][1]+"/"+tracks[28][1],markFrame=MARK,marks=marks,
                counterFinalSample=LAST,throughKickStart=limits(LAST,next_kick),beforeFirstLargeRootStep=limits(LAST,first_break),
                laterAvailable=limits(LAST,frames[-1]),continuousCoverage=zones(frames),largeRootSteps=jumps,
                spotPositions={f:measures[f] for f in sampleframes if f in measures},
                scope="Positions on original source frames. The registered role swap keeps both physical sides. Distance screens alone cannot identify a planted foot, rest pose, hit or native arrival.",
                nativeRun=False)
    with out.open("x",encoding="utf8") as fp:json.dump(report,fp,indent=2)
    for k in ("throughKickStart","beforeFirstLargeRootStep","laterAvailable"):print(k,report[k])
    print("after counter",measures[LAST]["distance"],"steps",jumps[:4])
    return report

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source",type=Path);p.add_argument("out",type=Path)
    a=p.parse_args();survey(a.source,a.out)
