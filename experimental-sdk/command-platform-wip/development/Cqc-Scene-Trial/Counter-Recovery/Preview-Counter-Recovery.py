"""Show the original fall followed by both re-decoded forward recovery actions on one fixed deck."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys


def encode(out, cut):
    import av
    from PIL import Image,ImageDraw,ImageFont
    info=json.loads((out/"VISUAL-POSES.PRIVATE.json").read_bytes())["fall-and-getup"]
    frames=info["frames"]
    title=ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf",19)
    body=ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf",14)
    path=out/"Diamond-Dogs-forward-recovery.mp4"
    gif=out/"Diamond-Dogs-forward-recovery.titled.gif"
    still=out/"Diamond-Dogs-forward-recovery.png"
    thumbs=[]
    with av.open(str(path),"w",options={"movflags":"+faststart"}) as movie:
        track=movie.add_stream("libx264",rate=10);track.width=480;track.height=402
        track.pix_fmt="yuv420p";track.options={"crf":"17","preset":"fast"};track.codec_context.thread_count=2
        for i,f in enumerate(frames):
            if f<183: phase="Stock fall"
            elif f<183+cut: phase="Ground recovery"
            else: phase="Getting back to stance"
            canvas=Image.new("RGB",(480,402),(26,33,38));draw=ImageDraw.Draw(canvas)
            draw.text((12,4),"Diamond Dogs   /   Forward recovery",font=title,fill=(249,248,240))
            draw.text((12,31),phase+"    ·    Ordinary DD soldier",font=body,fill=(216,227,231))
            with Image.open(out/"fall-and-getup"/f"{f:03}.png") as src:
                canvas.paste(src.convert("RGB"),(40,56))
            draw.text((12,374),"Stock MGSV motion  ·  Fixed camera  ·  Offline mesh preview",font=body,fill=(216,227,231))
            for packet in track.encode(av.VideoFrame.from_image(canvas)):movie.mux(packet)
            if i==len(frames)*2//3: canvas.save(still)
            if i%2==0 or i==len(frames)-1:
                thumbs.append((i,canvas.resize((420,352),Image.Resampling.LANCZOS).convert("P",palette=Image.Palette.ADAPTIVE,colors=80)))
        for packet in track.encode():movie.mux(packet)
    durations=[(thumbs[i+1][0]-t)*100 if i+1<len(thumbs) else 100 for i,(t,_) in enumerate(thumbs)]
    thumbs[0][1].save(gif,save_all=True,append_images=[p for _,p in thumbs[1:]],duration=durations,
                      disposal=1,loop=0,optimize=True)
    with av.open(str(path)) as check:
        pts=[frame.pts for frame in check.decode(video=0)]
        if len(pts)!=len(frames) or pts!=sorted(set(pts)):raise ValueError("Invalid movie timeline")
    with Image.open(gif) as check:
        if check.info["loop"]!=0 or check.n_frames<60:raise ValueError("GIF readback")
    files={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in [path,gif,still]}
    evidence=dict(frames=len(frames),sourceIntervals=432,fallSamples=183,checkedPoses=616,
                  placementFixed=True,ordinaryGameplay=False,previewRate=10,files=files)
    with (out/"MEDIA.PRIVATE.json").open("x",encoding="utf8") as stream:json.dump(evidence,stream,indent=2)
    print(evidence)


def main(work,blender,pair,skin_file):
    inputs=work/"actor-helpers"; staged=work/"authored-rise"; out=work/"forward-recovery-preview"
    out.mkdir()
    body=(inputs/"stock-dd-counterpart.world.f32").read_bytes()
    recovery=(staged/"authored-getup.world.f32").read_bytes()
    if len(body)!=183*96*28 or len(recovery)!=433*96*28:raise ValueError("Missing fall or recovery samples")
    with (out/"fall-and-getup.world.f32").open("xb") as stream:stream.write(body);stream.write(recovery)
    cut=json.loads((staged/"COUNTER-RISE-ACTIONS.PRIVATE.json").read_bytes())["cut"]
    env=dict(os.environ,OMP_NUM_THREADS="2",OPENBLAS_NUM_THREADS="2",MKL_NUM_THREADS="2",PYTHONDONTWRITEBYTECODE="1")
    command=[str(blender),"--background","--factory-startup","-t","2","--python-exit-code","2","--python",str(Path(__file__).resolve()),
             "--",str(pair),str(skin_file),str(out)]
    with (out/"render.log").open("xb") as log:
        result=subprocess.run(command,cwd=out,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=1200)
    if result.returncode:raise RuntimeError((out/"render.log").read_text(errors="replace")[-1800:])
    encode(out,cut)


if __name__=="__main__":
    if "--" in sys.argv:
        pair,skin,out=(Path(x).resolve() for x in sys.argv[sys.argv.index("--")+1:])
        renderer=runpy.run_path(str(Path(__file__).with_name("Render-Counter-Roles.py")))
        renderer["render_records"](pair,skin,out,out,[dict(label="fall-and-getup",file="fall-and-getup.world.f32",
                                                    meshIndex=1,frames=616)],stride=3)
    else:
        main(*(Path(x).resolve() for x in sys.argv[1:]))
