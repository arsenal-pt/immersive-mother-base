"""One measured support/takeoff refinement, replaying the unchanged qualified R3 solver.

Only partner left loaded-floor targets and its right139â€“149 takeoff arc change.
Every original/rejected packet remains intact. No archive, native or GPU actions.
"""
from pathlib import Path
import hashlib,json,os,subprocess,sys
H=Path(__file__).resolve().parent;C=H.parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def smooth(t):
 t=max(0.,min(1.,t));return t*t*t*(10.+t*(-15.+6.*t))
def main():
 assert sha(H/'fit-r3/positions/PACKED-PUNCH-SHOES.PRIVATE.json')=='adb37744fa9d534457455e7108b4c35500f5bf99090b04bdf0548b36478a58a0'
 out=H/'fit-r7';out.mkdir();plans=out/'plans';plans.mkdir();positions=out/'positions';positions.mkdir();temp=out/'tmp';temp.mkdir()
 for name in('drill_lead','drill_partner'):
  p=H/'fit-r3/plans'/(name+'.json');d=json.loads(p.read_bytes())
  if name=='drill_partner':
   for a,b in((0,18),(81,123)):
    for frame in range(max(1,a),b+1):
     target=d['sides']['left']['targets'][frame]['target'];target[1]=min(target[1],.001)
   for frame in range(140,149):
    t=frame-139;d['sides']['right']['targets'][frame]['target'][1]+=.030*smooth(t/3)*(1-smooth((t-3)/7))
  with(plans/(name+'.json')).open('x',encoding='utf8')as f:json.dump(d,f,separators=(',',':'),allow_nan=False)
 solver=H/'fit-r3/solver';dll=solver/'bin/Release/net10.0/Punch.dll'
 pins=[{'path':str(p),'sha256':sha(p)}for p in list(solver.glob('*.cs'))+[dll,solver/'Punch.csproj',Path(__file__)]]
 (out/'SOLVER-AND-RECIPE-PINS.PRIVATE.json').write_text(json.dumps(pins,indent=2),encoding='utf8')
 env=dict(os.environ,TEMP=str(temp),TMP=str(temp),DOTNET_CLI_HOME=str(out/'dotnet-home'),DOTNET_CLI_TELEMETRY_OPTOUT='1',DOTNET_NOLOGO='1',DOTNET_PROCESSOR_COUNT='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
 info=json.loads((H/'packed/INPUTS.PRIVATE.json').read_bytes());pair=C/'motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification'
 command=['dotnet',dll,C/'imb-cqc-return-20261118/deck-fit-20261118/candidate2/solver',pair,C/'motherbase-scene-asset-identification-20261118/weapon-handoff-check/player2-rig-index-check/human_finger.frig',info['referenceLayoutBank'],C/'imb-cqc-soldier-counter-20261118/counter-ground/SOLE-WEIGHTS.PRIVATE.json',positions,plans]
 log=out/'fit.log'
 with log.open('xb')as f:r=subprocess.run(list(map(str,command)),cwd=out,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=180)
 print('fit',r.returncode,log.read_text(encoding='utf8')[-5000:],flush=True)
 if r.returncode:return r.returncode
 for p in pins:assert sha(Path(p['path']))==p['sha256']
 for original,new,changes in[
  ('Check-Punch-Footwork.py','Check-Punch-Footwork-r7.py',{'fit-r3':'fit-r7'}),
  ('Render-Punch-Comparison.py','Render-Punch-Comparison-r7.py',{'fit-r3':'fit-r7'}),
  ('Freeze-Punch-Packet.py','Freeze-Punch-Packet-r7.py',{'fit-r3':'fit-r7','CORRECTED-PUNCH-REVIEW.PRIVATE.json':'CORRECTED-PUNCH-REVIEW-R7.PRIVATE.json',"'Check-Punch-Footwork.py'":"'Check-Punch-Footwork-r7.py'","'Render-Punch-Comparison.py'":"'Render-Punch-Comparison-r7.py'","'Freeze-Punch-Packet.py'":"'Freeze-Punch-Packet-r7.py'"})]:
  text=(H/original).read_text()
  for a,b in changes.items():text=text.replace(a,b)
  if original=='Freeze-Punch-Packet.py':
   text=text.replace("sourceRecords=[record(H/p)for p in sources]","sources += ['Refine-Punch-Support-r7.py'];sourceRecords=[record(H/p)for p in sources]")
   # R4 uses unchanged R3 compiled source; final output is a plan-only refinement.
   text=text.replace("'fit-r7/solver/Fit-Punch-Soles.cs'","'fit-r3/solver/Fit-Punch-Soles.cs'").replace("'fit-r7/solver/Fit-Standing-Footwork.cs'","'fit-r3/solver/Fit-Standing-Footwork.cs'")
   text=text.replace("assert sha(r2)==proof['roles']['drill_lead']['newSha256']","assert sha(r2)==proof['roles']['drill_lead']['newSha256']")
  with(H/new).open('x',encoding='utf8')as f:f.write(text)
 stages=[('review',['Review-Packed-Punch.py','fit-r7/positions','CORRECTED-PUNCH-REVIEW-R7.PRIVATE.json'],90),('verify',['Check-Punch-Footwork-r7.py'],90),('render',['Render-Punch-Comparison-r7.py'],240)]
 for label,args,bound in stages:
  log=out/(label+'.log')
  with log.open('xb')as f:r=subprocess.run([sys.executable,'-B',*args],cwd=H,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=bound)
  print(label,r.returncode,log.read_text(encoding='utf8',errors='replace')[-6500:],flush=True)
  if r.returncode:return r.returncode
  if label=='review':
   review=json.loads((H/'CORRECTED-PUNCH-REVIEW-R7.PRIVATE.json').read_bytes())
   assert all(foot['standing']['flagged']==0 for role in review['records'].values()for foot in role['feet'].values()),'Remaining low-level coherent patch'
 return 0
if __name__=='__main__':raise SystemExit(main())
