"""Build the ordinary Soldier2 role-exchange controller from the verified scene.15 Lua payload."""
from pathlib import Path
import hashlib
import json
import sys
import uuid

PARENT = "8070a50aca7a8123ededa408674d7306d595436d88c9ec2c799bb3e7d31f9200"
TARGET = "mod/nlab/NativeCqcTraining.lua"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def revised(data):
    source = data.decode("utf-8")
    newline = "\r\n" if "\r\n" in source else "\n"
    lines = source.splitlines()

    def index(marker):
        hits = [i for i, line in enumerate(lines) if line.strip() == marker]
        if len(hits) != 1:
            raise ValueError(f"Expected one {marker!r}, found {len(hits)}")
        return hits[0]

    def block(marker, body, after=False, replace=False):
        i = index(marker)
        prefix = lines[i][:len(lines[i])-len(lines[i].lstrip())]
        pos = i + int(after)
        lines[pos:pos + int(replace)] = [prefix + line if line else "" for line in body.splitlines()]

    block("local function compare(label,point)", """local returnReferences = usesMatchedHold(r.scene) and (not action or ended.actionIndex == 4) and {} or nil""")
    block("local function compare(label,point)", """ if returnReferences then returnReferences[#returnReferences + 1] = copyPoint(point) end""", after=True)
    block("a.sceneExit=copyPoint(p)", """if returnReferences then a.returnReferences = returnReferences end""", after=True)
    block("local function rememberFailure(r,a,kind,extra)", """-- Fox can report the held action's common origin, role entry, section entry or animated endpoint.
-- Only release the held action when the object is away from every registered position.
local function readyAtNextRole(a, live)
 local walk = a.exchangeWalk
 if not walk then
  for _, point in ipairs(assert(a.returnReferences, "missing completed role positions")) do
   if nearMark(live, point, .005, .01) then return true end
  end
  walk = {from=copyPoint(live), route=a.target.route, issued=raw()}
  a.exchangeWalk = walk
  request(a, {id="SpecialAction", action="PlayMotion", isDisable=true})
  a.motionOwned = false
  a.motionStage = "return_walk"
  local result = soldiers.ApplyLifeAction({actor=a.id, kind="move", target=a.target}, world.realNow)
  assert(result ~= false, "station return route refused")
  return false
 end
 if not nearMark(live, a.target, .005, .01) then
  walk.arrival = nil
  return false
 end
 local previous = walk.arrival
 walk.arrival = copyPoint(live)
 return previous ~= nil and nearMark(live, previous, .002, .002)
end
""")
    block("a.previousReturnMark=copyPoint(assert(ended.sourceTerminal))", """a.exchangeWalk = nil""", after=True)
    block("-- Keep the previous neutral action owned through the exchange. Disabling",
          """-- Validate both partners before issuing a walking or held-pose command.
local reported = {}""", replace=True)
    del lines[index("-- it here hands the soldier back to route AI between two drill actions.")]
    block('assert(a.motionOwned and arrived(a,origin),"role exchange lost the previous station mark")',
          """assert(same(a), "role exchange staff changed")
local live = position(a.id)
reported[a.id] = live
if a.exchangeWalk then
 assert(a.motionStage == "return_walk" and nearMark(live, target, 1.25, .25), "return walk left the station")
else
 assert(a.motionOwned and nearMark(live, origin, .5, .25), "role exchange lost the previous station mark")
end""", replace=True)
    first = index('assert((origin.x-target.x)^2+(origin.z-target.z)^2<1.5625 and math.abs(origin.y-target.y)<.25,"role exchange outside calibrated station")') + 2
    last = index("r.roleExchangePreparations=(r.roleExchangePreparations or 0)+1") + 2
    if lines[first].strip() != "for _,a in ipairs({first,second})do" or lines[last].strip() != "pair.preparing=true":
        raise ValueError("Missing owned pair handoff")
    prefix = lines[first][:len(lines[first])-len(lines[first].lstrip())]
    pre = """local ready = true
if usesMatchedHold(r.scene) then
 for _, a in ipairs({first, second}) do
  if not readyAtNextRole(a, reported[a.id]) then ready = false end
 end
end
if ready then"""
    lines[first:last+1] = [prefix + line for line in pre.splitlines()] + [" " + line for line in lines[first:last+1]] + [prefix + "end"]
    block('a.motionStage="prepare";a.info.target=nil', """a.motionOwned = true""")
    block('r.sceneReturns[#r.sceneReturns+1]=a.sceneReturn', """if a.exchangeWalk then
 a.sceneReturn.walkedReturn = {route=a.exchangeWalk.route, from=a.exchangeWalk.from,
  arrived=copyPoint(a.exchangeWalk.arrival), issued=a.exchangeWalk.issued, held=raw()}
end""")
    block("if usesMatchedHold(r.scene) then holdNextRole(a,pair,target,false)",
          """if usesMatchedHold(r.scene) then holdNextRole(a,pair,target,a.exchangeWalk ~= nil)""", replace=True)
    return (newline.join(lines) + (newline if source.endswith("\n") else "")).encode("utf-8")


def build(previous, output):
    if output.exists():
        raise FileExistsError(output)
    manifest_data = (previous / "installer/package-manifest.json").read_bytes()
    if sha(manifest_data) != PARENT:
        raise ValueError("Expected the accepted scene.15 manifest")
    manifest = json.loads(manifest_data)
    if manifest["version"] != "1.0.0-scene.15" or len(manifest["files"]) != 21:
        raise ValueError("Incomplete parent Lua inventory")
    temporary = output.with_name("controller-work-" + uuid.uuid4().hex)
    changed = []
    for row in manifest["files"]:
        source = previous / row["source"]
        data = source.read_bytes()
        if len(data) != row["size"] or sha(data) != row["sha256"]:
            raise ValueError(row["source"])
        if row["target"] == TARGET:
            data = revised(data)
            changed.append(row["target"])
        dest = temporary / row["source"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    if changed != [TARGET]:
        raise ValueError("Expected one revised Lua module")
    temporary.rename(output)
    print(TARGET, sha((output/"core/GameDir"/TARGET).read_bytes()))


if __name__ == "__main__":
    build(*(Path(p).resolve() for p in sys.argv[1:]))
