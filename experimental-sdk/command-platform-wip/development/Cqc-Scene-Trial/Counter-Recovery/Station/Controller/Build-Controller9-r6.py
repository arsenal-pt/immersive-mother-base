"""Focused source-only correction: one cohort-owned message listener.
Replays R5's reviewed source on fresh private copies, preserving its RED packet.
"""
from pathlib import Path
import hashlib, json, difflib
CASE=Path(__file__).resolve().parent
BASE=CASE.parent/'imb-cqc-return-20261118/kick-station-20261118/phase-controller/trial-r3'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def once(s,a,b):
    assert s.count(a)==1, ('anchor',a[:100],s.count(a))
    return s.replace(a,b,1)
def main():
    src=CASE/'candidate-r5'; dst=CASE/'candidate-r6'; dst.mkdir()
    assert sha(src/'core/GameDir/mod/nlab/NativeCqcTraining.lua')=='b2e705b5c5bb4441278a6a8a0f3ae4f23b9f846bc6b54e4efdc4887ab558ef32'
    for p in src.rglob('*.lua'):
        q=dst/p.relative_to(src);q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(p.read_bytes())
    p=dst/'core/GameDir/mod/nlab/NativeCqcTraining.lua'; old=p.read_text(encoding='utf-8-sig'); s=old
    s=once(s,' if counterChild then\n  local captured=assert(counterOptions.cohort)', ''' if counterChild then
  -- Only the cohort owns the real registry lease. Each pair closes its own handle.
  observer.Attach=function(registry,subscriptions)
   return assert(counterOptions.prepared).Listen(counterOptions.station,registry,subscriptions)
  end
  local captured=assert(counterOptions.cohort)''')
    s=once(s,'    result.cleanupComplete=allDone and allCleanup and not(g.stopErrors and #g.stopErrors>0)', '    result.cleanupComplete=allDone and allCleanup and g.sharedDetached==true and not(g.stopErrors and #g.stopErrors>0)')
    s=once(s,'    local ok,e=pcall(function()\n     -- Validate all four native identities', '''    g.subscriptions={};g.handles={};g.closed={};g.sharedDetached=false
    function g.Listen(slot,registry,subscriptions)
     assert(not g.listener and not g.handles[slot] and registry==InfMain.messageExecTable,"counter registry/handle changed")
     if g.registry then assert(g.registry==registry,"counter registry changed")else g.registry=registry end
     for _,subscription in ipairs(subscriptions)do g.subscriptions[#g.subscriptions+1]=subscription end
     local handle={}
     setmetatable(handle,{__index=function(_,key)
      if key=="handlerErrors"then return g.listener and g.listener.handlerErrors or 0 end
     end})
     function handle.Detach()
      if g.closed[slot]then return true end
      if g.listener then
       if InfMain.messageExecTable~=g.registry then return false,"message registry changed"end
       for _,entry in ipairs(g.listener.entries)do
        if entry.class[entry.message]~=entry.installed then return false,"message registry changed"end
       end
      end
      g.closed[slot]=true
      local allClosed=true
      for childSlot in pairs(g.handles)do if not g.closed[childSlot]then allClosed=false end end
      if allClosed then
       if g.listener then
        local ok,conflicts=g.listener.Detach();g.sharedDetached=ok
        return ok,conflicts
       else g.sharedDetached=true end
      end
      return true
     end
     g.handles[slot]=handle;return handle
    end
    local ok,e=pcall(function()
     -- Validate all four native identities''')
    # The local variable named pairs is the existing pair-planner module.
    s=once(s,'for childSlot in pairs(g.handles)do','for childSlot=1,#g.children do')
    s=once(s,'      child.Start({assert(byId[pair[1].id]),assert(byId[pair[2].id])},observations,2,false,true,"grounded_counter")\n     end\n    end)', '''      child.Start({assert(byId[pair[1].id]),assert(byId[pair[2].id])},observations,2,false,true,"grounded_counter")
     end
     assert(#g.children==2 and #g.subscriptions>0,"counter cohort listener incomplete")
     g.listener=observer.Attach(assert(g.registry),g.subscriptions)
    end)''')
    s=once(s,'    for _,child in ipairs(group.children)do child.Update(roster,observations)end', '''    for _,child in ipairs(group.children)do
     child.Update(roster,observations)
     local current=combine(group)
     if current.state=="INTERRUPTED"then api.Stop(current.reason);return end
    end''')
    s=once(s,'    for _,child in ipairs(group.children)do if child.kickHandoffPending then child.AdvanceCompletedKickAction()end end', '''    for _,child in ipairs(group.children)do
     if child.kickHandoffPending then child.AdvanceCompletedKickAction()end
     local current=combine(group)
     if current.state=="INTERRUPTED"then api.Stop(current.reason);return end
    end''')
    p.write_text(s,encoding='utf-8')
    (CASE/'CONTROLLER9-R6-vs-R5.diff').write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True),fromfile='candidate-r5/NativeCqcTraining.lua',tofile='candidate-r6/NativeCqcTraining.lua')),encoding='utf-8')
    diff=''
    for rel in ['nlab/NativeCqcTraining.lua','modules/NpcLife.lua']:
        a=BASE/'core/GameDir/mod'/rel;b=dst/'core/GameDir/mod'/rel
        diff+=''.join(difflib.unified_diff(a.read_text(encoding='utf-8-sig').splitlines(True),b.read_text(encoding='utf-8-sig').splitlines(True),fromfile='trial-r3/'+rel,tofile='candidate-r6/'+rel))
    (CASE/'CONTROLLER9-R6.diff').write_text(diff,encoding='utf-8')
    manifest={str(x.relative_to(dst)).replace('\\','/'):sha(x) for x in dst.rglob('*.lua')}
    assert len(manifest)==21
    (CASE/'SOURCE-MANIFEST-R6.PRIVATE.json').write_text(json.dumps({'files':manifest,'profileSHA256':sha(CASE/'profile/CounterPhaseProfile.lua'),'diagnosticOnly':True,'native':False},indent=2),encoding='utf-8')
    print('SOURCE_READY',sha(p))
if __name__=='__main__':main()
