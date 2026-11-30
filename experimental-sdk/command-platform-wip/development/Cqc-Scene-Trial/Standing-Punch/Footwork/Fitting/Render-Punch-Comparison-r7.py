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
 start=time.monotonic();out=H/('visual-before'if before_only else'visual');out.mkdir();clean=out/'clean';clean.mkdir();titled=out/'titled';titled.mkdir()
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
 for i in (41,50,56,117,120,123):
  board=Image.new('RGB',(1440,456),(18,24,29));draw=ImageDraw.Draw(board)
  for col,label in enumerate(('Before: source-derived shoes','Before: second camera'if before_only else'After: authored forward foot placements')):
   im=image(poses[col][:,i],i,col if before_only else 0);board.paste(im,(720*col,35));draw.text((col*720+10,8),label,font=font,fill=(245,245,241))
  draw.text((10,438),f'Encoded interval {i} | unchanged root, upper body, key clock, and walking return',font=small,fill=(226,230,226))
  board.save(out/f'Punch-before-after-{i:03}.png');stills.append(board.resize((720,228),Image.Resampling.LANCZOS))
 sheet=Image.new('RGB',(1440,684))
 for n,im in enumerate(stills):sheet.paste(im,((n%2)*720,(n//2)*228))
 sheet.save(out/'Punch-before-after-contact-sheet.png')
 if before_only:
  (out/'BEFORE-VISUAL.PRIVATE.json').write_text(json.dumps({'nativeGameplay':False,'inputManifest':sha(paths[0]/'PACKED-PUNCH-SHOES.PRIVATE.json'),'intervals':[41,50,56,117,120,123],'views':2,'source':str(source),'sourceSha256':sha(source),'elapsedSeconds':time.monotonic()-start},indent=2),encoding='utf8');return
 movie=out/'Standing-punch-corrected-role-cycle.mp4';gif=[];selected=list(range(0,621,4))
 with av.open(str(movie),'w',options={'movflags':'+faststart'})as dest:
  stream=dest.add_stream('libx264',rate=Fraction(15,2));stream.width=1440;stream.height=456;stream.pix_fmt='yuv420p';stream.codec_context.thread_count=1;stream.options={'crf':'19','preset':'fast'}
  for i in selected:
   assert time.monotonic()-start<240,'Finite 240s CPU visualization bound'
   raw=Image.new('RGB',(1440,404))
   for vi in (0,1):raw.paste(image(cycles[1][:,i],i,vi),(720*vi,0))
   board=Image.new('RGB',(1440,456),(18,24,29));board.paste(raw,(0,35));draw=ImageDraw.Draw(board)
   phase=i%310;label='Exchange'if phase<208 else'Walking role change'if phase<304 else'Ready hold'
   draw.text((10,8),f'Standing punch | round {min(2,i//310+1)} | {label} | interval {i} | {i/30:.2f}s',font=font,fill=(246,246,242))
   draw.text((10,438),'Forward source-derived strikes; authored foot placements and walking return; private two-view reconstruction',font=small,fill=(220,226,220))
   if i in (0,48,120,208,280,312,428,516,588,620):raw.save(clean/f'{i:04}.png');board.save(titled/f'{i:04}.png')
   gif.append(board.resize((720,228),Image.Resampling.LANCZOS))
   for packet in stream.encode(av.VideoFrame.from_image(board)):dest.mux(packet)
  for packet in stream.encode():dest.mux(packet)
 gifpath=out/'Standing-punch-corrected-role-cycle.titled.gif';gif[0].save(gifpath,save_all=True,append_images=gif[1:],duration=[133,133,134]*52,loop=0,optimize=False)
 thumb=out/'Standing-punch-corrected-role-cycle.thumbnail.png';gif[30].save(thumb)
 with av.open(str(movie))as video:frames=[f.pts for f in video.decode(video=0)]
 assert len(frames)==len(selected) and frames==sorted(set(frames))
 receipt={'nativeGameplay':False,'renderSource':str(source),'renderSourceSha256':sha(source),'reader':str(reader),'readerSha256':sha(reader),'sampledIntervals':selected,'chosenIntervalsPerSecond':30,'displayFps':7.5,'forwardOnly':True,'unchangedSixIntervalHoldReused':True,'twoRounds':True,'views':2,'elapsedSeconds':time.monotonic()-start,'outputs':{p.name:{'sha256':sha(p),'bytes':p.stat().st_size}for p in [movie,gifpath,thumb,out/'Punch-before-after-contact-sheet.png',out/'PUNCH-CYCLES.PRIVATE.npz']},'limits':'No engine, native placement, FOVA/material, cloth/physics or gameplay timing proof. Tested numeric FMDL mesh skinning is reused; heads are same-package reference appearances.'}
 with(out/'VISUAL-RECEIPT.PRIVATE.json').open('x',encoding='utf8')as f:json.dump(receipt,f,indent=2)
 print(json.dumps(receipt,indent=2))
if __name__=='__main__':main()
