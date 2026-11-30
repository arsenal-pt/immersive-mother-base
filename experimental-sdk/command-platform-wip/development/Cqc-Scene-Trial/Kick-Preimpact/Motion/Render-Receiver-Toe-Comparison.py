"""Uniform two-view full-DD before/after: existing source + one private toe edit."""
from pathlib import Path
from fractions import Fraction
import os,json,hashlib,runpy,math,time
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageOps
import av
H=Path(__file__).resolve().parent;C=H.parent
B=C/'imb-kick-swept-20261119/readback/positions';A=H/'toe-clearance-r1/positions'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 begin=time.monotonic();out=H/'visual';out.mkdir()
 assert sha(H/'PREIMPACT-REVIEW.PRIVATE.json')=='646416cf2cb05046d45589deafcee4c65b174c30faea2d145cac1957c1857217'
 oldrow=next(r for r in json.loads((B/'PACKED-KICK-SHOES.PRIVATE.json').read_bytes())['records']if r['name']=='fall_strike')
 newrow=json.loads((A/'PACKED-RECEIVER-TOE.PRIVATE.json').read_bytes())['records'][0]
 leadfolder=C/'imb-kick-pivot-fit-20261119/candidate-r2/positions';leadrow=json.loads((leadfolder/'PACKED-KICK-CANDIDATE.PRIVATE.json').read_bytes())['records'][0]
 def read(folder,row,name,kind,tail,key):
  p=folder/(name+'.'+kind+'.f32');assert sha(p)==row[key]
  return np.fromfile(p,dtype='<f4').reshape((row['samples'],)+tail)[::4].astype(float)
 lead=read(leadfolder,leadrow,'kick_strike','world',(96,7),'worldSha256')
 receivers=[read(folder,row,'fall_strike','world',(96,7),'worldSha256')for folder,row in [(B,oldrow),(A,newrow)]]
 shoes=[read(folder,row,'fall_strike','soles',(2,142,3),'sampleSha256')for folder,row in [(B,oldrow),(A,newrow)]]
 for x in receivers+shoes:x[...,0]-=1.1150248461840442;x[...,2]+=2.0579388732688373
 variants=[np.stack([lead,x])for x in receivers]
 p=C/'imb-counter-pair-loop-20261119/Render-Counter-Cycle.py';assert sha(p)=='7c63eada6addd64360bfec3ad6e629ea2b12a7d30b07e5ff321d1146aa3a761c'
 renderer=runpy.run_path(str(p));g=renderer['make_frame'].__globals__
 geometry=renderer['read_meshes'](C/'motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification',C/'asset-tool-stable-execution-20261026/prepared-shared233-r2/public/tools/asset-reference-pipeline/decoder/FmdlReader.py')
 points=np.concatenate([x[:,110:146,:,:3].reshape(-1,3)for x in variants]);centre=(points.min(0)+points.max(0))/2
 cameras=[]
 for degrees in [35,125]:
  yaw=math.radians(degrees);v=renderer['unit']([math.sin(yaw),.22,math.cos(yaw)]);right=renderer['unit'](np.cross([0,1,0],v));up=renderer['unit'](np.cross(v,right));matrix=np.asarray([right,up,v]).T
  projection=(points-centre)@matrix;scale=min(650/np.ptp(projection[:,0]),305/np.ptp(projection[:,1]))*.86;cameras.append((matrix,scale))
 def project(xyz,view):
  m,scale=cameras[view];q=(xyz-centre)@m
  return np.rint(q[:,:2]*[scale,-scale]+[360,207]).astype(int),q[:,2]
 crops=[]
 for view in [0,1]:
  xy,_=project(np.concatenate([x[110:146,1].reshape(-1,3)for x in shoes]),view);lo,hi=xy.min(0),xy.max(0)
  crops.append((max(0,int(lo[0])-24),max(37,int(lo[1])-28),min(720,int(hi[0])+25),min(373,int(hi[1])+24)))
 font=ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',19);small=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',15)
 def board(frame):
  canvas=Image.new('RGB',(1440,1248),(18,24,29));draw=ImageDraw.Draw(canvas)
  draw.text((10,5),f'Receiver toe sweep | interval{frame} / scene{2251+frame} | forward30Hz reference | orange receiver, blue lead',font=font,fill=(242,244,240))
  for variant in [0,1]:
   for view in [0,1]:
    m,_=cameras[view];g['project']=lambda xyz,ignored,v=view:project(xyz,v)
    image=renderer['make_frame'](variants[variant][:,frame],*geometry,m,renderer['backdrop'](m),frame)
    pen=ImageDraw.Draw(image);pen.rectangle((0,0,720,36),fill=(25,32,38));pen.rectangle((0,373,720,404),fill=(25,32,38))
    label='BEFORE: current stock receiver'if variant==0 else 'AFTER: authored +40mm peak clearance'
    pen.text((10,6),label+f' / view{view+1}',font=font,fill=(242,244,240));pen.text((10,379),'Same root/heading/upper contact, left support and clocks',font=small,fill=(224,230,225))
    x,y=variant*720,30+view*600;canvas.paste(image,(x,y))
    detail=ImageOps.contain(image.crop(crops[view]),(720,160),Image.Resampling.LANCZOS);letterbox=Image.new('RGB',(720,160),(18,24,29));letterbox.paste(detail,((720-detail.width)//2,(160-detail.height)//2));canvas.paste(letterbox,(x,y+410))
  draw.text((10,1224),'Owned DD mesh / reference plane / uniform shoe scale / isolated packed edit; no native floor, force or collision acceptance',font=small,fill=(224,230,225))
  return canvas
 movie=out/'Receiver-preimpact-toe-before-after-110-145.mp4';gif_frames=[]
 with av.open(str(movie),'w',options={'movflags':'+faststart'})as dst:
  stream=dst.add_stream('libx264',rate=Fraction(30,1));stream.width=1440;stream.height=1248;stream.pix_fmt='yuv420p';stream.codec_context.thread_count=1;stream.options={'crf':'18','preset':'fast'}
  for i,frame in enumerate(range(110,146)):
   assert time.monotonic()-begin<180,'Finite single-CPU180s preview bound'
   image=board(frame)
   if frame in [110,116,122,125,128,136,142,145]:image.save(out/f'frame-{frame:04}.png')
   if i%2==0:gif_frames.append(image.resize((480,416),Image.Resampling.LANCZOS))
   for packet in stream.encode(av.VideoFrame.from_image(image)):dst.mux(packet)
  for packet in stream.encode():dst.mux(packet)
 gif=out/'Receiver-preimpact-toe-before-after-110-145.titled.gif';gif_frames[0].save(gif,save_all=True,append_images=gif_frames[1:],duration=[round((i+1)*2000/30)-round(i*2000/30)for i in range(len(gif_frames))],loop=0,optimize=False);gif_frames[len(gif_frames)//2].save(out/'Receiver-preimpact-toe-before-after.thumbnail.png')
 with av.open(str(movie))as video:pts=[f.pts for f in video.decode(video=0)]
 assert len(pts)==36 and pts==sorted(set(pts))
 result={'status':'PRIVATE_TWO_VIEW_BEFORE_AFTER_CLOSED','first':110,'last':145,'frames':36,'fps':30,'forwardOnly':True,'uniformScale':True,'roleColours':{'receiver':'orange','lead':'blue'},'crops':crops,'elapsedSeconds':time.monotonic()-begin,'files':{p.name:{'bytes':p.stat().st_size,'sha256':sha(p)}for p in out.iterdir()if p.is_file()},'limitations':'Offline skinned same-game model and reference plane; no native playback/force/cloth/full collision proof.'}
 with(out/'VISUAL-PREIMPACT.PRIVATE.json').open('x',encoding='utf-8')as f:json.dump(result,f,indent=2)
 print(json.dumps({'elapsedSeconds':result['elapsedSeconds'],'movie':str(movie),'movieSHA256':sha(movie),'visualReceiptSHA256':sha(out/'VISUAL-PREIMPACT.PRIVATE.json')},indent=2))
if __name__=='__main__':main()
