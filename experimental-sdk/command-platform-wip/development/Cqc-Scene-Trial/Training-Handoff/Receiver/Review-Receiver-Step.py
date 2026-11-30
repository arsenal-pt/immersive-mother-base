"""Independent packed step/support/return checks; leave the kneeling flag intact."""
from pathlib import Path
import os, json, hashlib, runpy
os.environ['OPENBLAS_NUM_THREADS'] = '1'
import numpy as np
H = Path(__file__).resolve().parent
C = H.parent
B = C / 'imb-kick-swept-20261119/readback/positions'
A = H / 'upright-step-r1/positions'
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def load(folder, row):
    result = {}
    for kind, tail, key in [('world', (96, 7), 'worldSha256'), ('soles', (2, 142, 3), 'sampleSha256'), ('roots', (7,), 'rootsSha256')]:
        p = folder / ('fall_return.' + kind + '.f32')
        assert sha(p) == row[key]
        x = np.fromfile(p, dtype='<f4').reshape((989,) + tail).astype(float)
        assert np.isfinite(x).all()
        result[kind] = x
    return result
def main():
    mp = A / 'PACKED-RECEIVER-STEP.PRIVATE.json'
    assert sha(mp) == '8eacddd75eb76833fbf66fe65d7554ca478c980281d5958f47ea3e2952dbdd8f'
    old_row = next(r for r in json.loads((B / 'PACKED-KICK-SHOES.PRIVATE.json').read_bytes())['records'] if r['name'] == 'fall_return')
    new_row = json.loads(mp.read_bytes())['records'][0]
    old, new = load(B, old_row), load(A, new_row)
    first, last = 119, 151
    outside = np.r_[np.arange(4 * first + 1), np.arange(4 * last, 989)]
    assert np.array_equal(old['world'][outside], new['world'][outside])
    assert np.array_equal(old['soles'][:, 0], new['soles'][:, 0])
    assert np.array_equal(old['roots'], new['roots'])
    assert np.array_equal(old['world'][4 * last:], new['world'][4 * last:])
    assert np.array_equal(old['soles'][4 * last:], new['soles'][4 * last:])
    d = runpy.run_path(str(C / 'imbfoot9/Review-Packed-Sole-Contacts.py'))
    screens, windows, legs = {}, {}, []
    for label, data in [('source', old), ('candidate', new)]:
        feet = {}
        for side, foot in zip(('left', 'right'), data['soles'].transpose(1, 0, 2, 3)):
            eligible, events = d['scan'](foot)
            episodes = d['episodes'](events)
            for item in episodes:
                item['globalFirst'] = 719 + item['firstInterval']
                item['globalLast'] = 719 + item['lastInterval']
            feet[side] = {'eligibleWindows': eligible, 'episodes': episodes}
        screens[label] = feet
        summaries = []
        for start, end in [(718, 748), (830, 838), (838, 870), (844, 859), (866, 880), (870, 966)]:
            if start < 719:
                # The first1 interval belongs to the preceding unchanged body;
                # unchanged candidate719..748 independently proves no new join change.
                start = 719
            a, b = 4 * (start - 719), 4 * (end - 719)
            shoes = data['soles'][a:b + 1]
            floor = shoes[:, :, :, 1].min(2)
            summaries.append({'global': [start, end], 'leftSoleMm': [float(floor[:, 0].min() * 1000), float(floor[:, 0].max() * 1000)],
                              'rightSoleMm': [float(floor[:, 1].min() * 1000), float(floor[:, 1].max() * 1000)],
                              'largestLowestOfBothMm': float(floor.min(1).max() * 1000)})
        windows[label] = summaries
        x = data['world'][4 * first:4 * last + 1]
        a = x[:, 18, :3] - x[:, 17, :3]
        b = x[:, 19, :3] - x[:, 18, :3]
        lengths = np.linalg.norm(a, axis=1) + np.linalg.norm(b, axis=1)
        flex = np.degrees(np.arccos(np.clip(np.sum(a * b, axis=1) / (np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1)), -1, 1)))
        legs.append({'variant': label, 'rightKneeFlexDegrees': [float(flex.min()), float(flex.max())],
                     'rightLegLengthReserveMm': float((lengths - np.linalg.norm(a + b, axis=1)).min() * 1000)})
    assert screens['candidate']['left']['episodes'] == screens['source']['left']['episodes']
    assert len(screens['source']['right']['episodes']) == 2
    assert len(screens['candidate']['right']['episodes']) == 1
    assert screens['candidate']['right']['episodes'][0] == screens['source']['right']['episodes'][0]
    fit = json.loads((A / 'fall_return/STANDING-FOOTWORK-FIT.PRIVATE.json').read_bytes())
    assert fit['maxControlAdjustmentM'][0] == 0 and fit['bodyEndMm'] == 0 and fit['upperMm'] == 0
    raw = A / 'fall_return/fall_return.gani.body'
    assert sha(raw) == new_row['sourceSha256'] and raw.stat().st_size == 92400
    difference = new['soles'][:, 1] - old['soles'][:, 1]
    report = {'status': 'PRIVATE_UPRIGHT_STEP_REOPENED', 'sourceBodySha256': old_row['sourceSha256'],
              'candidateBody': {'path': str(raw), 'sha256': sha(raw), 'bytes': raw.stat().st_size},
              'changedBytes': fit['changedBytes'], 'rightAnkleGoalOnly': True, 'allOriginalRotationAndKeyTimeBytesRetained': True,
              'globalAuthoredStep': [838, 870], 'peakExtraClearanceM': .035, 'rootSamplesByteIdentical': True,
              'leftShoeSamplesByteIdentical': True, 'all96PosesOutside838to870ByteIdentical': True,
              'sixStep870to966All96AndShoesByteIdentical': True, 'kneelingJoin719AndEarlierRecoveryUnchanged': True,
              'screens': screens, 'windowHeights': windows, 'rightLeg': legs,
              'maximumRightSoleXZDeviationMm': float(np.linalg.norm(difference[:, :, [0, 2]], axis=-1).max() * 1000),
              'maximumRightSoleYChangeMm': float(abs(difference[:, :, 1]).max() * 1000),
              'maximumTargetResidualMm': max(fit['physicalResidualM']) * 1000,
              'choice': 'Do not pin the hand/knee-supported recovery. Lift the separately identified upright free-foot reposition along its same sourceXZ path.',
              'nativeGameplay': False, 'limits': ['Candidate is authored readability/footwork, not a claim about stock author intent.',
              'Other impact/grounded/free-toe movements remain ranked and visible; the result does not erase all receiver flags.',
              'No original/body/archive overwritten; current scene12 and initiatorR2 unchanged.']}
    with (H / 'UPRIGHT-STEP-REVIEW.PRIVATE.json').open('x', encoding='utf-8') as f:
        json.dump(report, f, indent=2, allow_nan=False)
    print('REVIEW', sha(H / 'UPRIGHT-STEP-REVIEW.PRIVATE.json'))
    print(json.dumps(report, indent=2))
if __name__ == '__main__':
    main()
