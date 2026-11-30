"""Summarize the real baseline/candidate Lua executions; no new execution or pose solve."""
from pathlib import Path
import collections,hashlib,json,math,runpy
Q=Path(__file__).resolve().parent;N=Q.parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def pin(p):return {'path':str(p),'bytes':p.stat().st_size,'sha256':sha(p)}
def load(p):return json.loads(p.read_bytes())
def save(p,x):
 with p.open('x',encoding='utf-8',newline='\n')as f:json.dump(x,f,indent=2,allow_nan=False);f.write('\n')
def punch(x):return next(t['terminal'] for t in x['terminals'] if t['terminal'].get('rehearsal')=='punch_counter')
def shape(raw):
 t=punch(raw);starts=t['continuousStarts'];ends=t['sceneEnds'];returns=t['sceneReturns']
 assert len(starts)==len(ends)==16 and len({r['commandId'] for r in starts})==16
 endmap={(e['id'],e['round']):e for e in ends};retmap={(r['id'],r['round']):r for r in returns}
 direct=held=walks=0;maxxz=0.
 for s in starts:
  end=endmap[(s['id'],s['round'])]
  assert end['commandId']==s['commandId'] and end['path']==s['path'] and end['motionRequests']==s['motionRequests']
  assert end['receivedAt']>=s['sentAt']+304/30-1e-7
  assert s['startFrame']==0 and s['interpFrame']==0 and s['phaseDeadline']==s['sentAt']+12
  if s['admissionKind']=='completed_round_at_own_mark':
   direct+=1;assert s['round']>1 and 'holdCommandId' not in s and 'holdPath' not in s and 'holdEndReceivedAt' not in s
   previous=endmap[(s['id'],s['round']-1)];r=retmap[(s['id'],s['round'])]
   assert s['priorEndCommandId']==previous['commandId'] and s['priorEndReceivedAt']==previous['receivedAt']
   assert s['priorEndPath']==previous['path'] and s['priorEndPosition']==previous['sourceTerminal']
   assert s['motionRequests']==previous['motionRequests']+1 and s['epoch']==previous['epoch'] and s['identity']==previous['identity'] and s['staff']==previous['staff']
   assert r['kind']=='direct_completed_round' and r['priorEndCommandId']==previous['commandId'] and r['priorEndReceivedAt']==previous['receivedAt']
   assert 'commandId' not in r and 'holdPath' not in r and 'walkedReturn' not in r
   m=s['markAdmission'];assert m['observedAt']==s['sentAt'] and m['horizontalError']<=.005 and abs(m['verticalError'])<=.01
   assert m==r['markAdmission'] and r['arrived']==m['reportedPosition'] and m['physicalMark']==s['anchor']
  else:
   held+=1;assert s['admissionKind']=='real_matched_hold_end' and s['holdCommandId'] and s['holdPath'] and s['holdEndReceivedAt']<=s['sentAt']
   led=[e for e in raw['callbackLedger'] if e['command']==s['holdCommandId']]
   assert len(led)==1 and led[0]['hold'] and led[0]['firstDeliveredAt']==s['holdEndReceivedAt']
   if s['round']>1:
    r=retmap[(s['id'],s['round'])];assert r['commandId']==s['holdCommandId'] and r['holdPath']==s['holdPath']
    if 'walkedReturn' in r:walks+=1;assert s['walkedReturn']==r['walkedReturn']
 for c in raw['commands']:
  if c.get('path','').endswith(('_drill_lead.gani','_drill_partner.gani')) and not c['disabled']:
   p,a=c['position'],c['startPos'];maxxz=max(maxxz,math.hypot(p['x']-a['x'],p['z']-a['z'])*1000)
 assert maxxz<1e-8
 assert not [c for c in raw['commands'] if c['id'] in ('Warp','SetPosition','SetRotation')]
 assert len(raw['prepareActivityCalls'])==0 and raw['fixtureDirectPerClassStartCalls']==0
 assert all(t['terminal']['state']=='FINISHED' and t['terminal']['cleanupComplete'] for t in raw['terminals'])
 for p in t['pairSessions']:assert p['last']['completedRounds']==4 and p['last']['completedCycles']==2 and p['last']['cleanupComplete']
 return {'fullStarts':16,'fullEnds':16,'directPriorFullEndAdmissions':direct,'realHoldEndAdmissions':held,'walkedActors':walks,'maximumRequestedHorizontalCorrectionMm':maxxz,
  'stations':[{'station':i+1,'rounds':p['last']['completedRounds'],'cycles':p['last']['completedCycles'],'cleanupComplete':p['last']['cleanupComplete']} for i,p in enumerate(t['pairSessions'])]}
def full_spatial(raw):
 rows=[]
 for r in raw['callbackLedger']:
  if not r['hold']:rows.append({k:r.get(k) for k in ('scene','slot','id','ordinal','path','frames','startPos','startRot','startFrame','interpFrame')})
 return sorted(rows,key=lambda r:(r['scene'],r['slot'],r['id'],r['ordinal']))
def mixed(raw):
 t=punch(raw);ends={(e['id'],e['round']):e for e in t['sceneEnds']};starts={(s['id'],s['round']):s for s in t['continuousStarts']};out=[]
 for r in t['sceneReturns']:
  if 'walkedReturn' not in r:continue
  w=r['walkedReturn'];actor=r['id'];round=r['round'];slot=r['slot']
  partner=next(s['id'] for s in t['continuousStarts'] if s['slot']==slot and s['round']==round and s['id']!=actor)
  prior=ends[(partner,round-1)];own=ends[(actor,round-1)];nxt=starts[(partner,round)]
  hold=next(e for e in raw['callbackLedger'] if e['command']==nxt['holdCommandId'])
  provider=[e for e in raw['providerEvents'] if e['actor']==actor and e['kind']=='move' and e['scene']=='punch_counter' and e['at']==w['issued']]
  assert len(provider)==1 and math.dist([w['from'][k] for k in 'xz'],[w['arrived'][k] for k in 'xz'])>.119999
  assert w['held']-w['issued']>=.5-1e-7 and hold['firstDeliveredAt']>=hold['issuedAt']+.2-1e-7
  out.append({'station':slot,'round':round,'walkingActor':actor,'positionedPartner':partner,'partnerPreviousRole':prior['role'],
   'partnerRealEndAt':prior['receivedAt'],'walkingActorRealEndAt':own['receivedAt'],'walkIssuedAt':w['issued'],
   'walkHeldAt':w['held'],'realHoldIssuedAt':hold['issuedAt'],'realHoldAcknowledgedAt':hold['firstDeliveredAt'],'nextFullAt':nxt['sentAt'],
   'route':w['route'],'routeDistanceMm':math.dist([w['from'][k] for k in 'xz'],[w['arrived'][k] for k in 'xz'])*1000,
   'positionedPartnerTotalWaitSeconds':nxt['sentAt']-prior['receivedAt'],
   'positionedPartnerPreviousEndPoseWaitSeconds':hold['issuedAt']-prior['receivedAt'],
   'positionedPartnerExplicitShortHoldSeconds':nxt['sentAt']-hold['issuedAt'],
   'routeIssuedToHoldSeconds':w['held']-w['issued'],'nativeFooting':'UNOBSERVED_MODELED_ROUTE'})
 return out
def main():
 out=Q/'final';out.mkdir(exist_ok=False)
 runs=load(Q/'comparison-r1/RUNS.PRIVATE.json');assert all(j['status']=='PASS' for j in runs['jobs'])
 source=load(Q/'CANDIDATE-SOURCE-R3.PRIVATE.json');assert source['controllerAfter']=='fca6a99cc96867f5640b47b3e5bfa9b08b7f99378270c5449518f3564e0ab353'
 candidate=Q/'candidate-r3/core/GameDir/mod';after={str(f.relative_to(candidate)).replace('\\','/'):sha(f) for f in candidate.rglob('*.lua')}
 assert after==source['after21'] and [k for k in after if after[k]!=source['before21'][k]]==['nlab/NativeCqcTraining.lua']
 measure=runpy.run_path(str(Q/'Measure-Punch-Handoffs-r3.py'))['measure']
 files={
  'base025':Q/'BASELINE-025.PRIVATE-normal.PRIVATE.json','candidate025':Q/'CANDIDATE-R3-025.PRIVATE-normal.PRIVATE.json',
  'base010':Q/'comparison-r1/base_010.PRIVATE-normal.PRIVATE.json','base050':Q/'comparison-r1/base_050.PRIVATE-normal.PRIVATE.json',
  'candidate010':Q/'comparison-r1/candidate_010.PRIVATE-normal.PRIVATE.json','candidate050':Q/'comparison-r1/candidate_050.PRIVATE-normal.PRIVATE.json',
  'baseEncoded':Q/'comparison-r1/base_encoded.PRIVATE-normal.PRIVATE.json','candidateEncoded':Q/'comparison-r1/candidate_encoded.PRIVATE-normal.PRIVATE.json'}
 timing={};raws={};checks={}
 for name,path in files.items():
  x=load(path);raws[name]=x;timing[name]=measure(path)
  if name.startswith('candidate'):checks[name]=shape(x)
 for a,b in [('base025','candidate025'),('base010','candidate010'),('base050','candidate050'),('baseEncoded','candidateEncoded')]:
  assert full_spatial(raws[a])==full_spatial(raws[b]),'spatial commands changed'
  assert timing[b]['maximumCallbackToNextFullSeconds']<=raws[b]['updateCadence']['ordinary']+1e-7
  assert all(r['nextHoldCount']==0 for r in timing[b]['handoffs'])
  assert timing[b]['maximumCallbackToNextFullSeconds']<timing[a]['maximumCallbackToNextFullSeconds']
 mixed_rows=[];positive_faults=[]
 for stem,model in [('candidate_faults','common_origin'),('candidate_encoded_faults','encoded_endpoint')]:
  packet=load(Q/('comparison-r1/'+stem+'.PRIVATE.json'));assert not packet['errors']
  for case,row in packet['cases'].items():
   path=Q/('comparison-r1/'+stem+'.PRIVATE-'+case+'.PRIVATE.json');x=load(path)
   if case.startswith('punch_') and x['expectedOutcome']=='FOUR_CLASSES_COMPLETE':
    positive_faults.append({'case':case,'model':model,'checks':shape(x),'raw':pin(path)})
   if case.startswith('punch_walked_'):
    mixed_rows.extend(dict(r,case=case,positionModel=model) for r in mixed(x))
 assert len(mixed_rows)==4
 for key in ('candidate025','candidateEncoded'):
  x=raws[key];cl=next(c for c in x['classes'] if c['scene']=='punch_counter')
  save(out/(key+'-PUNCH-GROUP.PRIVATE.json'),{'originalActive':cl['originalActive'],'last':punch(x),'raw':pin(files[key]),'native':False})
 report={'status':'PASSED_PRIVATE_ON_MARK_PUNCH_CONTINUATION_AND_WALKED_RECOVERY','writer':'CLOSED','native':False,
  'controllerSHA256':source['controllerAfter'],'baseControllerSHA256':source['controllerBefore'],'candidateMod':str(candidate),'unchangedOther20Lua':True,'candidate21LuaSHA256':after,
  'causalFinding':'restSeconds is zero. Original normal update arranged after its preparation block, then inserted a genuine six-interval static hold. Existing callback wakes remove the0.5s poll, but not those two steps.',
  'behavior':'Use the existing continuousRoleRounds session on punch only. Direct continuation requires two real prior ends and fresh ordinary readiness at each own mark; no setup hold or synthetic ACK. First arrivals and genuine walked correction retain actual hold/ACK, route/stability and ownership checks. No mutation inside message callbacks.',
  'timing':{k:{'ordinaryCadence':v['updateCadence']['ordinary'],'minimumCallbackToNextFullSeconds':v['minimumCallbackToNextFullSeconds'],'maximumCallbackToNextFullSeconds':v['maximumCallbackToNextFullSeconds'],'handoffs':[{k:r[k] for k in ('station','fromRound','toRound','pairLastRealCallback','nextFullAt','callbackToNextFullSeconds','nextHoldCount','holdAt','holdAcknowledgedAt')} for r in v['handoffs']]} for k,v in timing.items()},
  'normalChecks':checks,'positiveFaultChecks':positive_faults,'focusedExecution':runs,'mixedWalkedPartnerWaits':mixed_rows,
  'allFourClassesFullSpatialCommandsEqualToMatchingBaseline':True,'animationFramesAndNominalDurationsUnchanged':True,'playDeadlineSeconds':12,
  'rawNormalInputs':{k:pin(v) for k,v in files.items()},
  'evidenceSchemas':{'directStart':'admissionKind=completed_round_at_own_mark; priorEndCommandId/ReceivedAt/Path/Position; markAdmission includes physicalMark,reportedPosition,observedAt,updateSerial,horizontalError,verticalError. Hold fields ABSENT.',
   'directReturn':'kind=direct_completed_round, real prior end, requested/arrived physical mark and fresh markAdmission. No hold commandId,holdPath,walkedReturn.',
   'realHoldStart':'admissionKind=real_matched_hold_end; actual holdCommandId,holdPath,holdEndReceivedAt; walkedReturn only when an actual route was issued.',
   'walkedReturn':'Existing own route/from/arrived/issued/held plus true hold command and ACK, kind=walked_matched_hold; unmoved partner is paired_matched_hold.'},
  'limits':['All engine transforms, routes and callbacks are modeled; no native skeleton, collision, actual yaw or video is observed by this test.',
   'Fresh readiness retains the existing5mm XZ/10mm Y own-mark admission; all tested full startPos requests have exactly zero horizontal correction.',
   'Direct current-frame pose continuity reuses ROLE-FACING-BOUND.PRIVATE.json714476ace941d53838d10c94312998af513a6882f2be8a2dbd2316d4580b8774. No motion/skeleton/archive is decoded or edited.',
   'The positioned partner still waits at its actual previous endpoint during genuine off-mark walking. That distinct wait is reported, not hidden or called eliminated.',
   'No high-frequency callback dispatch was added. Callback→next full is bounded by the next ordinary update, so a coarse0.5s caller can still show a pause.',
   'Existing other-drill geometry/commands and shared muster/stop policy are preserved; normal-speed native review remains required.'],
  'sourceHistory':['First two timing readers confused plan round/ordinal fields; retained stderr. Correctedr3 measures actual ledger ordinals and real hold send times.',
   'The first source writer refused a whitespace anchor; the second private candidate failed Lua parse because its indentation helper removed a leading character. Both remain private rejected copies; R3 regenerated from untouched.22 and passes Lua5.1.'],
  'authoringSource':pin(Path(__file__)),'sourcePacket':pin(Q/'CANDIDATE-SOURCE-R3.PRIVATE.json')}
 save(out/'ORGANIC-PUNCH-REGRESSION.PRIVATE.json',report)
 print(json.dumps({'receipt':pin(out/'ORGANIC-PUNCH-REGRESSION.PRIVATE.json'),'timing':{k:[v['minimumCallbackToNextFullSeconds'],v['maximumCallbackToNextFullSeconds']]for k,v in timing.items()},'mixed':mixed_rows,'checks':checks},indent=2))
if __name__=='__main__':main()
