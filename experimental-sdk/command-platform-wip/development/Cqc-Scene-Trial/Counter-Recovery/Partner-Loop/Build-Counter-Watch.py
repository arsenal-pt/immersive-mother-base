"""Build/reopen new private watch actions using the unchanged pinned Soldier2 codec/rig.
Usage: python Build-Counter-Watch.py RIG_FILE (a fresh run directory is created).
No game, bank mutation, package mounting, network, or publication.
"""
from pathlib import Path
import hashlib,json,os,shutil,subprocess,sys

CASE=Path(__file__).resolve().parent
C=CASE.parent
CONTACT=C/'imb-cqc-soldier-counter-20261118/counter-ground/forward-contact'
PAIR=C/'motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification'

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rec(p):return dict(path=p.as_posix(),bytes=p.stat().st_size,sha256=sha(p))
def main(rig):
    assert sha(rig)=='634c585c6b04c8d3b6118e72c4f4112c3385e927132977c96295095c5ff9d183'
    out=CASE/'run';out.mkdir();build=out/'solver';build.mkdir();tmp=out/'tmp';tmp.mkdir()
    manifest=PAIR/'soldier2-binding/inverse-controls/forward-oracle/UPSTREAM-SOURCES.json'
    m=json.loads(manifest.read_bytes());assert m['ref']=='e889474b7aa80a2dacc08e2cca6a997baad2f013' and len(m['files'])==12
    pins=[rec(manifest),rec(CASE/'CounterWatch.cs'),rec(Path(__file__)),rec(rig)]
    for r in m['files']:
        p=CONTACT/'solver'/r['name'];b=p.read_bytes()
        assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==r['sha']
        (build/p.name).write_bytes(b);pins.append(rec(p))
    for n in ('CounterTransfer.cs','CounterRecovery.cs','CounterRiseActions.cs','FindMountedRecovery.cs','CounterRoleSteps.cs','ForwardCounterContact.cs'):
        p=CONTACT/'solver'/n;shutil.copyfile(p,build/n);pins.append(rec(p))
    shutil.copyfile(CASE/'CounterWatch.cs',build/'CounterWatch.cs')
    project=(CONTACT/'solver/ForwardContact.csproj').read_text(encoding='utf-8-sig')
    assert project.count('<StartupObject>ForwardContactCli</StartupObject>')==1
    (build/'CounterWatch.csproj').write_text(project.replace('ForwardContactCli','CounterWatchCli'),encoding='utf-8')
    shutil.copyfile(CONTACT/'solver/NuGet.Config',build/'NuGet.Config')
    binding=PAIR/'soldier2-binding/SOLDIER2-BINDING-COMPARISON.PRIVATE.json'
    bank=Path(json.loads(binding.read_bytes())['mount']['copy']);weights=CONTACT.parent/'SOLE-WEIGHTS.PRIVATE.json'
    for p in [binding,bank,weights,CONTACT/'CONTACT-CANDIDATE.PRIVATE.json',CONTACT/'FORWARD-CONTACT-READBACK.PRIVATE.json',
              CONTACT/'dd-contact-counter.gani.body',CONTACT/'dd-contact-step_counter.gani.body',CONTACT/'counter-ground.world.f32',CONTACT/'step_counter-ground.world.f32',
              C/'imb-cqc-return-20261118/kick-forward-route/reciprocal-swap/watch-ready/Author-Ready-Watch-R2.py']:
        pins.append(rec(p))
    (out/'INPUTS.PRIVATE.json').write_text(json.dumps(dict(inputs=pins,upstreamRevision=m['ref']),indent=2),encoding='utf-8')
    env=dict(os.environ,TEMP=str(tmp),TMP=str(tmp),DOTNET_CLI_HOME=str(out/'dotnet-home'),DOTNET_NOLOGO='1',
             DOTNET_CLI_TELEMETRY_OPTOUT='1',DOTNET_SKIP_FIRST_TIME_EXPERIENCE='1',DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE='1',
             MSBUILDDISABLENODEREUSE='1',DOTNET_PROCESSOR_COUNT='2')
    jobs=[('build',build,['dotnet','build','CounterWatch.csproj','-c','Release','--configfile','NuGet.Config','--disable-build-servers','--nologo','-v','quiet','-p:UseSharedCompilation=false','-m:1']),
          ('solve',out,['dotnet',build/'bin/Release/net10.0/CounterWatch.dll',CONTACT,PAIR,rig,bank,weights])]
    for label,cwd,cmd in jobs:
        r=subprocess.run(list(map(str,cmd)),cwd=cwd,env=env,capture_output=True,timeout=180)
        (out/(label+'.log')).write_bytes(r.stdout+r.stderr)
        if r.returncode:raise RuntimeError((r.stdout+r.stderr).decode(errors='replace')[-4000:])
    print((out/'WATCH-READBACK.PRIVATE.json').read_text()[:5000])
if __name__=='__main__':main(Path(sys.argv[1]).resolve())
