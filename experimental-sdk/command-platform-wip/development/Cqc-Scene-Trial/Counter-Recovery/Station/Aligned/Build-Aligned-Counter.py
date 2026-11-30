"""Single-threaded private duration alignment; copy this source pair to a fresh sibling for replay."""
from pathlib import Path
import hashlib,json,os,shutil,subprocess,sys

CASE=Path(__file__).resolve().parent
C=CASE.parent
WATCH=C/'imb-counter-watch-20261118'
CONTACT=C/'imb-cqc-soldier-counter-20261118/counter-ground/forward-contact'
PAIR=C/'motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification'
RIG=C/'motherbase-scene-asset-identification-20261118/weapon-handoff-check/player2-rig-index-check/human_finger.frig'

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rec(p):return dict(path=p.as_posix(),bytes=p.stat().st_size,sha256=sha(p))
def main():
    out=CASE/'run';out.mkdir();build=out/'solver';build.mkdir();tmp=out/'tmp';tmp.mkdir()
    old=json.loads((WATCH/'run/INPUTS.PRIVATE.json').read_bytes());upstream=old['upstreamRevision'];assert upstream=='e889474b7aa80a2dacc08e2cca6a997baad2f013'
    pins=[]
    # Reuse exact closed codec and helper source bytes. No downloads or package sources.
    for p in (WATCH/'run/solver').glob('*.cs'):
        if p.name=='CounterWatch.cs':continue
        origin=next(r for r in old['inputs'] if Path(r['path']).name==p.name)
        assert sha(p)==origin['sha256'];shutil.copyfile(p,build/p.name);pins.append(rec(p))
    shutil.copyfile(CASE/'AlignCounterChannels.cs',build/'AlignCounterChannels.cs')
    proj=(WATCH/'run/solver/CounterWatch.csproj').read_text(encoding='utf-8-sig');assert proj.count('CounterWatchCli')==1
    (build/'Aligned.csproj').write_text(proj.replace('CounterWatchCli','AlignedChannelCli'),encoding='utf-8')
    shutil.copyfile(WATCH/'run/solver/NuGet.Config',build/'NuGet.Config')
    binding=PAIR/'soldier2-binding/SOLDIER2-BINDING-COMPARISON.PRIVATE.json'
    bank=Path(json.loads(binding.read_bytes())['mount']['copy'])
    for p in [Path(__file__),CASE/'AlignCounterChannels.cs',WATCH/'CLOSED-WATCH-HANDOFF.PRIVATE.json',WATCH/'WRITER-ACK.PRIVATE.json',
              WATCH/'run/WATCH-QUALITY.PRIVATE.json',WATCH/'run/dd-counter-watch_a.gani.body',WATCH/'run/dd-counter-watch_b.gani.body',
              CONTACT/'dd-contact-counter.gani.body',CONTACT/'dd-contact-step_counter.gani.body',CONTACT/'FORWARD-CONTACT-READBACK.PRIVATE.json',
              RIG,binding,bank]:pins.append(rec(p))
    (out/'INPUTS.PRIVATE.json').write_text(json.dumps(dict(inputs=pins,upstreamRevision=upstream),indent=2),encoding='utf-8')
    env=dict(os.environ,TEMP=str(tmp),TMP=str(tmp),DOTNET_CLI_HOME=str(out/'dotnet-home'),DOTNET_NOLOGO='1',
             DOTNET_CLI_TELEMETRY_OPTOUT='1',DOTNET_SKIP_FIRST_TIME_EXPERIENCE='1',DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE='1',
             MSBUILDDISABLENODEREUSE='1',DOTNET_PROCESSOR_COUNT='1',OMP_NUM_THREADS='1')
    for label,cwd,cmd in [('build',build,['dotnet','build','Aligned.csproj','-c','Release','--configfile','NuGet.Config','--disable-build-servers','--nologo','-v','quiet','-p:UseSharedCompilation=false','-m:1']),
                          ('readback',out,['dotnet',build/'bin/Release/net10.0/Aligned.dll',CONTACT,WATCH,PAIR,bank])]:
        try:
            r=subprocess.run(list(map(str,cmd)),cwd=cwd,env=env,capture_output=True,timeout=180)
        except subprocess.TimeoutExpired as e:
            (out/(label+'.log')).write_bytes((e.stdout or b'')+(e.stderr or b''))
            (out/'TIMEOUT.PRIVATE.json').write_text(json.dumps(dict(stage=label,seconds=180)),encoding='utf-8')
            raise
        (out/(label+'.log')).write_bytes(r.stdout+r.stderr)
        if r.returncode:raise RuntimeError((r.stdout+r.stderr).decode(errors='replace')[-5000:])
    for r in pins:
        p=Path(r['path']);assert p.stat().st_size==r['bytes'] and sha(p)==r['sha256'],p
    data=json.loads((out/'ALIGNED-CHANNEL-READBACK.PRIVATE.json').read_bytes());print(json.dumps(data,indent=2))

if __name__=='__main__':main()
