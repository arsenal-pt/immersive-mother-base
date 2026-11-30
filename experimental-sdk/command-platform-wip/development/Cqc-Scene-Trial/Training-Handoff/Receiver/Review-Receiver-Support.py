"""Exact receiver windows and real DD hand/knee/shoe proximity, no motion edits."""
from pathlib import Path
import os, json, hashlib, runpy
os.environ['OPENBLAS_NUM_THREADS'] = '1'
import numpy as np
H = Path(__file__).resolve().parent
C = H.parent
P = C / 'imb-kick-swept-20261119/readback/positions'
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    report_path = C / 'imb-kick-swept-20261119/KICK-SWEPT-REVIEW.PRIVATE.json'
    assert sha(report_path) == '6c3a3b7b43ad82b6359f898eb394cb4c248a11e1bcfe669a3f3d9e7a374207e7'
    report = json.loads(report_path.read_bytes())
    bank_path = C / 'imbkbank12/KICK-BANK.PRIVATE.json'
    stage_path = C / 'imb-kick-integration-20261119/scene.12/SCENE-TRIAL-VERIFIED.json'
    assert sha(bank_path) == '74ef9db3d7ae731c1ebe83f3d67897753bdb8089506e0fb184001f6a4dd818af'
    assert sha(stage_path) == 'bd4e427730e469c8dd28b4cf2d99cbb8663332597a25db728d2bb6d37b9f4946'
    bank = json.loads(bank_path.read_bytes())
    assert bank['unchangedMotionBodies'] == 1402 and len(bank['changed']) == 1
    assert bank['changed'][0]['after'] == 'f4960e949625407888dc05ffd96aeac5addde0d984c1773952e90f8139bcccf8'
    assert bank['changed'][0]['name'].endswith('_kick_strike.gani')
    manifest_path = P / 'PACKED-KICK-SHOES.PRIVATE.json'
    assert sha(manifest_path) == '6e6083b9c9cf6ec5e790584ec115df0ef1723bcda894499f2b38609201055f87'
    rows = {r['name']: r for r in json.loads(manifest_path.read_bytes())['records']}
    parts = {kind: [] for kind in ('world', 'soles', 'roots')}
    for name in ('fall_strike', 'fall_watch', 'fall_rise', 'fall_return'):
        row = rows[name]
        for kind, tail, key in [('world', (96, 7), 'worldSha256'), ('soles', (2, 142, 3), 'sampleSha256'), ('roots', (7,), 'rootsSha256')]:
            path = P / (name + '.' + kind + '.f32')
            assert sha(path) == row[key]
            parts[kind].append(np.fromfile(path, dtype='<f4').reshape((row['samples'],) + tail).astype(float))
    data = {k: np.concatenate([x[:-1] for x in v] + [v[-1][-1:]]) for k, v in parts.items()}
    world, soles = data['world'], data['soles']
    assert world.shape == (3865, 96, 7)
    clock_path = C / 'imb-cqc-return-20261118/kick-forward-route/reciprocal-swap/action-phases/candidate/PHASE-TIME-MAP.PRIVATE.json'
    assert sha(clock_path) == '8707f3b1e735c57b3740e8119374413eb5e1e72f09776bbaf9cc579c41139d96'
    clock = json.loads(clock_path.read_bytes())['referenceOutputClock']
    def source_time(frame):
        return float(2251 + np.interp(frame, np.arange(len(clock)), clock)) if frame <= 870 else None
    renderer_path = C / 'imb-counter-pair-loop-20261119/Render-Counter-Cycle.py'
    assert sha(renderer_path) == '7c63eada6addd64360bfec3ad6e629ea2b12a7d30b07e5ff321d1146aa3a761c'
    renderer = runpy.run_path(str(renderer_path))
    pair = C / 'motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification'
    reader = C / 'asset-tool-stable-execution-20261026/prepared-shared233-r2/public/tools/asset-reference-pipeline/decoder/FmdlReader.py'
    meshes, _, _, skin = renderer['read_meshes'](pair, reader)
    rig = json.loads((pair / 'DDS3-RIG-JOIN.PRIVATE.json').read_bytes())['fmdlBoneHierarchy']
    def descendants(root):
        found = {root}
        for bone in rig:
            if bone['parentIndex'] in found:
                found.add(bone['boneIndex'])
        return found
    groups = {}
    specifications = [('leftHand', descendants(8), None), ('rightHand', descendants(12), None),
                      ('leftKnee', {13, 14}, np.array(rig[14]['modelPosition4f'][:3])),
                      ('rightKnee', {17, 18}, np.array(rig[18]['modelPosition4f'][:3]))]
    for label, bones, centre in specifications:
        selected = []
        for mesh in meshes[0]:
            fraction = (np.isin(mesh['target'], list(bones)) * mesh['w']).sum(axis=1)
            mask = fraction >= .85
            if centre is not None:
                mask &= np.linalg.norm(mesh['points'] - centre, axis=1) <= .10
            if mask.any():
                selected.append({k: mesh[k][mask] for k in ('points', 'target', 'local', 'w')})
        count = sum(len(x['points']) for x in selected)
        assert count > 10, (label, count)
        groups[label] = selected
    cache = {}
    def support(q):
        if q in cache:
            return cache[q]
        pose = world[q]
        rotation = renderer['rotations'](pose[:, 3:])
        surfaces = {k: np.concatenate([skin(m, rotation, pose[:, :3]) for m in v]) for k, v in groups.items()}
        lows = {k: float(x[:, 1].min() * 1000) for k, x in surfaces.items()}
        hand_knee = {}
        for hand in ('leftHand', 'rightHand'):
            hand_knee[hand] = min(float(np.linalg.norm(surfaces[hand][:, None] - surfaces[knee][None], axis=2).min() * 1000) for knee in ('leftKnee', 'rightKnee'))
        feet = soles[q, :, :, 1].min(axis=1)
        result = {'frame': q / 4, 'sourceSceneTime': source_time(q / 4), 'leftSoleMm': float(feet[0] * 1000),
                  'rightSoleMm': float(feet[1] * 1000), 'materialMinimumMm': lows, 'minimumHandToKneeMaterialMm': hand_knee,
                  'pelvisYmm': float(pose[0, 1] * 1000), 'principalKneeYmm': [float(pose[i, 1] * 1000) for i in (14, 18)],
                  'wristYmm': [float(pose[i, 1] * 1000) for i in (8, 12)]}
        cache[q] = result
        return result
    starts = {'fall_strike': 0, 'fall_watch': 318, 'fall_rise': 574, 'fall_return': 719}
    flags = []
    for row in report['materialTranslationCandidates']:
        if row['role'] != 'fall':
            continue
        flags.append({'body': row['body'], 'foot': row['foot'], 'episode': [row['globalFirst'], row['globalLast']],
                      'peak': [starts[row['body']] + f for f in row['peakWindow']], 'commonMm': row['peakTranslationMm'],
                      'leastMm': row['leastMaterialTravelMm'], 'persistentPoints': row['persistentVertices']})
    join = next(x for x in report['boundaries'] if x['before'] == 'fall_rise' and x['after'] == 'fall_return')
    episode = join['crossingPatchCandidates']['right'][0]
    flags.append({'body': 'fall_rise -> fall_return', 'foot': 'right', 'episode': [689 + episode['firstInterval'], 689 + episode['lastInterval']],
                  'peak': [689 + f for f in episode['peakWindow']], 'commonMm': episode['peakTranslationMm'],
                  'leastMm': episode['leastMaterialTravelMm'], 'persistentPoints': episode['persistentVertices'], 'actualCut': 719})
    for flag in flags:
        first, last = flag['peak']
        samples = [support(q) for q in range(4 * first, 4 * last + 1)]
        keys = ['leftSoleMm', 'rightSoleMm', 'pelvisYmm']
        metrics = {k: [min(x[k] for x in samples), max(x[k] for x in samples)] for k in keys}
        for part in groups:
            values = [x['materialMinimumMm'][part] for x in samples]
            metrics[part + 'MaterialMm'] = [min(values), max(values)]
        for hand in ('leftHand', 'rightHand'):
            values = [x['minimumHandToKneeMaterialMm'][hand] for x in samples]
            metrics[hand + 'ToKneeMm'] = [min(values), max(values)]
        foot = soles[4 * first:4 * last + 1, ('left', 'right').index(flag['foot'])]
        travel = np.linalg.norm((foot - foot[:1])[:, :, [0, 2]], axis=-1).max(axis=0)
        metrics['minimumAnyMaterialMaximumTravelMm'] = float(travel.min() * 1000)
        root = data['roots'][4 * first:4 * last + 1, :3]
        metrics['rootXZDisplacementMm'] = float(np.linalg.norm((root[-1] - root[0])[[0, 2]]) * 1000)
        flag['sourceSceneTimes'] = [source_time(first), source_time(last)]
        flag['supportMetrics'] = metrics
        flag['phaseContext'] = ('stock preparation/impact/fall' if first < 208 else 'stock ground settling' if first < 318 else
                                'stock recovery and kneeling' if first < 870 else 'authored six-step return')
        flag['forceOrIntentInferred'] = False
    flags.sort(key=lambda x: -x['commonMm'])
    for rank, flag in enumerate(flags, 1):
        flag['translationRank'] = rank
    join_samples = [support(q) for q in range(718 * 4, 748 * 4 + 1)]
    result = {'status': 'SCENE12_RECEIVER_SOURCE_SUPPORT_MEASURED', 'sourceStageSha256': sha(stage_path), 'bankReceiptSha256': sha(bank_path),
              'retainedBodies': {n: rows[n]['sourceSha256'] for n in starts}, 'selectedRateHz': 120, 'actualEngineRate': None,
              'join': {'globalCut': 719, 'sourceSceneCut': source_time(719), 'screenGlobal': [689, 749], 'episodeUnion': [690, 748],
                       'peakGlobal': [718, 748], 'peakSourceTimes': [source_time(718), source_time(748)], 'intervalsBeforeCut': 1,
                       'intervalsAfterCut': 29, 'quarterSamplesInPeak': 121, 'maximum96BoneJoinMm': join['maximumBonePositionMm'],
                       'maximumSoleJoinMm': join['maximumSolePositionMm'], 'sourceClockMeaning': 'Piecewise-linear provenance interpolation between baked reference-clock keys; decoded world samples are measured independently.'},
              'surfaceDefinitions': {k: {'points': sum(len(m['points']) for m in v), 'selection': '>=85% skin weight in named bone set; knee additionally within100mm of bind knee',
                                         'boneSet': sorted(spec[1])} for (k, v), spec in zip(groups.items(), specifications)},
              'rendererSha256': sha(renderer_path), 'readerSha256': sha(reader), 'flagsRanked': flags,
              'limits': ['Surface proximity is a support candidate, not a force measurement.', 'Hands near a knee can be bracing or occupied; this does not identify a prop or prove attachment.',
                         'No motion changed or new game payload extracted; scene12 and initiator R2 immutable.', 'Fall/ground recovery may legitimately roll or drag a free boot; detector flags do not establish unintended slide.'],
              'nativeGameplay': False}
    with (H / 'RECEIVER-SUPPORT.PRIVATE.json').open('x', encoding='utf-8') as f:
        json.dump(result, f, indent=2, allow_nan=False)
    with (H / 'JOIN-718-748-SAMPLES.PRIVATE.json').open('x', encoding='utf-8') as f:
        json.dump({'join': result['join'], 'samples': join_samples}, f, indent=2, allow_nan=False)
    print('REVIEW', sha(H / 'RECEIVER-SUPPORT.PRIVATE.json'))
    print('SURFACES', json.dumps(result['surfaceDefinitions']))
    print('JOIN', json.dumps(result['join']))
    print('RANKED', json.dumps(flags))
    print('JOIN_NAMED', json.dumps([support(q * 4) for q in (689, 710, 718, 719, 720, 730, 740, 748, 760, 780, 850, 870)]))
if __name__ == '__main__':
    main()
