"""Read the right-hand strike candidate from the same two stock DD roles at full body and hand scale."""
import hashlib,json,importlib.util,math,sys
from pathlib import Path
import numpy as np
from mathutils import Vector
pair,work=map(Path,sys.argv[sys.argv.index("--")+1:])
sha=lambda f: hashlib.sha256(f.read_bytes()).hexdigest()
src=pair/"render_dds3_pair_r2.py"
assert sha(src)=="acb130a1c22acf109b974dc2e9084a6301894e92706422180a3979cf355c21ea"
spec=importlib.util.spec_from_file_location("dd_pose",src);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
keys=work/"PAIR-2026-2304.PRIVATE.json"
assert sha(keys)=="3b15ff1d38f572d74cff22a978b2808f73198f4da0572abc585fb8717350872d"
m.p=json.loads(keys.read_bytes())
out=work/"strike-views";out.mkdir(exist_ok=False)
rig=json.loads((pair/"soldier2-binding/inverse-controls/PAIRED-RIG-PARENT-CONTROLS.PRIVATE.json").read_bytes())
assert rig["boneChains"]["RIG_SKL_020_RSHLD"]["bodyJointIndices"]==[10,11,12]
chains=[(37,38,39),(40,41,42),(43,44,45),(47,48,49),(50,51,52)]
assert all(m.bind[b]["parentIndex"]==a for ch in chains for a,b in zip(ch,ch[1:]))
def angle(points,chain):
    a,b,c=[np.asarray(points[i]) for i in chain]
    u=b-a;v=c-b
    return math.degrees(math.acos(float(np.clip(np.dot(u,v)/(np.linalg.norm(u)*np.linalg.norm(v)),-1,1))))
def measure(frame):
    receiver=m.pose(26,28,frame,"offsets")[1]
    blue=m.pose(23,25,frame,"offsets")[1]
    return dict(wrist=list(map(float,blue[12])),targetHead=list(map(float,receiver[4])),
                bothRoots=[list(map(float,v[0])) for v in (blue,receiver)],
                receiverTorso=list(map(float,receiver[2])),
                wristHeadDistance=float(np.linalg.norm(blue[12]-receiver[4])),
                shoulderWristSpan=float(np.linalg.norm(blue[12]-blue[10])),
                openHandNeutralJointBends=[angle(m.stock,c) for c in chains],
                rightHandJointBends=[angle(blue,c) for c in chains])
values={f:measure(f) for f in range(2096,2157)}
scene=m.scene_reset();scene.render.resolution_x=480;scene.render.resolution_y=348
body=m.load_skinned("dds3_main0_def.fmdl")
faces=[m.load_skinned("cm_m0_head0_v009_cov.fmdl"),m.load_skinned("cm_m0_head0_v011_cov.fmdl")]
actors=[]
for i,((sk,mv),face,color) in enumerate(zip([(23,25),(26,28)],faces,[(.31,.54,.73),(.74,.48,.26)])):
    meshes=[]
    for j,model in enumerate((body,face)):
        for n,mesh in enumerate(model["meshes"]):
            meshes.append((mesh,m.add_mesh(f"dd_{i}_{j}_{n}",mesh,color if j==0 else (.72,.58,.48))))
    actors.append(dict(skel=sk,move=mv,meshes=meshes))
frames=list(range(2096,2157,2))
bounds=[a for f in frames for a in m.apply_frame(actors,f,"offsets")]
low=np.min([a["min"] for a in bounds],axis=0);high=np.max([a["max"] for a in bounds],axis=0)
def fox_center(v): return Vector(m.coords(np.asarray(v)[None,:])[0])
center=fox_center((high+low)/2);m.plane(center,float(low[1])-.025)
full_scale=max(2.8,float(max(high-low))*1.24)
contact=fox_center((np.array(values[2119]["wrist"])+np.array(values[2119]["targetHead"]))/2)
files={}
for view,size,direction,focus,which in [
 ("a",full_scale,(3.3,-6,2.4),center,frames),("b",full_scale,(-3.3,6,2.0),center,frames),
 ("hand-a",.96,(3.3,-6,2.4),contact,[2114,2117,2119,2121,2124]),
 ("hand-b",.96,(-3.3,6,2.0),contact,[2114,2117,2119,2121,2124])]:
    m.camera(focus,direction,size)
    for f in which:
        m.apply_frame(actors,f,"offsets")
        path=out/f"{view}-{f}.png";scene.render.filepath=str(path);m.bpy.ops.render.render(write_still=True)
        files[path.name]=sha(path)
receipt=dict(scene=m.p["scene"],frames=frames,measurements=values,span=[2096,2156],
    blue={"actor":"HM_dds3_main0_demo1","SKEL":23,"MOVE":25,"shoulderElbowWrist":[10,11,12],"digitChains":chains},
    orange={"actor":"HM_dds3_main0_demo10","SKEL":26,"MOVE":28},
    sourceKeySHA256=sha(keys),rigReaderSHA256=sha(src),sourceFramesPerSecond=None,files=files)
(work/"010040-STANDING-STRIKE-VIEWS.PRIVATE.json").write_bytes((json.dumps(receipt,separators=(",",":"))+"\n").encode())
print('CANDIDATE_VIEWS',len(files),[(f,[round(x) for x in values[f]['rightHandJointBends']]) for f in (2114,2119,2124)],flush=True)
