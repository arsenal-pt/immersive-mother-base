"""Add independently scheduled training spectators to a copy of the verified scene.13 Lua payload."""
from pathlib import Path
import hashlib
import json
import math
import re
import sys
import uuid

PARENT = "197b482379dec0b4934a2733d28f387e6398ecf8d796b81d49463e2c47050fcf"
SEATS = (("rear-left", 1), ("rear-right", 2), ("left-flank", 1), ("right-flank", 2))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def replace_once(source, before, after):
    if source.count(before) != 1:
        raise ValueError(f"Expected one match, found {source.count(before)} for {before[:95]!r}")
    return source.replace(before, after)


def compile_places(seats):
    if [seat["id"] for seat in seats] != [name for name, _ in SEATS]:
        raise ValueError("Expected the four physical viewing marks")
    result = ["layout.trainingAudience = {"]
    used_names = set()
    for seat, (name, home) in zip(seats, SEATS):
        if len(seat["routes"]) != 2:
            raise ValueError("Missing one station direction at " + name)
        xyz = [seat[axis] for axis in "xyz"]
        if not all(math.isfinite(value) for value in xyz):
            raise ValueError("Invalid deck mark")
        result.append(' {id="%s", home=%d, directions={' % (name, home))
        for direction in seat["routes"]:
            route = direction["name"]
            degrees = direction["yawDegrees"]
            if not re.fullmatch(r"nlab_[a-z0-9_]+", route) or route in used_names or not math.isfinite(degrees):
                raise ValueError("Invalid spectator route or bearing")
            used_names.add(route)
            result.append('  {route="%s", routePoint=0, x=%.9f, y=%.9f, z=%.9f, yaw=%.9f},'
                          % (route, *xyz, degrees % 360))
        result.append(" }},")
    result.append("}")
    return "\n".join(result)


def build(parent, seats_file, destination):
    manifest = (parent / "installer/package-manifest.json").read_bytes()
    if digest(manifest) != PARENT:
        raise ValueError("Expected the original scene.13 release")
    rows = json.loads(manifest)["files"]
    if len(rows) != 21 or destination.exists():
        raise ValueError("Incomplete source or output already exists")
    native = "core/GameDir/mod/nlab/"
    facade = "core/GameDir/mod/modules/NpcLife.lua"
    extension = Path(__file__).with_name("Audience-Routines.lua").read_text("utf-8")
    places = compile_places(json.loads(seats_file.read_bytes())["seats"])
    destination.parent.mkdir(exist_ok=True, parents=True)
    changed = {}
    scratch = destination.with_name(destination.name + ".building-" + uuid.uuid4().hex[:8])
    scratch.mkdir()
    for row in rows:
        name = row["source"]
        original = (parent / name).read_bytes()
        if digest(original) != row["sha256"]:
            raise ValueError("Staged parent differs: " + name)
        output = original
        if name == native + "LifeLayout.lua":
            text = original.decode("utf-8").replace("\r\n", "\n")
            text = replace_once(text, "return layout", places + "\nreturn layout")
        elif name == native + "NpcLifeCore.lua":
            text = original.decode("utf-8").replace("\r\n", "\n")
            text = replace_once(text, '"FACILITY_USE","DUTY"}', '"FACILITY_USE","DUTY","WATCHING"}')
            text = replace_once(text, " a.activityOwner=nil;a.activityPhase=nil;", " a.watchEpoch=nil\n a.activityOwner=nil;a.activityPhase=nil;")
            text = replace_once(text, "function Life.Step(w,clock,now,observations,availability)", extension + "function Life.Step(w,clock,now,observations,availability)")
            text = replace_once(text, ' for _,id in ipairs(w.order)do\n  local a=w.actors[id];local o=observations[id]\n  if a.facility then',
                                ' updateAudience(w, availability and availability.trainingCue, availability and availability.audienceStaff)\n for _,id in ipairs(w.order)do\n  local a=w.actors[id];local o=observations[id]\n  if a.facility then')
            text = replace_once(text, 'elseif a.state=="GATHERING"then a.phase="gathered"', 'elseif a.state=="WATCHING"then a.phase="watching"\n   elseif a.state=="GATHERING"then a.phase="gathered"')
            text = replace_once(text, "states=Life.states,roles=Life.roles,", "trainingAudience=audienceSummary(w.trainingAudience,w.config.trainingAudience),lastTrainingAudience=w.lastTrainingAudience,\n  states=Life.states,roles=Life.roles,")
        elif name == native + "NativeCqcTraining.lua":
            text = original.decode("utf-8").replace("\r\n", "\n")
            anchor = " function api.Snapshot()\n"
            signal = ''' -- A crowd follows completed rounds; a missing spectator never enters either fighter lease.
 function api.CompletedAudienceRounds()
  return run and run.session.completedRounds or last and last.completedRounds or 0
 end
 function api.AudienceCue()
  if not run or run.validation or not paired or #run.actors ~= 4 or not safe() then return nil end
  local rounds = run.session.completedRounds
  return {epoch=run.epoch, scene=run.scene or "paired_training", fighters=run.byId, rounds={rounds, rounds}}
 end
'''
            text = replace_once(text, anchor, signal + anchor)
            anchor = "   local function combine(g,terminal)"
            signal = '''   local normalAudienceCue = api.AudienceCue
   api.AudienceCue = function()
if not group then return normalAudienceCue() end
if not safe() or #group.children ~= 2 then return nil end
return {epoch=group.epoch, scene="grounded_counter", fighters=group.logical,
  rounds={group.children[1].CompletedAudienceRounds(), group.children[2].CompletedAudienceRounds()}}
   end
'''
            text = replace_once(text, anchor, signal + anchor)
        elif name == facade:
            text = original.decode("utf-8").replace("\r\n", "\n")
            change = ''' local cue = cqcTraining and cqcTraining.AudienceCue()
 local audienceStaff
 if cue or world.trainingAudience then
  audienceStaff = {}
  local native = NpcSoldiers and NpcSoldiers.GetNativeInfo() or {}
  for _, entry in ipairs(roster) do
   local actor = native[entry.id]
   if entry.provider == "soldiers" and entry.native and actor and not actor.activityOwner then
audienceStaff[entry.id] = entry.name
   end
  end
 end
 local scheduledActions=core.Step(world,clock,now,observations,{shower=available,scheduledMusters=bells,deferMuster=deferMuster,
   trainingCue=cue,audienceStaff=audienceStaff})'''
            text = replace_once(text, " local scheduledActions=core.Step(world,clock,now,observations,{shower=available,scheduledMusters=bells,deferMuster=deferMuster})", change)
        else:
            text = None
        if text is not None:
            if original.count(b"\r\n") > original.count(b"\n") // 2:
                text = text.replace("\n", "\r\n")
            output = text.encode("utf-8")
            changed[name] = {"before": digest(original), "after": digest(output)}
        target = scratch / name
        target.parent.mkdir(exist_ok=True, parents=True)
        target.write_bytes(output)
    if len(changed) != 4:
        raise ValueError("Missing audience module in selected release")
    proof = {"parentManifest": PARENT, "seatsSha256": digest(seats_file.read_bytes()), "modules": changed}
    (scratch / "AUDIENCE-MODULES.PRIVATE.json").write_text(json.dumps(proof, indent=2), "utf-8")
    scratch.rename(destination)
    print("Built four crowd-related modules and preserved the other seventeen")


if __name__ == "__main__":
    build(*(Path(arg).resolve() for arg in sys.argv[1:]))
