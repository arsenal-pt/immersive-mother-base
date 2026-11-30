"""Fix presentation labels without changing any numerical data or historical media."""
from pathlib import Path
import json
from PIL import Image,ImageDraw,ImageFont
H=Path(__file__).resolve().parent
def main():
 p=H/'Freeze-Punch-Packet-r7.py';raw=p.read_bytes();backup=H/'Freeze-Punch-Packet-r7-before-label-fix.py'
 with backup.open('xb')as f:f.write(raw)
 s=raw.decode('utf8')
 for codes,text in[((0xe2,0x20ac,0x201c),'-'),((0xe2,0x2020,0x2019),'->'),((0xe2,0x2030,0xa4),'<='),((0xc3,0x2014),'x')]:s=s.replace(''.join(map(chr,codes)),text)
 s=s.replace('Both-actors-weighted-footing.png','Both-actors-weighted-footing-labeled.png')
 marker='sourceRecords=[record(H/p)for p in sources]';assert s.count(marker)==1
 s=s.replace(marker,"sources += ['Correct-Movement-Inset.py','Polish-Punch-Closure.py'];"+marker)
 marker="newjson(H/'CLOSED-PUNCH-FOOTWORK.PRIVATE.json',receipt)";assert s.count(marker)==1
 s=s.replace(marker,"receipt['staticInsetCorrection']=record(H/'visual-movement/aspect-corrected/ASPECT-CORRECTION.PRIVATE.json')\n receipt['presentationCaveat']='Movement MP4/GIF foot insets expand the same crop to a fixed panel in both columns; their full-body panels retain proportions. For anatomical proportions use the unaltered two-view whole-cycle preview or aspect-corrected static details. No pose/trajectory data changed.'\n "+marker)
 marker="with(H/'HANDOFF.md').open('x',encoding='utf8')as f:f.write('\\n'.join(lines))";assert s.count(marker)==1
 s=s.replace(marker,"lines += ['Presentation note: initial before/after movie foot insets expand a fixed crop; full-body panels remain proportional. The original two-view full-cycle preview has no inset scaling. Proportion-correct static touchdown/worst-span details are in `visual-movement/aspect-corrected/`, with exact source/output pins. No additional renderer or encoder ran for that correction.','']\n "+marker)
 p.write_text(s,encoding='utf8')
 proof=json.loads((H/'PUNCH-FOOTWORK-QUALIFICATION.PRIVATE.json').read_bytes())
 with Image.open(H/'visual/Both-actors-weighted-footing.png')as original:im=original.convert('RGB')
 pen=ImageDraw.Draw(im);font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',17);i=0
 for name in('drill_lead','drill_partner'):
  for side in('left','right'):
   y=232+204*i;maximum=max(x['afterMaximumAnchorErrorMm']for x in proof['roles'][name]['feet'][side]['stances'])
   pen.rectangle((70,y-2,1439,y+29),fill=(24,31,37));pen.text((75,y),f'Forward intervals 0-208 | max selected stance material error {maximum:.3f} mm | walking 208-304 remains byte/pose exact',font=font,fill=(211,221,226));i+=1
 with(H/'visual/Both-actors-weighted-footing-labeled.png').open('xb')as f:im.save(f,format='PNG')
 print('Presentation labels corrected; numerical curves and original media retained. No renderer or encoder started.')
if __name__=='__main__':main()
