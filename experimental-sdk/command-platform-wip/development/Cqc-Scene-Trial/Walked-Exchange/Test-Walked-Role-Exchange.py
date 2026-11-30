"""Exercise real Command 1 role exchanges with displacement, loss of a route, and staff replacement."""
import hashlib
import json
import math
from pathlib import Path
import sys

MODES = ("one", "other_pair", "both", "stalled", "replaced", "common_origin", "role_entry")


def change(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Expected one hook in the reviewed Lua fixture: {old[:90]}")
    return text.replace(old, new)


def instrument(lua):
    lua = change(lua, 'local provider=assert(loadstring(read_provider()',
                 '''local shifted, walked, firstHold, replaced = {}, {}, {}, {}
local mode = return_case
local simTime = 0
local function perturb(id)
 return (id==4 and (mode=="one" or mode=="both" or mode=="stalled" or mode=="replaced"))
     or (id==1 and (mode=="other_pair" or mode=="both"))
end
local provider=assert(loadstring(read_provider()''')
    lua = change(lua, 'and not routeCalls[id],"repeated route or unexpected arguments"',
                 '''and (not routeCalls[id] or (shifted[id] and routeCalls[id]==cmd.route and not walked[id])),
   "unexpected route or repeated walking request"''')
    lua = change(lua, 'local target=route_dest[cmd.route];nav[id]=target;routeCalls[id]=cmd.route',
                 '''local target=route_dest[cmd.route]
  if routeCalls[id] then
   walked[id]=cmd.route
   local p=actors[id]
   record_return("walk_order",id,now,p.x,p.y,p.z,target.x,target.y,target.z,cmd.route)
  end
  nav[id]=target;routeCalls[id]=cmd.route''')
    lua = change(lua, 'local limit=dt*(1.1+id*.15)', '''local limit=dt*(1.1+id*.15)
  local x0,y0,z0=a.x,a.y,a.z
  if walked[id] and (mode=="stalled" or replaced[id]) then limit=0 end''')
    lua = change(lua, 'a.z=a.z+part*dz end', '''a.z=a.z+part*dz end
  if walked[id] and not firstHold[id] and (x0~=a.x or z0~=a.z) then
   record_return("route_step",id,simTime,x0,y0,z0,a.x,a.y,a.z,walked[id])
  end''')
    lua = change(lua, 'now=step/8;walk(.125)', '''now=step/8
 if mode=="replaced" and walked[4] and not replaced[4] then
  actors[4].staff=9904;replaced[4]=true
 end
 for sub=1,8 do simTime=now-.125+sub/64;walk(1/64) end''')
    lua = change(lua, ' local current=byId[id]', ''' local current=byId[id]
 if replaced[id] then
  assert(cmd.id=="GetPosition" or cmd.id=="GetLifeStatus" or cmd.id=="GetStatus" or cmd.id=="GetStaffId",
   "a replacement staff member received a training command")
 end
 if cmd.id=="GetPosition" and a and a.completedRounds==1 and current and current.round==1 and current.ack
    and perturb(id) and not shifted[id] then
  shifted[id]=true
  local p=actors[id];local dx,dz=id==4 and .12 or -.072,id==4 and 0 or .096
  record_return("displacement",id,now,p.x,p.y,p.z,p.x+dx,p.y,p.z+dz,"")
  p.x=p.x+dx;p.z=p.z+dz
 end''')
    lua = change(lua, 'cmd.interpFrame==0 and disables[id]==1)', 'cmd.interpFrame==0 and disables[id]==1+(walked[id] and 1 or 0))')
    lua = change(lua, 'prep.blend==(round==1 and 6 or 0)', 'prep.blend==((round==1 or (round==2 and walked[id])) and 6 or 0)')
    lua = change(lua, '   if round==1 then\n    assert(seenWalk[id]', '''   if round==2 and shifted[id] and not firstHold[id] then
    firstHold[id]=true
    local actual=actors[id]
    record_return("first_swapped_hold",id,now,actual.x,actual.y,actual.z,p.x,p.y,p.z,cmd.path)
    assert(walked[id] and not nav[id] and at(actual,p), "hold moved an actor still away from his mark")
   end
   if round==1 then
    assert(seenWalk[id]''')
    lua = change(lua, 'swaps[id]==3 and moves[id]==1 and disables[id]==2',
                 'swaps[id]==3 and moves[id]==1+(walked[id] and 1 or 0) and disables[id]==2+(walked[id] and 1 or 0)')
    lua = change(lua, 'if good[scenario] then', '''if mode=="stalled" or mode=="replaced" then
 assert(last.state=="INTERRUPTED" and last.completedRounds==1 and playCount==4 and not firstHold[4],last.reason)
 if mode=="stalled" then assert(last.reason=="phase deadline" and last.cleanupComplete,last.reason)
 else assert(not last.cleanupComplete and actors[4].staff==9904,last.reason) end
elseif good[scenario] then''')
    return lua


def run(candidate, driver, routes, harness, facing, opening, reply, returns, libraries, output):
    output.mkdir(parents=True, exist_ok=False)
    original = driver.read_text("utf-8-sig")
    source = change(original, 'for case in ("animated_root","translated_arrival","incompatible_spacing"):',
                    'for case in (engine_case,):')
    source = change(source, 'results[case]=dict(rt.execute(setup+body).items())',
                    'rt.globals().record_return=record_return\n        rt.globals().return_case=mode\n        results[case]=dict(rt.execute(instrument(setup+body)).items())')
    cases = {}
    for mode in MODES:
        events = []
        def record_return(kind, actor, when, x0, y0, z0, x1, y1, z1, label):
            start, end = [x0,y0,z0], [x1,y1,z1]
            events.append(dict(kind=kind, actor=actor, at=when, start=start, end=end,
                               distanceMm=math.dist(start,end)*1000, label=label))
        engine_case = mode if mode in ("common_origin","role_entry") else "animated_root"
        env = dict(__name__="walked_exchange_test", __file__=str(driver), mode=mode,
                   instrument=instrument, record_return=record_return, engine_case=engine_case)
        exec(compile(source, str(driver), "exec"), env)
        file = output/(mode+".json")
        try:
            env["main"](candidate,routes,harness,facing,opening,reply,returns,libraries,file)
        finally:
            (output/(mode+"-events.json")).write_text(json.dumps(events,indent=2)+"\n",encoding="utf-8")
        result = json.loads(file.read_bytes())["cases"][engine_case]
        expected = {"one":{4},"other_pair":{1},"both":{1,4},"stalled":{4},"replaced":{4}}.get(mode,set())
        ordered = [e["actor"] for e in events if e["kind"]=="walk_order"]
        if sorted(ordered)!=sorted(expected):
            raise AssertionError((mode,"unexpected return route orders",ordered))
        for actor in expected:
            row = [e for e in events if e["actor"]==actor]
            holds = [e for e in row if e["kind"]=="first_swapped_hold"]
            steps = [e for e in row if e["kind"]=="route_step"]
            if mode not in ("stalled","replaced"):
                assert len(holds)==1 and holds[0]["distanceMm"]<0.01 and len(steps)>=4
                assert max(e["distanceMm"] for e in steps)<30 and abs(sum(e["distanceMm"] for e in steps)-120)<.02
                assert holds[0]["at"]-steps[-1]["at"]>=.249
        cases[mode]=dict(result=result, walkingOrders=len(ordered), events=events)
    report=dict(modules=21,controllerSha256=hashlib.sha256((candidate/"core/GameDir/mod/nlab/NativeCqcTraining.lua").read_bytes()).hexdigest(),
        driverSha256=hashlib.sha256(driver.read_bytes()).hexdigest(),gameCapture=False,cases=cases)
    dest=output/"WALKED-ROLE-EXCHANGE.PRIVATE.json"
    dest.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(dest,hashlib.sha256(dest.read_bytes()).hexdigest())


if __name__ == "__main__":
    run(*(Path(v).resolve() for v in sys.argv[1:]))
