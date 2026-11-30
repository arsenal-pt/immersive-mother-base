"""Derive four independent paired drills from the verified Command 1 controller."""
import hashlib
from pathlib import Path
import shutil
import sys

PARENT_SHA = "8e6c775c7a4378c2ba42fbd4b003020743724422b085c24efd8c5c1aa3ca4d8b"

def build(parent, out):
    module = Path("nlab/NativeCqcTraining.lua")
    raw = (parent / module).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == PARENT_SHA
    src = raw.decode()
    def sub(before, after, count=1):
        nonlocal src
        if src.count(before) != count:
            raise ValueError(f"Expected {count} matches for {before!r}, found {src.count(before)}")
        src = src.replace(before, after)
    for before, after in (("counterChildKey","stationChildKey"), ("counterOptions","stationOptions"), ("counterChild","stationChild")):
        src = src.replace(before, after)
    sub('  local armChild=stationChild and stationOptions.scene=="arm_check_cycle"',
        '  local armChild=stationChild and stationOptions.scene=="arm_check_cycle"\n'
        '  local groundedChild=stationChild and stationOptions.scene=="grounded_counter"\n'
        '  local stationNumber=stationChild and stationOptions.station')
    sub(' if stationChild then\n  local marks=(armChild and armProfile or counterProfile).stations[stationOptions.station].marks\n  trainingApproaches[armChild and "arm_check_cycle"or"grounded_counter"]={{marks[1].name,marks[2].name}}\n end',
        ' if armChild or groundedChild then\n'
        '  local marks=(armChild and armProfile or counterProfile).stations[stationNumber].marks\n'
        '  trainingApproaches[stationOptions.scene]={{marks[1].name,marks[2].name}}\n'
        ' elseif stationChild then\n'
        '  local routes=assert(trainingApproaches[stationOptions.scene][stationNumber])\n'
        '  trainingApproaches[stationOptions.scene]={routes}\n end')
    sub('layout.gather.sites[slot]', 'layout.gather.sites[stationNumber or slot]', 2)
    sub('    if stationChild then\n     local marks=', '    if armChild or groundedChild then\n     local marks=')
    sub('stationChild and not armChild','groundedChild',6)
    sub('actionStarts=(scene=="kick_cycle" or(groundedChild))','actionStarts=(scene=="kick_cycle" or groundedChild)')
    sub('if stationChild then\n     local opening=counterProfile', 'if groundedChild then\n     local opening=counterProfile')
    sub('if stationChild then\n      local opening=counterProfile','if groundedChild then\n      local opening=counterProfile')
    sub('(stationChild or prev.startRot==a.pair.heading)','(groundedChild or prev.startRot==a.pair.heading)')
    sub('not stationChild and paired and','not groundedChild and paired and',2)
    sub('not stationChild and Vector3(target.', 'not groundedChild and Vector3(target.')
    sub('not stationChild and pair.heading','not groundedChild and pair.heading')
    sub('if stationChild then a.sceneReturn.transformOverridesOmitted','if groundedChild then a.sceneReturn.transformOverridesOmitted')
    sub('elseif stationChild and not pair.preparing then','elseif groundedChild and not pair.preparing then')
    sub('or not stationChild and a.stanceHeading','or not groundedChild and a.stanceHeading')
    sub('or not stationChild and a.pair and a.pair.heading','or not groundedChild and a.pair and a.pair.heading')
    sub('last={state=r.session.state,reason=r.session.reason,participants={}', 'last={state=r.session.state,reason=r.session.reason,epoch=r.epoch,station=stationNumber,participants={}')
    sub('local s={version=M.version,motionProfile=roleCalibration', 'local s={version=M.version,station=stationNumber,motionProfile=roleCalibration')
    sub('s.active={state=d.state,rehearsal=r.scene,','s.active={state=d.state,station=stationNumber,rehearsal=r.scene,')
    sub('{slot=slot,first=station.first,second=station.second,anchor=station.anchor}',
        '{slot=slot,sourceSlot=station.sourceSlot or slot,first=station.first,second=station.second,anchor=station.anchor}')
    sub(' if not stationChild then\n   local normalStart,',
        ''' if stationChild then
  function api.StationState()
   if run then return true,run.session.state,run.session.reason end
   return false,last and last.state,last and last.reason
  end
 else
   local normalStart,''')
    sub('   local function combine(g,terminal)', '''   local stationProfiles={
    punch_counter="walked-standing-punch",kick_cycle="walked-kick",
    grounded_counter="counter-phase-local-no-overrides",arm_check_cycle="arm-cycle-fixed-physical-frames"
   }
   local function combine(g,terminal)''')
    sub('motionProfile=g.scene=="arm_check_cycle"and"arm-cycle-fixed-physical-frames"or"counter-phase-local-no-overrides",automatic=false',
        'motionProfile=stationProfiles[g.scene],stationClock="independent-pairs-v1",automatic=false')
    sub('counterDiagnostic=g.scene~="arm_check_cycle"','counterDiagnostic=g.scene=="grounded_counter"')
    sub('transformOverridesOmitted=g.scene~="arm_check_cycle"','transformOverridesOmitted=g.scene=="grounded_counter"')
    sub('or counterProfile.privateBankSha256,pairSessions={},participants={},actionStarts={}',
        'or g.scene=="grounded_counter"and counterProfile.privateBankSha256 or nil,pairSessions={},participants={},continuousStarts={},actionStarts={}')
    sub('   local function combine(g,terminal)', '''   local function appendStationRows(output,rows,slot,physicalSlots)
    for _,row in ipairs(rows or {}) do
     if physicalSlots then
      local copy={}
      for key,value in next,row do copy[key]=value end
      copy.station=slot
      if row.slot then copy.localSlot=row.slot;copy.slot=slot end
      output[#output+1]=copy
     else output[#output+1]=row end
    end
   end
   local function combine(g,terminal)
    local physicalSlots=g.scene=="punch_counter" or g.scene=="kick_cycle"''')
    sub('for _,a in ipairs(x.participants or{})do result.participants[#result.participants+1]=a end',
        'appendStationRows(result.participants,x.participants,slot,physicalSlots)')
    sub('      for _,e in ipairs(starts)do result.actionStarts[#result.actionStarts+1]=e end\n'
        '      for _,e in ipairs(ends)do result.sceneEnds[#result.sceneEnds+1]=e end\n'
        '      for _,e in ipairs(returns)do result.sceneReturns[#result.sceneReturns+1]=e end',
        '      local continuous=x.continuousStarts or type(score)=="table" and score.continuousStarts\n'
        '      appendStationRows(result.continuousStarts,continuous,slot,physicalSlots)\n'
        '      appendStationRows(result.actionStarts,starts,slot,physicalSlots)\n'
        '      appendStationRows(result.sceneEnds,ends,slot,physicalSlots)\n'
        '      appendStationRows(result.sceneReturns,returns,slot,physicalSlots)')
    sub('    if scene~="grounded_counter"and scene~="arm_check_cycle"then assert(not group,"counter diagnostic active");counterLast=nil;return normalStart(roster,observations,limit,validation,manual,scene,origin)end',
        '''    local legacyReview=manual and (scene=="punch_counter" or scene=="kick_cycle")
     and type(NpcLife)=="table" and NpcLife._CqcArrivalReview
    if not stationProfiles[scene] or legacyReview then
     assert(not group,"paired class already active");counterLast=nil
     return normalStart(roster,observations,limit,validation,manual,scene,origin)
    end''')
    sub('"four-person calibrated counter class required"','"calibrated four-soldier class required"')
    sub('then assert(armProfile.registered,"arm aliases not registered")\n     else','then assert(armProfile.registered,"arm aliases not registered")\n     elseif scene=="grounded_counter" then')
    sub('assert(safe()and not world.assemblyReservation and not world.group,"normal unreserved Command required")',
        '''local manualGathering=manual and (scene=="punch_counter" or scene=="kick_cycle")
     and world.group and world.group.kind=="GATHERING"
    assert(safe() and not world.assemblyReservation and (not world.group or manualGathering),"normal unreserved Command required")''')
    sub('epoch=(scene=="arm_check_cycle"and"arm_"or"counter_")',
        'epoch=({arm_check_cycle="arm_",grounded_counter="counter_",punch_counter="punch_",kick_cycle="kick_"})[scene]')
    sub('   local normalYieldForMuster=api.YieldForMuster','''   local normalCancelForAction=api.CancelForAction
   api.CancelForAction=function(action)
    if not group then return normalCancelForAction(action) end
    local actor=group.logical[action.actor]
    local lease=group.ownedEpochs[action.actor]
    if actor and lease and world.actors[action.actor]==actor and actor.activityOwner==lease then
     api.Stop("priority routine: "..tostring(action.kind))
    end
   end
   local normalYieldForMuster=api.YieldForMuster''')
    i=src.index('   api.Update=function(roster,observations)',src.index('   local function combine(g,terminal)'))
    j=src.index('   api.Snapshot=function()', i)
    src=src[:i]+'''   -- A late end belongs to one station. Only interruptions and final release concern both.
   local function updateStations(g,fast,roster,observations)
    local allFinished=true
    for _,child in ipairs(g.children) do
     local active=child.StationState()
     if active then
      if fast then
       if child.kickHandoffPending then child.AdvanceCompletedKickAction() end
      else child.Update(roster,observations) end
     end
     local running,state,reason=child.StationState()
     if state=="INTERRUPTED" then api.Stop(reason);return end
     if running or state~="FINISHED" then allFinished=false end
    end
    if allFinished then
     counterLast=combine(g);group=nil;api.kickHandoffPending=false
     if shift then shift.Closed(counterLast) end
    end
   end
   api.Update=function(roster,observations)
    if not group then return normalUpdate(roster,observations) end
    updateStations(group,false,roster,observations)
   end
   api.AdvanceCompletedKickAction=function()
    if not group then return normalAdvance() end
    api.kickHandoffPending=false
    updateStations(group,true)
   end
''' +src[j:]
    i=src.index('     local armMode=(group and group.scene==')
    j=src.index('     snapshot.active=group',i)
    src=src[:i]+'''     local scene=group and group.scene or counterLast.rehearsal
     snapshot.counterDiagnostic=scene=="grounded_counter"
     snapshot.armCycleDiagnostic=scene=="arm_check_cycle" or nil
     snapshot.transformOverridesOmitted=scene=="grounded_counter"
     snapshot.actualYaw="UNKNOWN_NOT_QUERIED";snapshot.nativeContinuityVerified=false
     snapshot.motionProfile=stationProfiles[scene];snapshot.stationClock="independent-pairs-v1"
'''+src[j:]
    sub('''   local normalYieldForMuster=api.YieldForMuster
   api.YieldForMuster=function(returnOrders)
    if not group then return normalYieldForMuster(returnOrders)end
    local ready=true
    for _,child in ipairs(group.children)do
     if not child.HoldForMuster()then ready=false end
    end
    return ready and api.Stop("scheduled muster",returnOrders)
   end''','''   local normalHoldForMuster=api.HoldForMuster
   api.HoldForMuster=function()
    if not group then return normalHoldForMuster() end
    local ready=true
    for _,child in ipairs(group.children) do
     if not child.HoldForMuster() then ready=false end
    end
    return ready
   end
   local normalYieldForMuster=api.YieldForMuster
   api.YieldForMuster=function(returnOrders)
    if not group then return normalYieldForMuster(returnOrders) end
    return api.HoldForMuster() and api.Stop("scheduled muster",returnOrders)
   end''')
    src=src.replace('counterLast','stationLast')
    for before,after in (('counter private pair changed','private station pair changed'),
                         ('captured counter pair unavailable','captured station pair unavailable'),
                         ('counter pair identity changed','station pair identity changed'),
                         ('counter capture group changed','station cohort changed'),
                         ('counter cohort changed before preparation','class roster changed before preparation'),
                         ('counter cohort listener incomplete','class listener incomplete'),
                         ('counter start failed: ','class start failed: ')):
        sub(before,after)
    if out.exists():
        raise FileExistsError(out)
    shutil.copytree(parent,out)
    (out/module).write_bytes(src.encode())
    print(hashlib.sha256(src.encode()).hexdigest())

if __name__=="__main__":
    build(Path(sys.argv[1]),Path(sys.argv[2]))
