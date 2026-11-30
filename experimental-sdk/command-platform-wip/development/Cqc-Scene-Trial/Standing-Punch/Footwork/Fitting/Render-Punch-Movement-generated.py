"""CPU-only actual DD-mesh comparison and reciprocal cycle; no game or editor.

Uses the retained tested FMDL skinning functions. Uniform colors and same-package
heads are reference appearances; this does not reproduce native materials/FOVA.
"""
from pathlib import Path
from fractions import Fraction
import hashlib,json,math,runpy,time,sys
import numpy as np
from PIL import Image,ImageDraw,ImageFont
import av
H=Path(__file__).resolve().parent;C=H.parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
 before_only='--before-only'in sys.argv
 start=time.monotonic();out=H/('visual-before'if before_only else'visual-movement');out.mkdir();clean=out/'clean';clean.mkdir();titled=out/'titled';titled.mkdir()
 source=C/'imb-counter-pair-loop-20261119/Render-Counter-Cycle.py';r=runpy.run_path(str(source));g=r['make_frame'].__globals__
 pair=C/'motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification'
 reader=C/'asset-tool-stable-execution-20261026/prepared-shared233-r2/public/tools/asset-reference-pipeline/decoder/FmdlReader.py'
 geo=r['read_meshes'](pair,reader)
 paths=[H/'packed/positions',H/('packed/positions'if before_only else'fit-r7/positions')];poses=[]
 for folder in paths:
  manifest=json.loads((folder/'PACKED-PUNCH-SHOES.PRIVATE.json').read_bytes());rows={x['name']:x for x in manifest['records']};roles=[]
  for name in ['drill_lead','drill_partner']:
   p=folder/(name+'.world.f32');assert sha(p)==rows[name]['worldSha256'];roles.append(np.fromfile(p,dtype='<f4').reshape(1217,96,7)[::4].astype(float))
  poses.append(np.stack(roles))
 pivot=poses[0][1,0,0,:3].copy();pivot[1]=0
 def mirrored(p):
  q=p.copy();q[...,0]=pivot[0]-p[...,0];q[...,2]=pivot[2]-p[...,2]
  q[...,3]=p[...,5];q[...,4]=p[...,6];q[...,5]=-p[...,3];q[...,6]=-p[...,4];return q
 cycles=[]
 for first in poses:
  second=mirrored(first[::-1]);cycles.append(np.concatenate((first,np.repeat(first[:,-1:],6,axis=1),second[:,1:],np.repeat(second[:,-1:],6,axis=1)),axis=1))
 assert cycles[0].shape==cycles[1].shape==(2,621,96,7)
 # Preserve all actual decoder samples, in one common physical station frame.
 np.savez_compressed(out/'PUNCH-CYCLES.PRIVATE.npz',before=cycles[0],after=cycles[1])
 cams=[];points=np.concatenate([x[...,:3].reshape(-1,3)for x in cycles]);centre=(points.min(0)+points.max(0))/2
 for yaw in (35,125):
  a=math.radians(yaw);view=r['unit']([math.sin(a),.22,math.cos(a)]);right=r['unit'](np.cross([0,1,0],view));up=r['unit'](np.cross(view,right));cam=np.asarray([right,up,view]).T
  projected=(points-centre)@cam;scale=min(650/max(.1,np.ptp(projected[:,0])),305/max(.1,np.ptp(projected[:,1])))
  cams.append((cam,scale*.9))
 def camera(cam,scale):
  def project(xyz,ignored):
   v=(xyz-centre)@cam;return np.rint(v[:,:2]*[scale,-scale]+[360,207]).astype(int),v[:,2]
  g['project']=project;return r['backdrop'](cam)
 font=ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',20);small=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',15)
 def image(pose,frame,view):
  cam,scale=cams[view];bg=camera(cam,scale);im=r['make_frame'](pose,*geo,cam,bg,frame)
  draw=ImageDraw.Draw(im);draw.rectangle((0,0,720,36),fill=(25,32,38));draw.rectangle((0,373,720,404),fill=(25,32,38))
  draw.text((10,7),'Standing punch / ordinary DD mesh / view '+str(view+1),font=font,fill=(242,244,240))
  draw.text((10,380),'Reconstructed packed motion; fixed deck; not native gameplay',font=small,fill=(220,224,220));return im
 # Two source windows where the old level material patch translated coherently.
 stills=[]
 for i in (41,50,56,117,120,123,137,139,140,143,145):
  board=Image.new('RGB',(1440,456),(18,24,29));draw=ImageDraw.Draw(board)
  for col,label in enumerate(('Before: source-derived shoes','Before: second camera'if before_only else'After: authored forward foot placements')):
   im=image(poses[col][:,i],i,col if before_only else 0);board.paste(im,(720*col,35));draw.text((col*720+10,8),label,font=font,fill=(245,245,241))
  draw.text((10,438),f'Encoded interval {i} | unchanged root, upper body, key clock, and walking return',font=small,fill=(226,230,226))
  board.save(out/f'Punch-before-after-{i:03}.png');stills.append(board.resize((720,228),Image.Resampling.LANCZOS))
 sheet=Image.new('RGB',(1440,228*((len(stills)+1)//2)))
 for n,im in enumerate(stills):sheet.paste(im,((n%2)*720,(n//2)*228))
 sheet.save(out/'Punch-before-after-contact-sheet.png')
 if before_only:
  (out/'BEFORE-VISUAL.PRIVATE.json').write_text(json.dumps({'nativeGameplay':False,'inputManifest':sha(paths[0]/'PACKED-PUNCH-SHOES.PRIVATE.json'),'intervals':[41,50,56,117,120,123],'views':2,'source':str(source),'sourceSha256':sha(source),'elapsedSeconds':time.monotonic()-start},indent=2),encoding='utf8');return

 quarter=[]
 for folder in paths:
  m=json.loads((folder/'PACKED-PUNCH-SHOES.PRIVATE.json').read_bytes());rows={x['name']:x for x in m['records']};actors=[]
  for name in('drill_lead','drill_partner'):
   p=folder/(name+'.world.f32');assert sha(p)==rows[name]['worldSha256'];actors.append(np.fromfile(p,dtype='<f4').reshape(1217,96,7).astype(float))
  quarter.append(np.stack(actors))
 # A fixed lower-leg crop retains a deck reference and both actors, without moving their poses.
 cam,scale=cams[0];camera(cam,scale)
 legs=np.concatenate([z[:,:833,[14,15,16,18,19,20],:3].reshape(-1,3)for z in quarter]);px,_=g['project'](legs,cam)
 lo,hi=px.min(0),px.max(0);crop=(max(0,int(lo[0])-18),max(37,int(lo[1])-20),min(720,int(hi[0])+19),min(373,int(hi[1])+20))
 records=[]
 def encode(label,indices,mode,rate):
  movie=out/(label+'.mp4');boards=[];size=(1440,690)
  with av.open(str(movie),'w',options={'movflags':'+faststart'})as dest:
   stream=dest.add_stream('libx264',rate=rate);stream.width,stream.height=size;stream.pix_fmt='yuv420p';stream.codec_context.thread_count=1;stream.options={'crf':'18','preset':'fast'}
   for index in indices:
    assert time.monotonic()-start<240,'Finite240s single-CPU movement-render bound'
    number=index/4 if mode=='quarter'else index
    board=Image.new('RGB',size,(18,24,29));draw=ImageDraw.Draw(board)
    for col in(0,1):
     pose=quarter[col][:,index]if mode=='quarter'else cycles[col][:,index]
     im=image(pose,int(number),0);x=720*col
     draw.text((x+10,8),'Original packed parent'if col==0 else'Private corrected candidate / not native',font=font,fill=(245,245,240))
     board.paste(im,(x,35));board.paste(im.crop(crop).resize((720,220),Image.Resampling.LANCZOS),(x,439))
    draw.text((10,664),f'Encoded interval {number:.2f} | '+('quarter-sample diagnostic at4x slower display'if mode=='quarter'else'Complete punch + walked reset + six-interval ready hold; chosen30 intervals/s'),font=small,fill=(224,231,232))
    if number in(41,50,56,117,120,123,137,139,139.75,140,143,145,208,280,304):
     board.save(titled/(label+'-'+str(number).replace('.','_')+'.png'))
     board.crop((0,72,1440,408)).save(clean/(label+'-'+str(number).replace('.','_')+'.png'))
    boards.append(board.resize((720,345),Image.Resampling.LANCZOS))
    for packet in stream.encode(av.VideoFrame.from_image(board)):dest.mux(packet)
   for packet in stream.encode():dest.mux(packet)
  gif=out/(label+'.titled.gif');durations=[round((i+1)*1000/float(rate))-round(i*1000/float(rate))for i in range(len(boards))]
  boards[0].save(gif,save_all=True,append_images=boards[1:],duration=durations,loop=0,optimize=False)
  thumb=out/(label+'.thumbnail.png');boards[len(boards)//2].save(thumb)
  with av.open(str(movie))as video:stamps=[f.pts for f in video.decode(video=0)]
  assert len(stamps)==len(indices)and stamps==sorted(set(stamps))
  records.append({'label':label,'inputMode':mode,'firstEncodedInterval':indices[0]/4 if mode=='quarter'else indices[0],'lastEncodedInterval':indices[-1]/4 if mode=='quarter'else indices[-1],'displayFps':float(rate),'slowDisplayFactor':4 if mode=='quarter'else 1,'frames':len(indices),'movie':{'path':str(movie),'sha256':sha(movie),'bytes':movie.stat().st_size},'gif':{'path':str(gif),'sha256':sha(gif),'bytes':gif.stat().st_size},'thumbnail':str(thumb)})
 encode('Full-punch-walked-reset-before-after',list(range(0,311,2)),'integer',15)
 encode('Lead-original-worst-41-56',list(range(35*4,62*4+1)),'quarter',30)
 encode('Partner-original-worst-117-123',list(range(115*4,125*4+1)),'quarter',30)
 encode('Partner-touchdown-and-lift-137-145',list(range(135*4,147*4+1)),'quarter',30)
 report={'nativeGameplay':False,'candidate':str(paths[1]),'inputManifests':[{'path':str(p/'PACKED-PUNCH-SHOES.PRIVATE.json'),'sha256':sha(p/'PACKED-PUNCH-SHOES.PRIVATE.json')}for p in paths],'renderSource':str(source),'renderSourceSha256':sha(source),'readerSha256':sha(reader),'clips':records,'elapsedSeconds':time.monotonic()-start,'limits':'Reconstructed owned DD geometry; same-package heads/reference colors. Quarter detail is slowed display only, never a changed GANI clock. Native blending, placement, cloth/FOVA and full collision are unproved.'}
 with(out/'MOVEMENT-REVIEW.PRIVATE.json').open('x',encoding='utf8')as f:json.dump(report,f,indent=2)
 print(json.dumps(report,indent=2))
if __name__=='__main__':main()
