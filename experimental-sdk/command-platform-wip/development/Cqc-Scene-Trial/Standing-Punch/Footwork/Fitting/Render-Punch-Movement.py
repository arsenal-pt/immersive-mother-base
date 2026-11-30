"""Continuous private before/after plus quarter-sample contact views, CPU only.

The complete round uses the chosen30-interval/s clock. Detail views explicitly
show four-times-slower quarter samples. This never changes a game motion or clock.
"""
from pathlib import Path
import sys,os
H=Path(__file__).resolve().parent
TAIL=r'''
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
'''
def main():
 candidate=sys.argv[1]
 assert candidate in('fit-r7','fit-r4')
 s=(H/'Render-Punch-Comparison.py').read_text().replace("out=H/('visual-before'if before_only else'visual')","out=H/('visual-before'if before_only else'visual-movement')").replace("else'fit-r3/positions'","else'"+candidate+"/positions'")
 s=s.replace('for i in (41,50,56,117,120,123):','for i in (41,50,56,117,120,123,137,139,140,143,145):').replace('(1440,684)','(1440,228*((len(stills)+1)//2))')
 marker=" movie=out/'Standing-punch-corrected-role-cycle.mp4'"
 assert s.count(marker)==1;s=s[:s.index(marker)]+TAIL
 p=H/'Render-Punch-Movement-generated.py'
 with p.open('x',encoding='utf8')as f:f.write(s)
 for key in('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[key]='1'
 exec(compile(s,str(p),'exec'),{'__name__':'__main__','__file__':str(p)})
if __name__=='__main__':main()
