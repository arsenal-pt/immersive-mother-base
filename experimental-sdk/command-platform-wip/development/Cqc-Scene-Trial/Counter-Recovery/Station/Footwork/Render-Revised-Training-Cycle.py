"""Render one complete two-round cycle from the revised paired motions on the actual DD meshes."""
from pathlib import Path
import hashlib
import json
import runpy
import sys

import av
import numpy as np
from PIL import Image, ImageDraw


def main(work, pair, reader, contact, watch, steps, fitted, qa_file, out):
    def digest(p):
        with p.open("rb") as stream:
            return hashlib.file_digest(stream,"sha256").hexdigest()
    outcome=json.loads(qa_file.read_bytes())
    if outcome["status"]!="QUALIFIED_PRIVATE_FOOTWORK":
        raise ValueError("Expected a reviewed packed pair")
    parent=runpy.run_path(str(work/"Check-Counter-Cycle.py"))
    render=runpy.run_path(str(work/"Render-Counter-Cycle.py"))
    clips,_=parent["load_actions"](contact,watch)
    original=dict(clips)
    clips["watch_a"]=original["watch_a"][18:]
    clips["counter"]=np.fromfile(fitted/"corrected-lead.world.f32","<f4").reshape(186,96,7)
    for name in ("fall","recover_b"):
        key="ddwalk_"+name
        clips[name]=np.fromfile(fitted/key/(key+".world.f32"),"<f4").reshape(-1,96,7)
    move=np.asarray(json.loads(steps.read_bytes())["mirroredStationTranslation"])
    poses, joins, schedules=parent["assemble"](clips,move,rounds=4)
    if poses.shape!=(2,2857,96,7) or any(e["largestJointMm"]>2 for e in joins):
        raise ValueError("Paired forward schedule or original shared pose changed")
    geom=render["read_meshes"](pair,reader)
    camera=render["scene_camera"]()
    back=render["backdrop"](camera)
    def draw(i):
        im=render["make_frame"](poses[:,i],*geom,camera,back,i)
        pen=ImageDraw.Draw(im)
        pen.rectangle((0,373,719,403),fill=(25,32,38))
        color=(238,241,235)
        t=i%714
        phase="Counter" if t<185 else "Partner recovers" if t<618 else "Walking role change"
        if i in (714,1428): phase="Roles exchanged"
        pen.text((12,377),f"{i/30:04.1f} s   ·   {phase}",font=render["FONT"],fill=color)
        pen.text((404,377),"Private DD mesh preview   ·   fixed camera",font=render["FONT"],fill=(191,202,202))
        return im
    out.mkdir()
    path=out/"Diamond-Dogs-revised-training-cycle.mp4"
    with av.open(str(path),"w",options={"movflags":"+faststart"}) as movie:
        st=movie.add_stream("libx264",rate=15)
        st.width,st.height=render["SIZE"]
        st.pix_fmt="yuv420p";st.codec_context.thread_count=1;st.options={"crf":"18","preset":"fast"}
        for i in range(0,1429,2):
            for packet in st.encode(av.VideoFrame.from_image(draw(i))):movie.mux(packet)
        for packet in st.encode():movie.mux(packet)
    with av.open(str(path)) as movie:
        times=[f.pts for f in movie.decode(video=0)]
    if len(times)!=715 or times!=sorted(set(times)):
        raise ValueError("Incomplete role-cycle video")
    picks=(0,20,65,100,143,185,372,569,617,650,685,714,772,890,1300,1428)
    sheet=Image.new("RGB",(1200,672))
    for idx,t in enumerate(picks):
        sheet.paste(draw(t).resize((300,168),Image.Resampling.LANCZOS),((idx%4)*300,(idx//4)*168))
    shot=out/"Revised-pair-contact-sheet.jpg";sheet.save(shot,quality=93)
    summary=dict(status="PRIVATE_RECONSTRUCTED_PAIRED_CYCLE", movie=str(path), movieSha256=digest(path), frames=len(times),
                 secondsAtFinalSample=47.6, testedRounds=4, testedRoleCycles=2, secondsTested=95.2,
                 sourceMaterialsVerifiedSha256=digest(qa_file), maximumSkeletonJoinMm=max(j["largestJointMm"] for j in joins),
                 roleChangeMaxMm=max(j["largestJointMm"] for j in joins if j["outgoing"] in ("step_counter","step_risen")),
                 stillSha256=digest(shot),nativeGameCapture=False)
    (out/"RECONSTRUCTED-CYCLE.PRIVATE.json").write_text(json.dumps(summary,indent=2),encoding="utf8")
    print(summary)


if __name__=="__main__":
    main(*(Path(s).resolve() for s in sys.argv[1:]))
