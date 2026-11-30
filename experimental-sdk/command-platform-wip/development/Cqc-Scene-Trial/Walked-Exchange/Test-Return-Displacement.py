"""Exercise a displacement after a matched punch round with the ordinary Soldier2 route provider."""
import hashlib
import json
from pathlib import Path
import sys


def one(text, old, new):
    if text.count(old) != 1:
        raise ValueError("The controller exercise no longer has the expected hook: " + old[:68])
    return text.replace(old,new)


def run(candidate, driver, route_map, continuous, facing, opening, reply, returns, libraries, output):
    source=driver.read_text("utf-8-sig")
    source=one(source,'for case in ("animated_root","translated_arrival","incompatible_spacing"):',
               'for case in ("animated_root",):')
    source=one(source,'results[case]=dict(rt.execute(setup+body).items())',
               'rt.globals().handoff_event=handoff_event\n        results[case]=dict(rt.execute(extend_fixture(setup+body)).items())')
    events=[]
    def handoff_event(kind, actor, serial, x0, y0, z0, x1, y1, z1, when):
        events.append(dict(kind=kind,actor=actor,round=serial,before=[x0,y0,z0],after=[x1,y1,z1],at=when))
    def extend_fixture(lua):
        lua=one(lua,"local originalSend=GameObject.SendCommand","local shifted=false\nlocal observedHold=false\nlocal originalSend=GameObject.SendCommand")
        lua=one(lua," local current=byId[id]",''' local current=byId[id]
 if id==4 and cmd.id=="GetPosition" and a and a.completedRounds==1 and current and current.round==1 and current.ack and not shifted then
  shifted=true
  local body=actors[id]
  handoff_event("displacement",id,round,body.x,body.y,body.z,body.x+.12,body.y,body.z,now)
  body.x=body.x+.12
 end
 if shifted and not observedHold and id==4 and round==2 and cmd.id=="SetSneakRoute" then
  local body=actors[id]
  handoff_event("walk_order",id,round,body.x,body.y,body.z,body.x,body.y,body.z,now)
 end''')
        lua=one(lua,"   if round==1 then\n    assert(seenWalk[id]",'''   if shifted and not observedHold and id==4 and round==2 then
    observedHold=true
    local body=actors[id]
    handoff_event("first_swapped_hold",id,round,body.x,body.y,body.z,p.x,p.y,p.z,now)
   end
   if round==1 then
    assert(seenWalk[id]''')
        return lua
    context={"__name__":"return_displacement_test","__file__":str(driver),"extend_fixture":extend_fixture,
             "handoff_event":handoff_event}
    exec(compile(source,str(driver),"exec"),context)
    if output.exists():
        raise FileExistsError(output)
    output.mkdir(parents=True)
    result=output/"controller-result.json"
    try:
        context["main"](candidate,route_map,continuous,facing,opening,reply,returns,libraries,result)
    finally:
        from math import dist
        for event in events:
            event["distanceMm"]=1000*dist(event["before"],event["after"])
        report=dict(source="Lua 5.1 with the game's authored Lua and a simulated ordinary route provider",
                    gameCapture=False,events=events,driverSha256=hashlib.sha256(driver.read_bytes()).hexdigest())
        (output/"exchange-observation.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(events))


if __name__=="__main__":
    run(*(Path(v).resolve() for v in sys.argv[1:]))
