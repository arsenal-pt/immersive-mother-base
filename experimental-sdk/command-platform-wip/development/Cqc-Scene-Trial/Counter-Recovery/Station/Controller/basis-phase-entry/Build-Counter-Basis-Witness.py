from pathlib import Path
import json,hashlib,os,subprocess,shutil
P=Path(__file__).resolve().parent;C=P.parent.parent
BASE=C/'imb-counter-aligned-packed-20261118'
PAIR=C/'motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification'
RIG=C/'motherbase-scene-asset-identification-20261118/weapon-handoff-check/player2-rig-index-check/human_finger.frig'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rec(p):return dict(path=p.as_posix(),bytes=p.stat().st_size,sha256=sha(p))
def main():
 out=P/'run';out.mkdir();build=out/'solver';build.mkdir();tmp=out/'tmp';tmp.mkdir();pins=[]
 old=json.loads((BASE/'run/INPUTS.PRIVATE.json').read_bytes())
 for p in (BASE/'run/solver').glob('*.cs'):
  if p.name=='AlignCounterChannels.cs':continue
  r=next(r for r in old['inputs'] if Path(r['path']).name==p.name);assert sha(p)==r['sha256'];shutil.copyfile(p,build/p.name);pins.append(rec(p))
 shutil.copyfile(P/'CounterBasisWitness.cs',build/'CounterBasisWitness.cs')
 proj=(BASE/'run/solver/Aligned.csproj').read_text(encoding='utf-8-sig');assert proj.count('AlignedChannelCli')==1
 (build/'Witness.csproj').write_text(proj.replace('AlignedChannelCli','CounterBasisCli'),encoding='utf-8');shutil.copyfile(BASE/'run/solver/NuGet.Config',build/'NuGet.Config')
 bank=Path(json.loads((PAIR/'soldier2-binding/SOLDIER2-BINDING-COMPARISON.PRIVATE.json').read_bytes())['mount']['copy'])
 for p in [Path(__file__),P/'CounterBasisWitness.cs',P/'INPUT-PLAN.PRIVATE.json',RIG,PAIR/'DDS3-RIG-JOIN.PRIVATE.json',bank]:pins.append(rec(p))
 (out/'INPUTS.PRIVATE.json').write_text(json.dumps(dict(inputs=pins),indent=2),encoding='utf-8')
 env=dict(os.environ,TEMP=str(tmp),TMP=str(tmp),DOTNET_CLI_HOME=str(out/'dotnet-home'),DOTNET_NOLOGO='1',DOTNET_CLI_TELEMETRY_OPTOUT='1',DOTNET_SKIP_FIRST_TIME_EXPERIENCE='1',DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE='1',MSBUILDDISABLENODEREUSE='1',DOTNET_PROCESSOR_COUNT='1',OMP_NUM_THREADS='1')
 for label,cwd,cmd in [('build',build,['dotnet','build','Witness.csproj','-c','Release','--configfile','NuGet.Config','--disable-build-servers','--nologo','-v','quiet','-p:UseSharedCompilation=false','-m:1']),('witness',out,['dotnet',build/'bin/Release/net10.0/Witness.dll',P/'INPUT-PLAN.PRIVATE.json',PAIR,RIG,bank])]:
  r=subprocess.run(list(map(str,cmd)),cwd=cwd,env=env,capture_output=True,timeout=180);(out/(label+'.log')).write_bytes(r.stdout+r.stderr)
  if r.returncode:raise RuntimeError((r.stdout+r.stderr).decode(errors='replace')[-4500:])
 for r in pins:assert sha(Path(r['path']))==r['sha256']
 d=json.loads((out/'BASIS-FK-RESTORATION.PRIVATE.json').read_bytes());print(json.dumps(d['transforms'],indent=2));print('ERRORS',[(r['role'],r['phase'],{k:v['all96'] for k,v in r['variants'].items()}) for r in d['output']]);print('WRONG_QUATS',d['wrongRotateAllOtherQuaternions']);print('DISPATCHES',json.dumps(d['dispatches'][:4],indent=2))
if __name__=='__main__':main()
