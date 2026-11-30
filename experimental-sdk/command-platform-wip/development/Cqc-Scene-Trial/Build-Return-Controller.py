"""Apply a pinned opt-in Command 1 controller extension in a separate private runtime copy."""
from pathlib import Path
import argparse
import difflib
import hashlib
import json
import shutil

PARENT_MANIFEST="792332412ee283e2fe72d817ed3fb91dc38c792cbf7659e25a095f9f4b9f5ec3"
PARENT_CONTROLLER="bffb2bcd515d6c04b206a9c03bb2ecd6679580d33e90344194a08b826be6eef6"
SOURCE=Path("core/GameDir/mod/nlab/NativeCqcTraining.lua")
def replace(s,old,new):
    if s.count(old)!=1:raise ValueError("Unexpected source at "+old[:90])
    return s.replace(old,new)
def modify(s,ending):
    s=replace(s,'version="0.3.0-scene-counter"','version="0.3.0-scene-return"')
    root="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_"
    marker=" local function punchScene(scene)"
    def vector(v):return "{"+",".join(k+"="+format(f,".15g") for k,f in zip("xyz",v))+"}"
    paths=' local returnPaths={initiator="'+root+'return_stagger.gani",\n  receiver="'+root+'return_counter.gani"}\n'
    endpoints=" local returnEnd={initiator="+vector(ending["return_stagger"])+",\n  receiver="+vector(ending["return_counter"])+"}\n"
    s=replace(s,marker,paths+endpoints+marker)
    s=replace(s,'return scene=="punch_counter" and replyPaths or scenePaths[scene]','return scene=="punch_counter" and returnPaths or scenePaths[scene]')
    s=replace(s,'(r.scene=="punch_counter" and replyEnd or punchEnd)[ended.role]','(r.scene=="punch_counter" and returnEnd or punchEnd)[ended.role]')
    s=replace(s,'openEnds=scene=="punch_counter" and {} or nil}', 'openEnds=scene=="punch_counter" and {} or nil,replyEnds=scene=="punch_counter" and {} or nil}')
    s=s.replace('openingEnds=r.openEnds,','openingEnds=r.openEnds,replyEnds=r.replyEnds,')
    s=replace(s,'a.openCommand=nil;a.openEnd=nil','a.openCommand=nil;a.openEnd=nil;a.replyCommand=nil;a.replyEnd=nil')
    i=s.index('  r.playStationReplies=function(now)')
    j=s.index('  port.CommandId=function',i)
    s=s[:i]+"""  -- Each station advances when both of its own actors finish the preceding beat.
  local function advanceStation(pair, now, event, stage, priorEnd, paths, nextStage, command, timestamp, label)
   local first,second=r.byId[pair.initiator],r.byId[pair.receiver]
   if not first[event] or not second[event] or first[event][timestamp] then return end
   for _,a in ipairs({first,second})do
    local actor=world.actors[a.id];local ended=a[event];local motion=a.lastMotion
    assert(actor==a.logicalActor and same(a) and actor.activityOwner==r.epoch and a.info.activityOwner==r.epoch
     and a.info.lifeControlled and not policy.UrgentNeed(actor,world.config.deferUnboundNeeds),label.." participant changed")
    assert(a.motionStage==stage and ended.id==a.id and ended.staff==a.staff and ended.identity==a.identity
     and ended.epoch==r.epoch and ended.round==r.session.roundSerial and ended.slot==pair.slot
     and motion and not motion.disabled and motion.commandId==ended.commandId and motion.path==ended.path
     and ended.receivedAt<=now and not ended[timestamp],"prior scene motion changed")
    local allowed=r.observe(a.id,a.identity,"play")
    assert(allowed and allowed.available and allowed.supported,"participant unavailable before "..label)
    local live=position(a.id)
    local terminal=formation.ScenePoint(pair.anchor,pair.heading,priorEnd[ended.role])
    local found=false
    for _,point in ipairs({terminal,a.expectedNeutralAnchor,pair.anchor})do
     if math.abs(live.y-point.y)<.2 and (live.x-point.x)^2+(live.z-point.z)^2<=.04 then found=true;break end
    end
    assert(found,"participant left the station before "..label)
    ended.reportedPosition=copyPoint(live)
   end
   for _,a in ipairs({first,second})do
    local ended=a[event];ended[timestamp]=now;a.motionStage=nextStage
    request(a,{id="SpecialAction",action="PlayMotion",path=paths[ended.role],commandId=a[command],
     startPos=Vector3(pair.anchor.x,pair.anchor.y,pair.anchor.z),startRot=pair.heading,startFrame=0,interpFrame=0,
     autoFinish=false,override=true,enableMessage=true,enableFinishInterrupted=false,enableGravity=false,enableCollision=false})
   end
  end
  r.playStationReplies=function(now)
   if r.scene~="punch_counter" or r.session.state~="PLAYING" or now>=r.session.phaseDeadline then return end
   for _,pair in ipairs(r.pairs)do
    advanceStation(pair,now,"openEnd","punch_open",punchEnd,replyPaths,"punch_reply","replyCommand","replySentAt","counter")
    advanceStation(pair,now,"replyEnd","punch_reply",replyEnd,returnPaths,"punch_return","command","returnSentAt","return")
   end
  end
"""+s[j:]
    s=replace(s,'assert(not r.session.usedCommands[firstCommand] and firstCommand~=a.alignCommand,"opening command collision")',
"""assert(not r.session.usedCommands[firstCommand] and firstCommand~=command and firstCommand~=a.alignCommand,"opening command collision")
     local answer=InfCore.StrCode32(epoch..":punch_reply:"..r.session.roundSerial..":"..id)
     assert(not r.session.usedCommands[answer] and answer~=command and answer~=firstCommand and answer~=a.alignCommand,"reply command collision")
     r.session.usedCommands[answer]=true;a.replyCommand=answer""")
    i=s.index('     elseif r.scene=="punch_counter" and a.openCommand and command==a.openCommand then')
    j=s.index('     elseif r.scene and a.played and command==a.command then',i)
    s=s[:i]+"""     elseif r.scene=="punch_counter" and ((a.openCommand and command==a.openCommand) or (a.replyCommand and command==a.replyCommand)) then
      local opening=command==a.openCommand
      local key=opening and "openEnd" or "replyEnd"
      local stage=opening and "punch_open" or "punch_reply"
      local path=opening and scenePaths.punch or replyPaths
      local motion=a.lastMotion
      local role=a.pair.initiator==id and "initiator" or "receiver"
      if not a[key] and a.motionStage==stage and r.session.state=="PLAYING"
       and same(a) and world.actors[id]==a.logicalActor and a.logicalActor.activityOwner==r.epoch
       and a.info.activityOwner==r.epoch and a.info.lifeControlled and motion and not motion.disabled
       and motion.commandId==command and motion.path==path[role]
       and a.lastEnd.receivedAt>=motion.sentAt and a.lastEnd.receivedAt<r.session.phaseDeadline then
       local ended={id=id,staff=a.staff,identity=a.identity,epoch=r.epoch,round=r.session.roundSerial,
        slot=a.pair.slot,role=role,path=motion.path,commandId=command,sentAt=motion.sentAt,receivedAt=a.lastEnd.receivedAt}
       a[key]=ended
       local bucket=opening and r.openEnds or r.replyEnds
       bucket[#bucket+1]=ended
      end
"""+s[j:]
    s=replace(s,'if not a.ended and same(a) and world.actors[id]==a.logicalActor',
              'if not a.ended and (r.scene~="punch_counter" or a.motionStage=="punch_return") and same(a) and world.actors[id]==a.logicalActor')
    s=replace(s,'     if command==a.command or (a.openCommand and command==a.openCommand) or command==a.alignCommand or command==a.recoveryCommand or command==a.settleCommand or command==a.neutralCommand then a.lastEnd={commandId=command,receivedAt=raw(),stage=a.motionStage}end','     if command==a.command or (a.openCommand and command==a.openCommand or command==a.replyCommand) or command==a.alignCommand or command==a.recoveryCommand or command==a.settleCommand or command==a.neutralCommand then a.lastEnd={commandId=command,receivedAt=raw(),stage=a.motionStage}end')
    return s
def build(parent,controls,output):
    assert hashlib.sha256((parent/"installer/package-manifest.json").read_bytes()).hexdigest()==PARENT_MANIFEST
    old=(parent/SOURCE).read_bytes()
    assert hashlib.sha256(old).hexdigest()==PARENT_CONTROLLER
    assert old.count(b"\r\n")==old.count(b"\n")
    cfg=json.loads(controls.read_bytes())
    ends={k:v["frames"][-1]["controls"][1] for k,v in cfg["actors"].items()}
    assert set(ends)=={"return_stagger","return_counter"} and abs(ends["return_stagger"][0])<.00001 and abs(ends["return_stagger"][2])<.00001
    assert max(abs(x-y) for x,y in zip(ends["return_counter"][::2],cfg["nextAnchorOffset"][::2]))<.00001
    before=old.decode().replace("\r\n","\n")
    after=modify(before,ends)
    output.mkdir(); runtime=output/"runtime"
    shutil.copytree(parent/"core",runtime/"core")
    (runtime/SOURCE).write_bytes(after.replace("\n","\r\n").encode())
    patch="".join(difflib.unified_diff(before.splitlines(True),after.splitlines(True),"a/"+SOURCE.as_posix(),"b/"+SOURCE.as_posix()))
    (output/"Cqc-Standing-Return.patch").write_bytes(patch.encode())
    print(runtime,hashlib.sha256((runtime/SOURCE).read_bytes()).hexdigest())
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("parent","controls","output"):p.add_argument(key,type=Path)
    build(**vars(p.parse_args()))
