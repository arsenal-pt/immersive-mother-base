"""Join the two stock beats and the fitted step return, preserving an increasing source clock and contact timing."""
from pathlib import Path
import hashlib
import json
import math
import sys

def read(path,pin):
    raw=path.read_bytes()
    assert hashlib.sha256(raw).hexdigest()==pin
    return json.loads(raw)

def ease(t):
    # Same displacement and speed as the untouched source at the far end, zero speed and acceleration at the held end.
    return t*t*t*(6-8*t+3*t*t)

def source_time(frame):
    window=10
    if frame<window:return window*ease(frame/window)
    if frame>208-window:return 208-window*ease((208-frame)/window)
    return frame

def mix(a,b,t):
    if len(a)==3:return [x+(y-x)*t for x,y in zip(a,b)]
    dot=sum(x*y for x,y in zip(a,b))
    if dot<0:b=[-x for x in b];dot=-dot
    dot=max(-1.,min(1.,dot))
    if dot<.9995:
        angle=math.acos(dot)
        wa,wb=math.sin((1-t)*angle)/math.sin(angle),math.sin(t*angle)/math.sin(angle)
    else:wa,wb=1-t,t
    v=[x*wa+y*wb for x,y in zip(a,b)]
    n=math.sqrt(sum(k*k for k in v))
    return [k/n for k in v]

def sample(controls,t):
    a=math.floor(t);b=math.ceil(t)
    if a==b:return controls[a]
    return [mix(x,y,t-a) for x,y in zip(controls[a],controls[b])]

def main(opening,reply,ret,out):
    op=read(opening,"2f08e4ec666522073013752c793446bc7d71055d8388261cb7ab6a7bf47a9cf5")
    rp=read(reply,"7773b7be4278dc8b1a4e68fb3858682c67567847444a1f67ca15a29cea267a3f")
    reset=read(ret,"c1ba52d6561d690c9e7b84fa4ce2c00c716614ec2937881206b1bb210d117c14")
    timeline=[source_time(f) for f in range(209)]
    assert all(x<y for x,y in zip(timeline,timeline[1:])) and timeline[10:199]==list(range(10,199))
    result={k:reset[k] for k in ("controlSlotTypes","geometryBoneIndices","nextAnchorOffset")}
    result.update(frameCount=304,sourceFightFrames=[2096,2304],sourceClock=timeline,
                  stepFrames=96,nativeGameplay=False,actors={})
    for role,one,two,three in (("drill_lead","punch","stagger","return_stagger"),
                              ("drill_partner","recoil","counter","return_counter")):
        clips=[[row["controls"] for row in d["actors"][name]["frames"]] for d,name in ((op,one),(rp,two),(reset,three))]
        assert clips[0][-1]==clips[1][0] and clips[1][-1]==clips[2][0]
        fight=clips[0]+clips[1][1:]
        values=[sample(fight,t) for t in timeline]+clips[2][1:]
        assert len(values)==305 and all(len(x)==56 for x in values)
        assert values[0]==clips[0][0] and values[-1]==clips[2][-1] and values[10:199]==fight[10:199]
        result["actors"][role]={"frames":[{"frame":i,"controls":c} for i,c in enumerate(values)]}
    with out.open("x",encoding="utf8") as f:json.dump(result,f,separators=(",",":"))
    print("305 samples per soldier, forward source clock; terminal original frame interval",208-timeline[-2])
if __name__=="__main__":
    main(*(Path(x).resolve() for x in sys.argv[1:]))
