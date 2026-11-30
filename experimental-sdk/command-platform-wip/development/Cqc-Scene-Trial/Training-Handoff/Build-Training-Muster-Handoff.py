"""Stage the daily-life handoff against the exact existing Command training release."""
import argparse
import hashlib
import json
from pathlib import Path

PARENT = "19919d60e0322666ff4df421ae93387707e2b01cd4a5a8960d5b55108140f0eb"


def change(text, previous, revised):
    if text.count(previous) != 1:
        raise ValueError("Unexpected Lua source at " + previous[:75])
    return text.replace(previous, revised, 1)


def core(text):
    text = change(text, "function Life.Step(w,clock,now,observations,availability)", '''-- Identify the scheduled bells before native training releases its own participants.
function Life.ScheduledMusters(w,clock)
 local day=w.day
 if clock-w.clock < -43200 then day=day+1 end
 local current=day*86400+clock
 local bells={}
 if w.pendingMuster then bells[1]=w.pendingMuster end
 for d=math.floor(w.absolute/86400),day do
  for _,hour in ipairs(w.config.muster.hours)do
   local bell=d*86400+hour*3600
   if w.absolute<bell and current>=bell and w.lastBell~=bell then bells[#bells+1]=bell end
  end
 end
 return bells
end
function Life.Step(w,clock,now,observations,availability)
 local bells=availability and availability.scheduledMusters or Life.ScheduledMusters(w,clock)''')
    text=change(text, " local previous=w.absolute\n w.clock=clock;", " w.clock=clock;")
    opening = ' for day=math.floor(previous/86400),math.floor(w.absolute/86400)do'
    lo=text.index(opening)
    hi=text.index(' for _,id in ipairs(w.order)do', lo)
    text=text[:lo]+''' for _,bell in ipairs(bells)do
  w.lastBell=bell
  if availability and availability.deferMuster then w.pendingMuster=bell
  else
   w.pendingMuster=nil
   group(w,"MUSTER",bell%86400==21600 and "06:00 morning muster"or "18:00 evening muster")
  end
 end
'''+text[hi:]
    return change(text, 'if kind=="muster"then group(w,"MUSTER",',
                  'if kind=="muster"then w.pendingMuster=nil;group(w,"MUSTER",')


def session(text):
    text=change(text,"if now>=session.restUntil then arrange(now)end",
                "if now>=session.restUntil and not session.yieldToMuster then arrange(now)end")
    return change(text,'if session.state=="ALIGNING"then play(now)', '''if session.state=="ALIGNING"then
    if not session.yieldToMuster then play(now)
    elseif now>=session.phaseDeadline then session.Stop("phase deadline")end''')


def coordinator(text):
    text=change(text, 'function api.Stop(reason)\n  if not run or ending then return false end;ending=true;local r=run', 'function api.Stop(reason,returnOrders)\n  if not run or ending then return false end;ending=true;local r=run\n  r.musterReturnOrders=returnOrders')
    text=change(text, 'for _,order in ipairs(orders)do attempt(function()soldiers.ApplyLifeAction(order,world.realNow)end)end', '''for _,order in ipairs(orders)do
     if r.musterReturnOrders then r.musterReturnOrders[#r.musterReturnOrders+1]=order
     else attempt(function()soldiers.ApplyLifeAction(order,world.realNow)end)end
    end''')
    marker=' function api.CancelForAction(action)'
    text=change(text,marker,''' -- A pending muster lets the current contact and return play forward.
 -- A pair already between rounds waits at its own marks for the other pair.
 function api.HoldForMuster()
  if not run then return true end
  run.session.yieldToMuster=true
  return run.session.state~="PLAYING"
 end
 function api.YieldForMuster(returnOrders)
  if not run then return true end
  return api.HoldForMuster() and api.Stop("scheduled muster",returnOrders)
 end
'''+marker)
    marker='   api.Stop=function(reason)\n    if not group then return normalStop(reason)end'
    text=change(text,'local ok,e=pcall(child.Stop,reason)','local ok,e=pcall(child.Stop,reason,returnOrders)')
    return change(text,marker,'''   local normalYieldForMuster=api.YieldForMuster
   api.YieldForMuster=function(returnOrders)
    if not group then return normalYieldForMuster(returnOrders)end
    local ready=true
    for _,child in ipairs(group.children)do
     if not child.HoldForMuster()then ready=false end
    end
    return ready and api.Stop("scheduled muster",returnOrders)
   end
'''+marker.replace('api.Stop=function(reason)','api.Stop=function(reason,returnOrders)').replace('normalStop(reason)','normalStop(reason,returnOrders)'))


def adapter(text):
    marker=' apply(core.Step(world,TppClock.GetTime("number"),now,observations,{shower=available}),now)'
    return change(text,marker,''' local clock=TppClock.GetTime("number")
 local bells=core.ScheduledMusters(world,clock)
 local deferMuster=false
 local returnOrders
 if #bells>0 and cqcTraining then
  returnOrders={}
  deferMuster=not cqcTraining.YieldForMuster(returnOrders)
  if not deferMuster and NpcSoldiers then
   -- Never send a muster route to a trainee whose provider still owns the actor.
   local staff=NpcSoldiers.GetNativeInfo()
   for _,s in ipairs(roster)do
    if s.pilotEligible and staff[s.id] and staff[s.id].activityOwner then deferMuster=true;break end
   end
  end
 end
 local scheduledActions=core.Step(world,clock,now,observations,{shower=available,scheduledMusters=bells,deferMuster=deferMuster})
 if returnOrders and #returnOrders>0 then
  -- A pending normal-duty restoration is useful only for staff without a newer order.
  local assigned={}
  for _,action in ipairs(scheduledActions)do assigned[action.actor]=true end
  local remaining={}
  for _,order in ipairs(returnOrders)do
   if not assigned[order.actor]then remaining[#remaining+1]=order end
  end
  apply(remaining,now)
 end
 apply(scheduledActions,now)''')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def stage(parent, dest):
    if dest.exists() or digest((parent/"installer/package-manifest.json").read_bytes()) != PARENT:
        raise ValueError("Expected a new folder and the reviewed scene.12 parent")
    previous = json.loads((parent/"SCENE-REGRESSION.json").read_bytes())["luaSHA256"]
    ops = {"NpcLifeCore.lua":core,"NpcLife.lua":adapter,"NativeCqcTraining.lua":coordinator,"CqcDrillSession.lua":session}
    raw = {}
    changes = {}
    for name, pin in previous.items():
        file = parent / "core/GameDir" / name
        data = file.read_bytes()
        if digest(data) != pin:
            raise ValueError("Lua identity differs at " + name)
        if file.name in ops:
            bom = data.startswith(b"\xef\xbb\xbf")
            src = data.decode("utf-8-sig")
            crlf = "\r\n" in src
            modified = ops[file.name](src.replace("\r\n","\n"))
            if crlf: modified = modified.replace("\n","\r\n")
            data = modified.encode("utf-8-sig" if bom else "utf-8")
            changes[name] = {"previous":pin, "revised":digest(data)}
        raw[name]=data
    if len(changes)!=4 or len(raw)!=21:
        raise ValueError("Expected four changed modules among 21")
    for name, data in raw.items():
        target=dest/"core/GameDir"/name
        target.parent.mkdir(parents=True,exist_ok=True)
        with target.open("xb") as f: f.write(data)
    packet=dict(parentManifest=PARENT, changed=changes, unchangedLua=17,
                luaSHA256={name:digest(data) for name,data in raw.items()},nativeGameplay=False)
    (dest/"MUSTER-MODULES.PRIVATE.json").write_text(json.dumps(packet,indent=2),encoding="utf8")
    print("Four handoff modules staged; 17 Lua modules unchanged")


if __name__=="__main__":
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument("parent",type=Path)
    args.add_argument("dest",type=Path)
    stage(**vars(args.parse_args()))
