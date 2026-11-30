"""Inspect both soldiers on one fixed deck and measure the mesh that actually touches it."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys


def render(pair, returns, work, out):
    import bpy
    import numpy as np
    from mathutils import Vector
    skin=runpy.run_path(str(returns/"Render-Station-Return.py"))
    model=skin["loader"](pair)
    control=json.loads((work/"STEP-CONTROLS.PRIVATE.json").read_bytes())
    scene=model.scene_reset()
    scene.render.resolution_x=672
    scene.render.resolution_y=432
    scene.render.resolution_percentage=100
    scene.display.render_aa="FXAA"
    roles=("counter","risen")
    bodies={}
    frame_parts={}
    feet={}
    for k,role in enumerate(roles):
        bodies[role]=np.fromfile(work/(role+"-step.world.f32"),dtype="<f4").reshape(385,96,7)
        body=model.load_skinned(skin["BODY"])
        head=model.load_skinned(skin["HEADS"][k])
        parts=[]
        for idx,part in enumerate((body,head)):
            for j,mesh in enumerate(part["meshes"]):
                obj=model.add_mesh(f"{role}-{idx}-{j}",mesh,skin["COLORS"][k] if idx==0 else (.65,.49,.38))
                parts.append((mesh,obj))
        frame_parts[role]=parts
        feet[role]=skin["boot_meshes"](body)
    roots=np.asarray([body[:,0,:3] for body in bodies.values()])
    midpoint=np.mean(roots,axis=(0,1))
    midpoint[1]=.92
    focus=Vector(model.coords(midpoint[None,:])[0])
    model.plane(focus,-.008)
    for k,role in enumerate(roles):
        mark=np.array(control["actors"][role]["frames"][-1]["controls"][1],dtype="f4")
        mark[1]=0
        skin["station"](mark,skin["COLORS"][k])
    camera=model.camera(focus,Vector((4.0,-1.55,1.30)),3.2)
    bpy.context.view_layer.update()
    rotation=camera.matrix_world.to_3x3().normalized()
    basis=np.asarray(rotation)[:,:2]
    origin=np.asarray(camera.location)
    low=np.full(2,np.inf)
    high=np.full(2,-np.inf)
    contacts={}
    for role in roles:
        samples={side:[] for side in feet[role]}
        for i,pose in enumerate(bodies[role]):
            rot,pos=skin["transforms"](pose)
            for side,mesh in feet[role].items():
                samples[side].append(model.skinned(mesh,rot,pos))
            if i%4==0:
                for mesh,_ in frame_parts[role]:
                    projected=(model.coords(model.skinned(mesh,rot,pos))-origin)@basis
                    low=np.minimum(low,projected.min(axis=0));high=np.maximum(high,projected.max(axis=0))
        samples={k:np.asarray(v) for k,v in samples.items()}
        with (out/(role+"-boots.PRIVATE.npz")).open("xb") as st:np.savez_compressed(st,**samples)
        stat=[]
        for phase in control["actors"][role]["supportIntervals"]:
            side=phase["support"];a=4*phase["first"];b=4*phase["last"]
            verts=samples[side][a:b+1].astype("f8")
            pick=verts[0,:,1]<=verts[0,:,1].min()+.020
            delta=verts[:,pick]-verts[0,pick]
            lowest=verts[:,:,1].min(axis=1)
            stat.append(dict(support=side,firstQuarter=a,lastQuarter=b,contactVertices=int(pick.sum()),
                 peakLateralTravelMm=float(1000*np.linalg.norm(delta[:,:,[0,2]],axis=-1).max()),
                 peakContactHeightChangeMm=float(1000*np.abs(delta[:,:,1]).max()),
                 supportSurfaceMinimumMm=float(1000*lowest.min()),supportSurfaceMaximumMm=float(1000*lowest.max())))
        feet_pair=[samples[s] for s in ("left","right")]
        # Clearance of the inside boot edge, projected along the actor's changing local left axis.
        # Flag projected overlap; a sideways projection alone does not establish physical intersection.
        lateral=[]
        for j in range(385):
            left,right=(boots[j] for boots in feet_pair)
            apart=left.mean(axis=0)-right.mean(axis=0)
            apart[1]=0
            if np.linalg.norm(apart)<1e-8:raise ValueError("Coincident boots")
            apart=apart/np.linalg.norm(apart)
            lateral.append(float(np.min(left@apart)-np.max(right@apart)))
        contacts[role]=dict(intervals=stat,weightedVerticesPerFoot={s:int(a.shape[1]) for s,a in samples.items()},
                 lowestAllBootMm=min(float(1000*v[:,:,1].min()) for v in samples.values()),
                 minBootSeparatingProjectionMm=1000*min(lateral))
    center=.5*(low+high)
    camera.location+=rotation@Vector((float(center[0]),float(center[1]),0))
    ratio=scene.render.resolution_x/scene.render.resolution_y
    camera.data.ortho_scale=float(max(high[0]-low[0],(high[1]-low[1])*ratio)/.80)
    bpy.context.view_layer.update()
    for i in range(0,385,8):
        for role in roles:
            rot,pos=skin["transforms"](bodies[role][i])
            for mesh,obj in frame_parts[role]:
                obj.data.vertices.foreach_set("co",model.coords(model.skinned(mesh,rot,pos)).ravel())
                obj.data.update()
        scene.render.filepath=str(out/f"step-{i:03}.png")
        bpy.ops.render.render(write_still=True)
    with (out/"SOLE-CHECK.PRIVATE.json").open("x",encoding="utf8") as st:
        json.dump(dict(quarters=385,roles=contacts,deckMetres=0,lowestBandMm=20,sceneCamera=list(camera.location)),st,indent=2,allow_nan=False)


def encode(out):
    import av
    from PIL import Image,ImageDraw,ImageFont
    video=out/"Diamond-Dogs-forward-role-swap.mp4"
    gif=out/"Diamond-Dogs-forward-role-swap.titled.gif"
    still=out/"Diamond-Dogs-forward-role-swap.png"
    title=ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf",19)
    normal=ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf",15)
    icons=[]
    with av.open(str(video),"w",options={"movflags":"+faststart"}) as film:
        stream=film.add_stream("libx264",rate=15);stream.width=672;stream.height=520
        stream.pix_fmt="yuv420p";stream.codec_context.thread_count=2;stream.options={"crf":"17","preset":"fast"}
        for i,q in enumerate(range(0,385,8)):
            canvas=Image.new("RGB",(672,520),(25,32,37));pen=ImageDraw.Draw(canvas)
            pen.text((14,6),"Diamond Dogs   /   Changing roles after the counter",font=title,fill=(251,249,242))
            pen.text((14,32),"Both soldiers return to a ready stance on their own side.",font=normal,fill=(223,233,235))
            with Image.open(out/f"step-{q:03}.png") as img:canvas.paste(img.convert("RGB"),(0,56))
            pen.text((14,492),f"Footwork sample {q//4} / 96   ·   Fixed camera   ·   Offline character preview",font=normal,fill=(221,231,233))
            for packet in stream.encode(av.VideoFrame.from_image(canvas)):film.mux(packet)
            if i==27:canvas.save(still)
            icons.append(canvas.resize((504,390),Image.Resampling.LANCZOS).convert("P",palette=Image.Palette.ADAPTIVE,colors=96))
        for packet in stream.encode():film.mux(packet)
    # A single forward preview. The stationary comparison repeats in the viewer only if the viewer selects replay.
    icons[0].save(gif,save_all=True,append_images=icons[1:],duration=[70,60,70]*16+[330],disposal=1,optimize=True)
    with av.open(str(video)) as inp:
        timestamps=[f.pts for f in inp.decode(video=0)]
        if len(timestamps)!=49 or timestamps!=sorted(set(timestamps)):raise ValueError("Bad video duration")
    with Image.open(gif) as data:
        if data.n_frames<43:raise ValueError("Incomplete movement GIF")
    with (out/"MEDIA.PRIVATE.json").open("x",encoding="utf8") as st:
        json.dump(dict(videoFrames=49,sourceIntervals=96,forwardOrder=True,realGame=False,
                  files={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in (video,gif,still)}),st,indent=2)


def main(blender,pair,returns,work,out):
    out.mkdir()
    env=dict(os.environ,OMP_NUM_THREADS="2",MKL_NUM_THREADS="2",OPENBLAS_NUM_THREADS="2",PYTHONDONTWRITEBYTECODE="1")
    with (out/"render.log").open("xb") as stream:
        proc=subprocess.run([str(blender),"--background","--factory-startup","-t","2","--python-exit-code","2","--python",str(Path(__file__).resolve()),"--",*map(str,(pair,returns,work,out))],cwd=out,env=env,stdout=stream,stderr=subprocess.STDOUT,timeout=1000)
    if proc.returncode:raise RuntimeError((out/"render.log").read_text(errors="replace")[-2300:])
    encode(out)


if __name__=="__main__":
    if "--" in sys.argv:
        render(*(Path(a).resolve() for a in sys.argv[sys.argv.index("--")+1:]))
    else:
        main(*(Path(a).resolve() for a in sys.argv[1:]))
