"""Render an on-mark standing exchange from the private DD rig and verified scene.23 command times."""
from pathlib import Path
import hashlib
import json
import math
import os
import runpy
import sys
import time

for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[name] = '1'
import av
import numpy as np
from PIL import Image, ImageDraw, ImageFont


def verified(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError('Source changed: ' + path.name)
    return data


def point_xyz(point):
    return np.array([point[k] for k in 'xyz'], dtype=float)


def on_deck(body, anchor, heading, center):
    """Apply the recorded scene transform to positions and XYZW body quaternions."""
    out = body.copy()
    sn, cs = math.sin(heading), math.cos(heading)
    hs, hc = math.sin(heading/2), math.cos(heading/2)
    out[...,0] = cs*body[...,0] + sn*body[...,2]
    out[...,2] = cs*body[...,2] - sn*body[...,0]
    out[...,:3] += point_xyz(anchor) - center
    x,y,z,w = (body[...,i] for i in (3,4,5,6))
    out[...,3] = hc*x + hs*z
    out[...,4] = hc*y + hs*w
    out[...,5] = hc*z - hs*x
    out[...,6] = hc*w - hs*y
    return out


def build(root, dest, trace, acceptance):
    started = time.monotonic()
    facing = root/'imb-scene22-role-facing-20261120/ROLE-FACING-BOUND.PRIVATE.json'
    facing_sha = '714476ace941d53838d10c94312998af513a6882f2be8a2dbd2316d4580b8774'
    verified(facing, facing_sha)
    accepted=json.loads(acceptance.read_bytes())
    if accepted.get('status')!='STANDING_READY_HANDOFF_VERIFIED_OFFLINE' or accepted.get('nativeGameplay') is not False:
        raise ValueError('Unrecognized standing-handoff proof')
    ref=next(row for row in accepted['evidence'] if Path(row['path']).resolve()==trace.resolve())
    raw=json.loads(verified(trace,ref['sha256']))
    terminal = next(x['terminal'] for x in raw['terminals'] if x['terminal']['rehearsal']=='punch_counter')
    pair = next(s['last']['rehearsal'] for s in terminal['pairSessions'] if s['station']==1)
    starts = {(s['round'],s['id']):s for s in pair['continuousStarts'] if s['round'] in (2,3)}
    ends = {s['commandId']:s for s in pair['ends']}
    holds = {s['id']:s for s in pair['returns'] if s['round']==3}
    ids = sorted(holds)
    if len(ids)!=2 or any(holds[i].get('walkedReturn') or holds[i].get('kind')!='direct_completed_round' for i in ids):
        raise ValueError('This view needs a real on-mark role swap')
    roles = ('initiator','receiver')
    full_dir = root/'imbpunch11/fit-r7/positions'
    packed = json.loads(verified(full_dir/'PACKED-PUNCH-SHOES.PRIVATE.json',
                    '827146ea500544cf6c1cb89ec64eb06b3b4ed5915546b3e8e23e104cd4fd1589'))
    records = {x['name']:x for x in packed['records']}
    full = {}
    for role,name in zip(roles,('drill_lead','drill_partner')):
        data = verified(full_dir/(name+'.world.f32'),records[name]['worldSha256'])
        full[role] = np.frombuffer(data,dtype='<f4').reshape(1217,96,7)[::4].astype(float)
    full['receiver'][...,:3] -= [0.4806535840034485,0.0,0.8024905920028687]
    center = sum(point_xyz(starts[2,i]['anchor']) for i in ids)/2
    center[1] = 0.0
    decks = {}
    for i in ids:
        for rnd in (2,3):
            s = starts[rnd,i]
            if s['startFrame']!=0 or s['frames']!=304 or s['interpFrame']!=0:
                raise ValueError('Unexpected standing motion')
            decks[rnd,i] = on_deck(full[s['role']],s['anchor'],s['heading'],center)
        following = starts[3,i]; role = following['role']
        if starts[2,i]['role']==role:
            raise ValueError('The soldiers did not swap roles')
        if following.get('admissionKind')!='completed_round_at_own_mark' or following.get('holdCommandId') is not None:
            raise ValueError('Expected an observed direct on-mark continuation')
    gaps = []
    for i in ids:
        for frm,to in ((decks[2,i][-1],decks[3,i][0]),):
            dist = np.linalg.norm(frm[:,:3]-to[:,:3],axis=1).max()
            if dist>0.00001:
                raise ValueError(f'Wrong station or role transform: {dist} meters')
            gaps.append(float(dist))
    open_at, swap_at = (starts[r,ids[0]]['sentAt'] for r in (2,3))
    if any(abs(starts[r,ids[0]]['sentAt']-starts[r,ids[1]]['sentAt'])>1e-5 for r in (2,3)):
        raise ValueError('The pair did not start together')
    prior=ends[starts[2,ids[0]]['commandId']]['receivedAt']
    for i in ids:
        extra=[c for c in raw['commands'] if c.get('actor')==i and c.get('id')=='SpecialAction'
               and not c.get('disabled') and c.get('action')=='PlayMotion' and prior<=c['at']<swap_at
               and '/nlab_p51_010040_dd_hold_' in str(c.get('path',''))]
        if extra:
            raise ValueError('Found an intervening matched hold in the direct exchange')
    fps=30
    count=math.ceil((swap_at-open_at+304/30)*fps)+1
    if count>660: raise ValueError('Unexpected duration')
    render_source = root/'imb-counter-pair-loop-20261119/Render-Counter-Cycle.py'
    verified(render_source,'7c63eada6addd64360bfec3ad6e629ea2b12a7d30b07e5ff321d1146aa3a761c')
    r = runpy.run_path(str(render_source))
    reader=root/'asset-tool-stable-execution-20261026/prepared-shared233-r2/public/tools/asset-reference-pipeline/decoder/FmdlReader.py'
    geo=r['read_meshes'](root/'motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification',reader)
    along = point_xyz(starts[2,ids[1]]['anchor']) - point_xyz(starts[2,ids[0]]['anchor'])
    along[1]=0; along=r['unit'](along)
    view=r['unit'](np.array([-along[2],.24,along[0]]) + .24*along)
    right=r['unit'](np.cross([0,1,0],view)); up=r['unit'](np.cross(view,right))
    camera=np.array([right,up,view]).T
    cloud=np.concatenate([s[...,:3].reshape(-1,3) for s in decks.values()])
    projected=cloud@camera
    offset=(projected.min(axis=0)+projected.max(axis=0))/2
    scale=min(628/(np.ptp(projected[:,0])+.35),270/(np.ptp(projected[:,1])+.18))
    def project(xyz,unused):
        data=xyz@camera-offset
        return np.rint(data[:,:2]*[scale,-scale]+[360,204]).astype(int),data[:,2]
    r['make_frame'].__globals__['project']=project
    background=r['backdrop'](camera)
    head=ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',19)
    font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',15)
    output=dest/'Standing-CQC-forward-handoff.mp4'
    partial=dest/'Standing-CQC-forward-handoff.progress.mp4'
    if output.exists() or partial.exists():raise FileExistsError(output)
    sheets=[]
    samples={0,70,262,round((swap_at-open_at)*fps)-2,round((swap_at-open_at)*fps)+6,round((swap_at-open_at)*fps)+70}
    with av.open(str(partial),'w',options={'movflags':'+faststart'}) as container:
        video=container.add_stream('libx264',rate=fps)
        video.width,video.height=720,404
        video.pix_fmt='yuv420p';video.codec_context.thread_count=1
        video.options={'crf':'18','preset':'fast'}
        for ix in range(count):
            if time.monotonic()-started>240:
                raise TimeoutError('The reviewed 240-second single-worker preview window ended')
            t=open_at+ix/fps
            poses=[]
            for i in ids:
                if t>=swap_at:
                    poses.append(decks[3,i][min(304,int((t-swap_at)*30+.5))])
                else:
                    poses.append(decks[2,i][min(304,int((t-open_at)*30+.5))])
            image=r['make_frame'](np.stack(poses),*geo,camera,background,ix)
            draw=ImageDraw.Draw(image)
            round_number=2 if t<swap_at else 3
            first_id=next(i for i in ids if starts[round_number,i]['role']=='initiator')
            label='Blue starts' if first_id==ids[0] else 'Orange starts'
            if prior<=t<swap_at: label='Changing roles'
            draw.rectangle((0,0,720,36),fill=(25,32,38))
            draw.text((12,5),'Standing CQC   /   '+label,font=head,fill=(243,244,237))
            draw.rectangle((0,373,720,403),fill=(25,32,38))
            draw.text((12,379),f'{ix/fps:04.1f} s    Command 1 · Station 1',font=font,fill=(226,230,226))
            draw.text((400,379),'DD rig preview · forward playback at 1×',font=font,fill=(205,214,215))
            if ix in samples:sheets.append((ix,image.resize((360,202),Image.Resampling.LANCZOS)))
            for packet in video.encode(av.VideoFrame.from_image(image)):container.mux(packet)
        for packet in video.encode():container.mux(packet)
    if not 0<partial.stat().st_size<=16*1024*1024:raise ValueError('Invalid movie size')
    with av.open(str(partial)) as video:
        decoded=[f for f in (frame.pts for frame in video.decode(video=0))]
        if len(decoded)!=count or decoded!=sorted(set(decoded)):raise ValueError('Incomplete movie')
    partial.rename(output)
    sheet=Image.new('RGB',(720,202*3),(25,32,38))
    for k,(_,thumb) in enumerate(sheets):sheet.paste(thumb,(k%2*360,k//2*202))
    sheet.save(dest/'Role-swap-contact-sheet.jpg',quality=92)
    receipt={'scene':'1.0.0-scene.23', 'station':1,'rounds':[2,3], 'nativeGameplay':False,
             'sourcePose':'Saved full bone buffers. Receiver positions re-expressed in its actor-local basis; packed equivalence bounded independently.',
             'sourceProof':facing_sha,'inputTrace':ref['sha256'],'inputController':accepted['candidateSha256'],
             'fixedCamera':True,'cameraTracksSoldiers':False,'fullPoseStarts':[open_at,swap_at],
             'endCallbackAt':prior,'directContinuation':True,'interveningHold':False,'callbackToNextStartSeconds':swap_at-prior,
             'maximumProxyJointGapMm':1000*max(gaps),'outputFrames':count,'fps':fps,'seconds':count/fps,
             'videoSha256':hashlib.sha256(output.read_bytes()).hexdigest(),'videoBytes':output.stat().st_size,
             'rendererSeconds':time.monotonic()-started,'limits':'Two on-mark rounds. The last source pose is held between recorded actions. Native idle/locomotion blending and return to patrol require game footage.'}
    with (dest/'READY-HANDOFF-PREVIEW.PRIVATE.json').open('x',encoding='utf-8') as f:json.dump(receipt,f,indent=2)
    print(json.dumps(receipt))


if __name__=='__main__':
    build(*(Path(v) for v in sys.argv[1:]))
