"""Render every changed frame of the smooth round and use exact-pose prior frames for the rest."""
from pathlib import Path
import json
import os
import runpy
import subprocess
import sys

def render_changed(pair,skin,render,cycle,out):
    edge=json.loads((cycle/"EDGE-TIMING-AND-FRAMES.PRIVATE.json").read_bytes())
    changed=edge["changedFrames"]
    assert len(changed)==36 and len(set(changed))==36
    src=render.read_text(encoding="utf8")
    marker="    for idx in frames:"
    assert src.count(marker)==1
    scope={"__name__":"continuous_preview","__file__":str(render)}
    exec(compile(src.replace(marker,"    frames="+repr(changed)+"\n"+marker),str(render),"exec"),scope)
    scope["render"](pair,skin,cycle/"CYCLE-POSES.npz",out)

def encode(base,overlay,video):
    source=(base/"Encode-Loop-Video.py").read_text(encoding="utf8")
    match='            with Image.open(file) as src:'
    assert source.count(match)==1
    src=source.replace(match,'            if f in edited: file=overlay/f"frame-{f:03}.png"\n'+match)
    src=src.replace("Original MGSV motions and new return steps","MGSV motions with a forward-only return")
    scope={"__name__":"continuous_encode","overlay":overlay,"edited":set(json.loads((overlay/"FRAMES.PRIVATE.json").read_bytes())["frames"])}
    exec(compile(src,str(base/"Encode-Loop-Video.py"),"exec"),scope)
    scope["main"](base/"frames",base/"remaining-frames",video)

def gif_from_video(video,out):
    from PIL import Image
    import av
    shots=[];times=[];still=None
    with av.open(str(video)) as movie:
        for n,frame in enumerate(movie.decode(video=0)):
            if n==42:still=frame.to_image()
            if n%3==0:
                img=frame.to_image();img.thumbnail((460,356),Image.Resampling.LANCZOS)
                shots.append(img.convert("P",palette=Image.Palette.ADAPTIVE,colors=64))
                times.append(100)
    assert len(shots)==207 and still is not None
    times[-1]=70
    still.save(out/"Diamond-Dogs-continuous-round.png")
    name=out/"Diamond-Dogs-continuous-round.titled.gif"
    shots[0].save(name,save_all=True,append_images=shots[1:],duration=times,disposal=1,loop=0,optimize=True)
    with Image.open(name) as gif:
        assert gif.n_frames==207 and gif.info["loop"]==0

if __name__=="__main__":
    if "--" in sys.argv:
        render_changed(*(Path(x).resolve() for x in sys.argv[sys.argv.index("--")+1:]))
    else:
        shader,pair,base=map(Path,sys.argv[1:])
        cycle=base/"continuous-motions/cycle";out=cycle/"preview";out.mkdir()
        overlay=cycle/"retimed-frames";helper=base.parent/"Render-Station-Return.py"
        env=dict(os.environ,OMP_NUM_THREADS="2",OPENBLAS_NUM_THREADS="2",MKL_NUM_THREADS="2",PYTHONDONTWRITEBYTECODE="1")
        for script,args,name in [(Path(__file__).resolve(),[pair,helper,base/"Render-Whole-Loop.py",cycle,overlay],"render"),
                                 (base/"Measure-Cycle-Footing.py",[pair,helper,cycle/"CYCLE-POSES.npz",cycle/"DECK-CONTACT.PRIVATE.json"],"footing")]:
            log=out/(name+".log")
            with log.open("xb") as stream:
                r=subprocess.run([shader,"--background","--factory-startup","-t","2","--python-exit-code","2","--python",script,"--",*args],
                                 cwd=pair,env=env,stdout=stream,stderr=subprocess.STDOUT,timeout=400)
            if r.returncode:raise RuntimeError(log.read_text(errors="replace")[-2200:])
        vid=out/"Diamond-Dogs-continuous-round.mp4"
        encode(base,overlay,vid)
        gif_from_video(vid,out)
