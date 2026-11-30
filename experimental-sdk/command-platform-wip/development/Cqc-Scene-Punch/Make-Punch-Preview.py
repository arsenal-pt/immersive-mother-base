"""Create the in-project titled, two-view source replay and frame-accurate hand sheet."""
from pathlib import Path
import hashlib,json
from PIL import Image,ImageDraw,ImageFont
work=Path(__file__).resolve().parent
out=work/"strike-views"
j=json.loads((work/"010040-STANDING-STRIKE-VIEWS.PRIVATE.json").read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(view,n):
    p=out/f"{view}-{n}.png"
    assert sha(p)==j["files"][p.name]
    return Image.open(p).convert("RGB")
def font(size,bold=False):
    return ImageFont.truetype(str(Path('C:/Windows/Fonts')/('segoeuib.ttf' if bold else 'segoeui.ttf')),size)
frames=[]
for frame in j["frames"]:
    panel=Image.new('RGB',(960,428),'#18232b');d=ImageDraw.Draw(panel)
    d.text((12,6),"Mother Base low morale  ·  DD punch and recoil",fill='white',font=font(22,True))
    d.text((12,39),f"p51_010040_000_final   |   Blue DD1 · Orange DD10   |   Source frame {frame}",fill='#d2dbe1',font=font(16))
    panel.paste(load('a',frame),(0,65));panel.paste(load('b',frame),(480,65));frames.append(panel)
path=work/'010040-dd-punch-and-recoil.titled.gif'
frames[0].save(path,save_all=True,append_images=frames[1:],loop=0,duration=90,optimize=False,disposal=2)
im=Image.open(path);assert getattr(im,'n_frames',0)==len(j["frames"])==31 and im.size==(960,428)
sheet=Image.new('RGB',(5*232,2*190+64),'#18232b');d=ImageDraw.Draw(sheet)
d.text((10,5),"Right-hand strike  ·  Two fixed views",fill='white',font=font(23,True))
d.text((10,36),"Low-morale scene  |  Blue DD1 · Orange DD10",fill='#cedae1',font=font(16))
for row,view in enumerate(['hand-a','hand-b']):
    for col,frame in enumerate((2114,2117,2119,2121,2124)):
        pic=load(view,frame);pic.thumbnail((232,160));x=232*col;y=64+190*row
        sheet.paste(pic,(x+(232-pic.width)//2,y));d.text((x+8,y+161),str(frame),fill='white',font=font(16))
close=work/'010040-right-hand-source-frames.png';sheet.save(close)
result=dict(scene=j['scene'],sourceWindowInclusive=j['span'],referenceHeads=True,
    classification="DD1 draws back and swings a closed right fist across DD10's face; DD10 recoils and steps away. This is a source animation, without native gameplay or damage evidence.",
    actor=j['blue'],partner=j['orange'],sourceKeySha256=j['sourceKeySHA256'],sourceSha256=sha(work/'010040-STANDING-STRIKE-VIEWS.PRIVATE.json'),
    reviewPlayback=dict(sourceFrameStride=2,displayMilliseconds=90,sourceFPS=None),gif=dict(path=path.as_posix(),bytes=path.stat().st_size,sha256=sha(path),frames=31),
    detail=dict(path=close.as_posix(),sha256=sha(close)),gameplayVerified=False)
(work/'SOURCE-PUNCH-QUALIFICATION.PRIVATE.json').write_bytes((json.dumps(result,indent=2)+'\n').encode())
print('verified',len(frames),'frames',path.stat().st_size,sha(path))
