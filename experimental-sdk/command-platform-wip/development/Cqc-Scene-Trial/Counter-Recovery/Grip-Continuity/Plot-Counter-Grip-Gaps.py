"""Small numeric diagnostic only; no new character or game rendering."""
from pathlib import Path
import csv,json,math
from PIL import Image,ImageDraw,ImageFont
Q=Path(__file__).resolve().parent
r=json.loads((Q/'COUNTER-GRIP-CONTINUITY.PRIVATE.json').read_bytes())
rows=list(csv.DictReader((Q/'ALL-FOUR-CNP-PAIRS.PRIVATE.csv').open(encoding='utf-8')))
rows=[x for x in rows if float(x['frame'])<=167]
colors=[(70,145,230),(219,120,73),(116,181,131),(185,135,214)]
font=lambda n:ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',n)
im=Image.new('RGB',(1100,880),(24,31,39));p=ImageDraw.Draw(im)
p.text((30,15),'Grounded counter: ordinary DD hand sockets',font=font(27),fill=(242,245,244))
p.text((30,54),'True packed-GANI / FRIG quarter-frame FK | stock-derived interval 0-167',font=font(17),fill=(192,205,215))
p.text((35,95),'Counter -> fall       Minimum gap       Source frame       Orientation at that minimum',font=font(18),fill=(230,235,239))
for i,a in enumerate(r['pairs']):
 b=a['sampledMinimum'];lab=('R'if a['counterSocket'].endswith('RIGHT_HAND')else'L')+' -> '+('R'if a['fallSocket'].endswith('RIGHT_HAND')else'L')
 p.text((38,125+29*i),f'{lab:8}              {b["gapMm"]:8.3f} mm             {b["frame"]:6.2f}                  {b["orientationDegrees"]:7.3f} deg',font=font(19),fill=colors[i])
series=[]
for a in r['pairs']:series.append([x for x in rows if x['counterSocket']==a['counterSocket']and x['fallSocket']==a['fallSocket']])
def panel(box,key,maximum,title):
 x0,y0,x1,y1=box;p.text((x0,y0-29),title,font=font(19),fill=(232,238,240))
 for t in range(5):
  y=y1-(y1-y0)*t/4;p.line((x0,y,x1,y),fill=(61,72,84));p.text((x0-57,y-10),f'{maximum*t/4:.0f}',font=font(15),fill=(170,185,195))
 for f in [0,30,60,90,120,150,167]:
  x=x0+(x1-x0)*f/167;p.line((x,y0,x,y1),fill=(44,55,66));p.text((x-12,y1+5),str(f),font=font(15),fill=(170,185,195))
 for i,data in enumerate(series):
  pts=[(x0+(x1-x0)*float(z['frame'])/167,y1-(y1-y0)*float(z[key])/maximum)for z in data];p.line(pts,fill=colors[i],width=2)
 p.rectangle(box,outline=(145,160,173),width=1)
maximum=math.ceil(max(float(x['gapMm'])for x in rows)/250)*250
panel((100,300,1055,495),'gapMm',maximum,'Socket separation (mm)')
panel((100,575,1055,770),'orientationDegrees',180,'Socket frame difference (degrees; identical local attachment)')
p.text((445,806),'Source frame (not native/video wall time)',font=font(16),fill=(190,202,210))
p.text((30,840),'No counter prop/grip mount or ownership is established. This is a numerical diagnostic, not gameplay footage.',font=font(16),fill=(196,205,211))
with(Q/'Counter-grip-geometry.png').open('xb')as f:im.save(f,format='PNG')
print(Q/'Counter-grip-geometry.png')
