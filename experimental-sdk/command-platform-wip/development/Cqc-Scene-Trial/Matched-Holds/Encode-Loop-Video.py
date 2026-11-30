"""Encode the complete fixed-camera timeline from separately drawn mesh frames."""
import json
from pathlib import Path
import sys
import av
from PIL import Image,ImageDraw,ImageFont

def main(first,extra,output):
    m=json.loads((first/"FRAMES.PRIVATE.json").read_bytes());n=json.loads((extra/"FRAMES.PRIVATE.json").read_bytes())
    phases={f:p for item in (m,n) for f,p in zip(item["frames"],item["phases"])}
    assert sorted(phases)==list(range(620)) and len(m["frames"])+len(n["frames"])==620
    style=ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf",19)
    caption=ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf",15)
    small=ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf",12)
    names={"opening":"Opening strike","answer":"Counter and stagger","return":"Stepping back","ready":"Ready for the next exchange"}
    assert not output.exists()
    with av.open(str(output),"w",options={"movflags":"+faststart"}) as container:
        stream=container.add_stream("libx264",rate=30);stream.width=624;stream.height=482
        stream.pix_fmt="yuv420p";stream.codec_context.thread_count=2;stream.options={"crf":"18","preset":"fast"}
        for f in range(620):
            image=Image.new("RGB",(624,482),(25,32,37));draw=ImageDraw.Draw(image)
            rnd,phase=phases[f].split("-")
            draw.text((16,6),"Diamond Dogs  /  Punch and counter",font=style,fill=(244,243,233))
            draw.text((16,35),f"Round {rnd}   ·   {names[phase]}",font=caption,fill=(205,213,219))
            file=(first if f in m["frames"] else extra)/f"frame-{f:03}.png"
            with Image.open(file) as src:image.paste(src.convert("RGB"),(0,60))
            draw.text((16,460),"Soldier2 mesh preview    ·    Fixed camera and practice marks    ·    30 frames per second",font=small,fill=(207,212,214))
            for packet in stream.encode(av.VideoFrame.from_image(image)):container.mux(packet)
        for packet in stream.encode():container.mux(packet)
    with av.open(str(output)) as movie:
        v=movie.streams.video[0];frames=list(frame.pts for frame in movie.decode(v))
        assert len(frames)==620 and frames==sorted(set(frames)) and v.average_rate==30
    print(f"620 distinct frames, 30 fps, {output.stat().st_size:,} bytes.")
if __name__=="__main__":
    main(*(Path(x).resolve() for x in sys.argv[1:]))
