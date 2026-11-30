"""Render each body on its own source timeline and record weighted DDS3 boot contact."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def render(pair, skin_file, poses, out):
    metadata = json.loads((poses/"BODY-TRANSFER.PRIVATE.json").read_bytes())
    render_records(pair, skin_file, poses, out, metadata["clips"][1:])


def render_records(pair, skin_file, poses, out, records, stride=2):
    import bpy
    import numpy as np
    from mathutils import Vector
    skin = module("counter_stock_mesh", skin_file)
    model = skin.loader(pair)
    summaries = {}
    for default_index, clip in enumerate(records):
        index = clip.get("meshIndex", default_index)
        label = clip["label"]
        folder = out/label
        folder.mkdir()
        raw = np.fromfile(poses/clip["file"], dtype="<f4").reshape(clip["frames"],96,7)
        scene = model.scene_reset()
        scene.render.resolution_x, scene.render.resolution_y = 400, 312
        scene.render.resolution_percentage = 100
        scene.display.render_aa = "FXAA"
        parts = []
        body = model.load_skinned(skin.BODY)
        headname = skin.HEADS[index]
        for i, part in enumerate((body, model.load_skinned(headname))):
            for j, mesh in enumerate(part["meshes"]):
                obj = model.add_mesh(f"dd-{i}-{j}",mesh,skin.COLORS[index] if i==0 else (.65,.49,.38))
                parts.append((mesh,obj))
        boots = skin.boot_meshes(body)
        # This point is a fixed camera target. Actor poses keep their actual XYZ in every sample.
        center = Vector(model.coords(raw[[0],0,:3])[0])
        center.z = .84
        model.plane(center, -.008)
        mark = raw[0,0,:3].copy()
        mark[1] = 0
        skin.station(mark, skin.COLORS[index])
        cam = model.camera(center, Vector((4.3,-1.3,1.05)), 3.15)
        bpy.context.view_layer.update()
        rot = cam.matrix_world.to_3x3().normalized()
        basis = np.asarray(rot)[:,:2]
        cam_origin = np.asarray(cam.location)
        low = np.full(2, np.inf)
        high = np.full(2, -np.inf)
        boot_points = {side:[] for side in boots}
        for sample in raw:
            rotations, positions = skin.transforms(sample)
            for mesh, _ in parts:
                projected = (model.coords(model.skinned(mesh,rotations,positions))-cam_origin)@basis
                low = np.minimum(low,projected.min(axis=0))
                high = np.maximum(high,projected.max(axis=0))
            for side,mesh in boots.items():
                boot_points[side].append(model.skinned(mesh,rotations,positions))
        center_xy = .5*(low+high)
        margin = .075
        cam.location += rot @ Vector((*center_xy,0))
        aspect = scene.render.resolution_x/scene.render.resolution_y
        cam.data.ortho_scale = float(max(high[0]-low[0],(high[1]-low[1])*aspect)/(1-2*margin))
        bpy.context.view_layer.update()
        corners = np.asarray([tuple(v) for v in cam.data.view_frame(scene=scene)])[:,:2]
        a,b = corners.min(axis=0), corners.max(axis=0)
        border = float(min(((low-center_xy-a)/(b-a)).min(), ((b-high+center_xy)/(b-a)).min()))
        if border < .07:
            raise ValueError("Framing cropped a stock mesh")
        camera = list(cam.location)
        rotation = list(cam.rotation_euler)
        frames = list(range(0,len(raw),stride))
        if frames[-1] != len(raw)-1:
            frames.append(len(raw)-1)
        for frame in frames:
            transforms, positions = skin.transforms(raw[frame])
            for mesh,obj in parts:
                co = model.coords(model.skinned(mesh,transforms,positions))
                obj.data.vertices.foreach_set("co",co.ravel())
                obj.data.update()
            scene.render.filepath = str(folder/f"{frame:03}.png")
            bpy.ops.render.render(write_still=True)
        if camera != list(cam.location) or rotation != list(cam.rotation_euler):
            raise ValueError("Camera moved")
        with (folder/"BOOTS.PRIVATE.npz").open("xb") as stream:
            np.savez_compressed(stream,**{side:np.stack(p) for side,p in boot_points.items()})
        summaries[label] = dict(frames=frames,poses=len(raw),cameraLocation=camera,
            orthoWidth=cam.data.ortho_scale,minimumBorder=border,body=skin.BODY,head=headname,
            meshSHA={name:digest(pair/name) for name in [skin.BODY,headname]})
    with (out/"VISUAL-POSES.PRIVATE.json").open("x",encoding="utf8") as stream:
        json.dump(summaries,stream,indent=2)


def encode(out, dest=None):
    dest = dest or out
    import av
    from PIL import Image, ImageDraw, ImageFont
    roles = json.loads((out/"VISUAL-POSES.PRIVATE.json").read_bytes())
    names = list(roles)
    descriptors = ["Counter role · adapted from Snake", "Partner · stock DD role"]
    font = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf",20)
    normal = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf",15)
    small = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf",13)
    title = "Diamond Dogs   /   Stock counter body check"
    fps = 15
    n = max((v["poses"]-1+1)//2 for v in roles.values())+1
    video = dest/"Diamond-Dogs-stock-counter.mp4"
    gif = dest/"Diamond-Dogs-stock-counter.titled.gif"
    sheet = dest/"Diamond-Dogs-stock-counter.png"
    thumbs = []
    poster = 21
    with av.open(str(video),"w",options={"movflags":"+faststart"}) as movie:
        st = movie.add_stream("libx264",rate=fps); st.width=800; st.height=416
        st.pix_fmt="yuv420p"; st.codec_context.thread_count=2; st.options={"crf":"17","preset":"fast"}
        for i in range(n):
            canvas = Image.new("RGB",(800,416),(25,32,37)); draw = ImageDraw.Draw(canvas)
            draw.text((12,2),title,font=font,fill=(250,250,245))
            for col, name in enumerate(names):
                x = 400*col
                frames = roles[name]["frames"]
                # Each panel ends at its last source sample without replay, reverse or extrapolation.
                sample = frames[min(i,len(frames)-1)]
                suffix = " (end)" if sample == frames[-1] else ""
                draw.text((x+12,31),descriptors[col],font=normal,fill=(222,230,235))
                with Image.open(out/name/f"{sample:03}.png") as src:
                    canvas.paste(src.convert("RGB"),(x,55))
                draw.text((x+12,370),f"Source sample {sample} / {frames[-1]}{suffix}",font=small,fill=(222,230,235))
            draw.line((399,27,399,389),fill=(133,148,154))
            draw.text((12,391),"Independent timelines  ·  Body-only mesh preview  ·  No prop  ·  Illustrative playback speed",font=small,fill=(210,218,220))
            for packet in st.encode(av.VideoFrame.from_image(canvas)):
                movie.mux(packet)
            if i==poster:
                canvas.save(sheet)
            if i%2==0 or i==n-1:
                thumb=canvas.resize((560,291),Image.Resampling.LANCZOS).convert("P",palette=Image.Palette.ADAPTIVE,colors=80)
                thumbs.append((i,thumb))
        for packet in st.encode(): movie.mux(packet)
    durations = [round((thumbs[i+1][0]-step)*1000/fps/10)*10 if i<len(thumbs)-1 else 70 for i,(step,_) in enumerate(thumbs)]
    thumbs[0][1].save(gif,save_all=True,append_images=[p for _,p in thumbs[1:]],duration=durations,disposal=1,loop=0,optimize=True)
    with av.open(str(video)) as check:
        pts = [frame.pts for frame in check.decode(video=0)]
        if len(pts)!=n or pts!=sorted(set(pts)):raise ValueError("Movie frames")
    with Image.open(gif) as anim:
        if anim.info["loop"]!=0 or anim.n_frames<40:raise ValueError("GIF frames")
    with (dest/"MEDIA.PRIVATE.json").open("x",encoding="utf8") as stream:
        json.dump(dict(videoFrames=n,illustrativeFps=fps,native=False,separateSourceTimelines=True,
                       outputs={x.name:digest(x) for x in (video,gif,sheet)}),stream,indent=2)


def main(blender, pair, helper, poses, out):
    out.mkdir()
    env = dict(os.environ,OMP_NUM_THREADS="2",OPENBLAS_NUM_THREADS="2",MKL_NUM_THREADS="2",PYTHONDONTWRITEBYTECODE="1")
    command = [str(blender),"--background","--factory-startup","-t","2","--python-exit-code","2",
               "--python",str(Path(__file__).resolve()),"--",*map(str,(pair,helper,poses,out))]
    with (out/"render.log").open("xb") as log:
        result = subprocess.run(command,cwd=out,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=1200)
    if result.returncode:
        raise RuntimeError((out/"render.log").read_text(errors="replace")[-2500:])
    encode(out)


if __name__=="__main__":
    if "--" in sys.argv:
        render(*(Path(x).resolve() for x in sys.argv[sys.argv.index("--")+1:]))
    else:
        main(*(Path(x).resolve() for x in sys.argv[1:]))
