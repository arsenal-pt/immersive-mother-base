"""Bind this controller-only trial to its immutable package and genuine paired-role evidence."""
import hashlib
import json
from pathlib import Path
import sys
from uuid import uuid4


def sha(data):
    return hashlib.sha256(data).hexdigest()


def once(s,a,b):
    if s.count(a)!=1: raise ValueError('Unexpected source occurrence: '+a[:70])
    return s.replace(a,b,1)


def build(previous,package,leaf_source,out):
    expected=['839f1723b737b0398ddc19f63c5569c218e0a2caffe73beb9bebc94444c766a9',
              '491f9e8b713a69939596a35c87abd02a7c57081b7296fe5b463978de1dfcf37a',
              '98b598aed0f3222493ccfb0b1c0d74b0239f518c3e1ab57d9b3db8bddf14cafc',
              'd80866cc6a5d69221ec0aa377f8355cf03ec27a9cf7c0421e38c2e829576eb36']
    inputs=json.loads((previous/'HANDOFF-SOURCES.json').read_bytes())
    checked={}
    for f,pin in inputs.items():
        data=(previous/f).read_bytes()
        if sha(data)!=pin:raise ValueError(f)
        checked[f]=data
    names=('Observe-Training.py','Trial-Actor-Local-Training.py','Review-Actor-Local-Punch.py','actor_local_trial.py')
    if [inputs[k] for k in names]!=expected: raise ValueError('Unknown actor-local observer')
    b=(package/'SCENE-TRIAL-VERIFIED.json').read_bytes();proof=sha(b);report=json.loads(b)
    if report['version']!='1.0.0-scene.23' or not report['archiveReusedFromParent'] or report['nativeAccepted']:
        raise ValueError('Expected the uninstalled controller-only trial')
    old_version='1.0.0-scene.22';new_version=report['version']
    old_proof='2133898d5f136d3e2e9636120270c1cfd921177f464e6957b1520e7500d5022e'
    old_manifest='dc7c6e99ac035f160d764f444a48f94286d3773247716fc3843a1db93041a6e0'
    old_tree='5226638259fd906f2cd992944c09fe75310a7e560b3b3affa052613bbd119e0c'
    old_case='E:/MGSV Modding/Private-Trials/sc22walk-20261120'
    case='E:/MGSV Modding/Private-Trials/sc23ready-20261120'
    helper=checked[names[3]].decode().replace(old_version,new_version)
    for old,new in [(old_proof,proof),(old_manifest,report['manifestSha256']),(old_tree,report['treeSha256']),
                    ('PRIVATE_ACTOR_LOCAL_RECEIVER_STAGED',report['status'])]:
        helper=once(helper,old,new)
    helper=once(helper,'receipt["archiveReusedFromParent"] is not False or receipt["parentArchivePinRejected"] is not True',
                f'receipt["archiveReusedFromParent"] is not True or receipt["parentArchivePinRejected"] is not False\n'
                f'            or receipt["parentSceneProof"] != {old_proof!r}')
    helper=once(helper,'RECEIPT_FIELDS = {','RECEIPT_FIELDS = {\n    "STANDING-READY-HANDOFF.PRIVATE.json": "standingReadyHandoff",')
    helper=once(helper,'    return receipt','    current = read_evidence(package / "STANDING-READY-HANDOFF.PRIVATE.json", receipt["standingReadyHandoff"])\n'
                '    if (current["candidateSha256"] != scripts["mod/nlab/NativeCqcTraining.lua"] or\n'
                '            proof["standingReadyHandoff"] != receipt["standingReadyHandoff"]):\n'
                '        raise ValueError("Standing handoff evidence disagrees with the installed controller")\n'
                '    return receipt')
    checked[names[3]]=helper.encode()
    leaf=leaf_source.read_bytes()
    checked['Review-Standing-Ready.py']=leaf
    joint=checked['Review-Independent-Stations.py'].decode()
    joint=once(joint,'cmd = {r["commandId"] for r in starts} | {r["commandId"] for r in holds}',
               'cmd = {r["commandId"] for r in starts} | {r["commandId"] for r in holds if r.get("commandId") is not None}')
    joint=once(joint,'cmd.update(r["holdCommandId"] for r in starts)','cmd.update(r["holdCommandId"] for r in starts if r.get("holdCommandId") is not None)')
    joint=once(joint,'roleSwapHolds=len(totals["sceneReturns"]),','roleSwapHolds=sum(row.get("kind") != "direct_completed_round" for row in totals["sceneReturns"]),\n'
              '                directRoleHandoffs=sum(row.get("kind") == "direct_completed_round" for row in totals["sceneReturns"]),')
    checked['Review-Ready-Stations.py']=joint.encode()
    obs=checked[names[0]].decode().replace(old_version,new_version).replace(old_case,case)
    obs=obs.replace('PRIVATE_ACTOR_LOCAL_RECEIVER_STAGED',report['status']).replace(old_manifest,report['manifestSha256']).replace(old_proof,proof)
    obs=once(obs,'2619d3dd13b804b4256826ca04b2bd15a7840414cdd0034e74f07b49fc76b037',report['controllerReceipt'])
    obs=once(obs,expected[3],sha(checked[names[3]]))
    obs=once(obs,'        punch_name = "Review-Station-Punch.py"','        station_name = "Review-Independent-Stations.py"\n        punch_name = "Review-Station-Punch.py"')
    old='            punch_name = "Review-Actor-Local-Punch.py"\n            hashes[punch_name] = '+repr(expected[2])
    new=('            station_name = "Review-Ready-Stations.py"\n            punch_name = "Review-Standing-Ready.py"\n'
         f'            hashes[station_name] = {sha(checked["Review-Ready-Stations.py"])!r}\n'
         f'            hashes[punch_name] = {sha(leaf)!r}\n'
         f'            hashes["Review-Actor-Local-Punch.py"] = {expected[2]!r}')
    obs=once(obs,old,new)
    obs=once(obs,'str(folder/"Review-Independent-Stations.py")','str(folder/station_name)')
    checked[names[0]]=obs.encode()
    launch=checked[names[1]].decode().replace(old_version,new_version).replace(old_case,case)
    launch=launch.replace(old_proof,proof).replace(old_manifest,report['manifestSha256'])
    launch=once(launch,expected[3],sha(checked[names[3]]))
    path_line=next(l for l in launch.splitlines() if l.startswith('PACKAGE = Path('))
    launch=once(launch,path_line,'PACKAGE = Path('+repr(package.resolve().as_posix())+')')
    checked[names[1]]=launch.encode()
    if out.exists():raise FileExistsError(out)
    temp=out.with_name('stage-native-handoff-'+uuid4().hex);temp.mkdir(parents=True)
    for name,data in checked.items():
        if name.endswith('.py'):compile(data,name,'exec')
        (temp/name).write_bytes(data)
    manifest={f:sha(data) for f,data in sorted(checked.items())}
    (temp/'HANDOFF-SOURCES.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    temp.rename(out)
    print(new_version,manifest[names[0]],manifest[names[1]])


if __name__=='__main__':
    build(*(Path(v) for v in sys.argv[1:]))
