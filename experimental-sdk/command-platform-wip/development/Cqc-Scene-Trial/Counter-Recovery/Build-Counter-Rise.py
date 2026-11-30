"""Build two forward Soldier2 actions without cutting the original 432-interval get-up short."""
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np


def main(work,upstream,source,pair,bank):
    path=Path(__file__).with_name("Check-Counter-Transfer.py")
    modspec=importlib.util.spec_from_file_location("counter_transfer",path)
    m=importlib.util.module_from_spec(modspec);modspec.loader.exec_module(m)
    hits=json.loads(m.read_pinned(work/"mounted-rises/MOUNTED-RECOVERY-SCREEN.PRIVATE.json",
                    "896298c0bd7a3166db9ee87981b6208e8efda6636d197be15c4f37748cfc9343"))["hits"]
    best=hits[0]
    if (best["Ordinal"],best["First"],best["Frames"],best["BodySHA"])!=(42,0,432,"40be2dc55703c730983f99ef19b692f400e2c3b633d733942ea30ae0bf4e75db"):
        raise ValueError("Unexpected recovery")
    world=np.frombuffer(m.read_pinned(work/"mounted-rises/rise-candidate-42.world.f32",
                        "db6e0c05e4164e5bdfd387efc7260ca01a1b0a926a787083d72b9fdd77560d42"),dtype="<f4").reshape(433,96,7)
    ranges=json.loads((work/"MOUNTED-RANGES.PRIVATE.json").read_bytes())
    row=ranges["entries"][42]
    if row["ordinal"]!=42 or row["code"]!=best["Code"]:raise ValueError("Wrong source body")
    # Locate the quietest full-body instant that keeps both actions inside the existing 12s watchdog.
    landmarks=[0,2,3,4,6,7,8,10,11,12,13,14,15,16,17,18,19,20]
    xyz=world[:,landmarks,:3].astype("f8")
    q=world[:,landmarks,3:].astype("f8")
    q/=np.linalg.norm(q,axis=2,keepdims=True)
    dp=np.linalg.norm(np.diff(xyz,axis=0),axis=2).max(axis=1)
    chord=np.minimum(np.linalg.norm(q[:-1]-q[1:],axis=2),np.linalg.norm(q[:-1]+q[1:],axis=2))
    da=4*np.arcsin(np.minimum(1,chord/2)).max(axis=1)
    cost=dp+.15*da
    cut=min(range(432-318,319),key=lambda i:(np.max(cost[i-3:i+3]),abs(i-216)))
    half=8; times=np.arange(433,dtype="f8")
    for t in range(cut-half,cut):
        u=(t-cut+half)/half
        times[t]=cut-half+half*(u+u*u-u**3)
    for t in range(cut+1,cut+half+1):
        u=(t-cut)/half
        times[t]=cut+half*(2*u*u-u**3)
    if not (np.all(np.diff(times)>0) and times[0]==0 and times[-1]==432 and times[cut]==cut):
        raise ValueError("Nonmonotone source clock")
    cfg=dict(ordinal=42,code=row["code"],bodySHA=best["BodySHA"],bodyOffset=row["offset"],bodyLength=row["length"],
             yawRadians=best["HeadingRadians"],shiftX=best["ShiftX"],shiftZ=best["ShiftZ"],cut=cut,
             originalIntervals=432,sourceTimes=times.tolist(),easeRadius=half,
             rawPeakNeighbourStepMetres=float(dp[cut-3:cut+3].max()),
             rawPeakNeighbourAngleDegrees=float(np.rad2deg(da[cut-3:cut+3].max())))
    out=work/"COUNTER-RISE-INPUT.PRIVATE.json"
    with out.open("x",encoding="utf8") as stream:json.dump(cfg,stream,indent=2,allow_nan=False)
    m.main(upstream,source,pair,bank,work/"authored-rise",action=out)


if __name__=="__main__":
    main(*(Path(x).resolve() for x in sys.argv[1:]))
