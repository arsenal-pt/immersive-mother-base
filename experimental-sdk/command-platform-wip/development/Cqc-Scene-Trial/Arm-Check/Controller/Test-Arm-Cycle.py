"""Actual ordinary command/controller/session/observer; deterministic engine/provider completion doubles."""
from pathlib import Path
import hashlib,json,sys
CASES=['normal','delayed_arrivals','independent_pair_delay','moved_actor','blocked_recovery','missing_setup','missing_full','late_full','cancel','foreign_native','foreign_logical','life_uncontrolled','replaced_actor','stopped_actor','departure']
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(candidate,facing,libraries,dest=None,terminal_sink=None,cases=None):
 sys.path.insert(0,str(libraries));from lupa.lua51 import LuaRuntime
 root=candidate/'core/GameDir/mod/nlab';h=Path(__file__).resolve().parent
 source=(facing/'Test-Cqc-Facing.lua').read_bytes();assert hashlib.sha256(source).hexdigest()=='744094559e946754288633f3148b3b110d55a00e8a42d8da984a92945f0fcfdd'
 anchor='api.Start(roster,observations(),4,false,true)';assert source.count(anchor.encode())==1
 fixture=source.decode().partition(anchor)[0]+Path(__file__).with_suffix('.lua').read_text(encoding='utf-8')
 def plain(x):
  if hasattr(x,'items'):
   d={k:plain(v)for k,v in x.items()}
   if d and all(isinstance(k,int)for k in d)and set(d)==set(range(1,len(d)+1)):return[d[i]for i in range(1,len(d)+1)]
   return d
  return x
 result={};failures={}
 for case in cases or CASES:
  L=LuaRuntime(unpack_returned_tuples=True)
  def read_module(name):
   assert Path(name).name==name and name.endswith('.lua')
   return ((h/'ArmCycleProfile.lua')if name=='ArmCycleProfile.lua'else(root/name)).read_text(encoding='utf-8-sig')
  L.globals().read_module=read_module;L.globals().read_adapter=lambda:(root.parent/'modules/NpcLife.lua').read_text(encoding='utf-8-sig');L.globals().scenario=case
  try:
   row=plain(L.execute(fixture));terminal=row.pop('terminal',None)
   if terminal_sink is not None and terminal is not None:terminal_sink(case,terminal)
   result[case]=row
  except Exception as e:failures[case]={'error':str(e),'diagnostic':plain(L.globals().fixture_terminal)}
 packet={'cases':result,'failures':failures,'lua':'Lua5.1','native':False,'engineAndRouteCompletion':'deterministic doubles; no native motion/facing/deck/continuity acceptance','sourceSHA256':{n:sha(root/n)for n in ['NativeCqcTraining.lua','CqcDrillSession.lua']},'normalCommandSHA256':sha(root.parent/'modules/NpcLife.lua'),'profileSHA256':sha(h/'ArmCycleProfile.lua'),'fixtureSHA256':{p.name:sha(p)for p in[Path(__file__),Path(__file__).with_suffix('.lua')]}}
 if dest:dest.write_text(json.dumps(packet,indent=2),encoding='utf-8')
 if failures:raise RuntimeError(json.dumps({k:v['error']for k,v in failures.items()},indent=2))
 return packet
if __name__=='__main__':
 h=Path(__file__).resolve().parent;c=h.parent
 cases=sys.argv[1:]or None
 def sink(case,x):(h/('TERMINAL-'+case+'.PRIVATE.json')).write_text(json.dumps(x,indent=2),encoding='utf-8')
 result=run(h/'candidate-r4',c/'imb-cqc-facing-20261118',Path('G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/python-libs'),h/'ARM-CYCLE-TEST-R3.PRIVATE.json',sink,cases)
 print(json.dumps(result,indent=2))