"""Current scene12 DD pair and receiver shoe, uniform private CPU views."""
from pathlib import Path
from fractions import Fraction
import os, json, hashlib, runpy, math, time
os.environ['OPENBLAS_NUM_THREADS'] = '1'
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps
import av
H = Path(__file__).resolve().parent
C = H.parent
P = C / 'imb-kick-swept-20261119/readback/positions'
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    start = time.monotonic()
    out = H / 'source-visual'
    out.mkdir()
    (out / 'clean').mkdir()
    (out / 'titled').mkdir()
    review_path = H / 'RECEIVER-SUPPORT.PRIVATE.json'
    assert sha(review_path) == '31925ccfe0bcd8a5123007cfa8d1fa5d5f44187433e0edf60ba0d1aca99bc24e'
    review = json.loads(review_path.read_bytes())
    rows = {r['name']: r for r in json.loads((P / 'PACKED-KICK-SHOES.PRIVATE.json').read_bytes())['records']}
    def read(folder, row, kind, tail):
        path = folder / (row['name'] + '.' + kind + '.f32')
        assert sha(path) == row['worldSha256' if kind == 'world' else 'sampleSha256']
        return np.fromfile(path, dtype='<f4').reshape((row['samples'],) + tail)[::4].astype(float)
    actors = []
    for prefix in ('kick', 'fall'):
        parts = [read(P, rows[prefix + '_' + name], 'world', (96, 7)) for name in ('strike', 'watch', 'rise', 'return')]
        actors.append(np.concatenate([p[:-1] for p in parts] + [parts[-1][-1:]]))
    poses = np.stack(actors)
    current = C / 'imb-kick-pivot-fit-20261119/candidate-r2/positions'
    cr = json.loads((current / 'PACKED-KICK-CANDIDATE.PRIVATE.json').read_bytes())['records'][0]
    assert cr['sourceSha256'] == 'f4960e949625407888dc05ffd96aeac5addde0d984c1773952e90f8139bcccf8'
    poses[0, :319] = read(current, cr, 'world', (96, 7))
    poses[1, :, :, 0] -= 1.1150248461840442
    poses[1, :, :, 2] += 2.0579388732688373
    source_path = C / 'imb-counter-pair-loop-20261119/Render-Counter-Cycle.py'
    assert sha(source_path) == '7c63eada6addd64360bfec3ad6e629ea2b12a7d30b07e5ff321d1146aa3a761c'
    renderer = runpy.run_path(str(source_path))
    globals_ = renderer['make_frame'].__globals__
    pair = C / 'motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification'
    reader = C / 'asset-tool-stable-execution-20261026/prepared-shared233-r2/public/tools/asset-reference-pipeline/decoder/FmdlReader.py'
    geometry = renderer['read_meshes'](pair, reader)
    points = poses[..., :3].reshape(-1, 3)
    centre = (points.min(0) + points.max(0)) / 2
    cameras = []
    for degrees in (35, 125):
        yaw = math.radians(degrees)
        view = renderer['unit']([math.sin(yaw), .22, math.cos(yaw)])
        right = renderer['unit'](np.cross([0, 1, 0], view))
        up = renderer['unit'](np.cross(view, right))
        matrix = np.asarray([right, up, view]).T
        projection = (points - centre) @ matrix
        scale = min(650 / np.ptp(projection[:, 0]), 305 / np.ptp(projection[:, 1])) * .86
        cameras.append((matrix, scale))
    shoe_parts = [read(P, rows['fall_' + name], 'soles', (2, 142, 3)) for name in ('strike', 'watch', 'rise', 'return')]
    shoes = np.concatenate([p[:-1] for p in shoe_parts] + [shoe_parts[-1][-1:]])
    shoes[..., 0] -= 1.1150248461840442
    shoes[..., 2] += 2.0579388732688373
    font = ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf', 20)
    small = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf', 15)
    def project(xyz, view):
        matrix, scale = cameras[view]
        p = (xyz - centre) @ matrix
        return np.rint(p[:, :2] * [scale, -scale] + [360, 207]).astype(int), p[:, 2]
    crops = {}
    for label, first, last in [('context', 600, 880), ('join', 689, 789), ('prep', 110, 145)]:
        crops[label] = []
        for view in (0, 1):
            xy, _ = project(shoes[first:last + 1, 1].reshape(-1, 3), view)
            lo, hi = xy.min(0), xy.max(0)
            crops[label].append((max(0, int(lo[0]) - 23), max(37, int(lo[1]) - 36), min(720, int(hi[0]) + 24), min(373, int(hi[1]) + 26)))
    def board(frame, crop_label, subtitle=''):
        canvas = Image.new('RGB', (1440, 690), (18, 24, 29))
        draw = ImageDraw.Draw(canvas)
        for view in (0, 1):
            matrix, scale = cameras[view]
            globals_['project'] = lambda xyz, ignored, v=view: project(xyz, v)
            background = renderer['backdrop'](matrix)
            image = renderer['make_frame'](poses[:, frame], *geometry, matrix, background, frame)
            pen = ImageDraw.Draw(image)
            pen.rectangle((0, 0, 720, 36), fill=(25, 32, 38))
            pen.rectangle((0, 373, 720, 404), fill=(25, 32, 38))
            pen.text((10, 7), 'Current DD pair / receiver orange / view ' + str(view + 1), font=font, fill=(242, 244, 240))
            pen.text((10, 380), 'Owned-mesh reconstruction; no native/force acceptance', font=small, fill=(224, 230, 225))
            x = view * 720
            canvas.paste(image, (x, 35))
            detail = ImageOps.contain(image.crop(crops[crop_label][view]), (720, 220), Image.Resampling.LANCZOS)
            letterbox = Image.new('RGB', (720, 220), (18, 24, 29))
            letterbox.paste(detail, ((720 - detail.width) // 2, (220 - detail.height) // 2))
            canvas.paste(letterbox, (x, 439))
        draw.text((10, 8), subtitle or 'Receiver support review / actual cut719 / peak718-748', font=font, fill=(242, 244, 240))
        draw.text((10, 664), f'Absolute interval{frame} | {frame / 30:.3f}s | full-speed selected clock | uniform right-shoe detail | originals unchanged', font=small, fill=(224, 230, 225))
        return canvas
    stills = []
    for rank, flag in enumerate(review['flagsRanked'], 1):
        frame = round(sum(flag['peak']) / 2)
        crop = 'prep' if frame < 150 else 'join' if 680 <= frame <= 800 else 'context'
        # For early falling/settling ranks use the context boot crop only as a
        # labelled body overview; the affected foot need not be in that inset.
        caption = f"Rank{rank}: {flag['foot']} | peak{flag['peak']} | {flag['commonMm']:.3f}mm | {flag['phaseContext']}"
        image = board(frame, crop, caption)
        image.save(out / 'titled' / f'rank-{rank:02}-{frame:04}.png')
        image.crop((0, 72, 1440, 408)).save(out / 'clean' / f'rank-{rank:02}-{frame:04}.png')
        stills.append(image.resize((720, 345), Image.Resampling.LANCZOS))
    sheet = Image.new('RGB', (1440, 345 * ((len(stills) + 1) // 2)), (18, 24, 29))
    for i, image in enumerate(stills):
        sheet.paste(image, ((i % 2) * 720, (i // 2) * 345))
    sheet.save(out / 'Receiver-flag-contexts.png')
    for frame in (649, 658, 689, 718, 719, 720, 733, 748, 766, 850):
        board(frame, 'join' if 689 <= frame <= 789 else 'context').save(out / 'titled' / f'frame-{frame:04}.png')
    clips = []
    def encode(label, indices, fps, crop):
        movie = out / (label + '.mp4')
        gif_frames = []
        with av.open(str(movie), 'w', options={'movflags': '+faststart'}) as destination:
            stream = destination.add_stream('libx264', rate=Fraction(fps, 1))
            stream.width, stream.height, stream.pix_fmt = 1440, 690, 'yuv420p'
            stream.codec_context.thread_count = 1
            stream.options = {'crf': '18', 'preset': 'fast'}
            for i, frame in enumerate(indices):
                assert time.monotonic() - start < 180, 'Finite180s single-CPU receiver preview bound'
                image = board(frame, crop)
                if i % 2 == 0:
                    gif_frames.append(image.resize((480, 230), Image.Resampling.LANCZOS))
                for packet in stream.encode(av.VideoFrame.from_image(image)):
                    destination.mux(packet)
            for packet in stream.encode():
                destination.mux(packet)
        gif = out / (label + '.titled.gif')
        duration = 2000 / fps
        gif_frames[0].save(gif, save_all=True, append_images=gif_frames[1:], duration=[round((i + 1) * duration) - round(i * duration) for i in range(len(gif_frames))], loop=0, optimize=False)
        gif_frames[len(gif_frames) // 2].save(out / (label + '.thumbnail.png'))
        with av.open(str(movie)) as video:
            stamps = [f.pts for f in video.decode(video=0)]
        assert len(stamps) == len(indices) and stamps == sorted(set(stamps))
        clips.append({'label': label, 'first': indices[0], 'last': indices[-1], 'sampleStride': indices[1] - indices[0], 'fps': fps,
                      'movie': {'path': str(movie), 'sha256': sha(movie), 'bytes': movie.stat().st_size}, 'gif': {'path': str(gif), 'sha256': sha(gif), 'bytes': gif.stat().st_size}})
        print('CLOSED_VIDEO', label, flush=True)
    encode('Receiver-recovery-context-600-880', list(range(600, 881, 2)), 15, 'context')
    encode('Receiver-join-and-recovery-689-789', list(range(689, 790)), 30, 'join')
    encode('Receiver-pre-impact-step-110-145', list(range(110, 146)), 30, 'prep')
    result = {'status': 'SOURCE_REVIEW_RENDERED', 'nativeGameplay': False, 'noMotionChanged': True, 'sourceStage': 'scene.12', 'sourceReviewSha256': sha(review_path),
              'rendererSha256': sha(source_path), 'readerSha256': sha(reader), 'uniformScale': True, 'cropPixels': crops, 'views': 2, 'clips': clips,
              'contactSheet': {'path': str(out / 'Receiver-flag-contexts.png'), 'sha256': sha(out / 'Receiver-flag-contexts.png')},
              'elapsedSeconds': time.monotonic() - start, 'limits': 'Same-game DD body/reference heads and colors; source floor is reconstructed. No cloth, forces, native anchors, prop occupancy or engine playback proof. Contact-sheet insets for early fall are context crops, not a measured close view.'}
    with (out / 'VISUAL-SOURCE-REVIEW.PRIVATE.json').open('x', encoding='utf-8') as f:
        json.dump(result, f, indent=2)
    print('RENDER_EXIT', sha(out / 'VISUAL-SOURCE-REVIEW.PRIVATE.json'), flush=True)
if __name__ == '__main__':
    main()
