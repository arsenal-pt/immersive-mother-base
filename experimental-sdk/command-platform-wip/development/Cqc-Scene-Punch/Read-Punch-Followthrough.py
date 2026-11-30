"""Measure whether the original recoil returns to the standing marks and inspect the answering arm movement."""
from pathlib import Path
import hashlib
import importlib.util
import json
import math
import sys

import numpy as np
from mathutils import Vector

pair,prior,output=map(Path,sys.argv[sys.argv.index("--")+1:])
if output.exists():
    raise FileExistsError(output)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
reader=pair/"render_dds3_pair_r2.py"
source=prior/"PAIR-2026-2304.PRIVATE.json"
if sha(reader)!="acb130a1c22acf109b974dc2e9084a6301894e92706422180a3979cf355c21ea" or sha(source)!="3b15ff1d38f572d74cff22a978b2808f73198f4da0572abc585fb8717350872d":
    raise ValueError("The two-actor source or pose reader changed.")
spec=importlib.util.spec_from_file_location("dd_pose",reader)
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
m.p=json.loads(source.read_bytes())
if m.p["tracks"]!={"HM_dds3_main0_demo1":{"skel":23,"move":25},"HM_dds3_main0_demo10":{"skel":26,"move":28}}:
    raise ValueError("The paired scene actors changed.")
binding=json.loads((pair/"soldier2-binding/inverse-controls/PAIRED-RIG-PARENT-CONTROLS.PRIVATE.json").read_bytes())
assert binding["boneChains"]["RIG_SKL_020_RSHLD"]["bodyJointIndices"]==[10,11,12]
fingers=[(37,38,39),(40,41,42),(43,44,45),(47,48,49),(50,51,52)]
assert all(m.bind[b]["parentIndex"]==a for chain in fingers for a,b in zip(chain,chain[1:]))


def planar(a,b):
    return math.hypot(float(a[0]-b[0]),float(a[2]-b[2]))


def bend(points,chain):
    a,b,c=[np.asarray(points[i]) for i in chain]
    u,v=b-a,c-b
    return math.degrees(math.acos(float(np.clip(np.dot(u,v)/(np.linalg.norm(u)*np.linalg.norm(v)),-1,1))))


tracks=((23,25),(26,28))  # DD1, then DD10
original=[m.pose(*tr,2096,"offsets")[2] for tr in tracks]
metrics={}
for frame in range(2157,2305):
    blue,orange=[m.pose(*tr,frame,"offsets") for tr in tracks]
    q1,q10=blue[1],orange[1]
    metrics[frame]=dict(dd1FromMark=planar(blue[2],original[0]),dd10FromMark=planar(orange[2],original[1]),
        planarSpacing=planar(blue[2],orange[2]),dd10WristToDd1Head=float(np.linalg.norm(q10[12]-q1[4])),
        dd10WristToDd1UpperTorso=float(np.linalg.norm(q10[12]-q1[3])),
        dd10RightWrist=list(map(float,q10[12])),dd1UpperTorso=list(map(float,q1[3])),
        dd1Head=list(map(float,q1[4])),dd10DigitBends=[bend(q10,c) for c in fingers])
best=min(metrics,key=lambda i:max(metrics[i]["dd1FromMark"],metrics[i]["dd10FromMark"]))
view_frames=[2157,2180,2215,2236,2240,2245,2250,2255,2260,2272,2280,2294,2304]
hand_frames=[2245,2248,2250,2252,2255]
scene=m.scene_reset();scene.render.resolution_x=480;scene.render.resolution_y=348
body=m.load_skinned("dds3_main0_def.fmdl")
faces=[m.load_skinned("cm_m0_head0_v009_cov.fmdl"),m.load_skinned("cm_m0_head0_v011_cov.fmdl")]
actors=[]
for index,((sk,mv),face,color) in enumerate(zip(tracks,faces,[(.31,.54,.73),(.74,.48,.26)])):
    meshes=[]
    for model_number,model in enumerate((body,face)):
        for number,mesh in enumerate(model["meshes"]):
            meshes.append((mesh,m.add_mesh(f"follow_{index}_{model_number}_{number}",mesh,color if model_number==0 else (.72,.58,.48))))
    actors.append(dict(skel=sk,move=mv,meshes=meshes))
bounds=[item for frame in view_frames for item in m.apply_frame(actors,frame,"offsets")]
low=np.min([item["min"] for item in bounds],axis=0)
high=np.max([item["max"] for item in bounds],axis=0)
def center(v):
    return Vector(m.coords(np.asarray(v)[None,:])[0])
mid=center((high+low)/2)
focus=center((np.array(metrics[2250]["dd10RightWrist"])+metrics[2250]["dd1Head"])/2)
m.plane(mid,float(low[1])-.025)
scale=max(2.8,float(max(high-low))*1.24)
output.mkdir()
files={}
for label,size,direction,focus_point,frames in (
        ("a",scale,(3.3,-6,2.4),mid,view_frames),("b",scale,(-3.3,6,2.),mid,view_frames),
        ("hand-a",.97,(3.3,-6,2.4),focus,hand_frames),("hand-b",.97,(-3.3,6,2.),focus,hand_frames)):
    m.camera(focus_point,direction,size)
    for frame in frames:
        m.apply_frame(actors,frame,"offsets")
        p=output/f"{label}-{frame}.png";scene.render.filepath=str(p)
        m.bpy.ops.render.render(write_still=True)
        files[p.name]=sha(p)
summary=dict(scene=m.p["scene"],roles={"DD1":list(tracks[0]),"DD10":list(tracks[1])},
    originalMarkFrame=2096,span=[2157,2304],poses=len(metrics),fixedMarkClosestFrame=best,
    fixedMarkClosest=metrics[best],bothWithin20cm=[i for i,r in metrics.items() if max(r["dd1FromMark"],r["dd10FromMark"])<=.2],
    sourceSHA256=sha(source),readerSHA256=sha(reader),originalFingerBends=[bend(m.stock,c) for c in fingers],
    measures=metrics,images=files,sourceFramesPerSecond=None,
    proof="Source movement and reconstructed fixed views. Ordinary platform gameplay and hit or attachment events remain unverified.")
(output/"PUNCH-FOLLOWTHROUGH.PRIVATE.json").write_text(json.dumps(summary,separators=(",",":"))+"\n",encoding="utf8")
print("FOLLOWTHROUGH",len(metrics),"poses",len(files),"views","closest",best,flush=True)
