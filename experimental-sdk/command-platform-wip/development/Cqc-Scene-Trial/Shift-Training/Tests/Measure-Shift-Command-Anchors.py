from pathlib import Path
import json,hashlib,sys,math,collections
Q=Path(__file__).resolve().parent;sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
src=Q/'CANDIDATE-INTEGRATION-R5.PRIVATE-normal.PRIVATE.json'
assert src.exists(),str(src)
x=json.loads(src.read_bytes())
sys.path.insert(0,'G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/python-libs');from lupa.lua51 import LuaRuntime
L=LuaRuntime(unpack_returned_tuples=True);t=L.execute((Q/'Source-Motion-Frames.lua').read_text());specs={p:{k:v for k,v in s.items()}for p,s in t.items()}
groups={};rows=[];full=collections.Counter();holds=collections.Counter()
for e in x['commands']:
 if e['id']!='SpecialAction'or e['disabled']:continue
 s=specs[e['path']];k=(s['scene'],e['actor'])
 if s['hold']:
  category='initial_hold'if holds[k]==0 else'later_role_hold';holds[k]+=1
 else:
  category='opening_full'if full[k]==0 else'later_full_or_phase_handoff';full[k]+=1
 key=s['scene']+'/'+category
 g=groups.setdefault(key,{'commands':0,'withStartPos':0,'omittedStartPos':0,'withStartRot':0,'maxHorizontalMetres':0,'maxAbsVerticalMetres':0})
 g['commands']+=1;g['withStartRot']+=int('startRot'in e)
 row={'scene':s['scene'],'category':category,'phase':s['phase'],'actor':e['actor'],'at':e['at'],'path':e['path'],'beforeActorNavOrigin':e['position'],'commandedStartPos':e.get('startPos')}
 if 'startPos'in e:
  g['withStartPos']+=1;a=e['position'];b=e['startPos'];dx,dy,dz=b['x']-a['x'],b['y']-a['y'],b['z']-a['z'];h=math.hypot(dx,dz)
  row.update(horizontalMetres=h,verticalMetres=dy,deltaXYZ=[dx,dy,dz]);g['maxHorizontalMetres']=max(g['maxHorizontalMetres'],h);g['maxAbsVerticalMetres']=max(g['maxAbsVerticalMetres'],abs(dy))
 else:g['omittedStartPos']+=1
 rows.append(row)
negative=[e for e in x['commands']if any(isinstance(e.get(k),(int,float))and e[k]<0 for k in ['speed','playSpeed'])]
forbidden=[e for e in x['commands']if e['id']in ['SetPosition','SetRotation','Warp']]
moves=[e for e in x['providerEvents']if e['kind']=='move'and e.get('scene')]
initial=[e for e in moves if e.get('classMoveOrdinal')==1];returns=[e for e in moves if e.get('classMoveOrdinal',0)>1]
report={'input':str(src),'inputSHA256':sha(src),'aggregateReceiptSHA256':sha(Q/'CANDIDATE-INTEGRATION-R5.PRIVATE.json'),'candidateControllerSHA256':json.loads((Q/'CANDIDATE-INTEGRATION-R5.PRIVATE.json').read_bytes())['actualSource']['nlab/NativeCqcTraining.lua'],'positionMetric':'command anchor minus pre-command simulated actor/nav origin; NOT feet, skeleton, visible root motion, contact or skating','groups':groups,'rows':rows,'explicitSetterWarpCommands':forbidden,'negativeRecordedSpeedCommands':negative,'providerCqcMoves':{'initialApproaches':len(initial),'sameClassLaterWalkOrders':len(returns),'laterWalkOrders':returns},'prepareActivityCalls':len(x['prepareActivityCalls']),'native':False,'limitations':['No foot, boot, dressed-model or skeletal samples exist in this harness.','Engine applies optional startPos directly to its mocked origin; actual SpecialAction transform semantics and animation root motion remain independent native observations.','startRot is captured but current native yaw is not available, so no measured yaw override delta is claimed.','Embedded authored walking inside the motions is not a provider move order and is not re-measured here.']}
(Q/'COMMAND-ANCHOR-R5.PRIVATE.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps({'groups':groups,'moves':report['providerCqcMoves'],'negativeSpeeds':len(negative),'forbidden':len(forbidden),'prepareActivityCalls':report['prepareActivityCalls'],'receiptSHA256':sha(Q/'COMMAND-ANCHOR-R5.PRIVATE.json'),'R5Exists':(Q/'CANDIDATE-INTEGRATION-R5.PRIVATE.json').exists(),'nonlocalSourceWritten':'nonlocal_gate'in(Q/'Exercise-Shift-Cqc.lua').read_text()},indent=2))