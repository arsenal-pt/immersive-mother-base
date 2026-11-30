"""Isolated .9 counter diagnostic. Generates Lua source only; never opens the game."""
from pathlib import Path
import hashlib,json,difflib,shutil
CASE=Path(__file__).resolve().parent
C=CASE.parent
BASE=C/'imb-cqc-return-20261118/kick-station-20261118/phase-controller/trial-r3'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def once(s,a,b):
    if s.count(a)==1:return s.replace(a,b,1)
    leading=a.lstrip(" ")
    if s.count(leading)==1:return s.replace(leading,b.lstrip(" "),1)
    if chr(10) in a:
        import re
        pattern=(chr(10)+"[ ]*").join(re.escape(line.lstrip(" ")) for line in a.split(chr(10)))
        found=list(re.finditer(pattern,s))
        if len(found)==1:
            m=found[0];return s[:m.start()]+b.lstrip(" ")+s[m.end():]
    raise ValueError(('anchor',a[:100],s.count(a)))
def main():
    assert sha(BASE/'core/GameDir/mod/nlab/NativeCqcTraining.lua')=='2281ff01861964b0de186cd2acd03e09edfa607cb7d6af61fc539313476f137e'
    dest=CASE/'candidate-r5';dest.mkdir();inputs=[]
    for f in BASE.rglob('*.lua'):
        out=dest/f.relative_to(BASE);out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes(f.read_bytes())
        inputs.append(dict(path=f.as_posix(),sha256=sha(f)))
    n=dest/'core/GameDir/mod/nlab';profile=CASE/'profile/CounterPhaseProfile.lua'
    p=n/'NativeCqcTraining.lua';s=p.read_text(encoding='utf-8-sig');original=s
    s=once(s,'local M={version="0.3.0-kick-cycle"}','local counterChildKey={}\nlocal M={version="0.3.0-counter-no-overrides"}')
    s=once(s,'function M.Create(core,world,layout,soldiers,proof)','function M.Create(core,world,layout,soldiers,proof,counterOptions)')
    s=once(s,' local observer=assert(loadfile(root.."NativeMotionObserver.lua"))()', ''' local observer=assert(loadfile(root.."NativeMotionObserver.lua"))()
 local counterProfile=assert(loadfile(root.."CounterPhaseProfile.lua"))()
 local counterChild=counterOptions and counterOptions.key==counterChildKey
 -- The unchanged four-person policy admits the whole cohort before either child.
 -- The private key prevents a public two-person admission path.
 if counterChild then
  local captured=assert(counterOptions.cohort)
  policy.Select=function(roster,actors,observations,site,limit,defer,prepare,service)
   assert(limit==2 and #roster==2 and #captured==2,"counter private pair changed")
   local out={}
   for i,a in ipairs(captured)do
    local actor,o=actors[a.id],observations[a.id]
    assert(roster[i].id==a.id and roster[i].name==a.identity and actor and actor.name==a.identity
     and not actor.activityOwner and o and o.real==true and o.available==true and o.alive~=false
     and not policy.UrgentNeed(actor,defer) and not(service and service(actor)),"captured counter pair unavailable")
    out[i]={id=a.id,identity=a.identity,native=true,role="soldier",available=true,label=a.label}
   end
   return out
  end
  pairs.Build=function(actors)
   assert(#actors==2 and actors[1].id~=actors[2].id and actors[1].identity~=actors[2].identity,"counter pair identity changed")
   local a,b=actors[1],actors[2]
   return {participants=2,pairs=1,fixedPartners=true,rounds={
    {{slot=1,initiator=a.id,receiver=b.id,initiatorIdentity=a.identity,receiverIdentity=b.identity,reverse=false}},
    {{slot=1,initiator=b.id,receiver=a.id,initiatorIdentity=b.identity,receiverIdentity=a.identity,reverse=true}}}}
  end
 end''')
    s=once(s,' scenePaths.kick_cycle=kickActions[1]',' scenePaths.kick_cycle=kickActions[1]\n scenePaths.grounded_counter=counterProfile.actions[1]\n local function scoreActions(scene)return scene=="grounded_counter" and counterProfile.actions or kickActions end')
    s=once(s,'local function usesMatchedHold(scene)return scene=="punch_counter" or scene=="kick_cycle" end','local function usesMatchedHold(scene)return scene=="punch_counter" or scene=="kick_cycle" or scene=="grounded_counter" end')
    s=once(s,'local function sceneOffset(scene)return scene=="kick_cycle" and kickReadyDelta or punchStart end','local function sceneOffset(scene)return scene=="grounded_counter" and counterProfile.readyDelta or scene=="kick_cycle" and kickReadyDelta or punchStart end')
    s=once(s,'local function heldPath(scene,role)return (scene=="kick_cycle" and kickHolds or holdPaths)[role] end','''local function heldPath(scene,role)
  if scene=="grounded_counter"then return counterProfile.holds[role].path end
  return (scene=="kick_cycle" and kickHolds or holdPaths)[role]
 end''')
    s=once(s,'if scene=="kick_cycle" then return kickActions[index][role].path end','if scene=="kick_cycle" or scene=="grounded_counter" then return scoreActions(scene)[index][role].path end')
    s=once(s,' local function nearMark(p,mark,horizontal,vertical)', ''' if counterChild then
  local marks=counterProfile.stations[counterOptions.station].marks
  trainingApproaches.grounded_counter={{marks[1].name,marks[2].name}}
 end
 local function nearMark(p,mark,horizontal,vertical)''')
    s=once(s,'  assert(same(a),"native identity changed")','''  assert(same(a),"native identity changed")
  if counterChild and command.id=="SpecialAction" and not command.isDisable then
   assert(command.startPos==nil and command.startRot==nil,"counter diagnostic must not override native transform")
  end''')
    s=once(s,'continuous.anchor=copyPoint(a.lastMotion.startPos);continuous.heading=a.lastMotion.startRot','''continuous.anchor=a.lastMotion.startPos and copyPoint(a.lastMotion.startPos)or nil;continuous.heading=a.lastMotion.startRot
    if counterChild then continuous.transformOverridesOmitted=true;continuous.actualYaw="UNKNOWN_NOT_QUERIED" end''')
    s=once(s,'scenePaths[scene]~=nil and limit==4 and manual==true','scenePaths[scene]~=nil and limit==(counterChild and 2 or 4) and manual==true')
    s=once(s,'    if usesMatchedHold(scene) then\n     local wide=', '''    if counterChild then
     local marks=counterProfile.stations[counterOptions.station].marks
     planned.common={x=marks[1].xyz[1],y=marks[1].xyz[2],z=marks[1].xyz[3]}
     planned.neutral={x=marks[2].xyz[1],y=marks[2].xyz[2],z=marks[2].xyz[3]}
    end
    if usesMatchedHold(scene) then
     local wide=''')
    s=once(s,'local epoch="cqc_"..tostring(math.floor(raw()*1000)).."_"..api.serial','local epoch="cqc_"..tostring(math.floor(raw()*1000)).."_"..api.serial..(counterChild and "_s"..counterOptions.station or "")')
    s=once(s,'actionStarts=scene=="kick_cycle" and {} or nil}','actionStarts=(scene=="kick_cycle" or counterChild) and {} or nil}')
    s=s.replace('kickActions[ended.actionIndex]','scoreActions(r.scene)[ended.actionIndex]')
    s=s.replace('kickActions[actionIndex]','scoreActions(r.scene)[actionIndex]')
    s=s.replace('kickActions[actionIndex-1]','scoreActions(r.scene)[actionIndex-1]')
    s=once(s,'and prev.startRot==a.pair.heading and command~=prev.commandId','and (counterChild or prev.startRot==a.pair.heading) and command~=prev.commandId')
    s=once(s,'startPos=paired and Vector3(startPoint.x,startPoint.y,startPoint.z)or nil,','startPos=not counterChild and paired and Vector3(startPoint.x,startPoint.y,startPoint.z)or nil,')
    s=once(s,'startRot=paired and a.pair.heading or nil,','startRot=not counterChild and paired and a.pair.heading or nil,')
    s=once(s,'    local nearest,best\n','''    if counterChild then
     local opening=counterProfile.actions[1][ended.role].sourceEntry
     local inSource=formation.ScenePoint(action.sourceEntry,action.sourceEntryYawRadians,action.finish)
     local relative={x=inSource.x-opening.x,y=inSource.y-opening.y,z=inSource.z-opening.z}
     terminal=formation.ScenePoint(entry,a.pair.heading,relative)
     ended.transformOverridesOmitted=true;ended.actualYaw="UNKNOWN_NOT_QUERIED"
     ended.nativeContinuityVerified=false
    end
    local nearest,best
''')
    s=once(s,'if action then compare("section_entry",formation.ScenePoint(entry,a.pair.heading,action.entry))','''if action then
     local sectionEntry=action.entry
     if counterChild then
      local opening=counterProfile.actions[1][ended.role].sourceEntry
      sectionEntry={x=action.sourceEntry.x-opening.x,y=action.sourceEntry.y-opening.y,z=action.sourceEntry.z-opening.z}
     end
     compare("section_entry",formation.ScenePoint(entry,a.pair.heading,sectionEntry))''')
    s=once(s,'interpFrame=entering and 6 or 0,startFrame=0,startPos=Vector3(target.x,target.y,target.z),\n        startRot=pair.heading,commandId=a.alignCommand}', '''interpFrame=entering and 6 or 0,startFrame=0,startPos=not counterChild and Vector3(target.x,target.y,target.z)or nil,
        startRot=not counterChild and pair.heading or nil,commandId=a.alignCommand}''')
    s=once(s,'a.sceneReturn.holdPath=cmd.path;a.sceneReturn.holdHeading=pair.heading\n        a.sceneReturn.holdAnchor=copyPoint(target)','''a.sceneReturn.holdPath=cmd.path;a.sceneReturn.holdHeading=cmd.startRot
        a.sceneReturn.holdAnchor=cmd.startPos and copyPoint(target)or nil
        if counterChild then a.sceneReturn.transformOverridesOmitted=true;a.sceneReturn.predictedRoleMark=copyPoint(target) end''')
    s=once(s,'        elseif not pair.preparing and arrived(first)and arrived(second)and fitWalkedMarks(pair,first,second)then','''        elseif counterChild and not pair.preparing then
         for _,a in ipairs({first,second})do
          if not a.counterReadySent then
           local p=position(a.id)
           if nearMark(p,a.target,.02,.025) then
            local previous=a.counterArrivalSample;a.counterArrivalSample=copyPoint(p)
            if previous and nearMark(p,previous,.002,.002)then
             a.motionOwned=true;a.motionStage="prepare";a.info.target=nil;a.expectedNeutralAnchor=copyPoint(p)
             holdNextRole(a,pair,p,true);a.counterReadySent=true
            end
           else a.counterArrivalSample=nil end
          end
         end
         if first.counterReadySent and second.counterReadySent then
          local a,b=first.expectedNeutralAnchor,second.expectedNeutralAnchor
          local measured=formation.SceneMarks(a,b,sceneOffset(r.scene))
          assert(nearMark(a,measured.common,.005,.01) and nearMark(b,measured.neutral,.005,.01),"counter walked spacing changed")
          r.stations[pair.slot].walkedMarks={copyPoint(a),copyPoint(b)}
          pair.anchor,pair.heading=copyPoint(a),measured.heading;pair.preparing=true
         end
        elseif not pair.preparing and arrived(first)and arrived(second)and fitWalkedMarks(pair,first,second)then''')
    s=once(s,'a.sceneReturn=nil;a.sceneExit=nil;a.continuousStart=nil;a.actionStart=nil;a.roundPlaybackAnchor=nil','a.sceneReturn=nil;a.sceneExit=nil;a.continuousStart=nil;a.actionStart=nil;a.roundPlaybackAnchor=nil;a.counterReadySent=nil;a.counterArrivalSample=nil')
    s=once(s,'if r.actionStarts and r.session.pendingActionHandoff then api.kickHandoffPending=true end','if r.actionStarts and r.session.pendingActionHandoff then api.kickHandoffPending=true;if counterChild and counterOptions.Pending then counterOptions.Pending()end end')
    fragment=(CASE/'Counter-Coordinator-r5.fragment.lua').read_text(encoding='utf-8')
    s=once(s,'  return api\nend\nreturn M',fragment+'  return api\nend\nreturn M')
    s=once(s,' local counterProfile=assert(loadfile(root.."CounterPhaseProfile.lua"))()',' local counterProfile=(function()'+chr(10)+profile.read_text(encoding='utf-8')+chr(10)+' end)()')
    s=once(s,'station={first=first,second=second,anchor=origin};r.stations[slot]=station','station={first=first,second=second,anchor=origin};r.stations[slot]=station;if counterChild then station.anchor=copyPoint(calibrationSites[slot].common);station.sourceSlot=counterOptions.station end')
    s=once(s,'counterOptions.station or "")','counterOptions.station.."_c"..counterOptions.campaign or "")')
    s=once(s,'core.BeginActivity(world,id,identity,epoch,world.realNow)','core.BeginActivity(world,id,identity,epoch,world.realNow);if counterChild then counterOptions.prepared.ownedEpochs[id]=epoch end')
    s=once(s,'return{controlled=a.info.lifeControlled,target=a.info.target,detour=a.info.detourUntil,',"""if counterChild then
     local group=assert(counterOptions.prepared);assert(group.key==counterChildKey and group.logical[id]==world.actors[id],"counter capture group changed")
     return assert(group.saved[id])
    end
    return{controlled=a.info.lifeControlled,target=a.info.target,detour=a.info.detourUntil,""")
    s=once(s,'local orders=core.PrepareActivity(world,selected,world.realNow)\n    for _,order in ipairs(orders)do soldiers.ApplyLifeAction(order,world.realNow)end',"""if counterChild then
     local group=assert(counterOptions.prepared)
     assert(group.key==counterChildKey and group.prepared==true,"four-person preparation missing")
     local owned=0
     for _,member in ipairs(group.cohort)do
      local actor=world.actors[member.id]
      assert(actor==group.logical[member.id] and actor.name==member.identity,"prepared cohort identity changed")
      if actor.activityOwner then
       assert(actor.activityOwner==group.ownedEpochs[member.id],"foreign activity owns the shared area");owned=owned+1
      end
     end
     assert((world.externalActivities or 0)==owned,"foreign activity owns the shared area")
    else
     local orders=core.PrepareActivity(world,selected,world.realNow)
     for _,order in ipairs(orders)do soldiers.ApplyLifeAction(order,world.realNow)end
    end""")
    s=once(s,'assert(command.startPos==nil and command.startRot==nil,"counter diagnostic must not override native transform")','assert(command.startPos==nil and command.startRot==nil,"counter diagnostic must not override native transform");assert(command.path and command.path:match("^/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddwalk_[a-z_]+%.gani$"),"raw counter alias excluded")')
    s=once(s,'requestedStanceHeading=a.stanceHeading,requestedContactHeading=a.pair and a.pair.heading,','requestedStanceHeading=not counterChild and a.stanceHeading or nil,requestedContactHeading=not counterChild and a.pair and a.pair.heading or nil,predictedCounterStanceHeading=counterChild and a.stanceHeading or nil,predictedCounterSourceHeading=counterChild and a.pair and a.pair.heading or nil,actualCounterYaw=counterChild and "UNKNOWN_NOT_QUERIED"or nil,')
    p.write_text(s,encoding='utf-8')
    life=dest/'core/GameDir/mod/modules/NpcLife.lua';old=life.read_text(encoding='utf-8-sig')
    new=once(old,'or command=="cqc_kick_cycle"then','or command=="cqc_kick_cycle"or command=="cqc_grounded_counter"then')
    new=once(new,'command=="cqc_kick_cycle" and "kick_cycle" or nil','command=="cqc_kick_cycle" and "kick_cycle" or command=="cqc_grounded_counter" and "grounded_counter" or nil')
    life.write_text(new,encoding='utf-8')
    diff=''.join(difflib.unified_diff(original.splitlines(True),s.splitlines(True),fromfile='trial-r3/NativeCqcTraining.lua',tofile='candidate/NativeCqcTraining.lua'))
    diff+=''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='trial-r3/NpcLife.lua',tofile='candidate/NpcLife.lua'))
    (CASE/'CONTROLLER9-R5.diff').write_text(diff,encoding='utf-8')
    (CASE/'SOURCE-MANIFEST-R5.PRIVATE.json').write_text(json.dumps(dict(baseline=inputs,changed={'NativeCqcTraining.lua':sha(p),'../modules/NpcLife.lua':sha(life)},profileSHA256=sha(profile),diagnosticOnly=True,native=False),indent=2),encoding='utf-8')
    print('SOURCE_READY',sha(p),sha(life))
if __name__=='__main__':main()
