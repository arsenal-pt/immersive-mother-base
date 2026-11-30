"""Two fixed, uniform-scale CPU views of actual packed 96-bone DD readback.
Existing stock mesh skinning/triangle renderer only; no editor/native game.
"""
from pathlib import Path
import os,runpy,json,hashlib,math
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
from PIL import Image,ImageDraw,ImageFont
import av
H=Path(__file__).resolve().parent;C=H.parent;out=H/'visual';out.mkdir(exist_ok=False)
source=C/'imb-counter-pair-loop-20261119/Render-Counter-Cycle.py'
assert hashlib.sha256(source.read_bytes()).hexdigest()=='7c63eada6addd64360bfec3ad6e629ea2b12a7d30b07e5ff321d1146aa3a761c'
m=runpy.run_path(str(source));g=m['make_frame'].__globals__
P=C/'motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification';reader=C/'asset-tool-stable-execution-20261026/prepared-shared233-r2/public/tools/asset-reference-pipeline/decoder/FmdlReader.py'
geometry=m['read_meshes'](P,reader)
proof=json.loads((H/'R2-FINAL-REVIEW.PRIVATE.json').read_bytes());profile=json.loads((H/'R2-FINAL-LOCAL.PRIVATE.json').read_bytes());n=profile['frameCount'];cut=profile['sourceFramesInclusive'][1]-402
poses=np.fromfile(H/'R2-FINAL-CYCLE-WORLD.f32',dtype='<f4').reshape(proof['cycleShape'])
font=m['FONT'];title=m['TITLE'];ink=m['INK']
center=np.array([.45,.85,.45]);scale=126.
def project(xyz,cam):
 view=(xyz-center)@cam;return np.rint(view[:,:2]*[scale,-scale]+[360,207]).astype(int),view[:,2]
g['project']=project
cams=[]
for view in [[1,.14,.35],[-.4,.14,1]]:
 view=m['unit'](view);right=m['unit'](np.cross([0,1,0],view));up=m['unit'](np.cross(view,right));cams.append(np.asarray([right,up,view]).T)
backgrounds=[m['backdrop'](cam)for cam in cams]
def draw(i):
 views=[]
 for k,(cam,bg)in enumerate(zip(cams,backgrounds)):
  im=m['make_frame'](poses[:,i],*geometry,cam,bg,i);pen=ImageDraw.Draw(im)
  pen.rectangle((0,0,720,36),fill=(25,32,38));pen.text((10,5),'DD2 / DD3 - R2 forward arm check and walking reset',font=title,fill=ink)
  local=i%n if i<2*n else n;roundnum=1 if i<n else 2
  phase=('Stock source '+str(402+local))if local<=cut else('Authored reset '+str(local-cut)+'/96')
  pen.rectangle((0,373,720,404),fill=(25,32,38));pen.text((10,377),f'{i/30:05.2f}s  Round{roundnum}  {phase}',font=font,fill=ink);pen.text((493,377),f'View{k+1} | private DD readback',font=font,fill=(190,202,204));views.append(im)
 canvas=Image.new('RGB',(1440,404));canvas.paste(views[0],(0,0));canvas.paste(views[1],(720,0));return canvas
selected=[0,14,60,112,152,cut,cut+16,cut+40,cut+72,n,2*n-96,2*n];sheet=Image.new('RGB',(2160,808));stills={}
for j,i in enumerate(selected):
 im=draw(i);stills[i]=im;sheet.paste(im.resize((720,202),Image.Resampling.LANCZOS),((j%3)*720,(j//3)*202))
sheet.save(out/'Arm-check-two-round-contact-sheet.png');draw(14).save(out/'Arm-check-thumbnail.png')
movie=out/'DD2-DD3-arm-check-forward-two-rounds.mp4';gif=[]
with av.open(str(movie),'w',options={'movflags':'+faststart'})as container:
 stream=container.add_stream('libx264',rate=15);stream.width,stream.height=1440,404;stream.pix_fmt='yuv420p';stream.codec_context.thread_count=1;stream.options={'crf':'19','preset':'fast'}
 for i in range(0,2*n,2):
  im=stills.get(i)or draw(i)
  for packet in stream.encode(av.VideoFrame.from_image(im)):container.mux(packet)
  if i%6==0:gif.append(im.crop((0,0,720,404)).convert('P',palette=Image.Palette.ADAPTIVE,colors=128))
 for packet in stream.encode():container.mux(packet)
gif[0].save(out/'DD2-DD3-arm-check-forward-two-rounds.titled.gif',save_all=True,append_images=gif[1:],duration=200,loop=0,optimize=False)
receipt={'type':'Reconstructed private stock-DD preview from independently decoded authored native bodies','curvePoses':2*n+1,'videoFrames':n,'durationSeconds':2*n/30,'fps':15,'worldPoseSource':'R2-FINAL-CYCLE-WORLD.f32','twoFixedCameras':True,'uniformXYScale':True,'nativeGameplayVerified':False,'actionIsUnarmedArmCheckNotDisarm':True,'physicalColours':{'blue':'DD2 actor, check then feed','orange':'DD3 actor, feed then check'},'renderDependency':{'path':str(source),'sha256':hashlib.sha256(source.read_bytes()).hexdigest()},'reader':{'path':str(reader),'sha256':hashlib.sha256(reader.read_bytes()).hexdigest()},'files':{p.name:{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}for p in out.iterdir()if p.is_file()}}
(out/'VISUAL-PROVENANCE.PRIVATE.json').write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt,indent=2))
