"""Visual triage of one new low-morale interval with the verified DD rig."""
from pathlib import Path
import sys, json, hashlib, importlib.util
import numpy as np
from mathutils import Vector
pair, output=map(Path,sys.argv[sys.argv.index("--")+1:])
def checksum(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
reader=pair/"render_dds3_pair_r2.py"
assert checksum(reader)=="acb130a1c22acf109b974dc2e9084a6301894e92706422180a3979cf355c21ea"
spec=importlib.util.spec_from_file_location("source_pair",reader)
source=importlib.util.module_from_spec(spec);spec.loader.exec_module(source)
data=output/"PAIR-2026-2304.PRIVATE.json"
assert checksum(data)=="3b15ff1d38f572d74cff22a978b2808f73198f4da0572abc585fb8717350872d"
source.p=json.loads(data.read_bytes())
assert source.p["windowHalfOpen"]==[2026,2305]
for chain in [(5,6,7,8),(9,10,11,12),(1,2,3,4)]:
    assert all(source.bind[child]["parentIndex"]==parent for parent,child in zip(chain,chain[1:]))
roles=[(26,28),(23,25)]
rows={}
for frame in range(2026,2305):
    poses=[source.pose(*tracks,frame,"offsets") for tracks in roles]
    local=[]
    for index,(q,joints,root,_) in enumerate(poses):
        other=poses[1-index][1]
        for wrist in (8,12):
            distance,target=min((float(np.linalg.norm(joints[wrist]-other[t])),t) for t in (2,3,4))
            extension=float(np.linalg.norm(joints[wrist]-joints[wrist-2]))
            local.append(dict(actor=index,wrist=wrist,target=target,distance=distance,armSpan=extension))
    rows[frame]=dict(candidates=local,roots=[list(map(float,p[2])) for p in poses])
def value(frame,index):
    return rows[frame]["candidates"][index]["distance"]
candidates=[]
for f in range(2038,2293):
    discontinuity=max(np.linalg.norm(np.array(rows[t]["roots"][actor])-np.array(rows[t-1]["roots"][actor]))
                      for actor in (0,1) for t in range(f-11,f+13))
    if discontinuity>.30:continue
    for i in range(4):
        d=value(f,i)
        if d!=min(value(t,i)for t in range(f-6,f+7)):continue
        depth=min(value(f-10,i)-d,value(f+10,i)-d)
        if depth<.04:continue
        candidates.append(dict(frame=f,index=i,distance=d,approachAndSeparation=depth,
                               score=depth-1.3*d,**{k:v for k,v in rows[f]["candidates"][i].items()if k!='distance'}))
candidates.sort(key=lambda c:c["score"],reverse=True)
picked=[]
for item in candidates:
    if all(abs(item["frame"]-other["frame"])>=25 for other in picked):
        picked.append(item)
    if len(picked)==3:break
assert picked,"no qualified source intervals"
picked.sort(key=lambda r:r["frame"])
frames=sorted({f for r in picked for f in [r["frame"]-10,r["frame"]-5,r["frame"],r["frame"]+5,r["frame"]+10]})
views=output/"source-views";views.mkdir(exist_ok=False)
scene=source.scene_reset();scene.render.resolution_x=400;scene.render.resolution_y=320
body=source.load_skinned("dds3_main0_def.fmdl")
heads=[source.load_skinned("cm_m0_head0_v011_cov.fmdl"),source.load_skinned("cm_m0_head0_v009_cov.fmdl")]
actors=[]
for i,((sk,mo),head,color) in enumerate(zip(roles,heads,[(.74,.48,.26),(.31,.54,.73)])):
    meshes=[]
    for j,model in enumerate((body,head)):
        for n,m in enumerate(model["meshes"]):
            meshes.append((m,source.add_mesh(f"actor_{i}_{j}_{n}",m,color if j==0 else (.72,.58,.48))))
    actors.append(dict(skel=sk,move=mo,meshes=meshes))
bounds=[a for frame in frames for a in source.apply_frame(actors,frame,"offsets")]
low=np.min([b["min"] for b in bounds],axis=0);high=np.max([b["max"] for b in bounds],axis=0)
center=Vector(source.coords(((high+low)/2)[None,:])[0]); scale=max(2.9,float(max(high-low))*1.30)
source.plane(center,float(low[1])-.025)
sources={}
for label,delta in [("primary",(3.3,-6,2.4)),("reverse",(-3.3,6,2))]:
    source.camera(center,delta,scale)
    for frame in frames:
        source.apply_frame(actors,frame,"offsets")
        path=views/f"{label}-{frame}.png"
        scene.render.filepath=str(path);source.bpy.ops.render.render(write_still=True)
        sources[path.name]=checksum(path)
report=dict(scene=source.p["scene"],span=source.p["windowHalfOpen"],roles=["HM_dds3_main0_demo10","HM_dds3_main0_demo1"],
            skelMove=roles,inputSha256=checksum(data),readerSha256=checksum(reader),sourceBytesRead=source.p["sourceStageReads"],
            rows=rows,selected=picked,frames=frames,views=sources,meaning="Closest wrist to projected upper-body pivot, with approach and separation. Inspect both views to classify each event. No contact or native gameplay is inferred from pivot distance.")
(output/"PAIR-PREKICK-SOURCE-SCREEN.PRIVATE.json").write_text(json.dumps(report,separators=(",",":")),encoding="utf-8")
print('PAIR_SCREEN_COMPLETE',[(x['frame'],round(x['distance'],3)) for x in picked],len(sources),flush=True)
