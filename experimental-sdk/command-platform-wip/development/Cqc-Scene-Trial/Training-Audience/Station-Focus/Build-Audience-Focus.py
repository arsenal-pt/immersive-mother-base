"""Build a Command 1 audience that follows the pair still training after a station clears."""
import argparse
import hashlib
from pathlib import Path


FILES = {
    "NativeCqcTraining.lua": "43e50a66034b5646aaa7a2fe2f27d937ca0d5a6af829428e50f572ac8626019e",
    "NpcLifeCore.lua": "29ea1d46794f05742083f98d3c6e96bf703ef2a93654839ee7e37813cdff5c87",
}


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise ValueError("Unexpected parent source at " + old[:75])
    return source.replace(old, new)


def station_cue(source):
    return replace_once(source, '''return {epoch=group.epoch, scene=group.scene or"grounded_counter", fighters=group.logical,
  rounds={group.children[1].CompletedAudienceRounds(), group.children[2].CompletedAudienceRounds()}}''',
'''local first, second = group.children[1], group.children[2]
local firstActive, secondActive = first.StationState(), second.StationState()
if not firstActive and not secondActive then return nil end
local remainingStation
if firstActive ~= secondActive then remainingStation = firstActive and 1 or 2 end
return {epoch=group.epoch, scene=group.scene or"grounded_counter", fighters=group.logical,
  remainingStation=remainingStation, rounds={first.CompletedAudienceRounds(), second.CompletedAudienceRounds()}}''')


def spectators(source):
    source = replace_once(source, "   local mark = place.directions[place.home]",
                          "   local focus = cue.remainingStation or place.home\n   local mark = place.directions[focus]")
    source = replace_once(source, "staff=nearest.nativeStaffId, focus=place.home,",
                          "staff=nearest.nativeStaffId, focus=focus,")
    source = replace_once(source,
'''    elseif not w.pendingMuster then
     -- A matched round at the other station prompts a native standing turn at this same XYZ.
     local other = 3 - member.focus
     if cue.rounds[other] > member.rounds[other] then''',
'''     -- Ignore exchanges that happened while this soldier was walking to the viewing mark.
     member.rounds[1], member.rounds[2] = cue.rounds[1], cue.rounds[2]
    end
    if not w.pendingMuster then
     local other = 3 - member.focus
     local followExchange = not cue.remainingStation and cue.rounds[other] > member.rounds[other]
     if cue.remainingStation == other or followExchange then''')
    return replace_once(source,
'''      log(w, actor.id, "CQC_SPECTATOR_TURN", "station " .. other .. " completed round " .. cue.rounds[other])''',
'''      local reason = cue.remainingStation and " is still training" or " completed round " .. cue.rounds[other]
      log(w, actor.id, "CQC_SPECTATOR_TURN", "station " .. other .. reason)''')


def build(parent, output):
    sources = parent / "core/GameDir/mod/nlab"
    changes = {}
    for name, edit in [("NativeCqcTraining.lua", station_cue), ("NpcLifeCore.lua", spectators)]:
        raw = (sources / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != FILES[name]:
            raise ValueError("Unexpected scene.20 source for " + name)
        newline = "\r\n" if b"\r\n" in raw else "\n"
        text = raw.decode("utf-8").replace("\r\n", "\n")
        if text.replace("\n", newline).encode("utf-8") != raw:
            raise ValueError("Mixed line endings in " + name)
        changes[name] = edit(text).replace("\n", newline).encode("utf-8")
    output.mkdir(parents=True, exist_ok=False)
    for name, data in changes.items():
        (output / name).write_bytes(data)
        print(name, hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parent", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    build(args.parent, args.output)
