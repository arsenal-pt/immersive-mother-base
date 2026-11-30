"""Make the titled two-view source sample and hand-contact sheet from the verified follow-through renders."""
from pathlib import Path
import hashlib
import json
import sys
from PIL import Image,ImageDraw,ImageFont

root=Path(sys.argv[1])
receipt=root/"PUNCH-FOLLOWTHROUGH.PRIVATE.json"
info=json.loads(receipt.read_bytes())
frames=sorted(int(name[2:-4]) for name in info["images"] if name.startswith("a-"))
assert frames==[2157,2180,2215,2236,2240,2245,2250,2255,2260,2272,2280,2294,2304]
def sampled(prefix,frame):
    name=f"{prefix}-{frame}.png";p=root/name
    if hashlib.sha256(p.read_bytes()).hexdigest()!=info["images"][name]:
        raise ValueError(name)
    with Image.open(p) as im:
        return im.convert("RGB")
fonts=Path("C:/Windows/Fonts")
regular=ImageFont.truetype(str(fonts/"segoeui.ttf"),17)
title=ImageFont.truetype(str(fonts/"segoeuib.ttf"),24)
small=ImageFont.truetype(str(fonts/"segoeui.ttf"),15)
bg=(23,30,36);light=(240,244,246);muted=(181,199,212)
slides=[]
for frame in frames:
    slide=Image.new("RGB",(972,430),bg)
    draw=ImageDraw.Draw(slide)
    draw.text((12,5),"Low morale at Mother Base",font=title,fill=light)
    draw.text((12,37),f"DD10 returns after the punch   /   source frame {frame}",font=regular,fill=muted)
    slide.paste(sampled("a",frame),(4,64));slide.paste(sampled("b",frame),(488,64))
    draw.text((12,408),"Blue  DD1     ·     Orange  DD10     ·     Two fixed source views     ·     Sampled poses at preview speed",font=small,fill=light)
    slides.append(slide)
out=root/"010040-DD10-return-and-response.titled.gif"
slides[0].save(out,format="GIF",save_all=True,append_images=slides[1:],duration=[550]+[300]*11+[750],loop=0,disposal=2)
with Image.open(out) as im:
    assert im.n_frames==13 and im.size==(972,430)
samples=[2245,2248,2250,2252,2255]
sheet=Image.new("RGB",(1212,464),bg);draw=ImageDraw.Draw(sheet)
draw.text((10,4),"DD10 right arm and DD1 reaction",font=title,fill=light)
draw.text((10,36),"MoraleOfMBIsLow  /  source frames 2245–2255  /  orange DD10, blue DD1",font=regular,fill=muted)
for row,view in enumerate(("hand-a","hand-b")):
    for col,frame in enumerate(samples):
        x=4+col*242;y=66+row*194
        crop=sampled(view,frame).resize((238,172),Image.Resampling.LANCZOS)
        sheet.paste(crop,(x,y))
        draw.text((x+3,y+173),f"{'A' if row==0 else 'B'}  {frame}",font=small,fill=light)
sheetpath=root/"010040-DD10-response-detail.png"
sheet.save(sheetpath)
for path in (out,sheetpath):
    print(path.name,path.stat().st_size,hashlib.sha256(path.read_bytes()).hexdigest())
