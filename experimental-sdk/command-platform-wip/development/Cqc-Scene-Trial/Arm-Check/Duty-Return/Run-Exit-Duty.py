from pathlib import Path
import hashlib,json,sys
Q=Path(__file__).resolve().parent;C=Q.parent
STAGE=C/'imb-arm-check-package-20261119/scene.17';M=STAGE/'core/GameDir/mod';P=C/'imb-arm-check-native-adapter-20261119'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(STAGE/'SCENE-TRIAL-VERIFIED.json')=='8ce5b7036b4436fcbc4e033b0cefd36ef4f02e44f027c90b92fd777685b5e959'
assert sha(STAGE/'installer/package-manifest.json')=='6bf6b9ce347e314be734d22e4c92b2c46fcff8cbfbc9fd8705ec2e76d51423ac'
assert sha(M/'nlab/NativeCqcTraining.lua')=='9aeef5e5762a207e22beec23c9e4f6613e7225811dc3f6c13a1a74c6c1b546f7'
assert sha(M/'modules/NpcSoldiers.lua')=='44a3e768e5a8536560bf53d9bbf91591ab5ef69b2442425139cf934a8e5aab57'
assert sha(P/'SOURCE-MANIFEST.PRIVATE.json')=='7f254b222ad9f7093761574ff9c39ff3eb71a3edc23c3a06ff2b478395d91d9f'
pins=json.loads((P/'SOURCE-MANIFEST.PRIVATE.json').read_bytes())['sources']
assert sha(P/'Test-Arm-Cycle.lua')==pins['Test-Arm-Cycle.lua']['sha256']
facing=C/'imb-cqc-facing-20261118/Test-Cqc-Facing.lua';assert sha(facing)=='744094559e946754288633f3148b3b110d55a00e8a42d8da984a92945f0fcfdd'
text=facing.read_text();anchor='api.Start(roster,observations(),4,false,true)';assert text.count(anchor)==1
prefix=text.partition(anchor)[0];anchor='local api=Native.Create(Core,world,config,soldiers,proof)';assert prefix.count(anchor)==1
prefix=prefix.replace(anchor,(Q/'Provider-Init.lua').read_text()+'\n'+anchor)
body=(P/'Test-Arm-Cycle.lua').read_text();anchor='local original=GameObject.SendCommand;local move=soldiers.ApplyLifeAction';assert body.count(anchor)==1
body=body.replace(anchor,'local commandLog,providerLog={},{}\n'+anchor)
a='GameObject.SendCommand=function(id,cmd)';assert body.count(a)==1
body=body.replace(a,a+'''
 if cmd.id:sub(1,3)~="Get"then
  commandLog[#commandLog+1]={actor=id,id=cmd.id,at=now,worldAt=world.realNow,path=cmd.path,disabled=cmd.isDisable==true,route=cmd.route,point=cmd.point,isRelaxed=cmd.isRelaxed,speed=cmd.speed,startFrame=cmd.startFrame,startRot=cmd.startRot,startPos=cmd.startPos and{x=cmd.startPos:GetX(),y=cmd.startPos:GetY(),z=cmd.startPos:GetZ()},position=p(actors[id])}
 end
''')
a='soldiers.ApplyLifeAction=function(action,...)';assert body.count(a)==1
body=body.replace(a,a+'''
 providerLog[#providerLog+1]={actor=action.actor,kind=action.kind,at=now,providerTime=select(1,...),worldAt=world.realNow,target=action.target and{route=action.target.route,routePoint=action.target.routePoint,x=action.target.x,y=action.target.y,z=action.target.z,duty=action.target.duty}or nil}
''')
a='return{state=last.state';assert body.count(a)==1;body=body.replace(a,(Q/'Exit-Checks.lua').read_text()+'\n'+a)
a='foreignWrites=#foreignWrites,native=false';assert body.count(a)==1;body=body.replace(a,'foreignWrites=#foreignWrites,exitDuty=exitDuty,native=false')
fixture=prefix+body;(Q/'COMPOSITE-EXIT-FIXTURE.lua').write_text(fixture,encoding='utf-8')
sys.path.insert(0,'G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/python-libs')
from lupa.lua51 import LuaRuntime
def plain(x):
 if hasattr(x,'items'):
  d={k:plain(v)for k,v in x.items()}
  if d and all(isinstance(k,int)for k in d)and set(d)==set(range(1,len(d)+1)):return[d[i]for i in range(1,len(d)+1)]
  return d
 return x
cases={};errors={}
for control in ['populated','empty']:
 L=LuaRuntime(unpack_returned_tuples=True)
 def read(name):
  assert Path(name).name==name
  return ((P/'ArmCycleProfile.lua')if name=='ArmCycleProfile.lua'else(M/'nlab'/name)).read_text(encoding='utf-8-sig')
 L.globals().read_module=read;L.globals().read_adapter=lambda:(M/'modules/NpcLife.lua').read_text(encoding='utf-8-sig');L.globals().read_provider=lambda:(M/'modules/NpcSoldiers.lua').read_text(encoding='utf-8-sig');L.globals().scenario='normal';L.globals().control=control
 try:
  row=plain(L.execute(fixture));(Q/('ACTUAL-PROVIDER-'+control+'.PRIVATE.json')).write_text(json.dumps(row,indent=2),encoding='utf-8');cases[control]=row['exitDuty']
 except Exception as e:errors[control]=str(e)
packet={'status':'PASS'if not errors else'FAILED','cases':cases,'errors':errors,'actualStagedSource':{rel:sha(M/rel)for rel in ['nlab/NativeCqcTraining.lua','nlab/NpcLifeCore.lua','modules/NpcSoldiers.lua','modules/NpcLife.lua']},'sourceFixture':{'facingSHA256':sha(facing),'armSHA256':sha(P/'Test-Arm-Cycle.lua')},'fixtureSHA256':{p.name:sha(p)for p in [Path(__file__),Q/'Provider-Init.lua',Q/'Exit-Checks.lua',Q/'COMPOSITE-EXIT-FIXTURE.lua']},'native':False,'simulated':['native asset-table route inventory','GameObject positions/commands and completion events','route walking'],'actual':['staged NpcSoldiers discovery/assign/roam/ApplyLifeAction','staged Core.EndActivity/PrepareActivity','staged NativeCqcTraining release and next ordinary NpcLife.Command']}
(Q/'EXIT-DUTY-CONTROL.PRIVATE.json').write_text(json.dumps(packet,indent=2),encoding='utf-8')
print(json.dumps({'status':packet['status'],'errors':errors,'cases':{k:{'firstExitCommands':[r['commands'][0]['id']for r in v['exits']],'firstDutyRoutes':[r.get('firstDutyRoute',{}).get('route')for r in v['exits']],'positions':[r['positionAfterRelease']for r in v['exits']],'nextRoutes':v['nextGroup']['routeDispatches']}for k,v in cases.items()}},indent=2))
if errors:sys.exit(1)