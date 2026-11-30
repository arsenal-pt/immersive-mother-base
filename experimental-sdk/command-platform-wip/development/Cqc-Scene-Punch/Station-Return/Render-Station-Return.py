"""Skin both owned stock soldiers to decoded Soldier2 world poses and measure the same boot vertices through each stance."""
from pathlib import Path
import hashlib
import importlib.util
import json
import math
import sys
import bpy
import numpy as np
from mathutils import Quaternion, Vector

ROLE = ("return_stagger", "return_counter")
BODY = "dds3_main0_def.fmdl"
HEADS = ("cm_m0_head0_v009_cov.fmdl", "cm_m0_head0_v011_cov.fmdl")
PINS = {BODY: "284f02d73a6f8ed4aa51ed28655edbe5e8b1c49f7992dd8bc8d17b3ba2bebcb0",
        HEADS[0]: "8a87026eff030a5860bd378784d6401b7cf2741c7e7f694c09cbfdf7a64b2169",
        HEADS[1]: "3537063ec79ff1735f4414464da74f6441f26234f0b6df118ef08c6d6c3f00bb",
        "render_dds3_pair_r2.py": "acb130a1c22acf109b974dc2e9084a6301894e92706422180a3979cf355c21ea"}
COLORS = ((.25,.50,.70),(.77,.42,.20))

def loader(pair):
    for name, pin in PINS.items():
        assert hashlib.sha256((pair/name).read_bytes()).hexdigest() == pin, name
    spec=importlib.util.spec_from_file_location("stock_pair",pair/"render_dds3_pair_r2.py")
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def transforms(pose):
    matrices=np.array([Quaternion((w,x,y,z)).to_matrix() for x,y,z,w in pose[:,3:]],dtype=np.float32)
    return matrices, pose[:,:3]

def boot_meshes(body):
    feet={}
    for side,bones in (("left",(15,16)),("right",(19,20))):
        groups=[]
        for mesh in body["meshes"]:
            weight=(np.isin(mesh["target"],bones)*mesh["w"]).sum(axis=1)
            select=weight>=.80
            if select.any():
                groups.append({k:mesh[k][select] for k in ("local","w","target")})
        assert groups
        feet[side]={k:np.concatenate([g[k] for g in groups]) for k in groups[0]}
    return feet

def support_check(m,world,feet,intervals):
    tracks={s:[] for s in feet}
    for pose in world:
        qm,pt=transforms(pose)
        for side,mesh in feet.items():
            tracks[side].append(m.skinned(mesh,qm,pt))
    tracks={s:np.asarray(v) for s,v in tracks.items()}
    rows=[]
    for interval in intervals:
        i=interval["first"]; j=interval["last"]; side=interval["support"]
        run=tracks[side][i:j+1]
        # Select fixed source vertex IDs at landing, then follow those exact IDs through toe-off.
        low=run[0,:,1]<=run[0,:,1].min()+.020
        delta=run[:,low,:]-run[0,low,:]
        rows.append(dict(first=i,last=j,support=side,soleVertices=int(low.sum()),heightAtLanding=float(run[0,:,1].min()),
                         minimumSoleHeight=float(run[:,:,1].min()),maximumSoleHeight=float(run[:,:,1].min(axis=1).max()),
                         maximumHorizontalSlip=float(np.linalg.norm(delta[:,:,[0,2]],axis=2).max()),
                         maximumVerticalTravel=float(np.abs(delta[:,:,1]).max())))
    return dict(intervals=rows,minimumByFoot={s:float(a[:,:,1].min()) for s,a in tracks.items()},
                sourceFloorAtFirstLast={s:[float(a[f,:,1].min()) for f in (0,-1)] for s,a in tracks.items()})

def station(center, color):
    bpy.ops.mesh.primitive_torus_add(location=(center[0],-center[2],.004),major_radius=.23,minor_radius=.009,
                                    major_segments=48,minor_segments=6)
    bpy.context.object.color=(*color,1)

def main(pair,controls,posefile,out):
    out.mkdir()
    m=loader(pair)
    source=json.loads(controls.read_bytes())
    poses={k:np.asarray(v,dtype=np.float32) for k,v in json.loads(posefile.read_bytes()).items()}
    assert set(poses)==set(ROLE) and all(v.shape==(97,96,7) and np.isfinite(v).all() for v in poses.values())
    scene=m.scene_reset()
    scene.render.resolution_x=544
    scene.render.resolution_y=400
    scene.display.render_aa="FXAA"
    body=m.load_skinned(BODY)
    feet=boot_meshes(body)
    actors={}
    audit={}
    for name,head,color in zip(ROLE,HEADS,COLORS):
        actors[name]=[]
        for part,meshset in enumerate((body,m.load_skinned(head))):
            for i,mesh in enumerate(meshset["meshes"]):
                obj=m.add_mesh(f"{name}-{part}-{i}",mesh,color if part==0 else (.65,.49,.38))
                actors[name].append((mesh,obj))
        audit[name]=support_check(m,poses[name],feet,source["actors"][name]["supportIntervals"])
    bpy.context.scene.world.color=(.065,.075,.082)
    cloud=np.concatenate([a[:,:,:3].reshape(-1,3) for a in poses.values()])
    mn,mx=cloud.min(axis=0),cloud.max(axis=0)
    mid=(mn+mx)*.5
    mid[1]=.94
    center=Vector(m.coords(mid[None,:])[0])
    m.plane(center,-.008)
    marks=[np.asarray(source["actors"][s]["frames"][-1]["controls"][1]) for s in ROLE]
    for mark,color in zip(marks,COLORS): station(mark,color)
    d=marks[1]-marks[0]; side=Vector((d[2],d[0],0)).normalized()
    oblique=Vector((side[0]*.68-side[1]*.73,side[1]*.68+side[0]*.73,.78))
    span=max(float(np.linalg.norm((mx-mn)[[0,2]])),3.1)
    views={"side":m.camera(center,side*6+Vector((0,0,1.7)),span*1.08),
           "oblique":m.camera(center,oblique*6,span*1.12)}
    frames=list(range(0,97,4))
    for f in frames:
        for name in ROLE:
            qm,pt=transforms(poses[name][f])
            for mesh,obj in actors[name]:
                xyz=m.skinned(mesh,qm,pt)
                obj.data.vertices.foreach_set("co",m.coords(xyz).ravel())
                obj.data.update()
        for view,camera in views.items():
            scene.camera=camera
            scene.render.filepath=str(out/f"{view}-{f:03}.png")
            bpy.ops.render.render(write_still=True)
    report=dict(source=posefile.name,poseSha256=hashlib.sha256(posefile.read_bytes()).hexdigest(),models=PINS,
                displayFrames=frames,roles=audit,floorY=0.,nativeGameplay=False,
                note="Full FMDL meshes, FOX-solved world transforms, fixed source floor and camera. Speed is illustrative.")
    (out/"BOOT-CONTACT-AND-VIEWS.PRIVATE.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    print("SOLVED MESHES",len(frames)*len(views))
if __name__=="__main__":
    main(*(Path(p).resolve() for p in sys.argv[sys.argv.index("--")+1:]))
