"""CPU-only full-speed current/R1 paired DD comparison, private reconstructed media."""
from pathlib import Path
from fractions import Fraction
import os,hashlib,json,runpy,math,time
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageOps
import av
H=Path(__file__).resolve().parent;C=H.parent;B=C/'imb-kick-swept-20261119/readback/positions';A=H/'candidate-r2/positions'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 start=time.monotonic();out=H/'visual-r2';out.mkdir();(out/'clean').mkdir();(out/'titled').mkdir()
 source=C/'imb-counter-pair-loop-20261119/Render-Counter-Cycle.py';r=runpy.run_path(str(source));g=r['make_frame'].__globals__
 pair=C/'motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification';reader=C/'asset-tool-stable-execution-20261026/prepared-shared233-r2/public/tools/asset-reference-pipeline/decoder/FmdlReader.py';geo=r['read_meshes'](pair,reader)
 bm=json.loads((B/'PACKED-KICK-SHOES.PRIVATE.json').read_bytes());am=json.loads((A/'PACKED-KICK-CANDIDATE.PRIVATE.json').read_bytes());br={x['name']:x for x in bm['records']};ar={x['name']:x for x in am['records']}
 def read(folder,row,kind,width):
  p=folder/(row['name']+'.'+kind+'.f32');assert sha(p)==row['worldSha256'if kind=='world'else'sampleSha256']
  return np.fromfile(p,dtype='<f4').reshape((row['samples'],)+width)[::4].astype(float)
 roles=[]
 for prefix in('kick','fall'):
  parts=[read(B,br[prefix+'_'+name],'world',(96,7))for name in('strike','watch','rise','return')]
  roles.append(np.concatenate([x[:-1]for x in parts]+[parts[-1][-1:]]))
 before=np.stack(roles);before[1,:,:,0]-=1.1150248461840442;before[1,:,:,2]+=2.0579388732688373
 after=before.copy();after[0,:319]=read(A,ar['kick_strike'],'world',(96,7));assert before.shape==(2,967,96,7)
 variants=[before,after];points=np.concatenate([x[...,:3].reshape(-1,3)for x in variants]);centre=(points.min(0)+points.max(0))/2
 yaw=math.radians(35);view=r['unit']([math.sin(yaw),.22,math.cos(yaw)]);right=r['unit'](np.cross([0,1,0],view));up=r['unit'](np.cross(view,right));cam=np.asarray([right,up,view]).T
 projected=(points-centre)@cam;scale=min(650/np.ptp(projected[:,0]),305/np.ptp(projected[:,1]))*.9
 def project(xyz,ignored):
  v=(xyz-centre)@cam;return np.rint(v[:,:2]*[scale,-scale]+[360,207]).astype(int),v[:,2]
 g['project']=project;background=r['backdrop'](cam)
 font=ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',20);small=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',15)
 # Actual soles define fixed crops. No moving camera can conceal shoe travel.
 sole_before=read(B,br['kick_strike'],'soles',(2,142,3));sole_after=read(A,ar['kick_strike'],'soles',(2,142,3))
 crops={}
 for label,side,a,b in [('left',0,104,184),('right',1,70,130)]:
  p=np.concatenate([x[a:b+1,side].reshape(-1,3)for x in(sole_before,sole_after)]);xy,_=project(p,cam);lo=xy.min(0);hi=xy.max(0)
  crops[label]=(max(0,int(lo[0])-22),max(37,int(lo[1])-34),min(720,int(hi[0])+23),min(373,int(hi[1])+25))
 def panel(data,f):
  im=r['make_frame'](data[:,f],*geo,cam,background,f);draw=ImageDraw.Draw(im)
  draw.rectangle((0,0,720,36),fill=(25,32,38));draw.rectangle((0,373,720,404),fill=(25,32,38))
  draw.text((10,7),'Ordinary DD / stock-derived paired kick',font=font,fill=(242,244,240));draw.text((10,380),'Owned-mesh reconstruction; chosen30Hz; not native gameplay',font=small,fill=(225,230,225));return im
 def board(f,crop):
  im=Image.new('RGB',(1440,690),(18,24,29));draw=ImageDraw.Draw(im)
  used=('right'if f<124 else'left')if crop=='auto'else crop
  for col,data in enumerate(variants):
   p=panel(data,f);im.paste(p,(720*col,35));detail=ImageOps.contain(p.crop(crops[used]),(720,220),Image.Resampling.LANCZOS);letterbox=Image.new('RGB',(720,220),(18,24,29));letterbox.paste(detail,((720-detail.width)//2,(220-detail.height)//2));im.paste(letterbox,(720*col,439))
   draw.text((720*col+10,8),'Current packed source'if col==0 else'R2: supported plants / original airborne strike',font=font,fill=(245,245,240))
  draw.text((10,664),f'Interval{f} / {f/30:.3f}s | full-speed selected clock | uniform-scale '+used+'-shoe detail | no root/partner/strike timing change',font=small,fill=(225,230,225));return im
 outputs=[]
 def encode(label,indices,fps,crop):
  movie=out/(label+'.mp4');gifs=[]
  with av.open(str(movie),'w',options={'movflags':'+faststart'})as dest:
   stream=dest.add_stream('libx264',rate=Fraction(fps,1));stream.width=1440;stream.height=690;stream.pix_fmt='yuv420p';stream.codec_context.thread_count=1;stream.options={'crf':'18','preset':'fast'}
   for i,f in enumerate(indices):
    assert time.monotonic()-start<300,'Finite300s single-CPU render bound'
    image=board(f,crop)
    if i%2==0:gifs.append(image.resize((480,230),Image.Resampling.LANCZOS))
    for packet in stream.encode(av.VideoFrame.from_image(image)):dest.mux(packet)
   for packet in stream.encode():dest.mux(packet)
  gif=out/(label+'.titled.gif');duration=2000/fps;gifs[0].save(gif,save_all=True,append_images=gifs[1:],duration=[round((i+1)*duration)-round(i*duration)for i in range(len(gifs))],loop=0,optimize=False)
  thumb=out/(label+'.thumbnail.png');gifs[len(gifs)//2].save(thumb)
  with av.open(str(movie))as video:pts=[f.pts for f in video.decode(video=0)]
  assert len(pts)==len(indices)and pts==sorted(set(pts))
  outputs.append({'label':label,'first':indices[0],'last':indices[-1],'displayFps':fps,'sampleStride':indices[1]-indices[0],'fullSpeedAtSelected30Hz':True,'crop':crop,'frames':len(indices),'movie':{'path':str(movie),'sha256':sha(movie),'bytes':movie.stat().st_size},'gif':{'path':str(gif),'sha256':sha(gif),'bytes':gif.stat().st_size}});print('CLOSED_VIDEO',label,flush=True)
 stills=[]
 for f in(80,96,106,114,117,120,124,136,142,164,166,170,184):
  image=board(f,'right'if f<118 else'left');image.save(out/'titled'/f'{f:04}.png');image.crop((0,72,1440,408)).save(out/'clean'/f'{f:04}.png');stills.append(image.resize((720,345),Image.Resampling.LANCZOS))
 sheet=Image.new('RGB',(1440,345*((len(stills)+1)//2)),(18,24,29))
 for i,image in enumerate(stills):sheet.paste(image,((i%2)*720,(i//2)*345))
 sheet.save(out/'Kick-R2-contact-sheet.png')
 encode('Full-kick-and-walked-return-before-after',list(range(0,967,2)),15,'auto')
 encode('Left-support-full-speed-104-184',list(range(104,185)),30,'left')
 encode('Right-step-and-preparation-full-speed-70-130',list(range(70,131)),30,'right')
 receipt={'status':'RENDERED_NOT_NATIVE','sourceRenderer':str(source),'sourceRendererSha256':sha(source),'fmdlReader':str(reader),'fmdlReaderSha256':sha(reader),'inputManifests':[{'path':str(p),'sha256':sha(p)}for p in(B/'PACKED-KICK-SHOES.PRIVATE.json',A/'PACKED-KICK-CANDIDATE.PRIVATE.json')],'referenceStationDelta':[-1.1150248461840442,0,2.0579388732688373],'allAnimationsForward':True,'noTimeReversal':True,'noSpeedRetiming':True,'roleAndPhaseJoins':'Exact decoded unchanged endpoints from closed kick audit and candidate104..184 proof; no native blending acceptance','insetUniformScale':True,'insetMethod':'Pillow ImageOps.contain with centered letterbox; original aspect preserved; no stretch','nativeCropPixels':crops,'clips':outputs,'contactSheet':{'path':str(out/'Kick-R2-contact-sheet.png'),'sha256':sha(out/'Kick-R2-contact-sheet.png')},'elapsedSeconds':time.monotonic()-start,'limits':'Ordinary owned DD mesh/rig with reference same-package heads/colors; no native materials/cloth/FOVA/physics, gameplay, action anchoring or actual engine timing proof.'}
 with(out/'VISUAL-R2.PRIVATE.json').open('x',encoding='utf-8')as f:json.dump(receipt,f,indent=2)
 print('RENDER_EXIT',sha(out/'VISUAL-R2.PRIVATE.json'),flush=True)
if __name__=='__main__':main()
