"""Build the continuous paired rehearsal from the frozen scene.5 controller."""
import difflib
import hashlib
from pathlib import Path
import shutil
import sys


PARENT_SHA = "5e774187b1cb2187cc70d7edf31a7b3815b1e39c004198e2f92232b272004802"
CONTROLLER = "core/GameDir/mod/nlab/NativeCqcTraining.lua"


def change(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Expected a unique scene.5 anchor: {old[:100]}")
    return text.replace(old, new)


def omit(text, first, last, replacement=""):
    start = text.index(first)
    end = text.index(last, start)
    if text.count(first) != 1 or text.count(last) != 1:
        raise ValueError(f"Ambiguous scene.5 range: {first}")
    return text[:start] + replacement + text[end:]


def main(parent, output):
    raw = (parent / CONTROLLER).read_bytes()
    if hashlib.sha256(raw).hexdigest() != PARENT_SHA:
        raise ValueError("Scene.5 controller differs from the pinned input.")
    old = raw.decode().replace("\r\n", "\n")
    text = change(old, "0.3.0-scene-hold", "0.3.0-scene-continuous")
    text = omit(text, " -- The opening and reply share", " local returnEnd=", """ -- The two body-only aliases contain 304 forward frame intervals at the authored 30 fps.
 local continuousFrames=304
 scenePaths.punch_counter={
  initiator="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_drill_lead.gani",
  receiver="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_drill_partner.gani"}
""")
    text = change(text, ' local function finalScenePaths(scene)return scene=="punch_counter" and returnPaths or scenePaths[scene] end\n', "")
    text = change(text, "finalScenePaths(r.scene)[ended.role]", "scenePaths[r.scene][ended.role]")
    text = change(text, "finalScenePaths(r.scene)[role]", "scenePaths[r.scene][role]")

    text = change(text, " local function request(a,command)", " local function request(a,command,continuous)")
    before = "\n  end\n  local tr=run and run.movementTrace"
    text = change(text, before, """
   if continuous then
    continuous.sentAt=a.lastMotion.sentAt;continuous.motionRequests=a.motionRequests
    continuous.anchor=copyPoint(a.lastMotion.startPos);continuous.heading=a.lastMotion.startRot
    continuous.startFrame=a.lastMotion.startFrame;continuous.interpFrame=a.lastMotion.interpFrame
   end
  end
  local tr=run and run.movementTrace""")
    text = change(text, "ends=r.sceneEnds,openingEnds=r.openEnds,replyEnds=r.replyEnds,returns=r.sceneReturns,",
                  "ends=r.sceneEnds,continuousStarts=r.continuousStarts,returns=r.sceneReturns,")
    text = change(text, 'openEnds=scene=="punch_counter" and {} or nil,replyEnds=scene=="punch_counter" and {} or nil',
                  'continuousStarts=scene=="punch_counter" and {} or nil')
    text = change(text, "a.sceneReturn=nil;a.sceneExit=nil;a.openCommand=nil;a.openEnd=nil;a.replyCommand=nil;a.replyEnd=nil",
                  "a.sceneReturn=nil;a.sceneExit=nil;a.continuousStart=nil")
    text = omit(text, "  -- Each station advances when both of its own actors finish the preceding beat.", "  port.CommandId=")
    text = omit(text, "   local firstCommand=command\n", '   setPhase(r,"practising")', """   local continuous
   if r.continuousStarts then
    local held=a.lastMotion
    assert(matchingPrepareEnd(r,a) and held and not held.disabled and held.commandId==a.alignCommand
     and held.path==holdPaths[role] and held.startRot==a.pair.heading and command~=held.commandId,
     "continuous rehearsal does not own its matched role hold")
    a.motionStage="punch_continuous"
    continuous={id=id,staff=a.staff,identity=identity,epoch=r.epoch,round=r.session.roundSerial,
     slot=a.pair.slot,role=role,path=scenePaths[r.scene][role],commandId=command,
     holdCommandId=held.commandId,holdPath=held.path,frames=continuousFrames,phaseDeadline=r.session.phaseDeadline}
    a.continuousStart=continuous;r.continuousStarts[#r.continuousStarts+1]=continuous
   end
""")
    text = change(text, "interpFrame=0,startFrame=0,commandId=firstCommand})",
                  "interpFrame=0,startFrame=0,commandId=command},continuous)")
    text = change(text, " or (a.openCommand and command==a.openCommand or command==a.replyCommand)", "")
    text = omit(text, '     elseif r.scene=="punch_counter" and ((a.openCommand',
                       '     elseif r.scene and a.played and command==a.command then')
    text = change(text, '      if not a.ended and (r.scene~="punch_counter" or a.motionStage=="punch_return") and same(a)',
"""      local continuous=a.continuousStart
      local current=not r.continuousStarts or a.motionStage=="punch_continuous" and continuous
       and continuous.commandId==command and continuous.motionRequests==a.motionRequests
      if not a.ended and current and same(a)""")
    text = change(text, "       a.roleEndProof=ended\n       r.sceneEnds[#r.sceneEnds+1]=ended",
"""       if continuous then ended.motionRequests=a.motionRequests end
       a.roleEndProof=ended
       r.sceneEnds[#r.sceneEnds+1]=ended""")
    text = change(text, "     r.playStationReplies(now)\n", "")
    text = change(text, "      if a.roleExchangeRound==r.session.roundSerial then\n",
                  '      if a.roleExchangeRound==r.session.roundSerial or r.continuousStarts and r.session.state=="PLAYING" then\n')
    text = change(text, "sceneEnds=r.sceneEnds,openingEnds=r.openEnds,replyEnds=r.replyEnds,sceneReturns=r.sceneReturns",
                  "sceneEnds=r.sceneEnds,continuousStarts=r.continuousStarts,sceneReturns=r.sceneReturns")

    output.mkdir()
    shutil.copytree(parent / "core", output / "core")
    result = text.replace("\n", "\r\n").encode()
    (output / CONTROLLER).write_bytes(result)
    patch = "".join(difflib.unified_diff(old.splitlines(True), text.splitlines(True), "a/" + CONTROLLER, "b/" + CONTROLLER))
    (output / "Cqc-Continuous-Rehearsal.patch").write_bytes(patch.encode())
    print(hashlib.sha256(result).hexdigest())


if __name__ == "__main__":
    main(*(Path(value).resolve() for value in sys.argv[1:]))