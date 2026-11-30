"""Stage a controller-only standing CQC handoff using the tested scene.22 package and animation bank."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import uuid


VERSION = '1.0.0-scene.23'
PARENT_VERSION = '1.0.0-scene.22'
BASE_PROOF = '2133898d5f136d3e2e9636120270c1cfd921177f464e6957b1520e7500d5022e'
BASE_MANIFEST = 'dc7c6e99ac035f160d764f444a48f94286d3773247716fc3843a1db93041a6e0'
BASE_TREE = '5226638259fd906f2cd992944c09fe75310a7e560b3b3affa052613bbd119e0c'
BASE_CONTROLLER = '72d29a0c3f3ed88440d8f32227df8b6cbe870b3571bdf0e2dcc5c8a80ea900be'
ARCHIVE = 'ac2fab8ed7ebd762af6b2ca3835b0e9056deecb51941962a1e7b6f5c9dde7f87'
TARGET = 'mod/nlab/NativeCqcTraining.lua'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def save(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,separators=(',',':')),encoding='utf-8')


def checked(path,sha):
    if digest(path)!=sha:
        raise ValueError('Input changed at '+str(path))
    return load(path)


def build(parent, acceptance, destination):
    if destination.exists():
        raise FileExistsError(destination)
    original=checked(parent/'SCENE-TRIAL-VERIFIED.json',BASE_PROOF)
    checked(parent/'installer/package-manifest.json',BASE_MANIFEST)
    runtime=checked(parent/'scene-runtime.json',BASE_TREE)
    if original['version']!=PARENT_VERSION or original['controllerSha256']!=BASE_CONTROLLER:
        raise ValueError('Wrong parent for this controller-only change')
    current=load(acceptance)
    candidate=Path(current['candidateFile'])
    if (current['status']!='STANDING_READY_HANDOFF_VERIFIED_OFFLINE'
            or current['baseController']!=BASE_CONTROLLER
            or current['candidateSha256']==BASE_CONTROLLER
            or digest(candidate)!=current['candidateSha256']
            or current['nativeGameplay'] is not False):
        raise ValueError('The earlier and current controllers need distinct evidence')
    for row in current['evidence']:
        if digest(Path(row['path']))!=row['sha256']:
            raise ValueError('A current execution input or result changed')
    installer=runpy.run_path(str(parent/'installer/install.py'))
    engine=installer['load_engine'](parent/'installer/transaction_engine.py')
    _,manifest,baseline=installer['load_release'](engine,parent)
    if len(baseline)!=21 or hashlib.sha256(baseline[TARGET]).hexdigest()!=BASE_CONTROLLER:
        raise ValueError('Expected the reviewed 21-script baseline')
    dependency=manifest['localDependencies']['master/0/00.dat']
    if dependency!={'bytes':770767872,'sha256':ARCHIVE} or original['archiveSHA256']!=ARCHIVE:
        raise ValueError('The animation-bank binding changed')
    archive=Path(original['archiveFile'])
    if archive.stat().st_size!=dependency['bytes']:
        raise ValueError('Private candidate archive length differs')
    into=destination.with_name(destination.name+'-staging-'+uuid.uuid4().hex)
    into.mkdir(parents=True)
    shutil.copytree(parent/'installer',into/'installer')
    shutil.copyfile(parent/'LICENSE',into/'LICENSE')
    for f in parent.glob('*.PRIVATE.json'):
        shutil.copyfile(f,into/f.name)
    shutil.copyfile(acceptance,into/'STANDING-READY-HANDOFF.PRIVATE.json')
    summary=checked(parent/'SCENE-REGRESSION.json',original['controllerReceipt'])
    hashes={}
    for row in manifest['files']:
        key=row['target']
        data=candidate.read_bytes() if key==TARGET else baseline[key]
        signature=hashlib.sha256(data).hexdigest()
        if key==TARGET:
            if data==baseline[key] or signature!=current['candidateSha256']: raise ValueError('Wrong controller delta')
            row.update(sha256=signature,size=len(data))
        elif signature!=row['sha256']:
            raise ValueError('Inherited Lua file differs '+key)
        hashes[key]=signature
        path=into/row['source']
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(data)
    scope='The body, archive and unaffected feature proofs come from scene.22. The standing handoff behavior uses the current controller checks.'
    summary.update(version=VERSION,parentControllerReceipt=original['controllerReceipt'],luaSHA256=hashes,
                   standingReadyHandoff=digest(acceptance),parentEvidenceScope=scope,nativeGameplay=False)
    save(into/'SCENE-REGRESSION.json',summary)
    runtime.update(version=VERSION,parentManifest=BASE_MANIFEST,files=manifest['files'],
                   controllerProofSha256=digest(into/'SCENE-REGRESSION.json'),standingReadyHandoff=digest(acceptance),
                   parentEvidenceScope=scope,nativeAccepted=False)
    save(into/'scene-runtime.json',runtime)
    manifest.update(version=VERSION,sourceTreeSha256=digest(into/'scene-runtime.json'))
    save(into/'installer/package-manifest.json',manifest)
    (into/'VERSION').write_text(VERSION+'\n',encoding='utf-8')
    readme=(parent/'README.md').read_text(encoding='utf-8').rstrip()
    (into/'README.md').write_text(readme+'\n\nFor the standing punch drill, this private trial uses the verified role-handoff controller. Its animations and other routines are inherited from the actor-local trial. Command 1 visual review is pending.\n',encoding='utf-8')
    _,reopened,actual=installer['load_release'](engine,into)
    if set(baseline)!=set(actual) or {k for k in baseline if baseline[k]!=actual[k]}!={TARGET} or reopened!=manifest:
        raise ValueError('Installer readback did not reproduce the one intended change')
    for filename in ('install.py','transaction_engine.py'):
        if digest(into/'installer'/filename)!=digest(parent/'installer'/filename):
            raise ValueError('Installer changed')
    report=dict(original,status='PRIVATE_STANDING_READY_HANDOFF_STAGED',version=VERSION,parentManifest=BASE_MANIFEST,
                parentSceneProof=BASE_PROOF,manifestSha256=digest(into/'installer/package-manifest.json'),
                treeSha256=digest(into/'scene-runtime.json'),controllerReceipt=digest(into/'SCENE-REGRESSION.json'),
                controllerSha256=current['candidateSha256'],standingReadyHandoff=digest(acceptance),
                changedLua=1,unchangedLua=20,archiveReusedFromParent=True,parentArchivePinRejected=False,
                previousArchiveQualification={'version':PARENT_VERSION,'archiveSha256':ARCHIVE,'freshArchiveReadAtStage':False},
                parentEvidenceScope=scope,nativeAccepted=False,installed=False)
    save(into/'SCENE-TRIAL-VERIFIED.json',report)
    into.rename(destination)
    print(json.dumps({'version':VERSION,'controller':report['controllerSha256'],'proof':digest(destination/'SCENE-TRIAL-VERIFIED.json'),'manifest':report['manifestSha256'],'tree':report['treeSha256'],'installed':False}))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('parent','acceptance','destination'):
        parser.add_argument(key,type=Path)
    build(**vars(parser.parse_args()))
