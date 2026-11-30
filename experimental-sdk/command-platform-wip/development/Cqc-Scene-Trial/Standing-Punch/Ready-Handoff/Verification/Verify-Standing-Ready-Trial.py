"""Verify the scene.23 installer, physical animation bank and native observation entry point offline."""
import hashlib
import json
from pathlib import Path
import runpy
import sys


def read(path):
    return json.loads(path.read_bytes())


def fingerprint(path):
    data=path.read_bytes()
    return {'path':path.as_posix(),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}


def check(package,handoff,output):
    version='1.0.0-scene.23'
    snapshot=read(package/'SCENE-TRIAL-VERIFIED.json')
    if snapshot['version']!=version or (snapshot['changedLua'],snapshot['unchangedLua'])!=(1,20):
        raise ValueError('Unexpected controller package')
    sources=read(handoff/'HANDOFF-SOURCES.json')
    for name,pin in sources.items():
        if fingerprint(handoff/name)['sha256']!=pin:
            raise ValueError('Changed observer source '+name)
    observer=runpy.run_path(str(handoff/'Observe-Training.py'))
    launch=runpy.run_path(str(handoff/'Trial-Actor-Local-Training.py'))
    _,_,_,_,manifest,original,_=launch['load']()
    if manifest['version']!=version or len(original)!=21:
        raise ValueError('Installer entry point resolved another package')
    target=manifest['files'][0]
    physical_root=(package/target['source']).parents[len(Path(target['target']).parts)-1]
    archive=Path(snapshot['archiveFile'])
    if observer['check_payload'](package,physical_root,archive)!=snapshot:
        raise ValueError('Observer resolved a different animation bank or controller')
    try:
        observer['actor_local']['check_archive'](package/'VERSION')
    except (OSError,ValueError,RuntimeError) as exc:
        wrong_archive=str(exc)
    else:
        raise ValueError('The gameplay observer accepted a non-archive')
    techniques=['arm_check_cycle','punch_counter','kick_cycle','grounded_counter']
    for name in techniques:
        checked=observer['terminal_reviewer'](name,observer['VERSION'],None,version)
        if not callable(checked):raise ValueError(name)
    note={'version':version,'privateInstallerReadbackLua':len(original),'sourceReceipt':fingerprint(package/'SCENE-TRIAL-VERIFIED.json'),
          'privateArchive':archive.as_posix(),'archiveBytes':archive.stat().st_size,'archiveSha256':snapshot['archiveSHA256'],
          'wrongArchiveRejected':wrong_archive,'ordinaryObserverReviewed':techniques,'sourceManifest':fingerprint(handoff/'HANDOFF-SOURCES.json'),
          'installed':False,'gameLaunched':False,'nativeVisualReview':'pending'}
    with output.open('x',encoding='utf-8') as f:json.dump(note,f,indent=2)
    print('Verified the production installer, 21 scripts, physical archive and four drill reviewers')


if __name__=='__main__':
    check(*(Path(v) for v in sys.argv[1:]))
