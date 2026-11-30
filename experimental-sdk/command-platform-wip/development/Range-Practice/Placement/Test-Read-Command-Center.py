"""Offline Lua 5.1 contract tests. No native game is opened or called."""
from pathlib import Path
import hashlib,json,sys
sys.stdout.reconfigure(encoding="utf-8")
H=Path(__file__).resolve().parent
sys.path.insert(0,r"G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/python-libs")
from lupa.lua51 import LuaRuntime
source=(H/"Read-Command-Center-Once.lua").read_text(encoding="utf-8")
before=hashlib.sha256(source.encode()).hexdigest()
lua=LuaRuntime(unpack_returned_tuples=True)
make=lua.eval(r"""function(source,c)
 local stats={nativeCalls=0,globalWrites=0,unapprovedCalls=0,requests={}}
 local env={type=type,pcall=pcall,tostring=tostring,math=math,ipairs=ipairs}
 env.vars={missionCode=c.mission or 30050,mbLayoutCode=c.layout or 3}
 if c.noContext then env.vars=nil end
 local function trap()
  return setmetatable({},{__index=function()
   return function()stats.unapprovedCalls=stats.unapprovedCalls+1;error("Unapproved native service")end
  end})
 end
 env.GameObject=trap();env.Gimmick=trap();env.MotherBaseStage=trap();env.DemoDaemon=trap()
 env.Fox=trap();env.io=trap();env.os=trap()
 local function object(values,isQuaternion)
  local v={}
  for i,k in ipairs({"X","Y","Z","W"})do
   local index=i
   if (isQuaternion or i<4) and not (c.missingW and k=="W") and not(c.missingX and not isQuaternion and k=="X") then
    v["Get"..k]=function()return values[index]end
   end
  end
  return v
 end
 local p=c.position or {1.25,-0.5,9}
 local q=c.quaternion or {0,0,0,1}
 if c.nanPosition then p={0/0,0,0}end
 if c.infinityQuaternion then q={0,math.huge,0,1}end
 if c.nilComponent then q={0,0,0}end
 env.mtbs_cluster={GetDemoCenter=function(cluster,plant)
  stats.nativeCalls=stats.nativeCalls+1
  stats.requests[#stats.requests+1]={cluster=cluster,plant=plant}
  if c.throwNative then error("fixture centre read failure")end
  return object(p,false),object(q,true)
 end}
 if c.noHelper then env.mtbs_cluster=nil end
 setmetatable(env,{__newindex=function()stats.globalWrites=stats.globalWrites+1;error("Global write")end})
 local chunk,err=loadstring(source,"private-command-center-sampler")
 assert(chunk,err);setfenv(chunk,env)
 local api=chunk()
 return api,stats,env
end""")
def tbl(v):return lua.table_from(v,recursive=True)
def plain(v):
 if hasattr(v,"items"):
  out={k:plain(x) for k,x in v.items()}
  if out and set(out)==set(range(1,len(out)+1)):return [out[i] for i in range(1,len(out)+1)]
  return out
 return v
rows=[]
def case(name,config,status,calls,enabled=True,after=None):
 api,stats,env=make(source,tbl(config))
 assert stats.nativeCalls==0 and stats.globalWrites==0
 actual=api.SampleOnce(tbl({"enableReadOnlyCenterSample":enabled}))
 result=plain(actual)
 assert result["status"]==status,(name,result)
 assert stats.nativeCalls==calls,(name,stats.nativeCalls)
 assert stats.globalWrites==stats.unapprovedCalls==0,name
 if calls:
  req=plain(stats.requests)
  assert req==[{"cluster":"Command","plant":"plnt0"}],req
 if after:after(result,env)
 if enabled:
  second=plain(api.SampleOnce(tbl({"enableReadOnlyCenterSample":True})))
  assert second["status"]=="ALREADY_CONSUMED" and stats.nativeCalls==calls
 else:
  second=plain(api.SampleOnce(tbl({"enableReadOnlyCenterSample":True})))
  assert second["status"]=="RAW_CENTER_CAPTURED_NOT_PLACEMENT_PROOF" and stats.nativeCalls==1
 assert stats.globalWrites==stats.unapprovedCalls==0
 rows.append({"case":name,"firstResult":result,"nativeCallsAtFirst":calls,"noGlobalOrUnapprovedNativeWrites":True,"secondResultStatus":second["status"],"mode":"OFFLINE_INSTRUMENTED_LUA51_FIXTURE"})
def positive(r,env):
 assert r["position"]=={"x":1.25,"y":-0.5,"z":9}
 assert r["rotationQuaternion"]=={"x":0,"y":0,"z":0,"w":1}
 assert r["rawComponentsPreserved"] and not r["quaternionNormalized"] and not r["worldPlacementResolved"]
case("raw-vector3-quat",{},"RAW_CENTER_CAPTURED_NOT_PLACEMENT_PROOF",1,after=positive)
case("raw-90degree-quaternion",{"quaternion":[0,2**-0.5,0,2**-0.5]},"RAW_CENTER_CAPTURED_NOT_PLACEMENT_PROOF",1)
case("disabled-does-not-call-or-consume",{},"NOT_ENABLED",0,enabled=False)
case("wrong-mission-no-call",{"mission":30051},"CONTEXT_NOT_ACCEPTED",0)
case("wrong-layout-no-call",{"layout":2},"CONTEXT_NOT_ACCEPTED",0)
case("missing-context-no-call",{"noContext":True},"CONTEXT_NOT_ACCEPTED",0)
case("invalid-context-no-call",{"mission":"30050"},"CONTEXT_NOT_ACCEPTED",0)
case("missing-helper-no-call",{"noHelper":True},"CONTEXT_NOT_ACCEPTED",0)
case("native-error-no-retry",{"throwNative":True},"CENTER_READ_ERROR",1)
case("missing-quaternion-w-no-retry",{"missingW":True},"CENTER_RESULT_TYPE_ERROR",1)
case("nil-quaternion-component",{"nilComponent":True},"CENTER_RESULT_INVALID",1)
case("nonfinite-position",{"nanPosition":True},"CENTER_RESULT_INVALID",1)
case("nonfinite-quaternion",{"infinityQuaternion":True},"CENTER_RESULT_INVALID",1)
case("zero-quaternion",{"quaternion":[0,0,0,0]},"CENTER_RESULT_INVALID",1)
def scaled(r,env):
 assert r["rotationQuaternion"]["w"]==2 and r["quaternionNormSquared"]==4
 assert r["quaternionNormError"]==1 and not r["quaternionNormalized"] and not r["worldPlacementResolved"]
case("nonunit-raw-preserved-no-normalization",{"quaternion":[0,0,0,2]},"RAW_CENTER_CAPTURED_NOT_PLACEMENT_PROOF",1,after=scaled)
case("missing-position-getter",{"missingX":True},"CENTER_RESULT_TYPE_ERROR",1)
for forbidden in ("SendCommand","SetOffsetPosition","SetDemoTransform","loadfile","dofile","require("):
 assert forbidden not in source,forbidden
assert hashlib.sha256((H/"Read-Command-Center-Once.lua").read_bytes()).hexdigest()==before
report={"status":"PASSED_PRIVATE_READONLY_CENTER_SAMPLER_LUA51","caseCount":len(rows),"cases":rows,"source":{"path":str(H/"Read-Command-Center-Once.lua"),"bytes":len(source.encode()),"sha256":before},"nativeGameCalls":0,"offlineCallsAreInstrumentedFakes":True,"nativeOrGameProcessStarted":False,"callbackRegistered":False,"installerOrArchiveChanged":False,"samplerSourceBeforeAfterExact":True}
with (H/"SAMPLER-OFFLINE-TESTS.PRIVATE.json").open("x",encoding="utf-8",newline="\n") as f:json.dump(report,f,indent=2);f.write("\n")
print(json.dumps({"status":report["status"],"cases":len(rows),"sourceSha256":before,"reportSha256":hashlib.sha256((H/"SAMPLER-OFFLINE-TESTS.PRIVATE.json").read_bytes()).hexdigest()}))
