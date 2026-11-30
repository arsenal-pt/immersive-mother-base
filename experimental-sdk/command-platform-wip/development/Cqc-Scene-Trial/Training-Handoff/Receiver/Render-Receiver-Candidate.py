"""Private current/candidate receiver comparison and unobscured rear recovery views."""
from pathlib import Path
from fractions import Fraction
import os, json, hashlib, runpy, math, time
os.environ['OPENBLAS_NUM_THREADS'] = '1'
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps
import av
H = Path(__file__).resolve().parent
C = H.parent
B = C / 'imb-kick-swept-20261119/readback/positions'
A = H / 'upright-step-r1/positions'
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    started = time.monotonic()
    out = H / 'candidate-visual'
    out.mkdir()
    (out / 'clean').mkdir()
    (out / 'titled').mkdir()
    qa = H / 'UPRIGHT-STEP-REVIEW.PRIVATE.json'
    assert sha(qa) == '3d967d2776b10dbaa1af31ad92f4d5fcef9bacb0d76ac8c98e084314a75e1150'
    rows = {r['name']: r for r in json.loads((B / 'PACKED-KICK-SHOES.PRIVATE.json').read_bytes())['records']}
    candidate = json.loads((A / 'PACKED-RECEIVER-STEP.PRIVATE.json').read_bytes())['records'][0]
    def read(folder, row, kind, tail):
        p = folder / (row['name'] + '.' + kind + '.f32')
        assert sha(p) == row['worldSha256' if kind == 'world' else 'sampleSha256']
        return np.fromfile(p, dtype='<f4').reshape((row['samples'],) + tail)[::4].astype(float)
    actors = []
    for prefix in ('kick', 'fall'):
        parts = [read(B, rows[prefix + '_' + n], 'world', (96, 7)) for n in ('strike', 'watch', 'rise', 'return')]
        actors.append(np.concatenate([p[:-1] for p in parts] + [parts[-1][-1:]]))
    before = np.stack(actors)
    current = C / 'imb-kick-pivot-fit-20261119/candidate-r2/positions'
    cr = json.loads((current / 'PACKED-KICK-CANDIDATE.PRIVATE.json').read_bytes())['records'][0]
    before[0, :319] = read(current, cr, 'world', (96, 7))
    before[1, :, :, 0] -= 1.1150248461840442
    before[1, :, :, 2] += 2.0579388732688373
    after = before.copy()
    updated = read(A, candidate, 'world', (96, 7))
    updated[:, :, 0] -= 1.1150248461840442
    updated[:, :, 2] += 2.0579388732688373
    after[1, 719:] = updated
    shoe_parts = [read(B, rows['fall_' + n], 'soles', (2, 142, 3)) for n in ('strike', 'watch', 'rise', 'return')]
    old_shoe = np.concatenate([p[:-1] for p in shoe_parts] + [shoe_parts[-1][-1:]])
    new_shoe = old_shoe.copy()
    new_shoe[719:] = read(A, candidate, 'soles', (2, 142, 3))
    for shoe in (old_shoe, new_shoe):
        shoe[..., 0] -= 1.1150248461840442
        shoe[..., 2] += 2.0579388732688373
    source = C / 'imb-counter-pair-loop-20261119/Render-Counter-Cycle.py'
    r = runpy.run_path(str(source))
    g = r['make_frame'].__globals__
    pair = C / 'motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification'
    reader = C / 'asset-tool-stable-execution-20261026/prepared-shared233-r2/public/tools/asset-reference-pipeline/decoder/FmdlReader.py'
    geometry = r['read_meshes'](pair, reader)
    points = np.concatenate([x[..., :3].reshape(-1, 3) for x in (before, after)])
    centre = (points.min(0) + points.max(0)) / 2
    cameras = []
    for degrees in (35, 125, 215, 305):
        a = math.radians(degrees)
        view = r['unit']([math.sin(a), .22, math.cos(a)])
        right = r['unit'](np.cross([0, 1, 0], view))
        up = r['unit'](np.cross(view, right))
        matrix = np.asarray([right, up, view]).T
        projected = (points - centre) @ matrix
        scale = min(650 / np.ptp(projected[:, 0]), 305 / np.ptp(projected[:, 1])) * .86
        cameras.append((matrix, scale))
    def project(xyz, view):
        matrix, scale = cameras[view]
        p = (xyz - centre) @ matrix
        return np.rint(p[:, :2] * [scale, -scale] + [360, 207]).astype(int), p[:, 2]
    crops = {}
    for label, first, last in [('context', 719, 837), ('late', 830, 880), ('rear', 718, 748)]:
        crops[label] = []
        p = np.concatenate([x[first:last + 1, 1].reshape(-1, 3) for x in (old_shoe, new_shoe)])
        for view in range(4):
            xy, _ = project(p, view)
            lo, hi = xy.min(0), xy.max(0)
            crops[label].append((max(0, int(lo[0]) - 24), max(37, int(lo[1]) - 40), min(720, int(hi[0]) + 25), min(373, int(hi[1]) + 27)))
    font = ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf', 20)
    small = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf', 15)
    def board(frame, mode):
        canvas = Image.new('RGB', (1440, 690), (18, 24, 29))
        draw = ImageDraw.Draw(canvas)
        focus = 'rear' if mode == 'rear' else 'late' if frame >= 838 else 'context'
        for column in (0, 1):
            view = column + 2 if mode == 'rear' else 0
            data = before if mode == 'rear' or column == 0 else after
            matrix, scale = cameras[view]
            g['project'] = lambda xyz, ignored, v=view: project(xyz, v)
            image = r['make_frame'](data[:, frame], *geometry, matrix, r['backdrop'](matrix), frame)
            pen = ImageDraw.Draw(image)
            pen.rectangle((0, 0, 720, 36), fill=(25, 32, 38))
            pen.rectangle((0, 373, 720, 404), fill=(25, 32, 38))
            title = 'Unchanged kneeling source / rear ' + str(column + 1) if mode == 'rear' else 'Scene12 receiver source' if column == 0 else 'Private upright clearance candidate'
            pen.text((10, 7), 'Ordinary DD pair / receiver orange', font=font, fill=(244, 244, 240))
            pen.text((10, 380), 'Reconstructed owned mesh; no native/force acceptance', font=small, fill=(225, 231, 225))
            x = column * 720
            canvas.paste(image, (x, 35))
            detail = ImageOps.contain(image.crop(crops[focus][view]), (720, 220), Image.Resampling.LANCZOS)
            box = Image.new('RGB', (720, 220), (18, 24, 29))
            box.paste(detail, ((720 - detail.width) // 2, (220 - detail.height) // 2))
            canvas.paste(box, (x, 439))
            draw.text((x + 10, 8), title, font=font, fill=(244, 244, 240))
        note = 'hand/knee-supported recovery preserved' if mode == 'rear' else 'same sourceXZ/clock; exact six-step return870-966'
        draw.text((10, 664), f'Absolute interval{frame} | {frame / 30:.3f}s | full-speed selected clock | uniform shoe detail | ' + note, font=small, fill=(225, 231, 225))
        return canvas
    stills = []
    for frame in (838, 844, 850, 854, 859, 866, 870, 878):
        image = board(frame, 'compare')
        image.save(out / 'titled' / f'{frame:04}.png')
        image.crop((0, 72, 1440, 408)).save(out / 'clean' / f'{frame:04}.png')
        stills.append(image.resize((720, 345), Image.Resampling.LANCZOS))
    sheet = Image.new('RGB', (1440, 1380))
    for i, image in enumerate(stills):
        sheet.paste(image, ((i % 2) * 720, (i // 2) * 345))
    sheet.save(out / 'Receiver-step-before-after.png')
    board(733, 'rear').save(out / 'titled' / 'kneeling-rear-0733.png')
    clips = []
    def encode(label, frames, mode):
        movie = out / (label + '.mp4')
        gif_frames = []
        with av.open(str(movie), 'w', options={'movflags': '+faststart'}) as dest:
            stream = dest.add_stream('libx264', rate=Fraction(30, 1))
            stream.width, stream.height, stream.pix_fmt = 1440, 690, 'yuv420p'
            stream.codec_context.thread_count = 1
            stream.options = {'crf': '18', 'preset': 'fast'}
            for i, frame in enumerate(frames):
                assert time.monotonic() - started < 180, 'Finite180s single-CPU candidate render bound'
                image = board(frame, mode)
                if i % 2 == 0:
                    gif_frames.append(image.resize((480, 230), Image.Resampling.LANCZOS))
                for packet in stream.encode(av.VideoFrame.from_image(image)):
                    dest.mux(packet)
            for packet in stream.encode():
                dest.mux(packet)
        gif = out / (label + '.titled.gif')
        gif_frames[0].save(gif, save_all=True, append_images=gif_frames[1:], duration=[round((i + 1) * 2000 / 30) - round(i * 2000 / 30) for i in range(len(gif_frames))], loop=0, optimize=False)
        gif_frames[len(gif_frames) // 2].save(out / (label + '.thumbnail.png'))
        with av.open(str(movie)) as video:
            stamps = [f.pts for f in video.decode(video=0)]
        assert len(stamps) == len(frames) and stamps == sorted(set(stamps))
        clips.append({'label': label, 'first': frames[0], 'last': frames[-1], 'fps': 30, 'sampleStride': 1, 'mode': mode,
                      'movie': {'path': str(movie), 'sha256': sha(movie), 'bytes': movie.stat().st_size}, 'gif': {'path': str(gif), 'sha256': sha(gif), 'bytes': gif.stat().st_size}})
        print('CLOSED_VIDEO', label, flush=True)
    encode('Receiver-step-and-six-step-return-before-after', list(range(719, 967)), 'compare')
    encode('Receiver-upright-reposition-full-speed-830-880', list(range(830, 881)), 'compare')
    encode('Receiver-kneeling-boot-rear-718-748', list(range(718, 749)), 'rear')
    receipt = {'status': 'PRIVATE_CANDIDATE_AND_UNCHANGED_RECOVERY_RENDERED', 'nativeGameplay': False, 'sourceStage': 'scene.12',
               'qaSha256': sha(qa), 'rendererSha256': sha(source), 'readerSha256': sha(reader), 'uniformScale': True, 'cropPixels': crops,
               'clips': clips, 'contactSheet': {'path': str(out / 'Receiver-step-before-after.png'), 'sha256': sha(out / 'Receiver-step-before-after.png')},
               'elapsedSeconds': time.monotonic() - started, 'limits': 'Reference DD heads/colors and owned mesh. Kneeling motion preserved. No native floor, force, cloth, full collision or engine-speed acceptance.'}
    with (out / 'VISUAL-CANDIDATE.PRIVATE.json').open('x', encoding='utf-8') as f:
        json.dump(receipt, f, indent=2)
    print('RENDER_EXIT', sha(out / 'VISUAL-CANDIDATE.PRIVATE.json'), flush=True)
if __name__ == '__main__':
    main()
