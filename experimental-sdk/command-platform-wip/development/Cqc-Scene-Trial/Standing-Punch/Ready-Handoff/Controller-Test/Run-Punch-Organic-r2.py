"""One shift arm and ordinary real Lua updates; game engine is explicitly simulated."""
from pathlib import Path
import argparse,hashlib,json,re,sys
Q=Path(__file__).resolve().parent;C=Q.parent
BASE=C/'imb-arm-check-package-20261119/scene.17/core/GameDir/mod'
CASES=['normal','punch_slow_1','punch_slow_2','kick_slow_1','kick_slow_2','punch_walked_1','punch_walked_2','kick_walked_1','kick_walked_2','punch_missing_1','punch_missing_2','kick_missing_1','kick_missing_2','punch_callbacks','kick_callbacks','punch_foreignnative','kick_foreignlogical','punch_replaced','kick_replaced','punch_muster','kick_muster','kick_latedrift_1','kick_latedrift_2','punch_released_2','kick_released_2','punch_owned_1','kick_owned_1','punch_directhold_1']
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def table_literal(text,name):
 m=re.search(r'\blocal\s+'+re.escape(name)+r'\s*=\s*',text);assert m,name
 start=m.end()
 if text[start]!='{':
  assert text.startswith('(function()',start)
  returned=re.search(r'\breturn\s*(?=\{)',text[start:]);assert returned
  start+=returned.end()
 assert text[start]=='{';depth=0;quote=None;escape=False
 for i in range(start,len(text)):
  ch=text[i]
  if quote:
   if escape:escape=False
   elif ch=='\\':escape=True
   elif ch==quote:quote=None
  elif ch in ['"',"'"]:quote=ch
  elif ch=='{':depth+=1
  elif ch=='}':
   depth-=1
   if depth==0:return text[start:i+1]
 raise ValueError('unterminated profile')
def plain(x):
 if hasattr(x,'items'):
  d={k:plain(v)for k,v in x.items()}
  if d and all(isinstance(k,int)for k in d)and set(d)==set(range(1,len(d)+1)):return[d[i]for i in range(1,len(d)+1)]
  return d
 return x
def lua(x):
 if isinstance(x,bool):return str(x).lower()
 if isinstance(x,(int,float)):return repr(x)
 if isinstance(x,str):return json.dumps(x)
 return '{'+','.join('['+lua(k)+']='+lua(v)for k,v in (enumerate(x,1)if isinstance(x,list)else x.items()))+'}'
def run(candidate_mod,output_json,cases=None,expected_controller_sha=None,ordinary_cadence=.25,position_model="common_origin"):
 candidate_mod=Path(candidate_mod);output_json=Path(output_json)
 if expected_controller_sha:assert sha(candidate_mod/'nlab/NativeCqcTraining.lua')==expected_controller_sha
 initial_sources={str(p.relative_to(candidate_mod)).replace('\\','/'):sha(p)for p in candidate_mod.rglob('*.lua')}
 sys.path.insert(0,'G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/python-libs')
 from lupa.lua51 import LuaRuntime
 source=(BASE/'nlab/NativeCqcTraining.lua').read_text(encoding='utf-8-sig');assert sha(BASE/'nlab/NativeCqcTraining.lua')=='9aeef5e5762a207e22beec23c9e4f6613e7225811dc3f6c13a1a74c6c1b546f7'
 T=LuaRuntime(unpack_returned_tuples=True);arm=plain(T.execute('return '+table_literal(source,'armProfile')));counter=plain(T.execute('return '+table_literal(source,'counterProfile')))
 specs={};routes={}
 for row in arm['rounds']:
  for body in row.values():
   specs[body['path']]={'frames':body['frames'],'scene':'arm_check_cycle','phase':'round','hold':False};specs[body['holdPath']]={'frames':6,'scene':'arm_check_cycle','phase':'setup','hold':True}
 for s in arm['stations']:
  for m in s['marks']:routes[m['name']]='arm_check_cycle'
 for i,score in enumerate(counter['actions'],1):
  for role in ['initiator','receiver']:specs[score[role]['path']]={'frames':score['frames'],'scene':'grounded_counter','phase':i,'hold':False}
 for h in counter['holds'].values():specs[h['path']]={'frames':6,'scene':'grounded_counter','phase':'setup','hold':True}
 for station in counter['stations']:
  for m in station['marks']:routes[m['name']]='grounded_counter'
 prefix='/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_'
 for suffix in ['drill_lead','drill_partner']:specs[prefix+suffix+'.gani']={'frames':304,'scene':'punch_counter','phase':'round','hold':False}
 for suffix in ['hold_punch','hold_recoil']:specs[prefix+suffix+'.gani']={'frames':6,'scene':'punch_counter','phase':'setup','hold':True}
 for phase,frames in [('strike',318),('watch',256),('rise',145),('return',247)]:
  assert re.search(r'name="'+phase+r'",frames='+str(frames),source)
  for role in ['kick','fall']:specs[prefix+role+'_'+phase+'.gani']={'frames':frames,'scene':'kick_cycle','phase':phase,'hold':False}
 for role in ['kick','fall']:specs[prefix+role+'_hold.gani']={'frames':6,'scene':'kick_cycle','phase':'setup','hold':True}
 for scene in ['punch_counter','kick_cycle']:
  m=re.search(r'^\s*'+scene+r'=\{\{([^\n]+)',source,re.M);assert m
  for name in re.findall(r'"(nlab_[^"]+)"',m[0]):routes[name]=scene
 assert len(routes)==16
 frames='return '+lua(specs);route_source='return '+lua(routes)
 (Q/'Source-Motion-Frames.lua').write_text(frames,encoding='utf-8');(Q/'Source-Approach-Routes.lua').write_text(route_source,encoding='utf-8')
 facing=C/'imb-cqc-facing-20261118/Test-Cqc-Facing.lua';assert sha(facing)=='744094559e946754288633f3148b3b110d55a00e8a42d8da984a92945f0fcfdd'
 prefix_source=facing.read_text().partition('local config=')[0];assert prefix_source.endswith('end\n')
 fixture=prefix_source+(Q/'Exercise-Punch-Organic.lua').read_text(encoding='utf-8')
 result={};errors={}
 for case in cases or CASES:
  L=LuaRuntime(unpack_returned_tuples=True)
  def read_module(name):
   assert Path(name).name==name and name.endswith('.lua')
   return(candidate_mod/'nlab'/name).read_text(encoding='utf-8-sig')
  L.globals().read_module=read_module;L.globals().read_provider=lambda:(candidate_mod/'modules/NpcSoldiers.lua').read_text(encoding='utf-8-sig');L.globals().read_frames=lambda:frames;L.globals().read_routes=lambda:route_source;L.globals().scenario=case;L.globals().ordinary_cadence=ordinary_cadence
  binding=C/'imb-standing-role-anchor-20261120/paired-roles/ROLE-BINDINGS.PRIVATE.json'
  assert sha(binding)=='c599b163e0b2a7b7464f8e1fe32f6c00751b4a54fe71a2f04910eee28b542258'
  endpoints={v['virtualPath']:v['lastRoot'] for v in json.loads(binding.read_bytes())['after'].values()}
  L.globals().position_report_model=position_model;L.globals().punch_endpoint_oracle=L.table_from(endpoints,recursive=True)
  try:
   row=plain(L.execute(fixture));(output_json.parent/(output_json.stem+'-'+case+'.PRIVATE.json')).write_text(json.dumps(row,indent=2),encoding='utf-8')
   result[case]={k:v for k,v in row.items()if k not in ['terminals','commands','providerEvents']}
  except Exception as e:errors[case]={'error':str(e),'diagnostic':plain(L.globals().fixture_diagnostic)}
 final_sources={str(p.relative_to(candidate_mod)).replace('\\','/'):sha(p)for p in candidate_mod.rglob('*.lua')}
 assert initial_sources==final_sources,'source changed during fixture run'
 packet={'cases':result,'errors':errors,'native':False,'sourceUnchangedDuringRun':True,'actualSource':{str(p.relative_to(candidate_mod)).replace('\\','/'):sha(p)for p in candidate_mod.rglob('*.lua')},'fixture':{'driver':sha(Path(__file__)),'lua':sha(Q/'Exercise-Punch-Organic.lua'),'facing':sha(facing)},'baselineControllerSHA256':sha(BASE/'nlab/NativeCqcTraining.lua'),'engineAndClock':'simulated; no native contact/facing/consent proof','perClassDirectStartCalls':0}
 output_json.write_text(json.dumps(packet,indent=2),encoding='utf-8')
 if errors:raise RuntimeError(json.dumps({k:v['error']for k,v in errors.items()},indent=2))
 return packet
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--mod',type=Path,required=True);a.add_argument('--out',type=Path,required=True);a.add_argument('--cases',nargs='*');a.add_argument('--expected-controller-sha');a.add_argument('--ordinary-cadence',type=float,default=.25);a.add_argument('--position-model',choices=['common_origin','encoded_endpoint'],default='common_origin');x=a.parse_args();p=run(x.mod,x.out,x.cases,x.expected_controller_sha,x.ordinary_cadence,x.position_model)
 print(json.dumps({'cases':list(p['cases']),'errors':p['errors']},indent=2))