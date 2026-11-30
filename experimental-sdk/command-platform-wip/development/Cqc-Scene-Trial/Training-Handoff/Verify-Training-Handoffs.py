"""Check independently paced partners and saved schedule handoffs on the staged Lua sources."""
from pathlib import Path
import hashlib
import json
import runpy
import sys


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pack(value):
    if not hasattr(value, "items"):
        return value
    items={k:pack(v) for k,v in value.items()}
    if items and set(items)==set(range(1,len(items)+1)):
        return [items[i] for i in range(1,len(items)+1)]
    return items


def unique(source, before, after):
    if source.count(before)!=1:
        raise ValueError("Staged fixture differs at "+before[:72])
    return source.replace(before,after,1)


def verify(package, controller, facing, libraries, grounded_cases, terminal, output):
    sys.path.insert(0,str(libraries))
    from lupa.lua51 import LuaRuntime
    changes=json.loads((package/"MUSTER-MODULES.PRIVATE.json").read_bytes())
    for name,expected in changes["luaSHA256"].items():
        assert sha(package/"core/GameDir"/name)==expected
    source=facing/"Test-Cqc-Facing.lua"
    assert sha(source)=="744094559e946754288633f3148b3b110d55a00e8a42d8da984a92945f0fcfdd"
    ref=controller/"Test-Counter-Station-r4.py"
    mod=runpy.run_path(str(ref))
    if not grounded_cases.exists():
        def capture(case,packet):
            if case=="animated_endpoint":
                with terminal.open("x",encoding="utf8") as dest:
                    json.dump(packet,dest,separators=(",",":"))
        mod["run"](package,facing,libraries,grounded_cases,capture)
    baseline=json.loads(grounded_cases.read_bytes())
    assert not baseline["failures"] and len(baseline["cases"])==24
    assert baseline["cases"]["independent_pair_delay"]["rounds"]==4
    root=package/"core/GameDir/mod"
    template=(controller/"Test-Counter-Station-r4.lua").read_text(encoding="utf8")
    template=unique(template,"for step=1,4400 do", """local musterOrders={}
local askedAt,musterAt
for step=1,4400 do""")
    template=unique(template," if api.kickHandoffPending then api.AdvanceCompletedKickAction()end", """ local first=prior[1]
 if first and first.round==1 and first.index==2 then askedAt=askedAt or now end
 if askedAt and step%5==0 and api.YieldForMuster(musterOrders) then musterAt=now;break end
 if api.kickHandoffPending then api.AdvanceCompletedKickAction()end""")
    end=template.index("fixture_terminal={")
    template=template[:end]+"""assert(last.state=="INTERRUPTED" and last.reason=="scheduled muster" and last.cleanupComplete)
assert(askedAt and musterAt and musterAt>askedAt)
local bySlot={}
for slot,snap in ipairs(last.pairSessions)do
 local pair=assert(snap.last)
 assert(pair.completedRounds==1 and pair.completedCycles==0 and pair.cleanupComplete)
 local finalAt
 for command,row in pairs(played)do
  if row.slot==slot and not row.hold then
   assert(row.round==1 and ends[command],"A pair started another exchange or abandoned a playing action")
   if row.index==4 then finalAt=math.max(finalAt or 0,ends[command])end
  end
 end
 bySlot[slot]=assert(finalAt)
end
assert(bySlot[2]>bySlot[1]+3 and musterAt>=bySlot[2],"Stations did not independently finish their returns")
local claimed={}
for _,order in ipairs(musterOrders)do assert(not claimed[order.actor]);claimed[order.actor]=true end
for id=1,4 do
 assert(claimed[id] and not info[id].activityOwner and not world.actors[id].activityOwner and not actors[id].unarmed)
end
return {requestedAt=askedAt,musterAt=musterAt,returnEndAt=bySlot,starts=starts,ends=accepted,orders=#musterOrders}
"""
    runtime=LuaRuntime(unpack_returned_tuples=True)
    def read(name):
        if Path(name).name!=name: raise ValueError(name)
        file=controller/"profile"/name if name=="CounterPhaseProfile.lua" else root/"nlab"/name
        return file.read_text(encoding="utf-8-sig")
    runtime.globals().read_module=read
    runtime.globals().read_adapter=lambda:(root/"modules/NpcLife.lua").read_text(encoding="utf-8-sig")
    runtime.globals().scenario="independent_pair_delay"
    start=source.read_text(encoding="utf8").split("api.Start(roster,observations(),4,false,true)")[0]
    test=pack(runtime.execute(start+template))
    assert test["starts"]==test["ends"]==16 and test["orders"]==4
    clock=runtime.execute("""local C=assert(loadfile('NpcLifeCore.lua'))()
local w=C.Create({facilities={},muster={hours={6,18},slots={}},autonomousDuties=false}, {}, 21599)
local b=C.ScheduledMusters(w,21600);assert(#b==1 and b[1]==21600)
C.Step(w,21600,1,{}, {scheduledMusters=b,deferMuster=true})
C.RebaseClock(w,21601)
assert(C.ScheduledMusters(w,21602)[1]==21600)
C.Step(w,21602,2,{}, {deferMuster=false});assert(#C.ScheduledMusters(w,21603)==0)
local eve=C.Create({facilities={},muster={hours={6,18},slots={}}},{},64799)
C.Step(eve,64800,1,{}, {deferMuster=true})
C.Request(eve,{kind='muster'},64801,2);assert(#C.ScheduledMusters(eve,64802)==0)
local night=C.Create({facilities={},muster={hours={6,18},slots={}}},{},86395)
assert(#C.ScheduledMusters(night,5)==0)
C.Step(night,5,1,{})
local morning=C.ScheduledMusters(night,21601);assert(#morning==1 and morning[1]==108000)
return true""")
    assert clock is True
    result=dict(passed=True,luaSHA256=changes["luaSHA256"],groundedCases=len(baseline["cases"]),
                sourceFixture=sha(ref.with_suffix(".lua")),profile=sha(controller/"profile/CounterPhaseProfile.lua"),
                independentPairMuster=test,deferredBellSurvivesClockRebase=True,manualMusterConsumesPendingBell=True,
                midnightRolloverPreserved=True,gameplay=False)
    with output.open("x",encoding="utf8") as dest:json.dump(result,dest,indent=2)
    print("24 grounded scenarios, independently timed muster returns",test,"and three clock cases")


if __name__=="__main__":
    verify(*(Path(v).resolve() for v in sys.argv[1:]))
