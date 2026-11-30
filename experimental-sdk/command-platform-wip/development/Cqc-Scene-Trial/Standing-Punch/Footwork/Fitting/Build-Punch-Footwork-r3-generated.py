"""Author forward foot placements on the existing punch; preserve its root, upper body, and return.

The new footstep schedule is authored, not a claim about the original cutscene or native contact.
Only float32 ankle-goal keys 16/19 may change; every original key time and other channel survives.
"""
from pathlib import Path
import hashlib,json,os,runpy,shutil,subprocess
import numpy as np
H=Path(__file__).resolve().parent;C=H.parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
P=runpy.run_path(str(C/'imbfoot9/Plan-Standing-Footwork.py'))
SCHEDULE={
 'drill_lead':{'left':[(0,10,.055),(42,56,.075),(90,107,.080),(131,142,.075),(165,194,.095)],
               'right':[(24,38,.080),(61,74,.070),(159,165,.050),(198,208,.080)]},
 'drill_partner':{'left':[(18,40,.080),(66,81,.080),(123,139,.090),(187,208,.085)],
                  'right':[(0,18,.080),(43,59,.105),(112,123,.085),(139,183,.105)]}}

def main():
 out=H/'fit-r3';out.mkdir();plans=out/'plans';plans.mkdir();build=out/'solver';build.mkdir();positions=out/'positions';positions.mkdir();temp=out/'tmp';temp.mkdir()
 original=H/'packed/positions';m=json.loads((original/'PACKED-PUNCH-SHOES.PRIVATE.json').read_bytes())
 for row in m['records']:
  name=row['name'];p=original/(name+'.soles.f32');assert sha(p)==row['sampleSha256']
  x=np.fromfile(p,dtype='<f4').reshape(1217,2,142,3)[::4].astype(float)
  swings=SCHEDULE[name];pivot=set()
  for side,entries in swings.items():
   start=0
   for a,b,_ in entries:pivot.add((side,start,a));start=b
   pivot.add((side,start,208))
  sides=P['build_roles'](x[:209],swings,pivot)
  for ix,side in enumerate(('left','right')):
   for f in range(209,305):
    v=int(np.argmin(x[f,ix,:,1]));point=x[f,ix,v].copy();point[1]=x[f,ix,:,1].min()
    sides[side]['targets'].append({'vertex':v,'target':point.tolist()})
  (plans/(name+'.json')).write_text(json.dumps({'sourceBody':row['sourceSha256'],'sourceSamples':row['sampleSha256'],'frames':304,'first':0,'last':208,'sides':sides},separators=(',',':')),encoding='utf8')
 pair=C/'motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification'
 hierarchy=json.loads((pair/'DDS3-RIG-JOIN.PRIVATE.json').read_bytes())['fmdlBoneHierarchy']
 legs={13,17};protected=[]
 for bone in hierarchy:
  if bone['boneIndex'] in legs or bone['parentIndex'] in legs:legs.add(bone['boneIndex'])
  else:protected.append(bone['boneIndex'])
 assert len(legs)==13 and len(protected)==83 and {8,12}.issubset(protected)
 protected_positions=protected.copy();protected=[i for i in protected if i not in(82,85)];assert len(protected)==81
 base=H/'packed/solver'
 for p in base.glob('*.cs'):
  if p.name!='Export-Punch-Soles.cs':shutil.copyfile(p,build/p.name)
 source=(H/'Export-Punch-Soles.cs').read_text()
 replacements={
  'PunchSoleCli':'PunchFitCli','ExportPunchSoles':'FitPunchFeet',
  'Require(args.Length==6,':'Require(args.Length==7,',
  'string path=Path.Combine(args[0],"010040-"+name+".gani.body");var raw=ReadPinned(path,pin);var clip=layout.Decode(raw);':
  '''string path=Path.Combine(args[0],"010040-"+name+".gani.body");var raw=ReadPinned(path,pin);
            RiseJoint[] Pose(GaniAnimation animation,float time) {
                AnimSkinner.BuildPalette(model,animation,time,drives,ikJobs:ik,frig:rig,helpBones:helpers);
                var q=Quaternion.Normalize(animation.ChannelBySeg(0)!.SampleRot(time));var v=animation.ChannelBySeg(1)!.SampleVec(time);
                return AnimSkinner.LastAnimWorld!.Select(m=>new RiseJoint(Vector3.Transform(m.Translation,q)+v,Quaternion.Normalize(q*Quaternion.CreateFromRotationMatrix(m)))).ToArray();
            }
            using var planDocument=JsonDocument.Parse(File.ReadAllBytes(Path.Combine(args[6],name+".json")));
            string fitOutput=Path.Combine(args[5],name);Directory.CreateDirectory(fitOutput);
            var protectedBones=new int[]{PROTECTED_BONES};
            var corrected=FitPlantedFeet(name,raw,data=>layout.Decode(data),Pose,shoes,planDocument.RootElement,fitOutput,protectedBones);
            var clip=layout.Decode(corrected);''',
  'sourceSha256=pin,sampleSha256':'sourceSha256=Convert.ToHexString(SHA256.HashData(corrected)).ToLowerInvariant(),parentSha256=pin,sampleSha256'}
 for old,new in replacements.items():
  assert source.count(old)>=1,(old,source.count(old));source=source.replace(old,new)
 source=source.replace('PROTECTED_BONES',','.join(map(str,protected)))
 (build/'Fit-Punch-Soles.cs').write_text(source,encoding='utf8')
 fitter=(C/'imbfoot9/Fit-Standing-Footwork.cs').read_text()
 marker='foreach(int bone in upper)'
 assert fitter.count(marker)==1
 extra='foreach(int bone in new int[]{'+','.join(map(str,protected_positions))+'}) Require(Vector3.Distance(a[bone].P,b[bone].P)<.000001f,"All83 nonleg world positions preserved");\n            '
 fitter=fitter.replace(marker,extra+marker)
 marker='decodedResidual[side]=Math.Max(decodedResidual[side],Vector3.Distance(measured,StepVec(target.GetProperty("target"))));'
 assert fitter.count(marker)==1
 fitter=fitter.replace(marker,'var error=measured-StepVec(target.GetProperty("target")); if(error.Length()>.0005f) Console.WriteLine($"TARGET_MISS name={name} t={t} side={side} error={error}"); '+marker)
 marker='Require(bodyEndMm<.001 && bodyEndDegrees<.001 && upperMm<.05 && upperDegrees<.02,'
 assert fitter.count(marker)==1
 fitter=fitter.replace(marker,'Console.WriteLine(JsonSerializer.Serialize(new { name, bodyEndMm, bodyEndDegrees, upperMm, upperDegrees, maxAdjustment, residuals, decodedResidual }));\n        Require(decodedResidual.All(v=>v<.0005f),"Weighted material reaches authored contact targets within0.5mm");\n        '+marker)
 fitter=fitter.replace('upperJointIds=upper,','upperJointIds=upper, protectedNonlegPositionCount=83, legDependentRotationHelperIds=new[]{82,85},')
 (build/'Fit-Standing-Footwork.cs').write_text(fitter,encoding='utf8')
 shutil.copyfile(base/'NuGet.Config',build/'NuGet.Config')
 (build/'Punch.csproj').write_text((base/'Punch.csproj').read_text().replace('PunchSoleCli','PunchFitCli'),encoding='utf8')
 inputs=json.loads((H/'packed/INPUTS.PRIVATE.json').read_bytes());pair=C/'motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification'
 rig=C/'motherbase-scene-asset-identification-20261118/weapon-handoff-check/player2-rig-index-check/human_finger.frig'
 weights=C/'imb-cqc-soldier-counter-20261118/counter-ground/SOLE-WEIGHTS.PRIVATE.json'
 fitted=C/'imb-cqc-return-20261118/deck-fit-20261118/candidate2/solver'
 env=dict(os.environ,TEMP=str(temp),TMP=str(temp),DOTNET_CLI_HOME=str(out/'dotnet-home'),DOTNET_CLI_TELEMETRY_OPTOUT='1',DOTNET_NOLOGO='1',DOTNET_SKIP_FIRST_TIME_EXPERIENCE='1',DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE='1',MSBUILDDISABLENODEREUSE='1',DOTNET_PROCESSOR_COUNT='1',OMP_NUM_THREADS='1')
 commands=[('build',build,['dotnet','build','Punch.csproj','-c','Release','--configfile','NuGet.Config','--disable-build-servers','--nologo','-v','quiet','-p:UseSharedCompilation=false','-m:1'],120),
  ('fit',out,['dotnet',build/'bin/Release/net10.0/Punch.dll',fitted,pair,rig,inputs['referenceLayoutBank'],weights,positions,plans],300)]
 for label,cwd,cmd,limit in commands:
  with(out/(label+'.log')).open('xb')as f:r=subprocess.run(list(map(str,cmd)),cwd=cwd,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=limit)
  if r.returncode:raise RuntimeError((out/(label+'.log')).read_text(encoding='utf8',errors='replace')[-4000:])
 print((out/'fit.log').read_text());print('FITTED_MANIFEST',sha(positions/'PACKED-PUNCH-SHOES.PRIVATE.json'))
if __name__=='__main__':main()
