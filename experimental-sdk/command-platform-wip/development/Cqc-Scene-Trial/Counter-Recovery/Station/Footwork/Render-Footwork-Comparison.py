"""Show both stock DD meshes on a fixed deck before and after changing the standing lead's feet."""
import hashlib
import json
from pathlib import Path
import runpy
import sys

import av
import numpy as np
from PIL import Image, ImageDraw, ImageFont


def main(work, pair, reader, contact, watch, steps, fit_dir, output):
    render = runpy.run_path(str(work/"Render-Counter-Cycle.py"))
    verifier = runpy.run_path(str(work/"Check-Counter-Cycle.py"))
    clips,_ = verifier["load_actions"](contact, watch)
    original,_,_ = verifier["assemble"](clips,np.asarray(json.loads(steps.read_bytes())["mirroredStationTranslation"]),rounds=1)
    lead = np.fromfile(fit_dir/"corrected-lead.world.f32",dtype="<f4").reshape(-1,96,7)
    if lead.shape != (186,96,7):
        raise ValueError("Standing exchange length")
    previous = original[:,:len(lead)]
    current = previous.copy()
    current[0] = lead
    if np.abs(previous[0,:,:13,:3]-lead[:,:13,:3]).max() > .0002:
        raise ValueError("Different upper bodies or scene placement")
    geo = render["read_meshes"](pair,reader)
    camera = render["scene_camera"]()
    backdrop = render["backdrop"](camera)
    legs = np.concatenate((previous[0,:,[14,15,16,18,19,20],:3].reshape(-1,3),
                           current[0,:,[14,15,16,18,19,20],:3].reshape(-1,3)))
    px,_ = render["project"](legs,camera)
    lo,hi = px.min(axis=0),px.max(axis=0)
    width = max(185,int(hi[0]-lo[0])+58, int((hi[1]-lo[1]+30)*2.35))
    height = int(width/2.35)
    cx,cy=(lo+hi)//2
    bottom=min(370,max(int(cy+height//2+6),int(hi[1]+15)))
    left=max(0,min(720-width,int(cx-width//2)))
    crop=(left,bottom-height,left+width,bottom)
    regular=ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf",16)
    title=ImageFont.truetype("C:/Windows/Fonts/seguisb.ttf",21)
    size=(960,488)
    movie=output/"Diamond-Dogs-footwork-comparison.mp4"
    sample_stills=[]
    def shot(i):
        canvas=Image.new("RGB",size,(28,35,41))
        pen=ImageDraw.Draw(canvas)
        for side,(poses,label) in enumerate(((previous,"Previous footwork"),(current,"Revised footwork"))):
            frame=render["make_frame"](poses[:,i],*geo,camera,backdrop,i)
            x=side*480
            pen.text((x+12,6),label,font=title,fill=(239,242,239))
            canvas.paste(frame.crop((0,37,720,373)).resize((480,224),Image.Resampling.LANCZOS),(x,37))
            canvas.paste(frame.crop(crop).resize((480,199),Image.Resampling.LANCZOS),(x,265))
        pen.line((479,37,479,464),fill=(174,186,184),width=2)
        pen.text((12,466),f"{i/30:.2f} s    ·    Blue soldier    ·    Fixed deck and camera    ·    Private mesh reconstruction",font=regular,fill=(211,222,221))
        return canvas
    with av.open(str(movie),"w",options={"movflags":"+faststart"}) as dest:
        stream=dest.add_stream("libx264",rate=15)
        stream.width,stream.height=size
        stream.pix_fmt="yuv420p"
        stream.codec_context.thread_count=1
        stream.options={"crf":"18","preset":"fast"}
        for i in range(0,186,2):
            frame=shot(i)
            if i in (20,34,56,86,116,142):
                sample_stills.append(frame.resize((480,244),Image.Resampling.LANCZOS))
            for packet in stream.encode(av.VideoFrame.from_image(frame)):dest.mux(packet)
        for packet in stream.encode():dest.mux(packet)
    with av.open(str(movie)) as source:
        stamps=[frame.pts for frame in source.decode(video=0)]
        if len(stamps)!=93 or stamps!=sorted(set(stamps)):
            raise ValueError("Incomplete video")
    sheet=Image.new("RGB",(960,732))
    for i,picture in enumerate(sample_stills):sheet.paste(picture,((i%2)*480,(i//2)*244))
    still=output/"Footwork-visual-review.png"
    sheet.save(still)
    report=dict(frameCount=93, fps=15, nativeCapture=False, private=True, sourceFrameRange=[0,184],
                movieSha256=hashlib.sha256(movie.read_bytes()).hexdigest(), reviewSha256=hashlib.sha256(still.read_bytes()).hexdigest())
    (output/"FOOTWORK-MEDIA.PRIVATE.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    print(report)


if __name__=="__main__":
    main(*(Path(s).resolve() for s in sys.argv[1:]))
