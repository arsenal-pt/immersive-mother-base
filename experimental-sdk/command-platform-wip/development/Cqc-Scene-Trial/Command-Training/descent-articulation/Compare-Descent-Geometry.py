"""Small retained-mesh visual comparison and support/contact measurements. No Blender or game."""
from pathlib import Path
import hashlib,json,math,runpy,sys
import numpy as np
from PIL import Image,ImageDraw,ImageFont
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main(pair,reader,parent,out):
 helper=runpy.run_path(str(parent/"Review-Falling-Leg-Triangles-R2.py"));meshes=helper["load_body"](pair,reader)
 paths=[parent/"solve-r3/TWO-ROUND-WORLD.f32",parent/"passive-ankle/solve/TWO-ROUND-WORLD.f32",out/"SMOOTH-CANDIDATE-WORLD.f32"]
 worlds=[np.fromfile(p,dtype="<f4").reshape(2,1933,96,7).astype(float) for p in paths]
 footlib=runpy.run_path(str(parent/"passive-ankle/Screen-Passive-Ankle.py"))
 font=ImageFont.load_default(size=16);small=ImageFont.load_default(size=13)
 def skin(pose):
  q=pose[:,3:].copy();q/=np.linalg.norm(q,axis=1,keepdims=True);allmeshes=[]
  for mesh in meshes:
   ix=mesh["target"];v=q[ix,:3];qw=q[ix,3:4];local=mesh["local"];t=2*np.cross(v,local)
   pts=((local+qw*t+np.cross(v,t)+pose[ix,:3])*mesh["w"][...,None]).sum(axis=1)
   allmeshes.append(pts)
  return allmeshes
 def basis(az,elev):
  v=np.array([math.cos(elev)*math.sin(az),math.sin(elev),math.cos(elev)*math.cos(az)])
  r=np.cross([0.,1.,0.],v);r/=np.linalg.norm(r);u=np.cross(v,r);return r,u,v
 def render(poses,w=512,h=340,az=.8,elev=.22,center=None,close=False):
  bodies=[skin(pose) for pose in poses]
  if close:
   center=poses[1][19,:3].copy();center[1]=.10
   r=poses[1][20,:3]-poses[1][19,:3];r[1]=0;r/=np.linalg.norm(r);u=np.array([0.,1.,0.]);v=np.cross(r,u)
   span=(.50,.34)
  else:r,u,v=basis(az,elev);center=np.array([-.25,.68,.70]);span=(3.35,2.28)
  # Keep variant camera identical: ankle and toe pivots are the same in every candidate.
  if close:
   r=worlds[0][1,current-2251,20,:3]-worlds[0][1,current-2251,19,:3];r[1]=0;r/=np.linalg.norm(r);v=np.cross(r,u)
  scale=min((w-20)/span[0],(h-42)/span[1])
  def project(x):
   z=x-center;return np.stack([w/2+(z@r)*scale,h/2-(z@u)*scale],axis=-1)
  image=Image.new("RGB",(w,h),(245,247,249));draw=ImageDraw.Draw(image)
  for x in np.arange(-2,2.5,.5):
   line=project(np.array([[x,0,-1.5],[x,0,3.0]]));draw.line([tuple(a) for a in line],fill=(205,211,218))
  for z in np.arange(-1.5,3.1,.5):
   line=project(np.array([[-2,0,z],[2,0,z]]));draw.line([tuple(a) for a in line],fill=(205,211,218))
  triangles=[];colors=[];depth=[]
  for person,(body,pose) in enumerate(zip(bodies,poses)):
   for mesh,pts in zip(meshes,body):
    faces=np.asarray(mesh["faces"],int)
    if close:
     wt=(np.isin(mesh["target"],(18,19,20))*mesh["w"]).sum(axis=1)
     faces=faces[(wt[faces]>=.15).any(axis=1)]
     if person==0:continue
    tris=pts[faces];norm=np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0]);norm/=np.maximum(np.linalg.norm(norm,axis=1,keepdims=True),1e-12)
    light=np.array([.3,.8,.4]);shade=.50+.45*np.abs(norm@light/np.linalg.norm(light))
    base=np.array([174,109,64] if person==0 else [52,112,191])
    rgb=np.clip(shade[:,None]*base,0,255).astype(np.uint8)
    triangles.extend(project(tris));colors.extend(rgb.tolist());depth.extend((tris.mean(axis=1)-center)@v)
  for k in np.argsort(depth):draw.polygon([tuple(a) for a in triangles[k]],fill=tuple(colors[k]))
  if close:
   floor=project(np.array([center+np.array([-1.,-.10,0]),center+np.array([1.,-.10,0])]))
   # World floor is y=0; horizontal screen line follows the zero-elevation diagnostic.
   yy=h/2+center[1]*scale;draw.line([(0,yy),(w,yy)],fill=(30,30,30),width=2)
   foot=footlib["feet"](meshes,poses[1])
   selected=foot[foot[:,1]<-.0025]
   for pt in project(selected):draw.ellipse((pt[0]-2,pt[1]-2,pt[0]+2,pt[1]+2),fill=(230,35,35))
  return image
 # Full-character source context, two fixed cameras, no altered variants.
 context=Image.new("RGB",(1024,5*370),(255,255,255));draw=ImageDraw.Draw(context)
 global current
 for row,current in enumerate((2390,2404,2417,2434,2460)):
  poses=worlds[0][:,current-2251]
  for col,az in enumerate((.8,2.37)):
   context.paste(render(poses,az=az),(col*512,row*370+28))
  draw.text((8,row*370+5),f"p51_010040 | source {current} | exact DDS3, receiver blue / kicker brown | reference deck y=0",fill="black",font=font)
 context.save(out/"SOURCE-SUPPORT-TWO-VIEW.png")
 # Small diagnostic showing the actual boot surface relative to the same floor.
 images=[];records=[];variants=("Exact source","Decoded 8-degree","Smooth ankle + toe (unpacked)")
 for current in (2412,2417,2425,2434,2440,2451,2459,2470):
  board=Image.new("RGB",(1536,374),(255,255,255));dr=ImageDraw.Draw(board)
  for col,world in enumerate(worlds):
   poses=world[:,current-2251];image=render(poses,close=True);board.paste(image,(col*512,30))
   sole=float(footlib["feet"](meshes,poses[1])[:,1].min())
   dr.text((col*512+7,4),f"{variants[col]} | {current} | sole {sole*1000:+.2f} mm",fill="black",font=small)
  images.append(board)
  records.append(dict(source=current,soleMillimetres=[float(footlib["feet"](meshes,a[1,current-2251])[:,1].min()*1000) for a in worlds]))
 selected=[1,3,5,7];sheet=Image.new("RGB",(1536,374*len(selected)),(255,255,255))
 for row,ix in enumerate(selected):sheet.paste(images[ix],(0,row*374))
 sheet.save(out/"BOOT-GEOMETRY-COMPARISON.png")
 durations=[max(100,int((b-a)/30*1000)) for a,b in zip((2412,2417,2425,2434,2440,2451,2459,2470),(2417,2425,2434,2440,2451,2459,2470,2476))]
 images[0].save(out/"010040-receiver-descent-comparison.titled.gif",save_all=True,append_images=images[1:],duration=durations,loop=0)
 # Material-point displacement where the source boot was at/below6mm above the reference deck.
 support=[]
 for source in (2390,2395,2404,2412,2417,2425,2430,2434,2440,2451,2459,2470):
  f=source-2251;pose=worlds[0][1,f];clouds=[footlib["feet"](meshes,a[1,f]) for a in worlds]
  near=clouds[0][:,1]<=.006
  row=dict(source=source,pelvisY=float(pose[0,1]),pelvisDistanceToFootXZ={},originalNearDeckVertexCount=int(near.sum()),variants=[])
  # The mean boot positions are proxies only, not a force-plate or COM estimate.
  for side,bones in (("right",(19,20)),("left",(15,16))):
   centre=pose[list(bones),:3].mean(axis=0)
   row["pelvisDistanceToFootXZ"][side]=float(np.linalg.norm((pose[0,:3]-centre)[[0,2]]))
  for label,cloud in zip(variants,clouds):
   row["variants"].append(dict(label=label,sole=float(cloud[:,1].min()),
    maxOriginalNearDeckVertexXZChange=float(np.linalg.norm((cloud-clouds[0])[:,[0,2]][near],axis=1).max()) if near.any() else None,
    lowestOriginalVertexXZChange=float(np.linalg.norm((cloud-clouds[0])[np.argmin(clouds[0][:,1]),[0,2]]))))
  support.append(row)
 result=dict(status="REFERENCE_GEOMETRY_AND_SOURCE_SUPPORT_RECORDED",supportEvidence=support,visualSoleComparisons=records,
  camera="Fixed orthographic geometry diagnostics; full source context uses two cameras. No engine render or textures.",
  floor="Reference plane y=0 from the retained station/ready calibration; native collision not measured.",
  anatomicalQualification="Only right foot19/toe20 changes; other94 bones/shin/pivot and main strike through2411 unchanged.",
  forceQualification="No force or load tracks: contact/height/velocity/pelvis projection are kinematic support clues, not measured weight.",
  poseSources=[dict(path=str(p),sha256=sha(p)) for p in paths],nativeGameplay=False,newCandidatePacked=False)
 with (out/"VISUAL-AND-SUPPORT.PRIVATE.json").open("x",encoding="utf8") as f:json.dump(result,f,indent=2)
 print(json.dumps(result))
if __name__=="__main__":main(*(Path(v) for v in sys.argv[1:]))
