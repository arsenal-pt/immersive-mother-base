-- Public normal IH callbacks and fake native Gimmick boundary only.
local now,broken,quest=0,false,nil
local queryMode,resetMode="normal","normal"
local requests,queries={},{}
local normal=true
local stage={cluster=0,layout=3,loading=false,activating=false}
vars={missionCode=30050};gvars={usingNormalMissionSlot=true}
mvars={mis_missionStateIsNotInGame=false}
InfCore={StrCode32=function(s)if s=="GameObject"then return 101 elseif s=="BreakGimmick"then return 202 end;error("unexpected hash name")end}
Time={GetRawElapsedTimeSinceStartUp=function()return now end}
MotherBaseStage={GetCurrentCluster=function()return stage.cluster end,GetCurrentLayout=function()return stage.layout end,
 IsLoading=function()return stage.loading end,IsActivating=function()return stage.activating end}
TppQuest={GetCurrentQuestName=function()if quest=="THROW"then error("query failed")end;return quest end}
TppGameObject={GAME_OBJECT_TYPE_IMPORTANT_BREAKABLE=888}
GameObject={NULL_ID=-1,GetTypeIndex=function(id)if id==100 or id==200 then return 888 elseif id==300 then return 777 end;error("unknown object")end}
Gimmick={IsBrokenGimmick=function(kind,locator,dataset,live)
 assert(kind==888 and locator==donorLocator and dataset==donorDataset and live==1,"wrong broken-state identity")
 queries[#queries+1]={at=now,kind=kind,locator=locator,dataset=dataset,live=live}
 if queryMode=="throw"then error("broken query failed")elseif queryMode=="unknown"then return nil end
 return broken
end,ResetGimmick=function(kind,locator,dataset)
 assert(kind==888 and locator==donorLocator and dataset==donorDataset,"cross-target reset")
 requests[#requests+1]={at=now,kind=kind,locator=locator,dataset=dataset}
 if resetMode=="throw"then error("reset failed")elseif resetMode=="false"then return false end
 -- Native state is changed only by a later explicit modeled engine observation.
 return nil
end}
local mod=assert(loadstring(moduleSource,"@Owned-Range-Board.lua"))()

-- Execute the unchanged pinned registrar and full dispatcher, with native services modeled.
local online,resend=false,1
mod.name="NlabOwnedRangeBoard"
InfModules={mod}
InfMain={IsOnlineMission=function()return online end}
InfCore.LogFlow=function()end
InfCore.debugMode=false
InfCore.PCallDebug=function(fn,...)
 local ok,value=pcall(fn,...)
 if not ok then error(value,0)end
 return value
end
Tpp={_requireList={},DoMessage=function()error("unexpected merged Messages call")end}
TppMission={CheckMessageOption=function()return true end}
TppDefine={MESSAGE_GENERATION={},DEFAULT_MESSAGE_GENERATION=1}
Mission={ON_MESSAGE_RESULT_RESEND="RESEND",GetCurrentMessageResendCount=function()return resend end}
local wrapper="local this={}\nlocal onMessageTable,onMessageTableSize,messageExecTable,messageExecTableSize\nlocal GetCurrentMessageResendCount=Mission.GetCurrentMessageResendCount\n"..registrationSource..dispatchSource.."\nreturn this"
local normalDispatcher=assert(loadstring(wrapper,"@Pinned-TppMain-Dispatch.lua"))()
normalDispatcher.SetMessageFunction({})

local function tick(t,checks)
 now=t;mod.Update(checks or{inGame=true,missionCanStart=true},now)
end
local function event(t,object,locator,dataset,sender,message)
 now=t;return normalDispatcher.OnMessage({},sender or 101,message or 202,object or 100,locator or 0x26d7f8b3,dataset or 0xf8f3d94b,999)
end
local function snap()return mod.Snapshot()end
mod.Init();tick(0)
if scenario=="normal"then
 assert(snap().state=="READY","expected an independently observed unbroken board")
 broken=true;event(.2);event(.25);event(.3)
 tick(1.19);assert(#requests==0,"visible down interval skipped")
 tick(1.2);assert(#requests==1 and snap().state=="WAIT_CLEAR","reset not requested once after down interval")
 event(1.21);tick(1.3);assert(#requests==1 and snap().confirmedClears==0,"request treated as clear")
 broken=false;tick(1.4);assert(snap().state=="READY" and snap().confirmedClears==1)
 broken=true;event(2);event(2.1);tick(2.99);assert(#requests==1)
 tick(3);assert(#requests==2);event(3.01)
 broken=false;tick(3.2)
 local s=snap();assert(s.confirmedBreaks==2 and s.resetRequests==2 and s.confirmedClears==2 and s.state=="READY")
 assert(requests[1].at==1.2 and requests[2].at==3)
 assert(s.shooterAttribution=="NOT_ESTABLISHED")
 return{scenario=scenario,status="PASS",snapshot=s,requests=requests,queryCount=#queries,native=false}
end

local handled=true
if scenario=="cross_target"then
 broken=true
 event(.2,200,0x26d7f8b4);event(.3,100,nil,0xf8f3d94c)
 event(.4,100,0xc817711b,0xde55259e);event(.5,300)
 event(.7,100,nil,nil,999);event(.8,100,nil,nil,nil,999)
 event(.9,100,0x26d7f8b3+.5);tick(2)
 assert(#requests==0 and snap().confirmedBreaks==0,"foreign event affected own board")
 assert(snap().state=="READY","ignored event disabled the healthy controller")
 event(2.1);tick(3.1);broken=false;tick(3.3)
 assert(#requests==1 and snap().confirmedClears==1,"valid own event failed after foreign controls")
elseif scenario=="null_object"then
 broken=true;event(.2,-1);tick(2)
 assert(#requests==0 and snap().confirmedBreaks==0)
elseif scenario=="not_broken"then
 event(.2);tick(2);assert(#requests==0 and snap().confirmedBreaks==0)
 broken=true;tick(3);assert(#requests==0,"polled break without event caused reset")
elseif scenario=="unknown_state"or scenario=="query_error"then
 broken=true;queryMode=scenario=="unknown_state"and"unknown"or"throw";event(.2);tick(2)
 assert(#requests==0 and snap().state=="FAULT")
elseif scenario=="reset_false"or scenario=="reset_error"then
 broken=true;event(.2);resetMode=scenario=="reset_false"and"false"or"throw";tick(1.2)
 tick(8);event(8.1);broken=false;tick(8.2)
 assert(#requests==1 and snap().state=="FAULT"and snap().confirmedClears==0,"failed reset retried or credited")
elseif scenario=="late_clear"then
 broken=true;event(.2);tick(1.2);broken=false;tick(4.21);event(4.3)
 assert(#requests==1 and snap().state=="FAULT"and snap().confirmedClears==0,"late clear credited")
elseif scenario=="near_deadline_clear"then
 broken=true;event(.2);tick(1.2);broken=false;tick(4.19)
 assert(#requests==1 and snap().state=="READY"and snap().confirmedClears==1)
elseif scenario=="late_dispatch"then
 broken=true;event(.2);tick(3.21);tick(7)
 assert(#requests==0 and snap().state=="FAULT","stale down interval dispatched reset")
elseif scenario=="external_clear"then
 broken=true;event(.2);broken=false;tick(.5);tick(2)
 assert(#requests==0 and snap().state=="FAULT"and snap().confirmedClears==0)
elseif scenario=="clock_reverse"then
 broken=true;event(.2);event(.1);tick(5)
 assert(#requests==0 and snap().state=="FAULT")
elseif scenario=="unknown_clock"then
 Time.GetRawElapsedTimeSinceStartUp=function()return nil end
 broken=true;event(.2);assert(#requests==0 and snap().state=="FAULT")
elseif scenario=="signed_hashes"then
 broken=true;event(.2,100,0x26d7f8b3,0xf8f3d94b-4294967296);tick(1.2);broken=false;tick(1.4)
 assert(#requests==1 and snap().confirmedBreaks==1 and snap().confirmedClears==1)
elseif scenario=="unknown_type"then
 GameObject.GetTypeIndex=function()return nil end;broken=true;event(.2);tick(2)
 assert(#requests==0 and snap().confirmedBreaks==0)
elseif scenario=="unknown_enum"then
 TppGameObject.GAME_OBJECT_TYPE_IMPORTANT_BREAKABLE=nil;broken=true;event(.2);tick(2)
 assert(#requests==0 and snap().confirmedBreaks==0)
elseif scenario=="missing_event_api"then
 GameObject=nil;broken=true;event(.2);tick(2)
 assert(#requests==0 and snap().confirmedBreaks==0,"missing type API allowed reset")
elseif scenario=="unknown_message_hash"then
 InfCore.StrCode32=function()return nil end;broken=true;now=.2
 normalDispatcher.OnMessage({},nil,nil,100,0x26d7f8b3,0xf8f3d94b,999);tick(1.2)
 assert(#requests==0 and snap().confirmedBreaks==0,"unknown class/message hashes accepted")
elseif scenario=="lifecycle_cancel"then
 broken=true;event(.2);mod.OnAllocateTop();tick(1.2);event(1.3);mod.OnReload();tick(2)
 assert(#requests==0 and snap().confirmedClears==0 and snap().cancellations==1)
elseif scenario=="snapshot_isolation"then
 local s=snap();s.confirmedBreaks=999;s.binding.locator="not-owned";s.history[1].reason="altered"
 broken=true;event(.2);tick(1.2);broken=false;tick(1.4)
 assert(#requests==1 and snap().confirmedBreaks==1 and snap().binding.locator==donorLocator)
elseif scenario:sub(1,8)=="context_"then
 broken=true;event(.2)
 local kind=scenario:sub(9);local checks
 if kind=="quest"then quest="mtbs_q42010"
 elseif kind=="quest_error"then quest="THROW"
 elseif kind=="quest_api"then TppQuest.GetCurrentQuestName=nil
 elseif kind=="mission"then vars.missionCode=10010
 elseif kind=="slot"then gvars.usingNormalMissionSlot=false
 elseif kind=="cluster"then stage.cluster=1
 elseif kind=="layout"then stage.layout=4
 elseif kind=="loading"then stage.loading=true
 elseif kind=="activating"then stage.activating=true
 elseif kind=="missionstate"then mvars.mis_missionStateIsNotInGame=true
 elseif kind=="checks"then checks={inGame=false,missionCanStart=true}
 elseif kind=="canstart"then checks={inGame=true,missionCanStart=false}
 else error("unknown context case")end
 tick(.5,checks);assert(#requests==0 and snap().state=="OFF"and snap().cancellations==1)

elseif scenario=="ih_resend"then
 broken=true;resend=0
 assert(event(.2)=="RESEND"and snap().confirmedBreaks==0)
 resend=1;event(.25);tick(1.25);broken=false;tick(1.4)
 assert(#requests==1 and snap().confirmedClears==1)
elseif scenario=="ih_registration"then
 online=true;normalDispatcher.SetMessageFunction({});broken=true;event(.2);tick(2)
 assert(#requests==0 and snap().confirmedBreaks==0)
 online=false;normalDispatcher.SetMessageFunction({});event(2.2);tick(3.2);broken=false;tick(3.4)
 assert(#requests==1 and snap().confirmedClears==1)

else handled=false end
if handled then return{scenario=scenario,status="PASS",snapshot=snap(),requests=requests,queryCount=#queries,native=false}end

error("unknown scenario: "..tostring(scenario))
