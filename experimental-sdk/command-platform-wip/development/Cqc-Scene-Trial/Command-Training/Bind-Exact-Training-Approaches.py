"""Bind the actual route names and preserve each participant's walked horizontal position."""
import hashlib
import json
import math
from pathlib import Path
import re
import sys

BASE = {"NpcLife.lua":"536eacb30ccc95a94811b555e739efe0edf6491c69d30a1e6f86c86171a2a1c5",
        "NativeCqcTraining.lua":"3051e4a91ba3e5b4cd2fd54237abec57e4c43e7daceacd98a5058e3e3e5c9106",
        "CqcDrillSession.lua":"ba1e077ea0958035c78d3c08e109c39eca5932f43323ddf6bd532a66b77bc96c"}


def sha(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()


def replace_once(s, old, new):
    if s.count(old)!=1:raise ValueError("Expected one exact source passage: "+old[:110])
    return s.replace(old,new,1)


def routes_lua(routes):
    names=set();parts=[" local trainingApproaches={"]
    for drill in ("punch_counter","kick_cycle"):
        slots=routes["drills"][drill]
        assert len(slots)==2
        # Verify against the actual two source vectors instead of rounded labels.
        width=math.hypot(.4806535840034485,.8024905920028687) if drill=="punch_counter" else math.hypot(-1.1150248461840442,2.057938873268837)
        rows=[]
        for station in slots:
            pair=[]
            for role in ("initiator","receiver"):
                mark=station[role];name=mark["name"]
                assert re.fullmatch(r"[a-z][a-z0-9_]+",name) and name not in names
                assert mark["point"]==0 and len(mark["nodes"])>=2
                assert all(math.dist(mark["nodes"][0],n)<.00001 for n in mark["nodes"][1:])
                names.add(name);pair.append('"'+name+'"')
            assert abs(math.dist(station["initiator"]["nodes"][0],station["receiver"]["nodes"][0])-width)<.00002
            rows.append("{"+",".join(pair)+"}")
        parts.append("  "+drill+"={"+",".join(rows)+"},")
    parts.append(" }")
    assert len(names)==8
    return "\n".join(parts)+"\n"


def runtime(src, routes):
    src=replace_once(src," local function nearMark(",routes_lua(routes)+" local function nearMark(")
    src=replace_once(src,"if scene==\"kick_cycle\" then\n     local wide=formation.SceneMarks(planned.common,planned.neutral,kickReadyDelta)",
                     "if usesMatchedHold(scene) then\n     local wide=formation.SceneMarks(planned.common,planned.neutral,sceneOffset(scene))")
    src=replace_once(src,"      or formation.ArmCheckMarks(firstMark,secondMark)\n",
                      """      or formation.ArmCheckMarks(firstMark,secondMark)
     if usesMatchedHold(r.scene) and station.walkedMarks then
      planned.common,planned.neutral=copyPoint(firstMark),copyPoint(secondMark)
     end
""")
    src=replace_once(src,"target.x,target.y,target.z=point.x,point.y,point.z;a.target=target",
                       """target.x,target.y,target.z=point.x,point.y,point.z
      if usesMatchedHold(r.scene) then
       target.route=trainingApproaches[r.scene][slot][index]
       target.routePoint=0
      end
      a.target=target""")
    src=replace_once(src,"if not nearMark(firstPos,measured.common,.02,.025) or not nearMark(secondPos,measured.neutral,.02,.025)",
                     "if not nearMark(firstPos,measured.common,.005,.01) or not nearMark(secondPos,measured.neutral,.005,.01)")
    src=replace_once(src,"nearMark(firstPos,last[1],.01,.01) or not nearMark(secondPos,last[2],.01,.01)",
                     "nearMark(firstPos,last[1],.002,.002) or not nearMark(secondPos,last[2],.002,.002)")
    src=replace_once(src,"local deck=measured.common.y\n      r.stations[pair.slot].walkedMarks={copyPoint(measured.common),{x=measured.neutral.x,y=deck,z=measured.neutral.z}}\n      pair.anchor,pair.heading=measured.common,measured.heading",
                      """-- Keep each observed X/Z exactly. The fit checks spacing and supplies only the common heading.
      local walked={copyPoint(firstPos),copyPoint(secondPos)}
      r.stations[pair.slot].walkedMarks=walked
      pair.anchor,pair.heading=copyPoint(firstPos),measured.heading""")
    src=replace_once(src,"local mark=i==1 and measured.common or measured.neutral", "local mark=walked[i]")
    src=replace_once(src,"local startPoint=actionStart and a.expectedNeutralAnchor or a.pair.anchor",
                     """local startPoint=actionStart and a.expectedNeutralAnchor or a.pair.anchor
    if r.scene=="punch_counter" then
     startPoint=copyPoint(a.expectedNeutralAnchor)
     if role=="receiver" then
      -- The receiver's punch clip already carries this horizontal opening offset.
      local offset=formation.ScenePoint({x=0,y=0,z=0},a.pair.heading,punchStart)
      startPoint.x=startPoint.x-offset.x;startPoint.z=startPoint.z-offset.z
     end
     a.roundPlaybackAnchor=copyPoint(startPoint)
    end""")
    src=replace_once(src,"or formation.ScenePoint(a.pair.anchor,a.pair.heading,(r.scene==\"punch_counter\" and returnEnd or punchEnd)[ended.role])",
                  "or formation.ScenePoint(a.roundPlaybackAnchor or a.pair.anchor,a.pair.heading,(r.scene==\"punch_counter\" and returnEnd or punchEnd)[ended.role])")
    src=replace_once(src,'else compare("common_origin",a.pair.anchor) end','else compare("common_origin",a.roundPlaybackAnchor or a.pair.anchor) end')
    src=replace_once(src,"a.sceneReturn=nil;a.sceneExit=nil;a.continuousStart=nil;a.actionStart=nil",
                        "a.sceneReturn=nil;a.sceneExit=nil;a.continuousStart=nil;a.actionStart=nil;a.roundPlaybackAnchor=nil")
    src=replace_once(src,"startPos=Vector3(target.x,pair.anchor.y,target.z)","startPos=Vector3(target.x,target.y,target.z)")
    src=replace_once(src,"a.sceneReturn.holdAnchor={x=target.x,y=pair.anchor.y,z=target.z}","a.sceneReturn.holdAnchor=copyPoint(target)")
    src=replace_once(src,"r.sceneEnds[#r.sceneEnds+1]=ended","r.sceneEnds[#r.sceneEnds+1]=ended\n       if r.actionStarts and r.session.pendingActionHandoff then api.kickHandoffPending=true end")
    src=replace_once(src," function api.Update(roster,observations)", """ -- A completed coordinated action may hand off on the next engine update between 4 Hz simulation steps.
 function api.AdvanceCompletedKickAction()
  api.kickHandoffPending=false
  if run and run.actionStarts and run.session.state=="PLAYING" and run.session.pendingActionHandoff then
   run.session.pendingActionHandoff=false
   api.Update()
  end
 end
 function api.Update(roster,observations)
  api.kickHandoffPending=false""")
    return src


def main(base, route_map, dest):
    config=json.loads(route_map.read_bytes())
    assert sha(Path(config["decodedRouteFile"]))==config["decodedRouteSha256"]
    assert len(config["drills"])==2
    dest.mkdir()
    for path in sorted((base/"core").rglob("*.lua")):
        target=dest/path.relative_to(base);target.parent.mkdir(parents=True,exist_ok=True)
        raw=path.read_bytes()
        if path.name in BASE:
            assert sha(path)==BASE[path.name]
            crlf=raw.count(b"\r\n")>raw.count(b"\n")//2
            source=raw.decode("utf8").replace("\r\n","\n")
            if path.name=="NativeCqcTraining.lua":
                source=runtime(source,config)
            elif path.name=="CqcDrillSession.lua":
                source=replace_once(source,"   session.nextPoll=0\n  end\n  return true","   session.nextPoll=0;session.pendingActionHandoff=true\n  end\n  return true")
                source=replace_once(source," local function play(now)\n", " local function play(now)\n  session.pendingActionHandoff=false\n")
            else:
                source=replace_once(source," if now<nextUpdate then return end;nextUpdate=now+.25", """ if now<nextUpdate then
  if cqcTraining and cqcTraining.kickHandoffPending then
   local ok,e=pcall(cqcTraining.AdvanceCompletedKickAction)
   if not ok then cqcTraining.Stop("kick handoff error");if #errors<32 then errors[#errors+1]=tostring(e)end end
  end
  return
 end
 nextUpdate=now+.25""")
            raw=(source.replace("\n","\r\n") if crlf else source).encode("utf8")
        target.write_bytes(raw)
    assert len(list((dest/"core").rglob("*.lua")))==21
    print("Eight named approach routes, literal walked X/Z and next-update action handoff")


if __name__=="__main__":
    main(*(Path(x).resolve() for x in sys.argv[1:]))
