"""Private on-mark punch continuation. Other 20 installer payloads stay exact."""
from pathlib import Path
import hashlib,shutil,difflib,json,re
N=Path('C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e')
Q=Path(__file__).resolve().parent
BASE=N/'imb-stage-actor-local-20261120/scene.22/core/GameDir/mod'
OUT=Q/'candidate-r3/core/GameDir/mod'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def patch(s,a,b):
 if s.count(a)==1:return s.replace(a,b)
 # Match the exact logical lines in the pinned source; preserve its indentation.
 lines=a.splitlines()
 pattern=r'(?m)^([ \t]*)'+re.escape(lines[0].lstrip())
 for line in lines[1:]:pattern+=r'\n[ \t]*'+re.escape(line.lstrip())
 matches=list(re.finditer(pattern,s))
 if len(matches)!=1:raise ValueError('Expected unique source anchor: '+a[:100])
 match=matches[0];indent=match.group(1)
 width=len(b.splitlines()[0])-len(b.splitlines()[0].lstrip())
 def reindent(line):
  if not line:return ''
  leading=len(line)-len(line.lstrip());delta=leading-width
  prefix=indent+' '*delta if delta>=0 else indent[:max(0,len(indent)+delta)]
  return prefix+line.lstrip()
 replacement='\n'.join(reindent(line) for line in b.splitlines())
 return s[:match.start()]+replacement+s[match.end():]
def main():
 assert sha(BASE/'nlab/NativeCqcTraining.lua')=='72d29a0c3f3ed88440d8f32227df8b6cbe870b3571bdf0e2dcc5c8a80ea900be'
 assert not OUT.exists()
 before={str(f.relative_to(BASE)).replace('\\','/'):sha(f) for f in BASE.rglob('*.lua')};assert len(before)==21
 shutil.copytree(BASE,OUT)
 f=OUT/'nlab/NativeCqcTraining.lua';original=f.read_text(encoding='utf-8-sig');s=original
 s=patch(s,'  local function rememberFailure(r,a,kind,extra)', '''  -- The opposite local role pose matches the completed world pose.
  -- A direct admission belongs to the real full end, never a synthetic hold ACK.
  local function matchingPunchContinuation(r,a)
   local previous=a.punchContinuation
   local ended=previous and previous.ended
   local motion=a.lastMotion
   return r.scene=="punch_counter" and ended and motion==previous.motion
    and same(a) and world.actors[a.id]==a.logicalActor
    and a.logicalActor.activityOwner==r.epoch and a.info.activityOwner==r.epoch and a.info.lifeControlled==true
    and ended.id==a.id and ended.staff==a.staff and ended.identity==a.identity
    and ended.epoch==r.epoch and ended.round==r.session.roundSerial-1
    and ended.path==scenePaths.punch_counter[ended.role]
    and not motion.disabled and motion.commandId==ended.commandId and motion.path==ended.path
    and ended.motionRequests==a.motionRequests and a.motionOwned==true
  end
  local function rememberFailure(r,a,kind,extra)''')
 s=patch(s,'    local firstAssembly=not r.stations;r.stations=r.stations or{}','    local firstAssembly=not r.stations;r.stations=r.stations or{}\n    local previousPunch = {}')
 s=patch(s,'       a.exchangeOrigin=copyPoint(live)','''       if r.scene=="punch_counter" then previousPunch[a.id]={ended=ended,motion=motion} end
       a.exchangeOrigin=copyPoint(live)''')
 s=patch(s,'      a.alignCommand=InfCore.StrCode32(epoch..":align:"..r.session.roundSerial..":"..a.id)','''      a.punchContinuation=previousPunch[a.id]
      a.punchPriorEnd=previousPunch[a.id] and previousPunch[a.id].ended or nil
      a.punchAdmission=nil
      a.alignCommand=InfCore.StrCode32(epoch..":align:"..r.session.roundSerial..":"..a.id)''')
 s=patch(s,'''    local allowed=status~=TppGameObject.NPC_STATE_DISABLE and life==TppGameObject.NPC_LIFE_STATE_NORMAL
    if entry and not submissionOnly then''','''    local allowed=status~=TppGameObject.NPC_STATE_DISABLE and life==TppGameObject.NPC_LIFE_STATE_NORMAL
    if r.scene=="punch_counter" and phase=="align" and a.punchContinuation then
     -- The session requires fresh ordinary readiness for both current actors.
     local direct=matchingPunchContinuation(r,a) and port.ContextSafe() and allowed and supported
      and actor==a.logicalActor and a.info.activityOwner==r.epoch and actor.activityOwner==r.epoch
      and a.info.lifeControlled==true and target and nearMark(p,target,.005,.01)
      and nearMark(assert(a.previousReturnMark),target,.002,.002)
     aligned=direct==true
     a.punchAdmission=direct and {kind="completed_round_at_own_mark",updateSerial=r.punchUpdateSerial,
      observedAt=raw(),reportedPosition=copyPoint(p),physicalMark=copyPoint(target),
      horizontalError=math.sqrt((p.x-target.x)^2+(p.z-target.z)^2),verticalError=p.y-target.y} or nil
    end
    if entry and not submissionOnly then''')
 s=patch(s,'''     assert(matchingPrepareEnd(r,a) and held and not held.disabled and held.commandId==a.alignCommand
      and held.path==holdPaths[role] and held.startRot==a.pair.heading and command~=held.commandId,
      "continuous rehearsal does not own its matched role hold")''','''     local admission=a.punchAdmission
     local direct=admission and admission.kind=="completed_round_at_own_mark"
     local previous=a.punchContinuation
     if direct then
      assert(matchingPunchContinuation(r,a) and admission.updateSerial==r.punchUpdateSerial
       and nearMark(a.observedPosition,admission.reportedPosition,.002,.002)
       and nearMark(a.observedPosition,a.expectedNeutralAnchor,.005,.01)
       and previous.ended.role~=role and command~=previous.ended.commandId
       and math.abs(math.cos(a.pair.heading-held.startRot)+1)<1e-9,
       "continuous punch lost its observed prior full-end admission")
     else
      assert(matchingPrepareEnd(r,a) and held and not held.disabled and held.commandId==a.alignCommand
       and held.path==holdPaths[role] and held.startRot==a.pair.heading and command~=held.commandId,
       "continuous rehearsal does not own its matched role hold")
     end''')
 s=patch(s,'''      holdCommandId=held.commandId,holdPath=held.path,frames=continuousFrames,phaseDeadline=r.session.phaseDeadline}
     a.continuousStart=continuous;r.continuousStarts[#r.continuousStarts+1]=continuous''','''      frames=continuousFrames,phaseDeadline=r.session.phaseDeadline}
     if direct then
      local ended=previous.ended
      continuous.admissionKind="completed_round_at_own_mark"
      continuous.priorEndCommandId=ended.commandId;continuous.priorEndReceivedAt=ended.receivedAt
      continuous.priorEndPath=ended.path;continuous.priorEndPosition=copyPoint(assert(ended.sourceTerminal))
      continuous.markAdmission=diagnosticCopy(admission,0)
      -- No hold was played or acknowledged on this undisturbed continuation.
      a.sceneReturn={kind="direct_completed_round",id=id,staff=a.staff,identity=identity,epoch=r.epoch,
       round=r.session.roundSerial,slot=a.pair.slot,requested=copyPoint(a.expectedNeutralAnchor),
       reportedStart=copyPoint(a.exchangeOrigin),arrived=copyPoint(a.observedPosition),arrivedAt=raw(),
       previousAnimatedEnd=copyPoint(ended.sourceTerminal),priorEndCommandId=ended.commandId,
       priorEndReceivedAt=ended.receivedAt,markAdmission=diagnosticCopy(admission,0)}
      r.sceneReturns[#r.sceneReturns+1]=a.sceneReturn
     else
      continuous.admissionKind="real_matched_hold_end"
      continuous.holdCommandId=held.commandId;continuous.holdPath=held.path
      continuous.holdEndReceivedAt=a.prepareEndProof.receivedAt
      if a.sceneReturn and a.sceneReturn.walkedReturn then
       continuous.walkedReturn=diagnosticCopy(a.sceneReturn.walkedReturn,0)
      end
     end
     a.punchContinuation=nil;a.punchAdmission=nil
     a.continuousStart=continuous;r.continuousStarts[#r.continuousStarts+1]=continuous''')
 s=patch(s,'continuousRoleRounds=r.scene=="arm_check_cycle",','continuousRoleRounds=r.scene=="arm_check_cycle" or r.scene=="punch_counter",')
 s=patch(s,'    local r=run;local now=raw()','    local r=run;local now=raw()\n    if r.scene=="punch_counter" then r.punchUpdateSerial=(r.punchUpdateSerial or 0)+1 end')
 s=patch(s,'      local function holdNextRole(a,pair,target,entering)\n       local role=', '''      local function holdNextRole(a,pair,target,entering)
       if r.scene=="punch_counter" then
        a.punchContinuation=nil;a.punchAdmission=nil
        if a.sceneReturn then a.sceneReturn.kind=entering and "walked_matched_hold" or "paired_matched_hold" end
       end
       local role=''')
 f.write_bytes(s.replace('\n','\r\n').encode('utf-8'))
 after={str(x.relative_to(OUT)).replace('\\','/'):sha(x) for x in OUT.rglob('*.lua')}
 assert [k for k in before if before[k]!=after[k]]==['nlab/NativeCqcTraining.lua']
 (Q/'NATIVE-PUNCH-ORGANIC-R3.diff').write_text(''.join(difflib.unified_diff(original.splitlines(True),s.splitlines(True),fromfile='scene.22/NativeCqcTraining.lua',tofile='candidate-r3/NativeCqcTraining.lua')),encoding='utf-8')
 receipt={'base':str(BASE),'candidate':str(OUT),'controllerBefore':before['nlab/NativeCqcTraining.lua'],'controllerAfter':after['nlab/NativeCqcTraining.lua'],'unchangedOther20':True,'before21':before,'after21':after,'generatorSHA256':sha(Path(__file__)),'native':False}
 with (Q/'CANDIDATE-SOURCE-R3.PRIVATE.json').open('x',encoding='utf-8') as stream:json.dump(receipt,stream,indent=2)
 print(json.dumps({'candidate':str(OUT),'controllerSHA256':receipt['controllerAfter'],'unchangedOther20':True}))
if __name__=='__main__':main()
