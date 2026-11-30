"""Recompose selected existing PNG foot insets with uniform scaling; no render/encoder.

The initial movement videos expand the same crop to a fixed panel in both columns.
Their full-body panels are faithful; these additional static details preserve proportions too.
"""
from pathlib import Path
import hashlib,json
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageOps
H=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 out=H/'visual-movement/aspect-corrected';out.mkdir()
 with np.load(H/'visual/PUNCH-CYCLES.PRIVATE.npz')as z:points=np.concatenate([z[k][...,:3].reshape(-1,3)for k in('before','after')])
 centre=(points.min(0)+points.max(0))/2
 unit=lambda a:np.asarray(a,dtype=float)/np.linalg.norm(a)
 a=np.radians(35);view=unit([np.sin(a),.22,np.cos(a)]);right=unit(np.cross([0,1,0],view));up=unit(np.cross(view,right));cam=np.asarray([right,up,view]).T
 projected=(points-centre)@cam;scale=min(650/max(.1,np.ptp(projected[:,0])),305/max(.1,np.ptp(projected[:,1])))*.9
 rows=[]
 for folder in('packed','fit-r7'):
  actors=[np.fromfile(H/folder/'positions'/(n+'.world.f32'),dtype='<f4').reshape(1217,96,7).astype(float)for n in('drill_lead','drill_partner')]
  rows.append(np.stack(actors))
 legs=np.concatenate([z[:,:833,[14,15,16,18,19,20],:3].reshape(-1,3)for z in rows]);p=(legs-centre)@cam;px=np.rint(p[:,:2]*[scale,-scale]+[360,207]).astype(int);lo,hi=px.min(0),px.max(0)
 crop=(max(0,int(lo[0])-18),max(37,int(lo[1])-20),min(720,int(hi[0])+19),min(373,int(hi[1])+20))
 selected=[('Lead-original-worst-41-56-50_0.png',50.),('Partner-original-worst-117-123-120_0.png',120.),('Partner-touchdown-and-lift-137-145-137_0.png',137.),('Partner-touchdown-and-lift-137-145-139_75.png',139.75),('Partner-touchdown-and-lift-137-145-143_0.png',143.),('Partner-touchdown-and-lift-137-145-145_0.png',145.),('Full-punch-walked-reset-before-after-304.png',304.)]
 font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',15);records=[];images=[]
 for name,frame in selected:
  src=H/'visual-movement/titled'/name
  with Image.open(src)as original:im=original.convert('RGB')
  draw=ImageDraw.Draw(im)
  for col in(0,1):
   x=720*col;part=im.crop((x+crop[0],35+crop[1],x+crop[2],35+crop[3]));part=ImageOps.contain(part,(720,220),Image.Resampling.LANCZOS)
   draw.rectangle((x,439,x+719,659),fill=(18,24,29));im.paste(part,(x+(720-part.width)//2,439+(220-part.height)//2))
  draw.rectangle((0,660,1439,689),fill=(18,24,29));draw.text((10,666),f'Interval {frame:g} | aspect-correct static close-up | original full-body pixels unchanged | private reconstruction, not native',font=font,fill=(224,231,232))
  dest=out/name
  with dest.open('xb')as f:im.save(f,format='PNG')
  images.append(im.resize((720,345),Image.Resampling.LANCZOS));records.append({'interval':frame,'source':str(src),'sourceSha256':sha(src),'output':str(dest),'sha256':sha(dest)})
 sheet=Image.new('RGB',(1440,1380),(18,24,29))
 for i,im in enumerate(images):sheet.paste(im,((i%2)*720,(i//2)*345))
 with(out/'Aspect-correct-movement-review.png').open('xb')as f:sheet.save(f,format='PNG')
 receipt={'nativeGameplay':False,'rendererOrEncoderStarted':False,'cropInOriginal720x404View':crop,'resizing':'Uniform aspect-preserving contain with letterboxing; full-body panels unchanged. Initial movie foot insets are expanded to their fixed panel, so use full-body views or these static details for anatomical proportions. Their before/after displacement comparison uses the same expansion.','outputs':records,'sourceCycleSha256':sha(H/'visual/PUNCH-CYCLES.PRIVATE.npz')}
 with(out/'ASPECT-CORRECTION.PRIVATE.json').open('x',encoding='utf8')as f:json.dump(receipt,f,indent=2)
 print(crop,sha(out/'ASPECT-CORRECTION.PRIVATE.json'))
if __name__=='__main__':main()
