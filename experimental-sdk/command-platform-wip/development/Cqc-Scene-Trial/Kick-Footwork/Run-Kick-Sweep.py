"""One bounded single-CPU readback of the exact ten retained .11 kick resources."""
from pathlib import Path
import hashlib,json,os,re,shutil,subprocess,sys
H=Path(__file__).resolve().parent;C=H.parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def checked(p,digest):
 raw=p.read_bytes();assert hashlib.sha256(raw).hexdigest()==digest,str(p);return raw
def main(phase_file):
 phase=json.loads(checked(phase_file,'cff9d9a71e00574cd029508da27f009f30f59a7aef35ef7772d3f8abaf89c52b'))
 stage=C/'imb-punch-integration-20261119/scene.11'
 proof=checked(stage/'SCENE-TRIAL-VERIFIED.json','473f4d4dba8e342d7f0b1bc7baf6a3eae2f8eae5808fff4c04120ed20c37aef2')
 package=json.loads(checked(stage/'installer/package-manifest.json','33fc65c3d5bb6b10f1ec6ae5afec7d28bd4777555f273a8c5b24afa066b7be31'))
 native=stage/'core/GameDir/mod/nlab/NativeCqcTraining.lua';text=checked(native,'554cef844487c716c5249f622e83b39b87fbcbaa3a2bdc4703c16e792460e2ed').decode('utf-8-sig')
 old_bank=json.loads(checked(C/'imbk25/KICK-SCENE-MOTIONS.PRIVATE.json','e12f1b2a5e5c8ab580e0e892a0d751014e04a13defbad9cd46f18967a3f3210c'))
 current_bank=json.loads(checked(C/'imbpbank11/PUNCH-BANK.PRIVATE.json','3d18d036e4fc64322a3a7504d0e41dea19c2116c9f3af577022c990b331bd814'))
 prefix=re.search(r'local kickPrefix="([^"]+)"',text).group(1)
 assert prefix=='/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_'
 block=text.split('local kickActions={',1)[1].split('\n  }',1)[0]
 actions=[];records=[];clock=0
 for line in block.splitlines():
  m=re.search(r'name="([^"]+)",frames=(\d+)',line)
  if not m:continue
  label,frames=m.group(1),int(m.group(2));action={'name':label,'frames':frames,'first':clock};clock+=frames
  for role in('initiator','receiver'):
   pattern=role+r'=\{path=kickPrefix\.\."([^"]+)",entry=\{x=([^,]+),y=([^,]+),z=([^}]+)\},finish=\{x=([^,]+),y=([^,]+),z=([^}]+)\}\}'
   q=re.search(pattern,line);assert q,(role,line)
   name=q.group(1).removesuffix('.gani');virtual=prefix+q.group(1);row=phase['actions'][name]
   assert row['frames']==frames and row['sha256']==old_bank['newMotions'][virtual]
   path=phase_file.parent/('010040-'+name+'.gani.body');assert path.stat().st_size==row['bytes'];checked(path,row['sha256'])
   records.append({'name':name,'path':str(path),'sha256':row['sha256'],'frames':frames,'role':role,'phase':label,'first':action['first'],'logicalPath':virtual})
   action[role]={'name':name,'entry':[float(x)for x in q.groups()[1:4]],'finish':[float(x)for x in q.groups()[4:7]]}
  actions.append(action)
 assert [(a['name'],a['frames'])for a in actions]==list(zip(('strike','watch','rise','return'),(318,256,145,247)))and clock==966
 for role,name in(('initiator','kick_hold'),('receiver','fall_hold')):
  virtual=prefix+name+'.gani';row=phase['actions'][name];path=phase_file.parent/('010040-'+name+'.gani.body')
  assert row['frames']==6 and row['sha256']==old_bank['newMotions'][virtual];checked(path,row['sha256'])
  records.append({'name':name,'path':str(path),'sha256':row['sha256'],'frames':6,'role':role,'phase':'hold','first':0,'logicalPath':virtual})
 assert len(records)==10 and current_bank['unchangedMotionBodies']==1401
 assert not {r['logicalPath']for r in records}.intersection(r['name']for r in current_bank['changed'])
 routes_file=C/'mbkickroutes/verified/ROUTE-READBACK.PRIVATE.json';routes=json.loads(checked(routes_file,'61544141adc5f9348afdc41236a895a5339746ca165cb1c49a5cd556053647d4'))
 selection={'stageVersion':'1.0.0-scene.11','stageManifestSha256':sha(stage/'installer/package-manifest.json'),'nativeSource':str(native),'nativeSourceSha256':sha(native),'historicalPhaseReceipt':str(phase_file),'historicalPhaseReceiptSha256':sha(phase_file),'oldBankReceiptSha256':sha(C/'imbk25/KICK-SCENE-MOTIONS.PRIVATE.json'),'currentBankReceiptSha256':sha(C/'imbpbank11/PUNCH-BANK.PRIVATE.json'),'currentBankLink':'stage declares same paths; .11 preserves1401 bodies except punch pair; retained slices match the named kick-bank receipt; no fresh archive re-audit','actions':actions,'records':records,'routes':[r for r in routes['routes']if r['drill']=='kick'],'readyDelta':[-1.1150248461840442,0,2.0579388732688373],'cuts':[0,318,574,719,966],'nativeGameplay':False}
 out=H/'readback';out.mkdir();build=out/'solver';build.mkdir();positions=out/'positions';positions.mkdir();temp=out/'tmp';temp.mkdir()
 selection_file=out/'SELECTION.PRIVATE.json';selection_file.write_text(json.dumps(selection,indent=2),encoding='utf8')
 base=C/'imbpunch11/packed/solver';pins=[]
 for p in base.glob('*.cs'):
  if p.name=='Export-Punch-Soles.cs':continue
  shutil.copyfile(p,build/p.name);pins.append({'path':str(p),'sha256':sha(p)})
 shutil.copyfile(H/'Export-Kick-Soles.cs',build/'Export-Kick-Soles.cs');shutil.copyfile(base/'NuGet.Config',build/'NuGet.Config')
 project=(base/'Punch.csproj').read_text(encoding='utf-8-sig');assert project.count('PunchSoleCli')==1
 (build/'Kick.csproj').write_text(project.replace('PunchSoleCli','KickSoleCli'),encoding='utf8')
 pair=C/'motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification';rig=C/'motherbase-scene-asset-identification-20261118/weapon-handoff-check/player2-rig-index-check/human_finger.frig';weights=C/'imb-cqc-soldier-counter-20261118/counter-ground/SOLE-WEIGHTS.PRIVATE.json'
 old_inputs=json.loads((C/'imbpunch11/packed/INPUTS.PRIVATE.json').read_bytes());bank=Path(old_inputs['referenceLayoutBank'])
 rig_facts=json.loads((pair/'DDS3-RIG-JOIN.PRIVATE.json').read_bytes());game_sources=[bank,rig,Path(rig_facts['stockFPK'])]+[Path(r['path'])for r in records]
 unique_input=sum(p.stat().st_size for p in game_sources);assert unique_input<64*1024**2
 # Conservative repeated original-file reads: selection, before/after pins,
 # decoder pinned reads and post-export source checks; derived reads excluded.
 repeated_read_bound=3*bank.stat().st_size+3*Path(rig_facts['stockFPK']).stat().st_size+6*sum(Path(r['path']).stat().st_size for r in records)+6*rig.stat().st_size+2*1024**2
 assert repeated_read_bound<128*1024**2
 for p in [Path(__file__),H/'Export-Kick-Soles.cs',phase_file,native,weights,rig,pair/'DDS3-RIG-JOIN.PRIVATE.json',pair/'soldier2-binding/SOLDIER2-BINDING-COMPARISON.PRIVATE.json']+game_sources:
  pins.append({'path':str(p),'sha256':sha(p)})
 (out/'INPUT-PINS.PRIVATE.json').write_text(json.dumps({'pins':pins,'referenceLayoutBank':str(bank),'uniqueGameSourceBytes':unique_input,'uniqueSourceCapBytes':64*1024**2,'conservativeRepeatedOriginalReadBytes':repeated_read_bound,'originalReadCapBytes':128*1024**2,'outputCapBytes':64*1024**2,'singleCpu':True,'newRenderOrFit':False},indent=2),encoding='utf8')
 env=dict(os.environ,TEMP=str(temp),TMP=str(temp),DOTNET_CLI_HOME=str(out/'dotnet-home'),DOTNET_CLI_TELEMETRY_OPTOUT='1',DOTNET_NOLOGO='1',DOTNET_SKIP_FIRST_TIME_EXPERIENCE='1',DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE='1',MSBUILDDISABLENODEREUSE='1',DOTNET_PROCESSOR_COUNT='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
 stages=[('build',build,['dotnet','build','Kick.csproj','-c','Release','--configfile','NuGet.Config','--disable-build-servers','--nologo','-v','quiet','-p:UseSharedCompilation=false','-m:1'],120),('export',out,['dotnet',build/'bin/Release/net10.0/Kick.dll',selection_file,pair,rig,bank,weights,positions],180)]
 for label,cwd,cmd,bound in stages:
  with(out/(label+'.log')).open('xb')as f:proc=subprocess.run(list(map(str,cmd)),cwd=cwd,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=bound)
  if proc.returncode:raise RuntimeError((out/(label+'.log')).read_text(encoding='utf-8-sig',errors='replace')[-5000:])
 for p in pins:assert sha(Path(p['path']))==p['sha256']
 print((out/'export.log').read_text(encoding='utf-8-sig'));print('MANIFEST',sha(positions/'PACKED-KICK-SHOES.PRIVATE.json'))
if __name__=='__main__':main(Path(sys.argv[1]))
