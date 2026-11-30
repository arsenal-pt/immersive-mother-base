"""Build an isolated21-target source candidate; never install or change source assets."""
from pathlib import Path
import json,hashlib,shutil,difflib,math,re
import argparse
cli=argparse.ArgumentParser(description="Inline the checked arm adapter/profile into the existing21 Lua targets; private source build only.")
cli.add_argument("--baseline",type=Path,required=True);cli.add_argument("--session",type=Path,required=True);cli.add_argument("--out",type=Path,required=True)
args=cli.parse_args()
H=Path(__file__).resolve().parent;B=args.baseline.resolve();OUT=args.out.resolve();MOD=OUT/'core/GameDir/mod';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()

def one(s,a,b):
 if s.count(a)==1:return s.replace(a,b)
 stripped=a.lstrip(' ')
 if s.count(stripped)==1:return s.replace(stripped,b.lstrip(' '))
 if '\n' in a:
  pattern='\n[ \t]*'.join(re.escape(x.lstrip())for x in a.split('\n'))
  hits=list(re.finditer(pattern,s))
  if len(hits)==1:
   m=hits[0];return s[:m.start()]+b.lstrip(' ')+s[m.end():]
 raise ValueError(('unique source anchor',a[:100],s.count(a)))
def lua(x,indent=0):
 if x is None:return 'nil'
 if isinstance(x,bool):return str(x).lower()
 if isinstance(x,(float,int)):
  assert math.isfinite(x);return repr(x)
 if isinstance(x,str):return json.dumps(x,ensure_ascii=True)
 items=list(enumerate(x,1))if isinstance(x,list)else list(x.items())
 return '{\n'+''.join(' '*(indent+1)+'['+lua(k)+']='+lua(v,indent+1)+',\n'for k,v in items)+' '*indent+'}'
assert not OUT.exists()
assert sha(B/'nlab/NativeCqcTraining.lua')=='ba81f309e86a8b83c12ded39a63ca70ca6825f391b4df091bc26c93f9ecc4714'
assert sha(B/'modules/NpcLife.lua')=='c4f5d64601c4b9fe070e1e531e2e69078b4d0f84fee97fc8b660b692fefd4bb9'
S=args.session.resolve();assert sha(S)=='0668b8991e4ea4b75579d9b8b38329f78c4e7adf7f5e71e5e9eb02b99538e232'
profilePath=H/'ARM-CYCLE-PROFILE.PRIVATE.json';assert sha(profilePath)=='cb0da1453de3f34d643c300401535838f557eaa52a8263edd91ad7f6a2427ef7'
profile=json.loads(profilePath.read_bytes())
assert (H/'ArmCycleProfile.lua').read_text(encoding='utf-8')=='return '+lua(profile)+'\n'
expected=json.loads((H/'BASELINE-SOURCE-PINS.PRIVATE.json').read_bytes())
actual={str(p.relative_to(B)).replace('\\','/'):sha(p)for p in B.rglob('*.lua')}
assert actual==expected and len(actual)==21,'baseline sources changed'
shutil.copytree(B,MOD);shutil.copyfile(S,MOD/'nlab/CqcDrillSession.lua')
p=B/'nlab/NativeCqcTraining.lua';data=p.read_bytes();crlf=b'\r\n'in data;s=data.decode('utf-8-sig').replace('\r\n','\n')
s=one(s,'  local counterChild=counterOptions and counterOptions.key==counterChildKey','  local armProfile='+lua(profile)+'\n  local counterChild=counterOptions and counterOptions.key==counterChildKey\n  local armChild=counterChild and counterOptions.scene=="arm_check_cycle"')
s=one(s,'  local scenePaths={arm_check=armPaths,punch={','  local scenePaths={arm_check_cycle={initiator=armProfile.rounds[1].a.path,receiver=armProfile.rounds[1].b.path},arm_check=armPaths,punch={')
s=one(s,'return scene=="punch_counter" or scene=="kick_cycle" or scene=="grounded_counter" end','return scene=="punch_counter" or scene=="kick_cycle" or scene=="grounded_counter" or scene=="arm_check_cycle" end')
s=one(s,'local function sceneOffset(scene)return scene=="grounded_counter"','local function sceneOffset(scene)return scene=="arm_check_cycle" and armProfile.sourceDelta or scene=="grounded_counter"')
s=s.replace('local marks=counterProfile.stations[counterOptions.station].marks','local marks=(armChild and armProfile or counterProfile).stations[counterOptions.station].marks')
s=one(s,'trainingApproaches.grounded_counter={{marks[1].name,marks[2].name}}','trainingApproaches[armChild and "arm_check_cycle"or"grounded_counter"]={{marks[1].name,marks[2].name}}')
s=one(s,'if counterChild and command.id=="SpecialAction" and not command.isDisable then','if counterChild and not armChild and command.id=="SpecialAction" and not command.isDisable then')
s=one(s,'   if command.id=="SpecialAction"then','   if armChild and command.id=="SpecialAction"and not command.isDisable then assert(armProfile.allowedPaths[command.path],"unregistered arm resource")end\n   if command.id=="SpecialAction"then')
s=one(s,'if counterChild then continuous.transformOverridesOmitted=true;continuous.actualYaw="UNKNOWN_NOT_QUERIED" end','if counterChild and not armChild then continuous.transformOverridesOmitted=true;continuous.actualYaw="UNKNOWN_NOT_QUERIED" end')
s=one(s,'actionStarts=(scene=="kick_cycle" or counterChild) and {} or nil','actionStarts=(scene=="kick_cycle" or(counterChild and not armChild)) and {} or nil')
s=one(s,'   local port={}','   local port={}\n'+(H/'ArmCyclePort.inc.lua').read_text())
s=one(s,"    -- Read Fox's reported object position independently of the animated root.","    if arm then return arm.Observe(a,actor,p,phase,life,status,supported)end\n    -- Read Fox's reported object position independently of the animated root.")
s=one(s,'   port.Arrange=function(round,leases,places,mode)','   port.Arrange=function(round,leases,places,mode)\n    if arm then return arm.Arrange(round,leases,places,mode)end')
s=one(s,'   port.Play=function(id,identity,role,partner,command,saved,actionIndex)','   port.Play=function(id,identity,role,partner,command,saved,actionIndex)\n    if arm then return arm.Play(id,identity,role,partner,command)end')
s=one(s,'   local planner={Build=function(actors,mode)return formation.Build(pairs,actors,mode)end}', '''   if arm then
    local release=port.Release
    port.Release=function(id,identity,saved,reason)
     local a=r.byId[id];local actor=world.actors[id]
     local record={id=id,staff=a.staff,identity=identity,side=a.armSide,epoch=r.epoch,reason=reason,
      startedAt=raw(),beforeNativeOwner=a.info.activityOwner or "NONE",beforeLogicalOwner=actor and actor.activityOwner or "NONE"}
     r.armCycle.cleanup[#r.armCycle.cleanup+1]=record
     record.lifeControlledAtRelease=a.info.lifeControlled==true
     if a.info.lifeControlled~=true then
      record.skippedPhysicalRestoration=true
      record.physicalRestoration="SKIPPED_LOST_OR_UNKNOWN_LIFE_CONTROL"
      if actor==a.logicalActor and actor.name==identity and actor.activityOwner==r.epoch then
       local ok,orders=pcall(core.EndActivity,world,id,identity,r.epoch,reason,world.realNow)
       record.logicalReleaseWithoutError=ok
       record.logicalOrdersNotDispatched=ok and type(orders)=="table"and #orders or nil
       if not ok then record.logicalError=tostring(orders)end
      end
      record.returnedWithoutError=false;record.endedAt=raw()
      record.afterNativeOwner=a.info.activityOwner or "NONE";record.afterLogicalOwner=actor and actor.activityOwner or "NONE"
      record.error="arm cleanup life control lost; physical restoration skipped"
      error(record.error,0)
     end
     local ok,value,detail=pcall(release,id,identity,saved,reason)
     record.endedAt=raw();record.returnedWithoutError=ok;record.returnValue=value;record.detail=detail
     record.afterNativeOwner=a.info.activityOwner or "NONE";record.afterLogicalOwner=actor and actor.activityOwner or "NONE"
     if not ok then record.error=tostring(value);error(value,0)end
     return value,detail
    end
   end
   local planner={Build=function(actors,mode)return formation.Build(pairs,actors,mode)end}''')
s=one(s,'actionScore=r.actionStarts and "kick_cycle" or nil,singleRehearsal=','continuousRoleRounds=r.scene=="arm_check_cycle",actionScore=r.actionStarts and "kick_cycle" or nil,singleRehearsal=')
s=one(s,'      if run~=r or id~=a.id then return end','      if run~=r or id~=a.id then return end\n      if arm then arm.Receive(a,id,command);return end')
s=one(s,'if run and run.actionStarts and run.session.state=="PLAYING" and run.session.pendingActionHandoff then','if run and(run.actionStarts or run.scene=="arm_check_cycle")and run.session.state=="PLAYING" and run.session.pendingActionHandoff then')
s=one(s,'      if paired and r.session.state=="ALIGNING"and not(r.arrivalReview and not r.arrivalReview.released)then','      if r.armAdapter then r.armAdapter.AlignUpdate()\n      elseif paired and r.session.state=="ALIGNING"and not(r.arrivalReview and not r.arrivalReview.released)then')
s=one(s,'  for _,a in ipairs(r.actors)do\n   last.participants[#last.participants+1]=','  if r.armCycle then r.armCycle.state=last.state;r.armCycle.reason=last.reason;r.armCycle.completedRounds=last.completedRounds;r.armCycle.completedCycles=last.completedCycles;r.armCycle.cleanupComplete=last.cleanupComplete;last.armCycle=diagnosticCopy(r.armCycle,0);last.actionStarts=last.armCycle.starts end\n  for _,a in ipairs(r.actors)do\n   last.participants[#last.participants+1]=')
a=s.index('function api.Snapshot()');i=s.index('return s',a);s=s[:i]+'   if run and run.armCycle then s.active.armCycle=diagnosticCopy(run.armCycle,0);s.active.armCycle.state=run.session.state;s.active.armCycle.completedRounds=run.session.completedRounds;s.active.armCycle.completedCycles=run.session.completedCycles;s.active.actionStarts=s.active.armCycle.starts;s.active.motionProfile="arm-cycle-fixed-physical-frames"end\n'+s[i:]
s=one(s,'if scene~="grounded_counter"then assert(not group','if scene~="grounded_counter"and scene~="arm_check_cycle"then assert(not group')
a=s.index('assert(counterProfile.basis==');b=s.index('assert(safe()and not world.assemblyReservation',a);validation=s[a:b];s=s[:a]+'     if scene=="arm_check_cycle"then assert(armProfile.registered,"arm aliases not registered")\n     else\n'+validation+'     end\n'+s[b:]
s=one(s,'epoch="counter_"..math.floor(raw()*1000).."_"..api.serial};group=g;counterLast=nil','epoch=(scene=="arm_check_cycle"and"arm_"or"counter_")..math.floor(raw()*1000).."_"..api.serial,scene=scene};group=g;counterLast=nil')
s=one(s,'campaign=g.campaign,Pending=function()','campaign=g.campaign,scene=scene,Pending=function()')
s=one(s,'},observations,2,false,true,"grounded_counter")','},observations,2,false,true,scene)')
s=one(s,'return {epoch=group.epoch, scene="grounded_counter", fighters=group.logical,','return {epoch=group.epoch, scene=group.scene or"grounded_counter", fighters=group.logical,')
s=one(s,'rehearsal="grounded_counter",state="ALIGNING",','rehearsal=g.scene or"grounded_counter",state="ALIGNING",')
s=one(s,'motionProfile="counter-phase-local-no-overrides",automatic=false','motionProfile=g.scene=="arm_check_cycle"and"arm-cycle-fixed-physical-frames"or"counter-phase-local-no-overrides",automatic=false')
s=one(s,'counterDiagnostic=true,transformOverridesOmitted=true,nativeContinuityVerified=false','counterDiagnostic=g.scene~="arm_check_cycle",armCycleDiagnostic=g.scene=="arm_check_cycle"or nil,transformOverridesOmitted=g.scene~="arm_check_cycle",nativeContinuityVerified=false')
s=one(s,'privateBankSHA256=counterProfile.privateBankSha256,pairSessions=','privateBankSHA256=g.scene=="arm_check_cycle"and armProfile.provenance.privateBankSHA256 or counterProfile.privateBankSha256,pairSessions=')
s=one(s,'      snapshot.counterDiagnostic=true;snapshot.transformOverridesOmitted=true;snapshot.actualYaw="UNKNOWN_NOT_QUERIED"','      local armMode=(group and group.scene=="arm_check_cycle")or(counterLast and counterLast.rehearsal=="arm_check_cycle")\n      snapshot.counterDiagnostic=not armMode;snapshot.armCycleDiagnostic=armMode or nil;snapshot.transformOverridesOmitted=not armMode;snapshot.actualYaw="UNKNOWN_NOT_QUERIED"')
s=one(s,'snapshot.nativeContinuityVerified=false;snapshot.motionProfile="counter-phase-local-no-overrides"','snapshot.nativeContinuityVerified=false;snapshot.motionProfile=armMode and"arm-cycle-fixed-physical-frames"or"counter-phase-local-no-overrides"')
s=s.replace('requestedStanceHeading=not counterChild and a.stanceHeading or nil','requestedStanceHeading=armChild and a.armHeading or not counterChild and a.stanceHeading or nil')
s=s.replace('requestedContactHeading=not counterChild and a.pair and a.pair.heading or nil','requestedContactHeading=armChild and a.armHeading or not counterChild and a.pair and a.pair.heading or nil')
s=s.replace('predictedCounterStanceHeading=counterChild and','predictedCounterStanceHeading=counterChild and not armChild and')
s=s.replace('predictedCounterSourceHeading=counterChild and','predictedCounterSourceHeading=counterChild and not armChild and')
s=s.replace('actualCounterYaw=counterChild and','actualCounterYaw=counterChild and not armChild and')
(MOD/'nlab/NativeCqcTraining.lua').write_bytes((s.replace('\n','\r\n')if crlf else s).encode('utf-8'))
p=B/'modules/NpcLife.lua';data=p.read_bytes();crlf=b'\r\n'in data;t=data.decode('utf-8-sig').replace('\r\n','\n')
t=one(t,'or command=="cqc_grounded_counter"then','or command=="cqc_grounded_counter"or command=="cqc_arm_check_cycle"then')
t=one(t,'local scene=command=="cqc_arm_check"','local scene=command=="cqc_arm_check_cycle"and"arm_check_cycle"or command=="cqc_arm_check"')
(MOD/'modules/NpcLife.lua').write_bytes((t.replace('\n','\r\n')if crlf else t).encode('utf-8'))
for rel in ['nlab/NativeCqcTraining.lua','modules/NpcLife.lua']:
 a=(B/rel).read_text(encoding='utf-8-sig').splitlines();b=(MOD/rel).read_text(encoding='utf-8-sig').splitlines();(OUT/(Path(rel).stem+'.diff')).write_text('\n'.join(difflib.unified_diff(a,b,fromfile='scene16/'+rel,tofile='candidate/'+rel))+'\n',encoding='utf-8');print(rel,sha(MOD/rel))
print('TARGETS',len(list(OUT.rglob('*.lua'))),'ROOT-SESSION',sha(MOD/'nlab/CqcDrillSession.lua'))