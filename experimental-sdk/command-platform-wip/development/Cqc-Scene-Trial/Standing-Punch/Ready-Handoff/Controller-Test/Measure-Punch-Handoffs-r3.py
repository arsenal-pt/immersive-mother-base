"""Measure actual ordinary-controller request and callback wall times."""
import argparse,json
from pathlib import Path

def measure(path):
 x=json.loads(path.read_bytes());ledger=x['callbackLedger'];full=[r for r in ledger if r['scene']=='punch_counter' and not r['hold']]
 assert len(full)==16 and len({r['command'] for r in full})==16
 rows=[]
 for station in (1,2):
  for round in (1,2,3):
   old=[r for r in full if r['slot']==station and r['ordinal']==round];new=[r for r in full if r['slot']==station and r['ordinal']==round+1]
   assert len(old)==len(new)==2 and all('firstDeliveredAt' in r for r in old)
   ended=max(r['firstDeliveredAt'] for r in old);sent=min(r['issuedAt'] for r in new)
   holds=[r for r in ledger if r['scene']=='punch_counter' and r['hold'] and r['slot']==station and ended-1e-7<=r['issuedAt']<=sent]
   rows.append({'station':station,'fromRound':round,'toRound':round+1,'pairLastRealCallback':ended,'nextFullAt':sent,'callbackToNextFullSeconds':sent-ended,
    'nextHoldCount':len(holds),'holdAt':min((r['issuedAt'] for r in holds),default=None),'holdAcknowledgedAt':max((r.get('firstDeliveredAt',0) for r in holds),default=None),
    'previous':[{k:r.get(k) for k in ('id','command','path','issuedAt','nominalDue','firstDeliveredAt','startPos','startRot')} for r in old],
    'next':[{k:r.get(k) for k in ('id','command','path','issuedAt','startPos','startRot')} for r in new]})
 return {'native':False,'scenario':x['scenario'],'updateCadence':x['updateCadence'],'handoffs':rows,'maximumCallbackToNextFullSeconds':max(r['callbackToNextFullSeconds'] for r in rows),
  'minimumCallbackToNextFullSeconds':min(r['callbackToNextFullSeconds'] for r in rows),'fourClassesComplete':x['shift']['completedClasses']==4}
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('raw',type=Path);a.add_argument('--maximum-delay',type=float);a.add_argument('--out',type=Path);q=a.parse_args();r=measure(q.raw)
 if q.out:
  with q.out.open('x',encoding='utf-8') as f:json.dump(r,f,indent=2)
 print(json.dumps({'maximum':r['maximumCallbackToNextFullSeconds'],'minimum':r['minimumCallbackToNextFullSeconds'],'handoffs':[{k:v for k,v in x.items() if k not in ('previous','next')} for x in r['handoffs']]},indent=2))
 if q.maximum_delay is not None and r['maximumCallbackToNextFullSeconds']>q.maximum_delay:raise SystemExit('RED: avoidable on-mark hold/cadence exceeds one normal update')
