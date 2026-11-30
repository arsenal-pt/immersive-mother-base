"""Build the opt-in four-part Command 1 drill from the verified punch release and decoded kick score."""
import hashlib
import json
from pathlib import Path
import sys

PHASES_SHA = "21c0afee8f774e4530dde061c7fb259358cdeabcb81cef7b5e902dd1571cdd49"
PARENT_MANIFEST = "a5064470679cb1677c73c740a3f162fc2c9d7907e578e0eba02ca7c48fd5b984"
LABELS = ("strike", "watch", "rise", "return")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError("Expected one match for " + old[:110])
    return s.replace(old, new, 1)


def vector(v):
    return "{x=%.17g,y=%.17g,z=%.17g}" % tuple(v)


def kick_score(proof):
    roots = proof["sectionRootVectors"]
    ready = [b-a for a,b in zip(roots["kick"]["horizontalOffset"], roots["fall"]["horizontalOffset"])]
    lines = [" -- Soldier2 roots are relative to that participant's own walked mark for every action.",
             " local kickReadyDelta="+vector(ready),
             ' local kickPrefix="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_"',
             ' local kickHolds={initiator=kickPrefix.."kick_hold.gani",receiver=kickPrefix.."fall_hold.gani"}',
             " local kickActions={"]
    for idx, label in enumerate(LABELS):
        fields = ['name="'+label+'"', 'frames='+str(proof['phases'][idx]['frames'])]
        for role, actor in (("initiator","kick"),("receiver","fall")):
            span = roots[actor]["sections"][idx]
            fields.append(role+'={path=kickPrefix.."'+actor+'_'+label+'.gani",entry='+vector(span["localizedStartRoot"])+
                          ',finish='+vector(span["localizedEndRoot"])+'}')
        lines.append("  {"+",".join(fields)+"},")
    lines.extend([" }", " scenePaths.kick_cycle=kickActions[1]",
        ' local function usesMatchedHold(scene)return scene=="punch_counter" or scene=="kick_cycle" end',
        ' local function sceneOffset(scene)return scene=="kick_cycle" and kickReadyDelta or punchStart end',
        ' local function heldPath(scene,role)return (scene=="kick_cycle" and kickHolds or holdPaths)[role] end',
        ' local function actionPath(scene,role,index)',
        '  if scene=="kick_cycle" then return kickActions[index][role].path end',
        '  return scenePaths[scene][role]',
        ' end', ''])
    return "\n".join(lines)


def change_session(source):
    source = once(source," local technique=config.motionMode", """ local kickScore=config.actionScore=="kick_cycle"
 assert(config.actionScore==nil or kickScore and config.rehearsalRounds==4,"unknown action score")
 local technique=config.motionMode""")
    source = once(source, "  session.commands={};session.ends={}", "  session.actionIndex=kickScore and 1 or nil\n  session.commands={};session.ends={}")
    source = once(source,"  session.ends[id]=true;return true", """  session.ends[id]=true
  if kickScore then
   -- Continue on the first normal update after every current actor's own completion.
   for actor in pairs(session.commands)do if not session.ends[actor]then return true end end
   session.nextPoll=0
  end
  return true""")
    source = once(source,'invoke(port,"CommandId",config.drillId,session.roundSerial,id)',
                         'invoke(port,"CommandId",config.drillId,session.roundSerial,id,session.actionIndex)')
    source = once(source,'session.commands[id],session.leases[id].saved)','session.commands[id],session.leases[id].saved,session.actionIndex)')
    source = once(source,'  if ready then\n   if session.state=="ALIGNING"then play(now)\n   else',"""  if kickScore and session.state=="PLAYING" and now>=session.phaseDeadline then
   session.Stop("phase deadline");return
  end
  if ready then
   if session.state=="ALIGNING"then play(now)
   elseif kickScore and session.actionIndex<4 then
    session.actionIndex=session.actionIndex+1
    session.commands={};session.ends={}
    play(now)
   else""")
    source = once(source,'else session.state="RESTING";session.restUntil=now+restSeconds end',
                         'else session.state="RESTING";session.restUntil=now+restSeconds;if kickScore then session.nextPoll=0 end end')
    return source


def change_native(src, proof):
    src = once(src,'local M={version="0.3.0-scene-continuous"}','local M={version="0.3.0-kick-cycle"}')
    src = once(src,' local function nearMark(',kick_score(proof)+' local function nearMark(')
    src = src.replace("punchScene(", "usesSceneMarks(")
    src = once(src,'return scene=="punch" or scene=="punch_counter" end','return scene=="punch" or usesMatchedHold(scene) end')
    src = once(src,"    assert(supportedPoint(planned.common)", """    if scene=="kick_cycle" then
     local wide=formation.SceneMarks(planned.common,planned.neutral,kickReadyDelta)
     planned.common,planned.neutral=wide.common,wide.neutral
    end
    assert(supportedPoint(planned.common)""")
    for old,new in [
            ('continuousStarts=scene=="punch_counter" and {} or nil}', 'continuousStarts=scene=="punch_counter" and {} or nil,actionStarts=scene=="kick_cycle" and {} or nil}'),
            ('ends=r.sceneEnds,continuousStarts=r.continuousStarts,returns=', 'ends=r.sceneEnds,continuousStarts=r.continuousStarts,actionStarts=r.actionStarts,returns='),
            ('sceneEnds=r.sceneEnds,continuousStarts=r.continuousStarts,sceneReturns=', 'sceneEnds=r.sceneEnds,continuousStarts=r.continuousStarts,actionStarts=r.actionStarts,actionIndex=d.actionIndex,sceneReturns='),
            ('formation.SceneMarks(firstMark,secondMark,punchStart)', 'formation.SceneMarks(firstMark,secondMark,sceneOffset(r.scene))'),
            ('formation.SceneMarks(firstPos,secondPos,punchStart)', 'formation.SceneMarks(firstPos,secondPos,sceneOffset(r.scene))'),
            ('if r.scene~="punch_counter" then return true end', 'if not usesMatchedHold(r.scene) then return true end'),
            ('and ended.path==scenePaths[r.scene][ended.role] and a.sceneExit', 'and ended.path==actionPath(r.scene,ended.role,ended.actionIndex) and a.sceneExit'),
            ('and phase=="align" and aligned then aligned=nearMark', 'and phase=="align" and aligned then aligned=nearMark'),
            ('if r.scene=="punch_counter" and phase=="align"', 'if usesMatchedHold(r.scene) and phase=="align"'),
            ('a.sceneReturn=nil;a.sceneExit=nil;a.continuousStart=nil','a.sceneReturn=nil;a.sceneExit=nil;a.continuousStart=nil;a.actionStart=nil'),
            ('if r.scene=="punch_counter" then\n       a.previousReturnMark', 'if usesMatchedHold(r.scene) then\n       assert(not r.actionStarts or ended.actionIndex==4,"incomplete kick cycle at role exchange")\n       a.previousReturnMark'),
            ('if r.scene=="punch_counter" then\n           assert(nearMark','if usesMatchedHold(r.scene) then\n           assert(nearMark'),
            ('if r.scene=="punch_counter" then holdNextRole(a,pair,target,false)', 'if usesMatchedHold(r.scene) then holdNextRole(a,pair,target,false)'),
            ('if r.scene=="punch_counter" then holdNextRole(a,pair,prepareAnchor,true)', 'if usesMatchedHold(r.scene) then holdNextRole(a,pair,prepareAnchor,true)'),
            ('path=holdPaths[role],autoFinish=false', 'path=heldPath(r.scene,role),autoFinish=false'),
            ('or r.continuousStarts and r.session.state=="PLAYING"', 'or (r.continuousStarts or r.actionStarts) and r.session.state=="PLAYING"'),
            ('singleRehearsal=r.scene=="arm_check",rehearsalRounds=', 'actionScore=r.actionStarts and "kick_cycle" or nil,singleRehearsal=r.scene=="arm_check",rehearsalRounds=')]:
        src = once(src,old,new)
    src = once(src,'if usesSceneMarks(r.scene) and phase=="recover" and a.ended and not a.sceneExit then',
              'if usesSceneMarks(r.scene) and phase=="recover" and a.ended and (not a.sceneExit or r.actionStarts) then')
    src = once(src,'local terminal=formation.ScenePoint(a.pair.anchor,a.pair.heading,(r.scene=="punch_counter" and returnEnd or punchEnd)[ended.role])\n    local entry=assert(a.expectedNeutralAnchor)',
               """local entry=assert(a.expectedNeutralAnchor)
    local action=r.actionStarts and kickActions[ended.actionIndex][ended.role]
    local terminal=action and formation.ScenePoint(entry,a.pair.heading,action.finish)
     or formation.ScenePoint(a.pair.anchor,a.pair.heading,(r.scene=="punch_counter" and returnEnd or punchEnd)[ended.role])""")
    src = once(src,'if math.abs(p.y-point.y)<.2 and (not best or d<best)', 'if math.abs(p.y-point.y)<(action and .025 or .2) and (not best or d<best)')
    src = once(src,'compare("source_terminal",terminal);compare("role_entry",entry);compare("common_origin",a.pair.anchor)',
               """compare("source_terminal",terminal);compare("role_entry",entry)
    if action then compare("section_entry",formation.ScenePoint(entry,a.pair.heading,action.entry))
    else compare("common_origin",a.pair.anchor) end""")
    src = once(src,'best<=.04,"punch ended outside its registered station positions"',
               'best<=(action and .02^2 or .04),"action ended outside its registered station positions"')
    src = once(src,'port.CommandId=function(epoch,round,id)return InfCore.StrCode32(epoch..":"..round..":"..id)end',
                      """port.CommandId=function(epoch,round,id,actionIndex)
    local key=epoch..":"..round..":"..id
    if actionIndex then key=key..":kick:"..actionIndex end
    return InfCore.StrCode32(key)
   end""")
    src = once(src,'port.Play=function(id,identity,role,partner,command)\n   local a=r.byId[id];a.command=command;',"""port.Play=function(id,identity,role,partner,command,saved,actionIndex)
    local a=r.byId[id]
    local actionStart
    if r.actionStarts then
     local action=assert(kickActions[actionIndex])
     local prev=assert(a.lastMotion)
     assert(a.identity==identity and same(a) and a.logicalActor==world.actors[id] and a.logicalActor.activityOwner==r.epoch
      and a.info.activityOwner==r.epoch and a.info.lifeControlled and a.motionOwned and not prev.disabled
      and prev.startRot==a.pair.heading and command~=prev.commandId,"kick action lost participant, heading or motion")
     if actionIndex==1 then
      assert(matchingPrepareEnd(r,a) and prev.commandId==a.alignCommand and prev.path==heldPath(r.scene,role),
       "kick entry does not own the ready pose")
     else
      local ended=assert(a.roleEndProof)
      assert(a.ended and a.sceneExit and ended.epoch==r.epoch and ended.round==r.session.roundSerial
       and ended.id==id and ended.role==role and ended.actionIndex==actionIndex-1 and ended.slot==a.pair.slot
       and prev.commandId==ended.commandId and prev.path==kickActions[actionIndex-1][role].path
       and a.motionRequests==ended.motionRequests and ended.positionBasis,"kick handoff lost previous action")
     end
     actionStart={id=id,identity=identity,staff=a.staff,slot=a.pair.slot,role=role,round=r.session.roundSerial,
      epoch=r.epoch,actionIndex=actionIndex,action=action.name,path=action[role].path,frames=action.frames,
      fromCommand=prev.commandId,commandId=command,phaseDeadline=r.session.phaseDeadline}
     r.actionStarts[#r.actionStarts+1]=actionStart
     a.sceneExit=nil;a.roleEndProof=nil;a.actionStart=actionStart
    end
    a.command=command;""")
    src = once(src,'   setPhase(r,"practising")\n   -- Paired',"""    if actionStart then a.motionStage="kick_action" end
    local startPoint=actionStart and a.expectedNeutralAnchor or a.pair.anchor
    setPhase(r,"practising")
    -- Paired""")
    src = once(src,'path=r.scene and scenePaths[r.scene][role] or paired','path=r.scene and actionPath(r.scene,role,actionIndex) or paired')
    src = once(src,'startPos=paired and Vector3(a.pair.anchor.x,a.pair.anchor.y,a.pair.anchor.z)or nil',
                       'startPos=paired and Vector3(startPoint.x,startPoint.y,startPoint.z)or nil')
    src = once(src,'startFrame=0,commandId=command},continuous)', 'startFrame=0,commandId=command},continuous or actionStart)')
    src = once(src,'if not a.ended and current and same(a)',"""local actionStart=a.actionStart
      if r.actionStarts then
       current=r.session.state=="PLAYING" and a.motionStage=="kick_action" and actionStart
        and actionStart.actionIndex==r.session.actionIndex and actionStart.commandId==command
        and actionStart.motionRequests==a.motionRequests
      end
      if not a.ended and current and same(a)""")
    src = once(src,'and motion.path==scenePaths[r.scene][role] and a.lastEnd.receivedAt', 'and motion.path==actionPath(r.scene,role,r.session.actionIndex) and a.lastEnd.receivedAt')
    src = once(src,'if continuous then ended.motionRequests=a.motionRequests end',"""if continuous or actionStart then ended.motionRequests=a.motionRequests end
       if actionStart then ended.actionIndex=actionStart.actionIndex;ended.action=actionStart.action end""")
    return src


def main(parent, packet, clips, trial):
    manifest = json.loads((parent/"installer/package-manifest.json").read_bytes())
    assert sha((parent/"installer/package-manifest.json").read_bytes()) == PARENT_MANIFEST
    assert sha(packet.read_bytes()) == PHASES_SHA
    proof = json.loads(packet.read_bytes())
    measured = json.loads((clips/"LOCAL-PHASE-CLIPS.PRIVATE.json").read_bytes())
    assert len(measured["actions"])==10 and measured["maximumJoinMm"]<.003
    for key,row in measured["actions"].items():
        assert sha((clips/("010040-"+key+".gani.body")).read_bytes())==row["sha256"]
    trial.mkdir()
    for row in manifest["files"]:
        raw = (parent/row["source"]).read_bytes()
        assert sha(raw) == row["sha256"]
        out = trial/row["source"]
        out.parent.mkdir(parents=True,exist_ok=True)
        changed = None
        if out.name in ("NativeCqcTraining.lua", "CqcDrillSession.lua", "NpcLife.lua"):
            line_end = "\r\n" if raw.count(b"\r\n")>raw.count(b"\n")//2 else "\n"
            data = raw.decode("utf8").replace("\r\n","\n")
            if out.name=="NativeCqcTraining.lua":
                changed=change_native(data,proof)
            elif out.name=="CqcDrillSession.lua":
                changed=change_session(data)
            else:
                changed=once(data,'or command=="cqc_punch_counter"then','or command=="cqc_punch_counter"or command=="cqc_kick_cycle"then')
                changed=once(changed,'and "punch_counter" or nil','and "punch_counter" or command=="cqc_kick_cycle" and "kick_cycle" or nil')
            raw=changed.replace("\n",line_end).encode("utf8")
        out.write_bytes(raw)
    print("Prepared opt-in cqc_kick_cycle against",manifest["version"])


if __name__=="__main__":
    main(*(Path(v).resolve() for v in sys.argv[1:]))
