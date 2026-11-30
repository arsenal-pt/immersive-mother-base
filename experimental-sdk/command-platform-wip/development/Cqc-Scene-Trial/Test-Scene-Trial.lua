-- Uses the original four-actor fixture and routes the command through NpcLife.Command.
local readFile=io.open
io.open=function() return nil end
local life=assert(loadstring(read_adapter(),"@NpcLife.lua"))()
io.open=readFile
local function bind(fn,name,value)
 for index=1,64 do
  local key=debug.getupvalue(fn,index)
  if key==name then debug.setupvalue(fn,index,value);return end
  if not key then break end
 end
 error("missing fixture dependency "..name)
end
bind(life.Command,"initialize",function()return true end)
bind(life.Command,"world",world)
bind(life.Command,"registryApi",{Collect=function()return roster,observations() end})
bind(life.Command,"cqcTraining",api)
assert(not pcall(api.Start,roster,observations(),6,false,true,"arm_check"))
assert(not pcall(api.Start,roster,observations(),4,false,false,"arm_check"))
assert(not pcall(api.Start,roster,observations(),4,true,true,"arm_check"))
life.Command("cqc_arm_check",now)
assert(api.Snapshot().active.rehearsal=="arm_check")
local crest="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010060_dd_"
local function listener(id)
 local group=InfMain.messageExecTable[hash("GameObject")]
 local ch=group and group[hash("SpecialActionEnd")]
 return ch and ch.sender[id]
end
local sceneDispatched,missingMessage,afterEnds=0,nil,nil
local function recordFor(id,command)
 for i=#records,1,-1 do
  local row=records[i]
  if row.id==id and hash(row.name)==command then return row end
 end
end
for step=1,1800 do
 now=step/8
 for i=#pending,1,-1 do
  local msg=pending[i]
  if msg.due<=now then
   table.remove(pending,i)
   local cb=listener(msg.id)
   local row=assert(recordFor(msg.id,msg.command))
   local contact=row.path:sub(1,#crest)==crest
   if cb and contact then
    sceneDispatched=sceneDispatched+1
    cb(msg.id,0,msg.command+1)
    cb(msg.id+100,0,msg.command)
    if scenario=="cancel" and sceneDispatched==2 then
     life.Command("cqc_stop",now)
    elseif scenario=="identity_change" and sceneDispatched==2 then
     actors[msg.id].staff=9999
     cb(msg.id,0,msg.command)
    elseif (scenario=="missing" or scenario=="late") and msg.id==4 then
     missingMessage=msg
    else
     cb(msg.id,0,msg.command)
     cb(msg.id,0,msg.command)
    end
   elseif cb then
    cb(msg.id,0,msg.command)
   end
  end
 end
 local pre=api.Snapshot().active
 if pre and scenario=="late" and missingMessage and now>=pre.phaseDeadline then
  local before=#pre.sceneEnds
  listener(missingMessage.id)(missingMessage.id,0,missingMessage.command)
  afterEnds=#api.Snapshot().active.sceneEnds
  assert(afterEnds==before and before==3,"late end was credited")
  missingMessage=nil
 end
 Core.Step(world,now,now,observations())
 api.Update(roster,observations())
 if not api.Snapshot().active then break end
end
local last=assert(api.Snapshot().last,"rehearsal is still active")
assert(last.rehearsal and last.rehearsal.technique=="arm_check")
if scenario=="complete" then
 assert(last.state=="FINISHED" and last.reason=="rehearsal complete" and last.rehearsal.finished)
 assert(last.completedRounds==1 and last.completedCycles==0,"single rehearsal credited as a repeat")
 assert(#last.rehearsal.ends==4 and sceneDispatched==4)
 local seen,roles,prep={}, {}, {}
 for _,row in ipairs(records)do
  if row.name:find(":align:",1,true) then prep[row.id]=row end
  if row.path==proof.receiverPath or row.path==proof.techniquePath or row.path==proof.recoveryPath then
   error("legacy role or prone recovery entered standing arm drill")
  end
 end
 for _,e in ipairs(last.rehearsal.ends)do
  assert(not seen[e.id] and e.staff==100+e.id and e.identity=="staff-"..e.id)
  assert(e.receivedAt>e.sentAt and e.path==crest..(e.role=="initiator" and "check" or "feed")..".gani")
  seen[e.id]=true
  roles[e.slot]=roles[e.slot] or {};roles[e.slot][e.role]=e
 end
 local function near(a,b)assert(math.abs(a-b)<1e-7,"registration or heading mismatch")end
 for slot=1,2 do
  local left,right=roles[slot].initiator,roles[slot].receiver
  local check,feed=recordFor(left.id,left.commandId),recordFor(right.id,right.commandId)
  local wanted=expected_marks[slot]
  near(check.angle,wanted.yaw);near(feed.angle,wanted.yaw)
  near(check.x,wanted.xa);near(check.z,wanted.za);near(feed.x,check.x);near(feed.z,check.z)
  near(prep[left.id].x,wanted.xa);near(prep[left.id].z,wanted.za)
  near(prep[right.id].x,wanted.xb);near(prep[right.id].z,wanted.zb)
  near(prep[left.id].angle,wanted.headingA);near(prep[right.id].angle,wanted.headingB)
 end
else
 assert(last.state=="INTERRUPTED" and not last.rehearsal.finished and last.completedRounds==0)
 if scenario=="cancel" then assert(last.reason=="manual cancellation")
 elseif scenario=="identity_change" then assert(not last.cleanupComplete,"replacement actor was treated as the owned soldier")
 else assert(last.reason=="phase deadline" and #last.rehearsal.ends==3)end
 if scenario=="late" then assert(afterEnds==3)end
end
for id=1,4 do
 if actors[id].staff==100+id then
  assert(not actors[id].unarmed and not info[id].activityOwner and not world.actors[id].activityOwner)
 end
end
return {state=last.state, reason=last.reason, ends=#last.rehearsal.ends, rounds=last.completedRounds,
 cycles=last.completedCycles, cleanup=last.cleanupComplete, receivedSceneMotions=sceneDispatched}
