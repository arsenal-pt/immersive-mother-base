"""Label and time a fixed-camera full-character loop. Colors follow people as they change roles."""
from pathlib import Path
import json
import math
import sys
from PIL import Image,ImageDraw,ImageFont

def font(size,bold=False):
    return ImageFont.truetype("C:/Windows/Fonts/"+("segoeuib.ttf" if bold else "segoeui.ttf"),size)

def main(source,out):
    out.mkdir()
    manifest=json.loads((source/"FRAMES.PRIVATE.json").read_bytes())
    frames=manifest["frames"]
    phases=manifest["phases"]
    headings={"opening":"Opening strike","answer":"Counter and stagger","return":"Stepping back","ready":"Ready for the next exchange"}
    images=[]
    times=[]
    for i,(frame,phase) in enumerate(zip(frames,phases)):
        rnd,action=phase.split("-")
        with Image.open(source/f"frame-{frame:03}.png") as src:
            art=src.convert("RGB")
        img=Image.new("RGB",(art.width,art.height+82),(25,32,37));draw=ImageDraw.Draw(img)
        draw.text((16,6),"Diamond Dogs  /  Punch and counter",font=font(20,True),fill=(244,243,233))
        draw.text((16,35),f"Round {rnd}   ·   {headings[action]}",font=font(15),fill=(205,213,219))
        img.paste(art,(0,60))
        draw.text((16,img.height-22),"Soldier2 mesh preview    ·    Fixed practice marks    ·    Original MGSV motions and new return steps",font=font(12),fill=(207,212,214))
        images.append(img)
        end=frames[i+1] if i+1<len(frames) else manifest["endFrame"]
        times.append(round(end/30*100)*10-round(frame/30*100)*10)
    dest=out/"Diamond-Dogs-punch-counter-full-cycle.titled.gif"
    images[0].save(dest,save_all=True,append_images=images[1:],duration=times,loop=0,optimize=False,disposal=1)
    keys=[0,43,146,260,308,352,461,584,619]
    contact=Image.new("RGB",(3*312,3*222),(25,32,37))
    for i,key in enumerate(keys):
        idx=min(range(len(frames)),key=lambda j:abs(frames[j]-key))
        tile=images[idx].copy();tile.thumbnail((312,220));contact.paste(tile,(i%3*312,i//3*222))
    contact.save(out/"Diamond-Dogs-full-cycle.png")
    with Image.open(dest) as gif:
        assert gif.is_animated and gif.info["loop"]==0
        total=0
        for f in range(gif.n_frames):
            gif.seek(f);total+=gif.info["duration"]
        assert abs(total-round(620/30*1000))<11
    print(dest, dest.stat().st_size, "decoded loop duration",total,"ms")
if __name__=="__main__":
    main(*(Path(x).resolve() for x in sys.argv[1:]))
