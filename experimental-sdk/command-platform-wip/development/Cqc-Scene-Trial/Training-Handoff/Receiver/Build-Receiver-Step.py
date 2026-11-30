"""One lifted free-foot reposition in the upright receiver; kneeling/return intact."""
from pathlib import Path
import os, json, hashlib, shutil, subprocess, runpy
os.environ['OPENBLAS_NUM_THREADS'] = '1'
import numpy as np
H = Path(__file__).resolve().parent
C = H.parent
P = C / 'imb-kick-swept-20261119/readback/positions'
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    review = H / 'RECEIVER-SUPPORT.PRIVATE.json'
    assert sha(review) == '31925ccfe0bcd8a5123007cfa8d1fa5d5f44187433e0edf60ba0d1aca99bc24e'
    rows = json.loads((P / 'PACKED-KICK-SHOES.PRIVATE.json').read_bytes())['records']
    row = next(r for r in rows if r['name'] == 'fall_return')
    assert row['sourceSha256'] == '23ac7f9b76ac7df1baf2f20a82eb5ed60f22bbf278cd6d7bebbe788503c23a3f'
    p = P / 'fall_return.soles.f32'
    assert sha(p) == row['sampleSha256']
    quarter = np.fromfile(p, dtype='<f4').reshape(989, 2, 142, 3).astype(float)
    soles = quarter[::4]
    first, last, height = 838 - 719, 870 - 719, .035
    left = quarter[4 * first:4 * last + 1, 0]
    floors = left[:, :, 1].min(1)
    assert floors.min() > -.005 and floors.max() < .015, 'Other boot must stay near the deck throughout the new step'
    detector = runpy.run_path(str(C / 'imbfoot9/Review-Packed-Sole-Contacts.py'))
    assert not detector['scan'](left)[1], 'No measured low left-support slide during the new right step'
    low = (left[:, :, 1] <= floors[:, None] + .020).all(0)
    move = np.linalg.norm((left - left[:1])[:, :, [0, 2]], axis=-1).max(0)
    support = {'global': [838, 870], 'leftSoleRangeMm': [float(floors.min() * 1000), float(floors.max() * 1000)],
               'persistentLowPoints': int(low.sum()), 'leastPersistentMaterialMaximumTravelMm': None if not low.any() else float(move[low].min() * 1000)}
    sides = {s: {'targets': []} for s in ('left', 'right')}
    for frame in range(248):
        for side, index in [('left', 0), ('right', 1)]:
            vertex = int(soles[frame, index, :, 1].argmin())
            target = soles[frame, index, vertex].copy()
            target[1] = soles[frame, index, :, 1].min()
            if side == 'right' and first < frame < last:
                target[1] += height * np.sin(np.pi * (frame - first) / (last - first)) ** 2
            sides[side]['targets'].append({'vertex': vertex, 'target': target.tolist()})
    out = H / 'upright-step-r1'
    out.mkdir()
    plans, build, positions, temp, inputs = [out / x for x in ('plans', 'solver', 'positions', 'tmp', 'input')]
    for path in (plans, build, positions, temp, inputs):
        path.mkdir()
    original = C / 'imb-cqc-return-20261118/kick-station-20261118/phase-controller/local-clips/010040-fall_return.gani.body'
    assert sha(original) == row['sourceSha256'] and original.stat().st_size == 92400
    shutil.copyfile(original, inputs / original.name)
    plan = {'sourceBody': row['sourceSha256'], 'frames': 247, 'first': first, 'last': last, 'sides': sides,
            'authored': True, 'globalStep': [838, 870], 'peakExtraClearanceM': height, 'sourceXZAndOrientationRetained': True,
            'kneelingJoin719AndRecoveryThrough838Unchanged': True, 'sixStep870to966Unchanged': True,
            'supportWitness': support, 'meaning': 'Lift the existing free-foot reposition; do not pin or re-time its source path.'}
    (plans / 'fall_return.json').write_text(json.dumps(plan, separators=(',', ':')), encoding='utf-8')
    base = C / 'imb-kick-pivot-fit-20261119/candidate-r2/solver'
    for path in base.glob('*.cs'):
        if path.name != 'Fit-Kick-Soles.cs':
            shutil.copyfile(path, build / path.name)
    wrapper = (base / 'Fit-Kick-Soles.cs').read_text(encoding='utf-8')
    assert wrapper.count('2dc50321faa67460aaf636b865a3a0f81325dc5d49498504bb713fd011f08527') == 1
    wrapper = wrapper.replace('2dc50321faa67460aaf636b865a3a0f81325dc5d49498504bb713fd011f08527', row['sourceSha256'])
    for before, after in [('kick_strike', 'fall_return'), ('clip.FrameCount==318', 'clip.FrameCount==247'),
                           ('frames=318,samples=1273', 'frames=247,samples=989'), ('1273L', '989L'),
                           ('one318-interval candidate;1273 poses', 'one247-interval receiver candidate;989 poses'),
                           ('PACKED-KICK-CANDIDATE.PRIVATE.json', 'PACKED-RECEIVER-STEP.PRIVATE.json')]:
        assert before in wrapper, before
        wrapper = wrapper.replace(before, after)
    (build / 'Fit-Kick-Soles.cs').write_text(wrapper, encoding='utf-8')
    shutil.copyfile(base / 'NuGet.Config', build / 'NuGet.Config')
    shutil.copyfile(base / 'KickFit.csproj', build / 'KickFit.csproj')
    facts = json.loads((C / 'imb-kick-swept-20261119/readback/INPUT-PINS.PRIVATE.json').read_bytes())
    pair = C / 'motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification'
    rig = C / 'motherbase-scene-asset-identification-20261118/weapon-handoff-check/player2-rig-index-check/human_finger.frig'
    weights = C / 'imb-cqc-soldier-counter-20261118/counter-ground/SOLE-WEIGHTS.PRIVATE.json'
    env = dict(os.environ, TEMP=str(temp), TMP=str(temp), DOTNET_CLI_HOME=str(out / 'dotnet-home'), DOTNET_CLI_TELEMETRY_OPTOUT='1', DOTNET_NOLOGO='1',
               DOTNET_SKIP_FIRST_TIME_EXPERIENCE='1', MSBUILDDISABLENODEREUSE='1', DOTNET_PROCESSOR_COUNT='1', OMP_NUM_THREADS='1')
    jobs = [('build', build, ['dotnet', 'build', 'KickFit.csproj', '-c', 'Release', '--configfile', 'NuGet.Config', '--disable-build-servers', '--nologo', '-v', 'quiet', '-p:UseSharedCompilation=false', '-m:1'], 120),
            ('fit', out, ['dotnet', build / 'bin/Release/net10.0/KickFit.dll', inputs, pair, rig, facts['referenceLayoutBank'], weights, positions, plans], 180)]
    for label, cwd, cmd, bound in jobs:
        with (out / (label + '.log')).open('xb') as f:
            result = subprocess.run(list(map(str, cmd)), cwd=cwd, env=env, stdout=f, stderr=subprocess.STDOUT, timeout=bound)
        if result.returncode:
            raise RuntimeError((out / (label + '.log')).read_text(encoding='utf-8-sig', errors='replace')[-4000:])
    assert sha(original) == row['sourceSha256']
    print(json.dumps(support))
    print((out / 'fit.log').read_text(encoding='utf-8-sig'))
    print('MANIFEST', sha(positions / 'PACKED-RECEIVER-STEP.PRIVATE.json'))
if __name__ == '__main__':
    main()
