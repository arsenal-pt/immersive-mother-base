from pathlib import Path
import hashlib,json,os,shutil,subprocess
CASE=Path(__file__).resolve().parent
C=CASE.parent
BASE=C/'imb-counter-aligned-packed-20261118'
CONTACT=C/'imb-cqc-soldier-counter-20261118/counter-ground/forward-contact'
PAIR=C/'motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rec(p):return dict(path=p.as_posix(),bytes=p.stat().st_size,sha256=sha(p))
def main():
 out=CASE/'run';out.mkdir();build=out/'solver';build.mkdir();tmp=out/'tmp';tmp.mkdir()
 old=json.loads((BASE/'run/INPUTS.PRIVATE.json').read_bytes());pins=[]
 for p in (BASE/'run/solver').glob('*.cs'):
  if p.name=='AlignCounterChannels.cs':continue
  original=next(r for r in old['inputs'] if Path(r['path']).name==p.name)
  assert sha(p)==original['sha256'];shutil.copyfile(p,build/p.name);pins.append(rec(p))
 for name in ['AlignedPackedCodec.cs','OpeningHolds.cs']:
  p=CASE/name;shutil.copyfile(p,build/name);pins.append(rec(p))
 project=(BASE/'run/solver/Aligned.csproj').read_text(encoding='utf-8-sig');assert project.count('AlignedChannelCli')==1
 (build/'OpeningHolds.csproj').write_text(project.replace('AlignedChannelCli','OpeningHoldCli'),encoding='utf-8')
 shutil.copyfile(BASE/'run/solver/NuGet.Config',build/'NuGet.Config')
 binding=PAIR/'soldier2-binding/SOLDIER2-BINDING-COMPARISON.PRIVATE.json';bank=Path(json.loads(binding.read_bytes())['mount']['copy'])
 for p in [Path(__file__),BASE/'CLOSED-ALIGNED-HANDOFF.PRIVATE.json',BASE/'WRITER-ACK.PRIVATE.json',BASE/'AlignCounterChannels.cs',
           CONTACT/'dd-contact-counter.gani.body',CONTACT/'dd-contact-fall.gani.body',CONTACT/'FORWARD-CONTACT-READBACK.PRIVATE.json',binding,bank]:pins.append(rec(p))
 (out/'INPUTS.PRIVATE.json').write_text(json.dumps(dict(inputs=pins,upstreamRevision='e889474b7aa80a2dacc08e2cca6a997baad2f013'),indent=2),encoding='utf-8')
 env=dict(os.environ,TEMP=str(tmp),TMP=str(tmp),DOTNET_CLI_HOME=str(out/'dotnet-home'),DOTNET_NOLOGO='1',DOTNET_CLI_TELEMETRY_OPTOUT='1',DOTNET_SKIP_FIRST_TIME_EXPERIENCE='1',DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE='1',MSBUILDDISABLENODEREUSE='1',DOTNET_PROCESSOR_COUNT='1',OMP_NUM_THREADS='1')
 for label,cwd,cmd in [('build',build,['dotnet','build','OpeningHolds.csproj','-c','Release','--configfile','NuGet.Config','--disable-build-servers','--nologo','-v','quiet','-p:UseSharedCompilation=false','-m:1']),
                       ('readback',out,['dotnet',build/'bin/Release/net10.0/OpeningHolds.dll',CONTACT,PAIR,bank])]:
  try:r=subprocess.run(list(map(str,cmd)),cwd=cwd,env=env,capture_output=True,timeout=180)
  except subprocess.TimeoutExpired as e:
   (out/(label+'.log')).write_bytes((e.stdout or b'')+(e.stderr or b''));raise
  (out/(label+'.log')).write_bytes(r.stdout+r.stderr)
  if r.returncode:raise RuntimeError((r.stdout+r.stderr).decode(errors='replace')[-5000:])
 for r in pins:assert sha(Path(r['path']))==r['sha256'] and Path(r['path']).stat().st_size==r['bytes']
 d=json.loads((out/'OPENING-HOLDS-READBACK.PRIVATE.json').read_bytes())
 print(json.dumps([{k:v for k,v in r.items() if k!='channels'} for r in d['outputs']],indent=2))
if __name__=='__main__':main()
