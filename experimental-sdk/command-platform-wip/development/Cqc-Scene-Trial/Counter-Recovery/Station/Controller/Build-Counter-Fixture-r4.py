"""Adds bounded observer-conflict, same-clock restart and normal-route checks."""
from pathlib import Path
CASE=Path(__file__).resolve().parent
def once(s,a,b):
    assert s.count(a)==1,(a[:80],s.count(a));return s.replace(a,b,1)
def main():
    py=(CASE/'Test-Counter-Station-r3.py').read_text(encoding='utf-8-sig')
    py=once(py,"'wrong_alias','foreign_activity']","'wrong_alias','foreign_activity','registry_changed']")
    (CASE/'Test-Counter-Station-r4.py').write_text(py,encoding='utf-8')
    s=(CASE/'Test-Counter-Station-r3.lua').read_text(encoding='utf-8-sig')
    s=once(s,'local fault,foreignAt','local fault,foreignAt,foreignRegistry')
    s=once(s,' if scenario=="cancel_return"then', ''' if scenario=="registry_changed"and not foreignRegistry then
  local row=prior[1]
  if row and row.index==2 and now>=row.issued+.5 then
   foreignRegistry={sender={}}
   InfMain.messageExecTable[hash("GameObject")][hash("SpecialActionEnd")]=foreignRegistry
   life.Command("cqc_stop",now);break
  end
 end
 if scenario=="cancel_return"then''')
    s=once(s,' if scenario=="foreign_owner"then assert(info[4].activityOwner=="foreign-owner"and #foreignWrites==0 and not last.cleanupComplete)end', ''' if scenario=="foreign_owner"then assert(info[4].activityOwner=="foreign-owner"and #foreignWrites==0 and not last.cleanupComplete)end
 if scenario=="registry_changed"then
  assert(foreignRegistry and InfMain.messageExecTable[hash("GameObject")][hash("SpecialActionEnd")]==foreignRegistry)
  assert(not last.cleanupComplete,"foreign registry cleanup falsely claimed")
 end''')
    s=once(s,'local bases={}','''local extra={}
if scenario=="animated_endpoint"then
 -- Start a second campaign at exactly the same clock, then deliver an old ID.
 local priorEpoch=last.epoch
 local oldRow;for _,row in pairs(played)do if not row.hold then oldRow=row;break end end
 GameObject.SendCommand=original;soldiers.ApplyLifeAction=move
 assert(api.Start(roster,observations(),4,false,true,"grounded_counter"))
 local nextState=assert(api.Snapshot().active)
 assert(nextState.epoch~=priorEpoch,"same-clock campaign epoch reused")
 local acceptedBefore=#nextState.sceneEnds
 handler(oldRow.id)(oldRow.id,0,oldRow.command)
 assert(#api.Snapshot().active.sceneEnds==acceptedBefore,"previous campaign callback accepted")
 assert(api.Stop("restart fixture complete"))
 assert(world.externalActivities==0 and api.Snapshot().last.cleanupComplete)
 extra.sameClockRestart=true;extra.oldCampaignIgnored=true;extra.restartCleanup=true
 -- Existing normal admission still uses the unchanged ordinary implementation.
 assert(api.Start(roster,observations(),4,false,true))
 assert(not api.Snapshot().counterDiagnostic and api.Snapshot().active)
 api.Stop("normal regression complete")
 assert(world.externalActivities==0 and api.Snapshot().last.cleanupComplete)
 extra.normalAfterCounter=true
end
local bases={}''')
    s=once(s,' visualResetModel=hiddenReset,logicalCompletionDoesNotProveVisual=hiddenReset,terminal=last}', ' visualResetModel=hiddenReset,logicalCompletionDoesNotProveVisual=hiddenReset,extraRegressions=extra,terminal=last}')
    (CASE/'Test-Counter-Station-r4.lua').write_text(s,encoding='utf-8')
if __name__=='__main__':main()
