"""Make the animation research handoff from fixed-camera screenshots of both decoded actors."""
import argparse
import json
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageOps

def font(size,bold=False):
    path=Path("C:/Windows/Fonts")/("segoeuib.ttf" if bold else "segoeui.ttf")
    return ImageFont.truetype(str(path),size) if path.is_file() else ImageFont.load_default(size=size)

def assemble(views,output):
    report=json.loads((views/"BOOT-CONTACT-AND-VIEWS.PRIVATE.json").read_bytes())
    output.mkdir()
    frames=[];thumbs={}
    for f in report["displayFrames"]:
        tile=Image.new("RGB",(1088,526),(21,28,34));draw=ImageDraw.Draw(tile)
        draw.text((18,8),"Command 1  /  Return to the practice marks",font=font(25,True),fill="#f1f3ee")
        draw.text((18,43),"p51_010040   ·   return_stagger + return_counter   ·   decoded Soldier2 animation",font=font(17),fill="#c2ced1")
        for i,(key,label) in enumerate((("side","Side view"),("oblique","Raised view"))):
            with Image.open(views/f"{key}-{f:03}.png") as image:
                tile.paste(image.convert("RGB"),(544*i,72))
            draw.text((544*i+12,78),label,font=font(15,True),fill="white",stroke_width=1,stroke_fill="#27333d")
        draw.text((18,482),"Blue  ·  returns from stagger       Amber  ·  returns from counter",font=font(18,True),fill="#e4eae8")
        draw.text((777,484),f"Offline rig preview     Frame {f:02d} / 96",font=font(16),fill="#c1cccf")
        frames.append(tile)
        if f in (0,16,32,48,64,80,96):
            crop=tile.crop((0,72,544,472))
            label=Image.new("RGB",(272,229),(23,31,36))
            label.paste(crop.resize((272,200),Image.Resampling.LANCZOS),(0,0))
            ImageDraw.Draw(label).text((7,202),f"Frame {f}",font=font(15),fill="#e2e9e5")
            thumbs[f]=label
    frames[0].save(output/"010040-pair-station-return.titled.gif",save_all=True,append_images=frames[1:],duration=[120]+[75]*(len(frames)-2)+[360],loop=0,optimize=False,disposal=2)
    frames[len(frames)//2].save(output/"010040-pair-station-return.png")
    sheet=Image.new("RGB",(272*4,502),(23,31,36))
    ImageDraw.Draw(sheet).text((12,7),"Two-soldier station return  ·  decoded character meshes",font=font(21,True),fill="white")
    for i,tile in enumerate(thumbs.values()):
        sheet.paste(tile,(i%4*272,42+i//4*229))
    sheet.save(output/"010040-pair-station-return-steps.png")
    with Image.open(output/"010040-pair-station-return.titled.gif") as animation:
        assert animation.n_frames==len(frames) and animation.size==(1088,526)
    print(len(frames),"frames, two fixed views, thumbnail, contact sheet")
if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("views",type=Path);parser.add_argument("output",type=Path)
    assemble(**vars(parser.parse_args()))
