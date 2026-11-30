"""Finite normal-path comparison and focused faults; no native engine."""
from pathlib import Path
import json,runpy,hashlib,sys,traceback
Q=Path(__file__).resolve().parent
N=Q.parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
driver=runpy.run_path(str(Q/'Run-Punch-Organic-r2.py'))
out=Q/'comparison-r1';out.mkdir(exist_ok=False)
base=N/'imb-stage-actor-local-20261120/scene.22/core/GameDir/mod'
candidate=Q/'candidate-r3/core/GameDir/mod'
jobs=[
 ('base_010',base,.1,'common_origin',['normal']),
 ('base_050',base,.5,'common_origin',['normal']),
 ('base_encoded',base,.25,'encoded_endpoint',['normal']),
 ('candidate_010',candidate,.1,'common_origin',['normal']),
 ('candidate_050',candidate,.5,'common_origin',['normal']),
 ('candidate_encoded',candidate,.25,'encoded_endpoint',['normal']),
 ('candidate_faults',candidate,.25,'common_origin',[
  'punch_slow_1','punch_slow_2','punch_walked_1','punch_walked_2',
  'punch_missing_1','punch_missing_2','punch_callbacks','punch_foreignnative',
  'punch_replaced','punch_muster','punch_owned_1','punch_released_2','punch_directhold_1',
  'kick_callbacks','kick_missing_1','kick_foreignlogical','kick_muster']),
 ('candidate_encoded_faults',candidate,.25,'encoded_endpoint',[
  'punch_walked_1','punch_walked_2','punch_slow_1','punch_slow_2','punch_callbacks'])]
rows=[]
for name,mod,cadence,model,cases in jobs:
 result=out/(name+'.PRIVATE.json')
 try:
  p=driver['run'](mod,result,cases,None,cadence,model)
  rows.append({'name':name,'status':'PASS','cases':len(cases),'ordinaryCadence':cadence,'positionModel':model,'path':str(result),'sha256':sha(result)})
 except Exception as e:
  rows.append({'name':name,'status':'FAIL','error':str(e),'path':str(result)})
 print(json.dumps(rows[-1]),flush=True)
report={'native':False,'controllerSHA256':sha(candidate/'nlab/NativeCqcTraining.lua'),'jobs':rows,'driverSHA256':sha(Q/'Run-Punch-Organic-r2.py'),'fixtureSHA256':sha(Q/'Exercise-Punch-Organic.lua')}
with (out/'RUNS.PRIVATE.json').open('x',encoding='utf-8')as f:json.dump(report,f,indent=2)
if any(x['status']!='PASS' for x in rows):raise SystemExit(1)
