"""Fixed two-view ordinary DD preview, reconstructed from reopened integer poses."""
from pathlib import Path
import hashlib
import json
import math
import os
import runpy
import sys
import time
for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"
sys.path.insert(0,"G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/python-libs")
import av
import numpy as np
from PIL import Image, ImageDraw, ImageFont
CASE = Path(__file__).resolve().parent
N = CASE.parent.parent

def info(path):
    data = path.read_bytes()
    return {"path":str(path),"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}

def build():
    started = time.monotonic()
    out = CASE / "preview-r1"
    out.mkdir()
    library = N / "imb-counter-pair-loop-20261119/Render-Counter-Cycle.py"
    assert info(library)["sha256"] == "7c63eada6addd64360bfec3ad6e629ea2b12a7d30b07e5ff321d1146aa3a761c"
    r = runpy.run_path(str(library))
    reader = N / "asset-tool-stable-execution-20261026/prepared-shared233-r2/public/tools/asset-reference-pipeline/decoder/FmdlReader.py"
    pair = N / "motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification"
    actors, faces, groups, skinned = r["read_meshes"](pair,reader)
    posefiles = [CASE / ("bridge-r1/"+role+".cycle.world.f32") for role in ("gun_player","gun_soldier")]
    poses = np.stack([np.fromfile(p,dtype="<f4").reshape(593,96,7) for p in posefiles]).astype(float)
    cameras = []
    for view in ([1,.28,.25],[-.72,.30,.90]):
        view = r["unit"](view)
        right = r["unit"](np.cross([0,1,0],view))
        up = r["unit"](np.cross(view,right))
        camera = np.array([right,up,view]).T
        cloud = poses[...,:3].reshape(-1,3) @ camera
        offset = (cloud.min(axis=0)+cloud.max(axis=0))/2
        scale = min(625/(np.ptp(cloud[:,0])+.65),255/(np.ptp(cloud[:,1])+.50))
        cameras.append((camera,offset,scale))
    light = r["unit"]([.78,1,-.25])
    pigments = ((97,164,196),(207,135,82),(190,153,126))
    palette = [tuple(round(c*(bucket/63)) for c in color) for color in pigments for bucket in range(64)]
    title = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf",25)
    font = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf",20)
    def project(xyz, camera, offset, scale):
        data = xyz @ camera - offset
        return np.rint(data[:,:2]*[scale,-scale]+[360,205]).astype(int),data[:,2]
    backgrounds = []
    for camera,offset,scale in cameras:
        image = Image.new("RGB",(720,404),(33,42,49))
        draw = ImageDraw.Draw(image)
        for tick in np.arange(-2,4.01,.5):
            for line in ([[tick,0,-2],[tick,0,4]],[[-2,0,tick],[4,0,tick]]):
                xy,_ = project(np.asarray(line),camera,offset,scale)
                draw.line(xy.reshape(-1).tolist(),fill=(62,76,82),width=1)
        backgrounds.append(image)
    def frame_at(number):
        vertices = []
        for actor,parts in enumerate(actors):
            pose = poses[actor,number]
            matrices = r["rotations"](pose[:,3:])
            vertices.extend(skinned(mesh,matrices,pose[:,:3]) for mesh in parts)
        world = np.concatenate(vertices)
        triangles = world[faces]
        normal = np.cross(triangles[:,1]-triangles[:,0],triangles[:,2]-triangles[:,0])
        normal /= np.maximum(np.linalg.norm(normal,axis=1)[:,None],1e-10)
        image = Image.new("RGB",(1440,404))
        for panel,(camera,offset,scale) in enumerate(cameras):
            xy,depth = project(world,camera,offset,scale)
            assert xy[:,0].min()>2 and xy[:,0].max()<718 and xy[:,1].min()>2 and xy[:,1].max()<402
            n = normal.copy()
            n[n@camera[:,2]<0] *= -1
            shade = np.clip(((.38+.62*np.maximum(0,n@light))*63).astype(int),0,63)
            order = np.argsort(depth[faces].mean(axis=1),kind="stable")
            polygons = xy[faces[order]].reshape(-1,6).tolist()
            colors = (64*groups[order]+shade[order]).tolist()
            panel_image = backgrounds[panel].copy()
            pen = ImageDraw.Draw(panel_image)
            for polygon,color in zip(polygons,colors):
                pen.polygon(polygon,fill=palette[color])
            image.paste(panel_image,(panel*720,0))
        return image
    def titled(clean, number):
        image = Image.new("RGB",(1440,480),(25,32,38))
        image.paste(clean,(0,39))
        pen = ImageDraw.Draw(image)
        pen.text((12,4),"MGSV gun-counter  /  authored forward DD recovery",font=title,fill=(244,245,237))
        phase = "Unchanged stock action135" if number<=135 else "New forward bridge24" if number<=159 else "Retained forward rise + watch433"
        pen.text((12,448),f"{number/30:05.2f} s   {phase}",font=font,fill=(233,237,230))
        pen.text((750,448),"Offline rig · 30 FPS assumption · no weapon-transfer proof",font=font,fill=(197,211,213))
        return image
    clean_path = out/"Gun-counter-forward-recovery-clean.mp4"
    movie_path = out/"Gun-counter-forward-recovery-titled.mp4"
    samples = {0,120,135,147,159,250,362,450,550,592}
    sheet = []
    gif_frames = []
    with av.open(str(clean_path),"w",options={"movflags":"+faststart"}) as clean_container, av.open(str(movie_path),"w",options={"movflags":"+faststart"}) as titled_container:
        streams = []
        for container,width,height in ((clean_container,1440,404),(titled_container,1440,480)):
            stream = container.add_stream("libx264",rate=30)
            stream.width,stream.height = width,height
            stream.pix_fmt = "yuv420p"
            stream.codec_context.thread_count = 1
            stream.options = {"crf":"20","preset":"fast"}
            streams.append((container,stream))
        for frame in range(593):
            if time.monotonic()-started>300:
                raise TimeoutError("Single-worker300s preview bound")
            clean = frame_at(frame)
            labeled = titled(clean,frame)
            for (container,stream),image in zip(streams,(clean,labeled)):
                for packet in stream.encode(av.VideoFrame.from_image(image)):
                    container.mux(packet)
            if frame%3==0:
                gif_frames.append(labeled.resize((720,240),Image.Resampling.LANCZOS))
            if frame in samples:
                still = out/f"frame-{frame:04d}.png"
                labeled.save(still)
                sheet.append((frame,labeled.resize((720,240),Image.Resampling.LANCZOS)))
        for container,stream in streams:
            for packet in stream.encode():
                container.mux(packet)
    gif_path = out/"Gun-counter-forward-recovery.gif"
    durations = [100]*len(gif_frames)
    durations[-1] = 70
    gif_frames[0].save(gif_path,save_all=True,append_images=gif_frames[1:],duration=durations,
        loop=0,optimize=False,disposal=2)
    thumbnail = out/"Gun-counter-forward-recovery-thumbnail.png"
    sheet[-2][1].save(thumbnail)
    board = Image.new("RGB",(1440,240*5),(25,32,38))
    for index,(_,image) in enumerate(sheet):
        board.paste(image,((index%2)*720,(index//2)*240))
    board.save(out/"Gun-counter-recovery-contact-sheet.jpg",quality=93)
    for path in (clean_path,movie_path):
        with av.open(str(path)) as container:
            times = [frame.pts for frame in container.decode(video=0)]
        assert len(times)==593 and times==sorted(set(times))
    result = {"schema":"gun-recovery-two-view-preview-v1","nativeGameplay":False,
        "fps":30,"frames":593,"sourceIntervals":592,"seconds":593/30,
        "fixedCameras":True,"views":2,"fullOrdinaryDDMeshes":True,
        "clean":info(clean_path),"titled":info(movie_path),"gif":info(gif_path),"thumbnail":info(thumbnail),
        "inputs":[info(p) for p in posefiles],"rendererLibrary":info(library),"fmdlReader":info(reader),
        "durationSeconds":time.monotonic()-started,
        "limits":["New24-frame bridge then retained forward rise/watch. Not a cyclic disarm.",
            "Source action shoe intersections are preserved, not repaired.",
            "No prop present, ownership or native gameplay implied.",
            "GIF10FPS sampling, duration19.77s; MP4 is30FPS assumed preview rate."]}
    with (out/"PREVIEW.PRIVATE.json").open("x",encoding="utf-8") as stream:
        json.dump(result,stream,indent=2)
    print(json.dumps(result,indent=2))
if __name__=="__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        build()
    except Exception:
        import traceback
        traceback.print_exc()
        raise SystemExit(1)
