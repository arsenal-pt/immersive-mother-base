"""Show the same two DD soldiers at normal preview speed through a full role exchange."""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import sys
import time

for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"
sys.path.insert(0, "G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/python-libs")
import av
import numpy as np
from PIL import Image, ImageDraw, ImageFont


def info(path):
    with path.open("rb") as source:
        sha = hashlib.file_digest(source, "sha256").hexdigest()
    return {"path": str(path), "bytes": path.stat().st_size, "sha256": sha}


def camera(poses, direction):
    look = np.array(direction, dtype=float)
    look /= np.linalg.norm(look)
    right = np.cross((0, 1, 0), look)
    right /= np.linalg.norm(right)
    view = np.array((right, np.cross(look, right), look)).T
    cloud = poses[..., :3].reshape(-1, 3) @ view
    center = (cloud.min(axis=0) + cloud.max(axis=0)) / 2
    scale = min(625/(np.ptp(cloud[:, 0])+.65), 255/(np.ptp(cloud[:, 1])+.50))
    return view, center, scale


def project(vertices, cam):
    view, center, scale = cam
    local = vertices @ view - center
    pixels = np.rint(local[:, :2]*(scale, -scale) + (360, 204)).astype(int)
    return pixels, local[:, 2]


def grid(cam):
    image = Image.new("RGB", (720, 404), (33, 42, 49))
    draw = ImageDraw.Draw(image)
    for tick in np.arange(-4, 4.01, .5):
        for ends in (((tick, 0, -4), (tick, 0, 4)), ((-4, 0, tick), (4, 0, tick))):
            pixels, _ = project(np.array(ends), cam)
            draw.line(pixels.reshape(-1).tolist(), fill=(62, 76, 82))
    return image


def render(native_root, cycle, review_hash, destination):
    report_file = cycle/"TWO-ROUND-CONTINUITY.PRIVATE.json"
    if info(report_file)["sha256"] != review_hash:
        raise ValueError("Unexpected cycle receipt")
    report = json.loads(report_file.read_bytes())
    if report["twoRoundIntervals"] != 1376 or report["cutsAfterIntervals"] != [592, 688, 1280, 1376]:
        raise ValueError("Unexpected forward timing")
    if set(report["outputs"]) != {"A", "B"}:
        raise ValueError("Missing physical soldier tracks")
    library = native_root/"imb-counter-pair-loop-20261119/Render-Counter-Cycle.py"
    if info(library)["sha256"] != "7c63eada6addd64360bfec3ad6e629ea2b12a7d30b07e5ff321d1146aa3a761c":
        raise ValueError("Unexpected DD mesh renderer")
    adapter = Path(__file__).resolve().parent.parent/"tools/scene23_storage.py"
    if info(adapter)["sha256"] != "5999391735b9218f6031c64ebb738d4280efd587178ac41b4638720142833995":
        raise ValueError("Unexpected native memory implementation")
    memory_type = runpy.run_path(str(adapter))["MemoryStatus"]
    def resources(start=False):
        data = memory_type()
        data.length = ctypes.sizeof(data)
        valid = bool(ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(data)))
        free = {d: shutil.disk_usage(d+":/").free for d in ("C", "E", "J")}
        passed = valid and data.availablePhysical >= (9 if start else 4)*1024**3
        passed = passed and all(value >= (11 if start and drive == "J" else 10)*1024**3 for drive, value in free.items())
        return {"passed": passed, "availableMemory": data.availablePhysical if valid else None, "freeDriveBytes": free}

    destination.mkdir()
    admission = resources(start=True)
    (destination/"admission.json").write_text(json.dumps(admission, indent=2), encoding="utf-8")
    if not admission["passed"]:
        raise RuntimeError("The private preview must wait for its normal memory and disk reserves")
    started = time.monotonic()
    tracks = []
    for actor in ("A", "B"):
        entry = report["outputs"][actor]
        path = cycle/(actor+".two-rounds.world.f32")
        if entry["file"] != path.name or entry["sha256"] != info(path)["sha256"] or entry["samples"] != 1376:
            raise ValueError("Wrong two-round motion")
        tracks.append(np.fromfile(path, dtype="<f4").reshape(1376, 96, 7))
    poses = np.stack(tracks).astype(float)
    cameras = [camera(poses, angle) for angle in ((1, .28, .25), (-.72, .30, .90))]
    backgrounds = [grid(cam) for cam in cameras]
    lib = runpy.run_path(str(library))
    pair = native_root/"motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification"
    reader = native_root/"asset-tool-stable-execution-20261026/prepared-shared233-r2/public/tools/asset-reference-pipeline/decoder/FmdlReader.py"
    actors, triangles, groups, skin = lib["read_meshes"](pair, reader)
    light = lib["unit"]([.78, 1, -.25])
    pigments = (*lib["UNIFORMS"], lib["SKIN"])
    palette = [tuple(round(c*t/63) for c in color) for color in pigments for t in range(64)]
    title = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 25)
    caption = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 20)

    def frame(number):
        vertices = []
        for actor, parts in enumerate(actors):
            pose = poses[actor, number]
            matrices = lib["rotations"](pose[:, 3:])
            vertices.extend(skin(part, matrices, pose[:, :3]) for part in parts)
        world = np.concatenate(vertices)
        faces = world[triangles]
        normals = np.cross(faces[:, 1]-faces[:, 0], faces[:, 2]-faces[:, 0])
        normals /= np.maximum(np.linalg.norm(normals, axis=1)[:, None], 1e-10)
        result = Image.new("RGB", (1440, 480), (25, 32, 38))
        for index, cam in enumerate(cameras):
            pixels, depths = project(world, cam)
            if pixels.min(0).min() < 2 or pixels[:, 0].max() > 717 or pixels[:, 1].max() > 401:
                raise ValueError(f"DD mesh leaves the camera at source frame {number}")
            normal = np.where((normals @ cam[0][:, 2] < 0)[:, None], -normals, normals)
            shades = np.clip(((.38+.62*np.maximum(0, normal @ light))*63).astype(int), 0, 63)
            order = np.argsort(depths[triangles].mean(axis=1), kind="stable")
            panel = backgrounds[index].copy()
            draw = ImageDraw.Draw(panel)
            for polygon, color in zip(pixels[triangles[order]].reshape(-1, 6).tolist(), (groups[order]*64+shades[order]).tolist()):
                draw.polygon(polygon, fill=palette[color])
            result.paste(panel, (720*index, 39))
        phase = number % 688
        if phase <= 135:
            action = "Counter"
        elif phase <= 159:
            action = "Landing"
        elif phase <= 592:
            action = "Getting back to guard"
        else:
            action = "Stepping into the opposite roles"
        draw = ImageDraw.Draw(result)
        draw.text((12, 3), "Diamond Dogs  /  Two rounds of counter training", font=title, fill=(245, 244, 238))
        draw.text((12, 447), f"Round {1+number//688}   ·   {action}   ·   {number/30:.1f} s", font=caption, fill=(236, 239, 232))
        draw.text((870, 447), "DD model preview   ·   30 fps   ·   weapon omitted", font=caption, fill=(199, 212, 212))
        return result

    movie = destination/"Diamond-Dogs-two-round-counter.mp4"
    gif = destination/"Diamond-Dogs-two-round-counter.gif"
    board = Image.new("RGB", (1440, 960), (25, 32, 38))
    stills = [0, 135, 450, 645, 688, 823, 1138, 1333]
    gif_frames = []
    with av.open(str(movie), "w", options={"movflags": "+faststart"}) as container:
        stream = container.add_stream("libx264", rate=30)
        stream.width, stream.height = 1440, 480
        stream.pix_fmt = "yuv420p"
        stream.codec_context.thread_count = 1
        stream.options = {"crf": "20", "preset": "fast"}
        for number in range(1376):
            if number % 30 == 0 and (time.monotonic()-started > 298 or not resources()["passed"]):
                raise RuntimeError("Preview reached its time or resource limit")
            image = frame(number)
            for packet in stream.encode(av.VideoFrame.from_image(image)):
                container.mux(packet)
            if number % 5 == 0:
                gif_frames.append(image.resize((600, 200), Image.Resampling.LANCZOS))
            if number in stills:
                pos = stills.index(number)
                board.paste(image.resize((720, 240), Image.Resampling.LANCZOS), (pos%2*720, pos//2*240))
        for packet in stream.encode():
            container.mux(packet)
    delays = [(round(min((i+1)*5, 1376)/30*100)-round(i*5/30*100))*10 for i in range(len(gif_frames))]
    gif_frames[0].save(gif, save_all=True, append_images=gif_frames[1:], duration=delays, loop=0, disposal=2, optimize=False)
    sheet = destination/"Diamond-Dogs-two-rounds.jpg"
    board.save(sheet, quality=93)
    with av.open(str(movie)) as container:
        ticks = [img.pts for img in container.decode(video=0)]
    if len(ticks) != 1376 or ticks != sorted(set(ticks)):
        raise ValueError("The encoded movie dropped or repeated poses")
    assets = [info(path) for path in (movie, gif, sheet)]
    if any(item["bytes"] > 16*1024**2 for item in assets) or sum(i["bytes"] for i in assets) > 32*1024**2:
        raise ValueError("Preview exceeded its output budget")
    receipt = {"twoRounds": True, "physicalIdentities": ["A", "B"], "uniqueSourceFrames": len(ticks),
               "previewFps": 30, "fixedViews": 2, "nativeGame": False, "heldPropShown": False,
               "continuity": info(report_file), "assets": assets, "seconds": time.monotonic()-started}
    (destination/"PREVIEW.PRIVATE.json").write_text(json.dumps(receipt, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(assets))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("native_root", type=Path)
    parser.add_argument("cycle", type=Path)
    parser.add_argument("review_hash")
    parser.add_argument("destination", type=Path)
    opts = parser.parse_args()
    render(opts.native_root, opts.cycle, opts.review_hash, opts.destination)

