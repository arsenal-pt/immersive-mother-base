"""Independent shoe registration against the rendered DD mesh and ranked turns."""
from pathlib import Path
import os, json, hashlib, runpy
os.environ['OPENBLAS_NUM_THREADS'] = '1'
import numpy as np
H = Path(__file__).resolve().parent
C = H.parent
P = C / 'imb-kick-swept-20261119/readback/positions'
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    source = H / 'RECEIVER-SUPPORT.PRIVATE.json'
    assert sha(source) == '31925ccfe0bcd8a5123007cfa8d1fa5d5f44187433e0edf60ba0d1aca99bc24e'
    review = json.loads(source.read_bytes())
    rows = {r['name']: r for r in json.loads((P / 'PACKED-KICK-SHOES.PRIVATE.json').read_bytes())['records']}
    parts = {'world': [], 'soles': []}
    for name in ('fall_strike', 'fall_watch', 'fall_rise', 'fall_return'):
        row = rows[name]
        for kind, tail, key in [('world', (96, 7), 'worldSha256'), ('soles', (2, 142, 3), 'sampleSha256')]:
            p = P / (name + '.' + kind + '.f32')
            assert sha(p) == row[key]
            parts[kind].append(np.fromfile(p, dtype='<f4').reshape((row['samples'],) + tail).astype(float))
    world, soles = [np.concatenate([x[:-1] for x in parts[k]] + [parts[k][-1][-1:]]) for k in ('world', 'soles')]
    wpath = C / 'imb-cqc-soldier-counter-20261118/counter-ground/SOLE-WEIGHTS.PRIVATE.json'
    assert sha(wpath) == '741e81b8147fe32a474cc9125984c7dfb90bf0fb392ac955d9fdbd01dfa0d6d6'
    weights = json.loads(wpath.read_bytes())
    r = runpy.run_path(str(C / 'imb-counter-pair-loop-20261119/Render-Counter-Cycle.py'))
    pair = C / 'motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification'
    reader = C / 'asset-tool-stable-execution-20261026/prepared-shared233-r2/public/tools/asset-reference-pipeline/decoder/FmdlReader.py'
    actors, _, _, skin = r['read_meshes'](pair, reader)
    check = runpy.run_path(str(C / 'imb-kick-pivot-fit-20261119/Check-Kick-Pivot.py'))
    registration = []
    for frame in (0, 125, 649, 719, 733, 850, 870):
        q = 4 * frame
        pose = world[q]
        rotation = r['rotations'](pose[:, 3:])
        for side, index, bones in [('left', 0, {14, 15, 16}), ('right', 1, {18, 19, 20})]:
            python = []
            for point in weights['feet'][side]:
                python.append(sum((rotation[x['bone']] @ np.asarray(x['local']) + pose[x['bone'], :3]) * x['weight'] for x in point))
            python = np.asarray(python)
            actual = []
            for mesh in actors[0]:
                mask = (np.isin(mesh['target'], list(bones)) * mesh['w']).sum(1) >= .80
                if mask.any():
                    subset = {k: mesh[k][mask] for k in ('points', 'target', 'local', 'w')}
                    actual.append(skin(subset, rotation, pose[:, :3]))
            actual = np.concatenate(actual)
            distances = np.linalg.norm(python[:, None, :] - actual[None, :, :], axis=2).min(1)
            registration.append({'frame': frame, 'side': side, 'pythonVsCSharpMaterialMaximumMm': float(np.linalg.norm(python - soles[q, index], axis=1).max() * 1000),
                                 'nearestActualRenderedLegVertexMaximumMm': float(distances.max() * 1000), 'nearestActualRenderedLegVertexMedianMm': float(np.median(distances) * 1000)})
    turns = []
    for flag in review['flagsRanked']:
        first, last = flag['peak']
        index = ('left', 'right').index(flag['foot'])
        x = soles[4 * first:4 * last + 1, index]
        a, b = x[0][:, [0, 2]], x[-1][:, [0, 2]]
        ac, bc = a.mean(0), b.mean(0)
        u, _, vt = np.linalg.svd((a - ac).T @ (b - bc))
        rotation = u @ vt
        if np.linalg.det(rotation) < 0:
            u[:, -1] *= -1
            rotation = u @ vt
        t = bc - ac @ rotation
        offset = np.eye(2) - rotation
        pivot = None if abs(np.linalg.det(offset)) < 1e-10 else np.linalg.solve(offset.T, t)
        low = ((x[:, :, 1] >= -.005) & (x[:, :, 1] <= .020)).all(0)
        material = np.linalg.norm((x - x[:1])[:, :, [0, 2]], axis=-1).max(0)
        ankle = 15 if index == 0 else 19
        a_q, b_q = world[4 * first, ankle, 3:], world[4 * last, ankle, 3:]
        orientation = np.degrees(2 * np.arccos(np.clip(abs(np.dot(a_q / np.linalg.norm(a_q), b_q / np.linalg.norm(b_q))), -1, 1)))
        turns.append({'rank': flag['translationRank'], 'body': flag['body'], 'foot': flag['foot'], 'peak': flag['peak'],
                      'planarYawDegrees': float(np.degrees(np.arctan2(rotation[0, 1], rotation[0, 0]))),
                      'ankleOrientationChangeDegrees': float(orientation), 'planarFitResidualMaximumMm': float(np.linalg.norm(a @ rotation + t - b, axis=1).max() * 1000),
                      'impliedPivotOutsideInitialSoleHullMm': None if pivot is None else check['distance_to_polygon'](pivot, check['hull'](a)) * 1000,
                      'nearDeckPersistentPoints': int(low.sum()), 'nearDeckMinimumMaterialMaximumTravelMm': None if not low.any() else float(material[low].min() * 1000),
                      'interpretation': 'Fitted planar pivot is approximate; classify using the actual body/hand/knee support and full-speed views, not this number alone.'})
    result = {'status': 'MATERIAL_REGISTRATION_AND_TURN_CHECK', 'sourceReviewSha256': sha(source), 'weightsSha256': sha(wpath),
              'registration': registration, 'turns': turns, 'noMotionChanged': True, 'nativeGameplay': False,
              'limits': 'Nearest rendered vertex validates material registration, not triangle contact or force. A low patch can be on a toe while the heel is raised.'}
    with (H / 'MATERIAL-AND-TURNS.PRIVATE.json').open('x', encoding='utf-8') as f:
        json.dump(result, f, indent=2, allow_nan=False)
    print('RECEIPT', sha(H / 'MATERIAL-AND-TURNS.PRIVATE.json'))
    print('MAX_REGISTRATION_MM', max(x['pythonVsCSharpMaterialMaximumMm'] for x in registration), max(x['nearestActualRenderedLegVertexMaximumMm'] for x in registration))
    print('TURNS', json.dumps(turns))
if __name__ == '__main__':
    main()
