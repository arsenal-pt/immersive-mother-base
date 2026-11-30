  if not counterChild then
   local normalStart,normalStop,normalUpdate,normalAdvance,normalSnapshot=api.Start,api.Stop,api.Update,api.AdvanceCompletedKickAction,api.Snapshot
   local group,counterLast
   local function combine(g,terminal)
    local result={version=M.version,motionProfile="counter-phase-local-no-overrides",automatic=false,ready=api.ready,
     counterDiagnostic=true,transformOverridesOmitted=true,nativeContinuityVerified=false,actualYaw="UNKNOWN_NOT_QUERIED",
     privateBankSHA256=counterProfile.privateBankSha256,pairSessions={},participants={},actionStarts={},sceneEnds={},sceneReturns={},
     rehearsal="grounded_counter",state="ALIGNING",completedRounds=4,completedCycles=2,epoch=g.epoch}
    local allDone,allCleanup,anyPlaying,interrupted=true,true,false,false
    for slot,child in ipairs(g.children)do
     local snap=child.Snapshot();result.pairSessions[slot]=snap
     local x=snap.active or snap.last
     if x then
      result.completedRounds=math.min(result.completedRounds,x.completedRounds or 0)
      result.completedCycles=math.min(result.completedCycles,x.completedCycles or 0)
      if x.state=="PLAYING"then anyPlaying=true end
      if x.state=="INTERRUPTED"then interrupted=true;result.reason=x.reason end
      for _,a in ipairs(x.participants or{})do result.participants[#result.participants+1]=a end
      local score=x.rehearsal
      local starts=x.actionStarts or type(score)=="table"and score.actionStarts or{}
      local ends=x.sceneEnds or type(score)=="table"and score.ends or{}
      local returns=x.sceneReturns or type(score)=="table"and score.returns or{}
      for _,e in ipairs(starts)do result.actionStarts[#result.actionStarts+1]=e end
      for _,e in ipairs(ends)do result.sceneEnds[#result.sceneEnds+1]=e end
      for _,e in ipairs(returns)do result.sceneReturns[#result.sceneReturns+1]=e end
     end
     if snap.active then allDone=false;allCleanup=false
     elseif not snap.last or snap.last.cleanupComplete~=true then allCleanup=false end
    end
    result.state=interrupted and "INTERRUPTED"or allDone and "FINISHED"or anyPlaying and "PLAYING"or"ALIGNING"
    result.cleanupComplete=allDone and allCleanup and not(g.stopErrors and #g.stopErrors>0)
    result.cleanupErrors=g.stopErrors
    if terminal then result.reason=terminal end
    return result
   end
   api.Start=function(roster,observations,limit,validation,manual,scene)
    if scene~="grounded_counter"then assert(not group,"counter diagnostic active");counterLast=nil;return normalStart(roster,observations,limit,validation,manual,scene)end
    assert(not run and not group and limit==4 and manual==true and validation~=true and api.automatic==false,"manual four-person counter diagnostic only")
    assert(counterProfile.basis=="section-local-rigid"and counterProfile.optionalTransformOverrides=="omitted","counter basis not qualified")
    for index,action in ipairs(counterProfile.actions)do
     assert(action.frames==({185,203,230,96})[index],"counter phase duration changed")
     for _,role in ipairs({"initiator","receiver"})do
      local item=action[role]
      assert(item.entry.x==0 and item.entry.y==0 and item.entry.z==0
       and item.entryRotation[1]==0 and item.entryRotation[2]==0 and item.entryRotation[3]==0 and item.entryRotation[4]==1
       and item.path:match("^/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddwalk_[a-z_]+%.gani$"),"counter raw origin/alias not admitted")
     end
    end
    assert(safe()and not world.assemblyReservation and not world.group,"normal unreserved Command required")
    local cohort,reason=selectCohort(roster,observations,4,true,false);assert(cohort,reason)
    table.sort(cohort,function(a,b)return a.identity<b.identity end)
    local byId={};for _,a in ipairs(roster)do byId[a.id]=a end
    api.serial=api.serial+1
    local g={key=counterChildKey,children={},cohort=cohort,saved={},logical={},ownedEpochs={},campaign=api.serial,
     epoch="counter_"..math.floor(raw()*1000).."_"..api.serial};group=g;counterLast=nil
    local ok,e=pcall(function()
     -- Validate all four native identities before the single manual preparation.
     for _,a in ipairs(cohort)do
      local actor=assert(world.actors[a.id]);local info=assert(soldiers.GetNativeInfo()[a.id])
      assert(actor.name==a.identity and not actor.activityOwner and not info.activityOwner
       and GameObject.SendCommand(a.id,{id="GetStaffId"})==actor.nativeStaffId
       and GameObject.SendCommand(a.id,{id="GetStateFlag"})==0
       and GameObject.SendCommand(a.id,{id="GetLifeStatus"})==TppGameObject.NPC_LIFE_STATE_NORMAL
       and GameObject.SendCommand(a.id,{id="GetStatus"})~=TppGameObject.NPC_STATE_DISABLE,"counter cohort changed before preparation")
      g.logical[a.id]=actor
     end
     local orders=core.PrepareActivity(world,cohort,world.realNow)
     for _,order in ipairs(orders)do soldiers.ApplyLifeAction(order,world.realNow)end
     g.prepared=true
     -- Capture every native duty/route before either pair acquires a lease.
     for _,a in ipairs(cohort)do
      local info=assert(soldiers.GetNativeInfo()[a.id])
      g.saved[a.id]={controlled=info.lifeControlled,target=info.target,detour=info.detourUntil,
       route=info.route,point=info.routePoint,identity=a.identity,equip=GameObject.SendCommand(a.id,{id="GetCurrentEquipId"})}
     end
     for slot=1,2 do
      local pair={cohort[2*slot-1],cohort[2*slot]}
      local opts={key=counterChildKey,station=slot,cohort=pair,prepared=g,campaign=g.campaign,Pending=function()api.kickHandoffPending=true end}
      local child=M.Create(core,world,layout,soldiers,proof,opts);g.children[slot]=child
      child.Start({assert(byId[pair[1].id]),assert(byId[pair[2].id])},observations,2,false,true,"grounded_counter")
     end
    end)
    if not ok then api.Stop("counter start failed: "..tostring(e));error(e)end
    return true
   end
   api.Stop=function(reason)
    if not group then return normalStop(reason)end
    local g=group;g.stopErrors={}
    for slot,child in ipairs(g.children)do
     local ok,e=pcall(child.Stop,reason)
     if not ok then g.stopErrors[#g.stopErrors+1]={slot=slot,error=tostring(e)}end
    end
    counterLast=combine(g,reason);counterLast.state="INTERRUPTED";group=nil;api.kickHandoffPending=false
    return counterLast.cleanupComplete
   end
   api.Update=function(roster,observations)
    if not group then return normalUpdate(roster,observations)end
    for _,child in ipairs(group.children)do child.Update(roster,observations)end
    local state=combine(group)
    if state.state=="INTERRUPTED"then api.Stop(state.reason)
    elseif state.state=="FINISHED"then counterLast=state;group=nil end
   end
   api.AdvanceCompletedKickAction=function()
    if not group then return normalAdvance()end
    api.kickHandoffPending=false
    for _,child in ipairs(group.children)do if child.kickHandoffPending then child.AdvanceCompletedKickAction()end end
    if group then
     local state=combine(group)
     if state.state=="INTERRUPTED"then api.Stop(state.reason)
     elseif state.state=="FINISHED"then counterLast=state;group=nil end
    end
   end
   api.Snapshot=function()
    local snapshot=normalSnapshot()
    if group or counterLast then
     snapshot.counterDiagnostic=true;snapshot.transformOverridesOmitted=true;snapshot.actualYaw="UNKNOWN_NOT_QUERIED"
     snapshot.nativeContinuityVerified=false;snapshot.motionProfile="counter-phase-local-no-overrides"
     snapshot.active=group and combine(group)or nil;snapshot.last=counterLast
    end
    return snapshot
   end
  end
