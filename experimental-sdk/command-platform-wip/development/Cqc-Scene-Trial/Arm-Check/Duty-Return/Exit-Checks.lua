-- All first-run assertions above are unchanged. Inspect actual provider/core exit, then start the next ordinary group.
local finalAt={}
for _,v in ipairs(last.pairSessions)do for _,e in ipairs(v.last.armCycle.ends)do if e.round==4 then finalAt[e.id]=e.receivedAt end end end
local exits={};local cut=#commandLog
for id=1,4 do
 local q={id=id,finalEndAt=assert(finalAt[id]),commands={},providerActions={},positionAfterRelease=p(actors[id]),lifeControlledAfterRelease=info[id].lifeControlled,activityOwnerAfterRelease=info[id].activityOwner or"NONE",routeAfterRelease=info[id].route,logicalStateAfterRelease=world.actors[id].state,logicalDutyAfterRelease=world.actors[id].duty or"NONE"}
 for _,e in ipairs(commandLog)do if e.actor==id and e.at>=q.finalEndAt then q.commands[#q.commands+1]=copy(e)end end
 for _,e in ipairs(providerLog)do if e.actor==id and e.at>=q.finalEndAt then q.providerActions[#q.providerActions+1]=copy(e)end end
 assert(q.commands[1].id=="SpecialAction"and q.commands[1].disabled,"exit did not first disable its held motion")
 local routeCount=0
 for _,e in ipairs(q.commands)do
  assert(not e.startPos and not e.startRot and not e.path and not e.speed and not e.startFrame,"explicit exit transform/replay override")
  assert(e.id~="SetPosition"and e.id~="SetRotation"and e.id~="Warp","explicit exit teleport")
  if e.id=="SetSneakRoute"then
   routeCount=routeCount+1;assert(e.route=="fixture_native_patrol_after_CQC"and e.point==0 and e.isRelaxed==true,"wrong ordinary native route")
   q.firstDutyRoute=copy(e)
  end
 end
 assert(#q.providerActions==1 and q.providerActions[1].kind=="roam","real Core.EndActivity did not emit the modeled routine return")
 if control=="empty"then assert(routeCount==0);q.emptyRouteControl=true
 else assert(routeCount==1 and q.firstDutyRoute.at==q.finalEndAt,"first duty route not issued on normal final-end update")end
 local m=expected(id);q.registeredMark={x=m.xyz[1],y=m.xyz[2],z=m.xyz[3]}
 assert(near(q.positionAfterRelease,q.registeredMark,.00000001),"exit changed simulated position")
 exits[id]=q
end
local beforeNext={};for id=1,4 do beforeNext[id]=p(actors[id])end
local startsBefore=starts;local movesBefore=moveCount
assert(life.Command("cqc_arm_check_cycle",now)~=false)
local nextState=assert(active());assert(nextState.epoch~=last.epoch)
local nextCommands={};local nextRoutes=0
for i=cut+1,#commandLog do local e=commandLog[i];nextCommands[#nextCommands+1]=copy(e)
 assert(e.id~="SpecialAction"or e.disabled,"next group played before route arrival/setup")
 if e.id=="SetSneakRoute"then local m=expected(e.actor);assert(e.route==m.name and e.point==0);nextRoutes=nextRoutes+1 end
end
assert(nextRoutes==4 and moveCount==movesBefore+4 and starts==startsBefore,"next group failed to use four named approaches")
for id=1,4 do assert(near(beforeNext[id],p(actors[id]),.00000001),"route dispatch changed mocked current position")end
assert(life.Command("cqc_stop",now)~=false)
assert(not active()and api.Snapshot().last.cleanupComplete and world.externalActivities==0)
local exitDuty={control=control,exits=exits,nextGroup={epoch=nextState.epoch,commands=nextCommands,routeDispatches=nextRoutes,fullStartsBeforeArrival=starts-startsBefore,cleanupComplete=api.Snapshot().last.cleanupComplete},native=false,routeListIsSyntheticControl=true,nativeExitContinuity="UNKNOWN_NOT_OBSERVED",actualRuntimeRouteList="UNKNOWN_NOT_QUERIED"}