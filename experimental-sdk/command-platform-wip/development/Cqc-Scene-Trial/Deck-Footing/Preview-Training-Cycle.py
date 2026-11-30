"""Frame both complete MGSV meshes together throughout one continuous fixed-camera training cycle."""
from pathlib import Path
import hashlib
import importlib.util
import json
import os
import subprocess
import sys


def get_module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    return mod


def render(pair, skin_script, array_file, out, kind):
    import bpy
    import numpy as np
    from mathutils import Vector
    skin=get_module("verified_pair",skin_script)
    model=skin.loader(pair)
    with np.load(array_file,allow_pickle=False) as data:
        world=data["world"]; marks=data["marks"]; phases=data["phase"].astype(str).tolist()
    assert world.ndim==4 and world.shape[1:]==(2,96,7)
    assert marks.shape==(2,3) and len(phases)==len(world) and 1 < len(phases) <= 2200
    scene=model.scene_reset()
    scene.render.resolution_x=720;scene.render.resolution_y=416;scene.render.resolution_percentage=100
    scene.display.render_aa="FXAA"
    body=model.load_skinned(skin.BODY)
    actors=[]
    for i,(head,color) in enumerate(zip(skin.HEADS,skin.COLORS)):
        parts=[]
        for part,stock in enumerate((body,model.load_skinned(head))):
            for j,mesh in enumerate(stock["meshes"]):
                obj=model.add_mesh(f"dd-{i}-{part}-{j}",mesh,color if part==0 else (.65,.49,.38))
                parts.append((mesh,obj))
        actors.append(parts)
    center=Vector(model.coords(np.asarray([marks.mean(axis=0)],dtype=np.float32))[0]);center.z=.90
    model.plane(center,-.008)
    for mark,color in zip(marks,skin.COLORS):skin.station(mark,color)
    axis=marks[1]-marks[0]
    side=Vector((axis[2],axis[0],0)).normalized()
    cam=model.camera(center,side*6+Vector((0,0,2.2)),3.45)
    bpy.context.view_layer.update()
    orientation=cam.matrix_world.to_3x3().normalized()
    basis=np.asarray(orientation,dtype=np.float64)[:,:2]
    origin=np.asarray(cam.location)
    bounds=np.empty((len(world),2,2,2))
    def points(frame,actor,parts):
        mats,pos=skin.transforms(world[frame,actor])
        for mesh,obj in parts:yield obj,model.coords(model.skinned(mesh,mats,pos))
    for frame in range(len(world)):
        for actor,parts in enumerate(actors):
            minimum=np.full(2,np.inf);maximum=-minimum
            for _,vertices in points(frame,actor,parts):
                xy=(vertices-origin)@basis
                minimum=np.minimum(minimum,xy.min(axis=0));maximum=np.maximum(maximum,xy.max(axis=0))
            bounds[frame,actor]=[minimum,maximum]
    low=bounds[:,:,0].min(axis=(0,1));high=bounds[:,:,1].max(axis=(0,1));middle=(low+high)/2
    cam.location += orientation @ Vector((middle[0],middle[1],0))
    margin=.065
    aspect=scene.render.resolution_x/scene.render.resolution_y
    width=float(max(high[0]-low[0],(high[1]-low[1])*aspect)/(1-2*margin))
    cam.data.ortho_scale=width;bpy.context.view_layer.update()
    frame_corners=np.asarray([tuple(c) for c in cam.data.view_frame(scene=scene)])
    wl=frame_corners[:,:2].min(axis=0);wh=frame_corners[:,:2].max(axis=0)
    norm=(bounds-middle-wl)/(wh-wl)
    min_border=min(float(norm[:,:,0].min()),float(1.-norm[:,:,1].max()))
    assert min_border >= margin-1e-5 and min_border<.25
    location=list(cam.location);direction=list(cam.rotation_euler)
    receipt=dict(actualWorldSamples=len(world),physicalSoldiers=2,stockMeshHashes=skin.PINS,
                 orthographicWidthMeters=width,marginOfImage=min_border,cameraLocation=location,
                 sameCameraForAllFrames=True,referenceDeckY=0,gameplay=False)
    with (out/"FRAMING.PRIVATE.json").open("x",encoding="utf8") as stream:json.dump(receipt,stream,indent=2)
    frames=out/"frames";frames.mkdir()
    for frame in range(len(world)):
        for actor,parts in enumerate(actors):
            for obj,vertices in points(frame,actor,parts):
                obj.data.vertices.foreach_set("co",vertices.ravel())
                obj.data.update()
        scene.render.filepath=str(frames/f"{frame:04d}.png");bpy.ops.render.render(write_still=True)
    assert location==list(cam.location) and direction==list(cam.rotation_euler)
    with (out/"FRAME-PHASES.PRIVATE.json").open("x",encoding="utf8") as stream:json.dump(phases,stream)


def encode(out,kind):
    import av
    from PIL import Image,ImageDraw,ImageFont
    phases=json.loads((out/"FRAME-PHASES.PRIVATE.json").read_bytes())
    title={"punch":"Diamond Dogs  /  Punch and counter","kick":"Diamond Dogs  /  Kick and recovery"}[kind]
    labels={"opening":"Opening strike","answer":"Counter and stagger","return":"Stepping back","ready":"Ready",
            "entry":"Approach","strike":"Training exchange","rise":"Recovery","swap":"Swapping roles"}
    head=ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf",21)
    sub=ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf",15)
    small=ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf",13)
    prefix=f"Diamond-Dogs-{kind}-cycle"
    video=out/(prefix+".mp4");gif=out/(prefix+".titled.gif");still=out/(prefix+".png")
    stamps=[];images=[]
    with av.open(str(video),"w",options={"movflags":"+faststart"}) as movie:
        track=movie.add_stream("libx264",rate=30);track.width=720;track.height=496
        track.pix_fmt="yuv420p";track.codec_context.thread_count=2;track.options={"crf":"18","preset":"fast"}
        for i,phase in enumerate(phases):
            rnd,phase_name=phase.split("-",1)
            canvas=Image.new("RGB",(720,496),(25,32,37));draw=ImageDraw.Draw(canvas)
            draw.text((17,5),title,font=head,fill=(245,244,235))
            draw.text((17,34),"Round "+rnd+"   ·   "+labels.get(phase_name,phase_name),font=sub,fill=(213,221,225))
            with Image.open(out/"frames"/f"{i:04d}.png") as src:canvas.paste(src.convert("RGB"),(0,58))
            draw.text((17,476),"MGSV soldier mesh preview    ·    Fixed station marks    ·    30 fps",font=small,fill=(203,214,219))
            for pkt in track.encode(av.VideoFrame.from_image(canvas)):movie.mux(pkt)
            if i==min(42,len(phases)//4):canvas.save(still)
            if i%3==0:
                thumb=canvas.copy();thumb.thumbnail((460,338),Image.Resampling.LANCZOS)
                images.append(thumb.convert("P",palette=Image.Palette.ADAPTIVE,colors=64))
                stamps.append(100)
        for pkt in track.encode():movie.mux(pkt)
    stamps[-1]=round((len(phases)-(len(images)-1)*3)*1000/30/10)*10
    images[0].save(gif,save_all=True,append_images=images[1:],duration=stamps,loop=0,disposal=1,optimize=True)
    with Image.open(gif) as g:
        assert g.info["loop"]==0
        gif_frames=g.n_frames
    with av.open(str(video)) as movie:
        stream=movie.streams.video[0]
        pts=[frame.pts for frame in movie.decode(stream)]
        assert len(pts)==len(phases) and pts==sorted(set(pts)) and stream.average_rate==30
    data=dict(frames=len(phases),gifFrames=gif_frames,rate=30,ordinaryGameplay=False,
              outputs={f.name:{"size":f.stat().st_size,"sha256":hashlib.sha256(f.read_bytes()).hexdigest()} for f in (video,gif,still)})
    with (out/"MEDIA.PRIVATE.json").open("x",encoding="utf8") as stream:json.dump(data,stream,indent=2)
    print(data,flush=True)


def main(blender,pair,helper,arrays,out,kind):
    out.mkdir()
    env=dict(os.environ,OMP_NUM_THREADS="2",OPENBLAS_NUM_THREADS="2",MKL_NUM_THREADS="2",PYTHONDONTWRITEBYTECODE="1")
    cmd=[str(blender),"--background","--factory-startup","-t","2","--python-exit-code","2","--python",str(Path(__file__).resolve()),
         "--",*map(str,(pair,helper,arrays,out)),kind]
    with (out/"render.log").open("xb") as log:
        run=subprocess.run(cmd,cwd=pair,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=1200)
    if run.returncode:raise RuntimeError((out/"render.log").read_text(errors="replace")[-1800:])
    encode(out,kind)


if __name__=="__main__":
    if "--" in sys.argv:
        args=sys.argv[sys.argv.index("--")+1:]
        render(*(Path(a).resolve() for a in args[:-1]),args[-1])
    else:main(*(Path(a).resolve() for a in sys.argv[1:-1]),sys.argv[-1])
