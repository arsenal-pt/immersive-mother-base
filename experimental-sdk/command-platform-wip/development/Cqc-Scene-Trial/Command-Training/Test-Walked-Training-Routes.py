"""Drive the normal command and the stock-route provider against decoded FRT nodes and a bounded walking model."""
import hashlib
import json
import math
from pathlib import Path
import runpy
import sys


def one(text, old, new):
    assert text.count(old)==1,old[:100]
    return text.replace(old,new,1)


def positions(routes, proof, scenario):
    delta=[b-a for a,b in zip(proof["sectionRootVectors"]["kick"]["horizontalOffset"],
                              proof["sectionRootVectors"]["fall"]["horizontalOffset"])]
    route_dest={}
    stations=[]
    for slot in routes["drills"]["kick_cycle"]:
        a,b=[slot[role] for role in ("initiator","receiver")]
        points=[]
        for role, mark in (("kick",a),("fall",b)):
            x,y,z=mark["nodes"][0]
            if scenario=="translated_arrival":x+=.12;z-=.07
            if scenario=="asymmetric_arrival":
                x+=.0025 if role=="kick" else -.001
                z-=.0015 if role=="kick" else 0
            if scenario=="narrow_arrival":
                mid=[(i+j)/2 for i,j in zip(a["nodes"][0],b["nodes"][0])]
                x=mid[0]+(x-mid[0])*.47
                z=mid[2]+(z-mid[2])*.47
            point=[x,y,z]
            route_dest[mark["name"]]=dict(zip("xyz",point))
            points.append(point)
        stations.append(points)
    result={}
    for n in range(1,5):
        rows={}
        for index,pair in enumerate(stations,1):
            a,b=pair if n%2 else reversed(pair)
            base=math.atan2(b[0]-a[0],b[2]-a[2])-math.atan2(delta[0],delta[2])
            h=math.atan2(math.sin(base),math.cos(base));row={"yaw":h}
            for role,mark in (("kick",a),("fall",b)):
                def world(v):
                    return dict(x=mark[0]+math.cos(h)*v[0]+math.sin(h)*v[2],y=mark[1]+v[1],
                                z=mark[2]-math.sin(h)*v[0]+math.cos(h)*v[2])
                row[role]={"mark":dict(zip("xyz",mark)),"sections":[{"start":world(c["localizedStartRoot"]),
                     "end":world(c["localizedEndRoot"])} for c in proof["sectionRootVectors"][role]["sections"]]}
            rows[index]=row
        result[n]=rows
    return result,route_dest


PROVIDER = """
local provider=assert(loadstring(read_provider(),"@NpcSoldiers.lua"))()
for id,record in pairs(info)do provider.GetNativeInfo()[id]=record end
local nav,routeCalls,seenWalk={}, {}, {}
local previousProvider=soldiers.ApplyLifeAction
soldiers.ApplyLifeAction=function(action,at,...)
 if action.kind~="move" then return previousProvider(action,at,...) end
 if scenario=="ignored_metadata" then
  local copy={};for k,v in pairs(action)do copy[k]=v end
  copy.target={};for k,v in pairs(action.target)do copy.target[k]=v end
  copy.target.x=copy.target.x+10;copy.target.z=copy.target.z-7
  action=copy
 end
 return provider.ApplyLifeAction(action,at,...)
end
local baseNative=GameObject.SendCommand
GameObject.SendCommand=function(id,cmd)
 if cmd.id=="SetSneakRoute" and route_dest[cmd.route]then
  assert(cmd.point==0 and cmd.x==nil and cmd.z==nil and not routeCalls[id],"repeated route or unexpected arguments")
  local target=route_dest[cmd.route];nav[id]=target;routeCalls[id]=cmd.route
 end
 return baseNative(id,cmd)
end
local function walk(dt)
 for id,t in pairs(nav)do
  local a=actors[id];local dx,dy,dz=t.x-a.x,t.y-a.y,t.z-a.z;local d=math.sqrt(dx*dx+dy*dy+dz*dz)
  local limit=dt*(1.1+id*.15)
  if d<=limit then a.x,a.y,a.z=t.x,t.y,t.z;nav[id]=nil;seenWalk[id]=true
  else local part=limit/d;a.x=a.x+part*dx;a.y=a.y+part*dy;a.z=a.z+part*dz end
 end
end
"""


def main(candidate, route_file, phase_file, facing, libraries, target, terminal_sink=None):
    base=Path(__file__).resolve().parent
    original=runpy.run_path(str(base/"Test-Kick-Station-R2.py"))
    sys.path.insert(0,str(libraries))
    from lupa.lua51 import LuaRuntime
    routes=json.loads(route_file.read_bytes())
    assert hashlib.sha256(Path(routes["decodedRouteFile"]).read_bytes()).hexdigest()==routes["decodedRouteSha256"]
    packet=phase_file.read_bytes()
    assert hashlib.sha256(packet).hexdigest()=="21c0afee8f774e4530dde061c7fb259358cdeabcb81cef7b5e902dd1571cdd49"
    proof=json.loads(packet)
    stub=(facing/"Test-Cqc-Facing.lua").read_bytes()
    assert hashlib.sha256(stub).hexdigest()=="744094559e946754288633f3148b3b110d55a00e8a42d8da984a92945f0fcfdd"
    start=stub.decode().split("api.Start(roster,observations(),4,false,true)")[0]
    suite=(base/"Test-Kick-Station-R2.lua").read_text()
    suite=one(suite,'local originalOpen=io.open',PROVIDER+'\\nlocal originalOpen=io.open'.replace('\\n','\n'))
    suite=one(suite,'local function active()return api.Snapshot().active end',"""local function active()return api.Snapshot().active end
-- Keep the normal 4 Hz world updates below and exercise the real NpcLife.Update between them.
for i=1,80 do
 local k=debug.getupvalue(life.Update,i)
 if k=="nextUpdate"then debug.setupvalue(life.Update,i,1e8);break end
end""")
    l=suite.index('  local pos=actors[action.actor]' if '  local pos=actors[action.actor]' in suite else '  local a=actors[action.actor]')
    r=suite.index(' end\n return result\nend',l)
    suite=suite[:l]+suite[r:]
    suite=one(suite,'local nominal={animated_root=true','local nominal={ignored_metadata=true,asymmetric_arrival=true,animated_root=true')
    suite=one(suite,' now=step/20',' now=step/20;walk(.05)')
    suite=one(suite,'if label=="hold" then',"""if label=="hold" then
  if round==1 then
   assert(seenWalk[id] and not nav[id],"prepared before reaching the decoded waypoint")
   assert(samePoint(target,actors[id]),"ready action moved the soldier off the walked position")
  end""")
    suite=one(suite,'Core.Step(world,now,now,observations());api.Update(roster,observations())\n end',
                    'Core.Step(world,now,now,observations());api.Update(roster,observations())\n else\n  life.Update({inGame=true,missionCanStart=true},now)\n end')
    suite=one(suite,'now-ended[p.command]<=.42','now-ended[p.command]<=.101')
    suite=one(suite,'assert(moveCount[id]==1 and disabled[id]==2)','assert(routeCalls[id] and moveCount[id]==1 and disabled[id]==2)')
    if terminal_sink is not None:
        suite = one(suite, 'local trial=assert(last.rehearsal)',
                    'local trial=assert(last.rehearsal)\nterminal_sink(last)')
    nlab=candidate/"core/GameDir/mod/nlab"
    provider=(nlab.parent/"modules/NpcSoldiers.lua").read_bytes()
    assert hashlib.sha256(provider).hexdigest()=="44a3e768e5a8536560bf53d9bbf91591ab5ef69b2442425139cf934a8e5aab57"
    def read(name):
        if Path(name).name!=name or not name.endswith(".lua"):raise ValueError(name)
        return (nlab/name).read_text("utf-8-sig")
    cases,errors={},{}
    for case in (*original["CASES"],"ignored_metadata","asymmetric_arrival"):
        runtime=LuaRuntime(unpack_returned_tuples=True)
        p,goals=positions(routes,proof,case)
        runtime.globals().proof_points=runtime.table_from(p,recursive=True)
        runtime.globals().route_dest=runtime.table_from(goals,recursive=True)
        runtime.globals().scenario=case
        if terminal_sink is not None:
            runtime.globals().terminal_sink = lambda packet, name=case: terminal_sink(name, packet)
        runtime.globals().read_module=read
        runtime.globals().read_provider=lambda:provider.decode("utf-8-sig")
        runtime.globals().read_adapter=lambda:(nlab.parent/"modules/NpcLife.lua").read_text("utf-8-sig")
        try:cases[case]=dict(runtime.execute(start+suite).items())
        except Exception as e:errors[case]=str(e)
    if errors:raise RuntimeError(json.dumps(errors,indent=2))
    receipt=dict(scenarios=cases,decodedRouteSha256=routes["decodedRouteSha256"],
                 actualModules=["NpcLife","NpcSoldiers","NativeCqcTraining","CqcDrillSession"],
                 simulation="bounded gait to the named FRT node, injected engine callbacks and reported positions",
                 actualLoadedGame=False)
    with target.open("x",encoding="utf8") as f:json.dump(receipt,f,indent=2)
    print(len(cases),"scenarios",cases["animated_root"],cases["staggered_callbacks"])


if __name__=="__main__":
    main(*(Path(v).resolve() for v in sys.argv[1:]))
