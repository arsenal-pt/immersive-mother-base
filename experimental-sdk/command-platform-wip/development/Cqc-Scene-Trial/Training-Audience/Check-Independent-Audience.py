"""Verify the audience reads each grounded pair’s own completed round during the normal four-person command."""
from pathlib import Path
import hashlib
import json
import sys


FACING = "744094559e946754288633f3148b3b110d55a00e8a42d8da984a92945f0fcfdd"
COUNTER = "d8d5b01f23325cac86fe18d4e5e441e5647a904438c2772ff601ba695cd571e4"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def insert(text, marker, before):
    if text.count(marker) != 1:
        raise ValueError("Unexpected fixture at " + marker)
    return text.replace(marker, before + "\n" + marker)


def test(package, fixtures, facing, libraries, output):
    src, base = fixtures/"Test-Counter-Station-r4.lua", facing/"Test-Cqc-Facing.lua"
    if sha(src) != COUNTER or sha(base) != FACING:
        raise ValueError("Counter or game-provider fixture changed")
    sys.path.insert(0,str(libraries))
    from lupa.lua51 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    root = package/"core/GameDir/mod"
    def read(name):
        if Path(name).name != name:
            raise ValueError(name)
        file = fixtures/"profile"/name if name == "CounterPhaseProfile.lua" else root/"nlab"/name
        return file.read_text(encoding="utf-8-sig")
    lua.globals().read_module = read
    lua.globals().read_adapter = lambda: (root/"modules/NpcLife.lua").read_text(encoding="utf-8-sig")
    lua.globals().scenario = "independent_pair_delay"
    changes = []
    def observe(first, second, t):
        changes.append({"rounds": [int(first),int(second)], "seconds": round(t,3)})
    lua.globals().record_rounds = observe
    prefix = base.read_text("utf-8").split("api.Start(roster,observations(),4,false,true)")[0]
    source = insert(src.read_text("utf-8"),"for step=1,4400 do","local previousOne, previousTwo, seenEpoch = -1, -1, nil")
    source = insert(source," if api.kickHandoffPending then api.AdvanceCompletedKickAction()end", """
 local cue = api.AudienceCue()
 if cue then
  assert(cue.scene=="grounded_counter" and #cue.rounds==2 and (not seenEpoch or seenEpoch==cue.epoch))
  seenEpoch=cue.epoch
  for id=1,4 do assert(cue.fighters[id] and cue.fighters[id].id==id) end
  for id in pairs(cue.fighters)do assert(id>=1 and id<=4) end
  assert(cue.rounds[1]>=previousOne and cue.rounds[2]>=previousTwo)
  if previousOne~=cue.rounds[1] or previousTwo~=cue.rounds[2] then record_rounds(cue.rounds[1],cue.rounds[2],now) end
  previousOne,previousTwo=cue.rounds[1],cue.rounds[2]
 end""")
    source = insert(source,"fixture_terminal={","assert(seenEpoch==last.epoch and api.AudienceCue()==nil and last.cleanupComplete)")
    result = dict(lua.execute(prefix + source).items())
    def saved_counts(seq):
        return any(row["rounds"]==seq for row in changes)
    assert changes and changes[0]["rounds"]==[0,0] and saved_counts([1,0]) and saved_counts([1,1]), changes
    assert result["rounds"] == 4 and result["cycles"] == 2 and result["starts"] == result["ends"] == 64 and result["cleanup"], result
    report = dict(passed=True, independentStationRounds=True, releasedCue=True, sourceFixture=COUNTER,
                  controllerSha256=sha(root/"nlab/NativeCqcTraining.lua"), roundChanges=changes,
                  roundsPerPair=4, roleCyclesPerPair=2, totalRoleStarts=64, totalRoleEnds=64, nativeGameplay=False)
    with output.open("x",encoding="utf-8") as dest:
        json.dump(report,dest,indent=2)
    print("Grounded counter cue changes", changes, "and both stations closed")


if __name__=="__main__":
    test(*(Path(arg).resolve() for arg in sys.argv[1:]))
