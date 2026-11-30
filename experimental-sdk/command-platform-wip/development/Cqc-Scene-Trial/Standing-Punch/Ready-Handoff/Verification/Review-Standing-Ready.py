"""Review actual command, mark and role evidence for a completed standing CQC station."""
import hashlib
import math
from pathlib import Path
import runpy


shared=Path(__file__).with_name('Review-Actor-Local-Punch.py')
if hashlib.sha256(shared.read_bytes()).hexdigest()!='98b598aed0f3222493ccfb0b1c0d74b0239f518c3e1ab57d9b3db8bddf14cafc':
    raise ValueError('The actor-local station geometry verifier differs')
old=runpy.run_path(str(shared))
finite=old['finite_number'];point=old['point'];error=old['point_error']
EPS=old['GEOMETRY_EPSILON'];STEM=old['SOURCE_STEM']


def need(condition,message):
    if not condition:raise ValueError(message)


def seat_same(a,b):
    return max(error(a,b))<=EPS


def command_id(x):
    return type(x) is int and 0<=x<=0xffffffff


def person(row):
    return row['id'],row['staff'],row['identity']


def verify_mark(record, target, previous_end, current):
    need(record.get('kind')=='completed_round_at_own_mark','Wrong direct mark admission')
    observed=point(record,'reportedPosition')
    need(seat_same(point(record,'physicalMark'),target),'A direct swap changed its physical mark')
    h,v=error(observed,target)
    need(h<=.005+EPS and v<=.01+EPS,'A direct swap started away from its mark')
    need(finite(record.get('horizontalError')) and finite(record.get('verticalError'))
         and abs(record['horizontalError']-h)<=EPS and abs(record['verticalError']-v)<=EPS,'Invalid measured mark errors')
    need(type(record.get('updateSerial')) is int and record['updateSerial']>0,'Missing ordinary update identity')
    t=record.get('observedAt')
    need(finite(t) and previous_end['receivedAt']<=t<=current['sentAt'],'The direct mark observation was stale')
    return h,v


def verify_direct(swap, start, previous):
    need(swap.get('kind')=='direct_completed_round' and not swap.get('walkedReturn'),
         'A direct swap cannot claim an ordinary walking correction')
    need(all(start.get(k) is None for k in ('holdCommandId','holdPath','holdEndReceivedAt'))
         and all(swap.get(k) is None for k in ('holdCommandId','holdPath','holdEndReceivedAt','holdAnchor')),
         'A direct continuation cannot claim a matched hold')
    need(start['motionRequests']==previous['motionRequests']+1,'A direct swap issued an extra or missing action')
    need(start['priorEndCommandId']==previous['commandId'] and start['priorEndPath']==previous['path']
         and start['priorEndReceivedAt']==previous['receivedAt'],'A direct swap used another completion')
    need(seat_same(point(start,'priorEndPosition'),point(previous,'sourceTerminal')),
         'The direct swap previous end position changed')
    mark=start['markAdmission']
    need(swap.get('commandId') is None and swap['priorEndCommandId']==previous['commandId']
         and swap['priorEndReceivedAt']==previous['receivedAt'] and swap['markAdmission']==mark,
         'The direct arrival is not bound to the observed end and admission')
    departure=point(swap,'reportedStart')
    departure_error=error(departure,point(start,'anchor'))
    need(seat_same(point(swap,'requested'),point(start,'anchor'))
         and max(error(point(swap,'arrived'),point(mark,'reportedPosition')))<=.002+EPS
         and departure_error[0]<=.5+EPS and departure_error[1]<=.25+EPS
         and seat_same(point(swap,'previousAnimatedEnd'),point(previous,'sourceTerminal')),
         'The standing direct arrival has inconsistent position evidence')
    need(finite(swap.get('arrivedAt')) and previous['receivedAt']<=swap['arrivedAt']<=start['sentAt'],
         'Direct arrival time falls outside its role change')
    return verify_mark(mark,point(start,'anchor'),previous,start)


def verify_held(swap, start, previous, route, holds_seen, full_ids):
    role=start['role'];hid=start.get('holdCommandId')
    need(command_id(hid) and hid not in holds_seen and hid not in full_ids,'A matched hold reused a command ID')
    holds_seen.add(hid)
    need(start.get('holdPath')==STEM+old['HOLD_ROLES'][role]+'.gani','Unexpected matched hold path')
    ended=start.get('holdEndReceivedAt')
    need(finite(ended) and ended<=start['sentAt'],'The hold ended after the full animation started')
    if previous is None:return False
    need(swap.get('kind')!='direct_completed_round' and swap['commandId']==hid
         and swap.get('holdPath')==start['holdPath'],'Missing the next held role')
    need(previous['receivedAt']<=ended<=start['sentAt'],'Stale matched hold acknowledgment')
    need(start.get('walkedReturn')==swap.get('walkedReturn'),
         'The next motion must carry the same walking evidence as the return')
    walked=old['check_return_requests'](previous,start,swap,route)
    requested=point(swap,'requested');anchor=point(swap,'holdAnchor')
    need(seat_same(anchor,point(start,'anchor')) and seat_same(anchor,requested),'A held transition shifted the actor')
    need(abs(math.remainder(swap['holdHeading']-start['heading'],math.tau))<=EPS,'A held transition changed heading')
    need(seat_same(point(swap,'previousAnimatedEnd'),point(previous,'sourceTerminal')),
         'A held swap used another animation endpoint')
    need(max(error(point(swap,'previousAnimatedEnd'),requested))<=old['RETURN_SEAM_LIMIT'],'The next mark does not meet the motion endpoint')
    need(finite(swap.get('arrivedAt')) and previous['receivedAt']<=swap['arrivedAt']<=start['sentAt'],'Invalid held arrival time')
    need(max(error(point(swap,'arrived'),requested))<=old['HOLD_ARRIVAL_LIMIT'],'The held soldier missed the arrival mark')
    return walked


def terminal_evidence(last, technique, epoch, controller=None, *, local_pair=False):
    need(local_pair and technique=='punch_counter' and controller==old['WALKED_CONTROLLER'],'Wrong station or controller')
    need(last.get('epoch')==epoch and last.get('state')=='FINISHED' and last.get('cleanupComplete') is True
         and last.get('reason')=='rehearsal complete' and (last.get('completedRounds'),last.get('completedCycles'))==(4,2),'Incomplete standing drill')
    tr=last['rehearsal'];station=last['station']
    need(station in (1,2) and tr['technique']==technique and tr['finished'] and not tr.get('openingEnds')
         and not tr.get('replyEnds'),'Unexpected standing class evidence')
    starts={(r['round'],r['id']):r for r in tr['continuousStarts']}
    ends={(r['round'],r['id']):r for r in tr['ends']}
    returns={(r['round'],r['id']):r for r in tr['returns']}
    need(len(tr['continuousStarts'])==len(starts)==len(tr['ends'])==len(ends)==8 and set(starts)==set(ends),'Missing or duplicate full commands')
    need(len(tr['returns'])==len(returns)==6 and set(returns)=={k for k in starts if k[0]>1},'Missing or duplicate role swaps')
    ids={i for _,i in starts}
    need(len(ids)==2 and set(starts)=={(j,i) for j in range(1,5) for i in ids},'Wrong standing roster')
    roster={i:person(starts[1,i]) for i in ids}
    need(all(len({v[j] for v in roster.values()})==2 for j in (0,1,2)),'The two soldiers share an identity')
    first_role={i:starts[1,i]['role'] for i in ids}
    original={i:point(starts[1,i],'anchor') for i in ids}
    full_ids={r['commandId'] for r in starts.values()}
    need(len(full_ids)==8 and all(command_id(k) for k in full_ids),'Missing or duplicated full motion identity')
    holds=set();durations=[];direct=walked=0
    for rnd in range(1,5):
        pair={}
        for i in ids:
            s=starts[rnd,i];end=ends[rnd,i];target=point(s,'anchor');role=s['role']
            need(person(s)==person(end)==roster[i] and s['slot']==end['slot']==1 and s['epoch']==end['epoch']==epoch,'A soldier changed staff, epoch or station')
            need(role in old['CONTINUOUS_ROLES'] and role not in pair and s['path']==STEM+old['CONTINUOUS_ROLES'][role]+'.gani','Wrong role motion')
            need(all(s[k]==end[k] for k in ('commandId','path','sentAt','role','motionRequests')) and type(s['motionRequests']) is int and s['motionRequests']>0,'A new action interrupted the full motion')
            need((s['frames'],s['startFrame'],s['interpFrame'])==(304,0,0),'The full forward clip is required')
            start_t=s['sentAt'];finish_t=end['receivedAt'];deadline=s['phaseDeadline'];elapsed=finish_t-start_t
            need(all(finite(t) for t in (start_t,finish_t,deadline,s['heading'])) and elapsed>=304/old['AUTHORED_FPS']-old['ADAPTER_UPDATE_SECONDS']
                 and start_t<finish_t<deadline<=start_t+12+EPS,'Invalid standing phase window')
            durations.append(elapsed)
            need(end.get('positionBasis') in ('source_terminal','role_entry','common_origin') and finite(end['horizontalError'])
                 and 0<=end['horizontalError']<=.200001,'Missing full-motion end observation')
            point(end,'reportedPosition')
            lx,ly,lz=old['LOCAL_END'][role];c,sn=math.cos(s['heading']),math.sin(s['heading'])
            x,y,z=target;expected=(x+c*lx+sn*lz,y+ly,z-sn*lx+c*lz)
            need(seat_same(expected,point(end,'sourceTerminal')) and seat_same(original[i],target),'A full motion changed its physical side or packed endpoint')
            prev=ends.get((rnd-1,i));row=returns.get((rnd,i))
            if prev is not None:
                need(prev['role']!=role and person(row)==roster[i] and row['slot']==1 and row.get('epoch',epoch)==epoch,'Partners did not exchange roles on their own marks')
            kind=s.get('admissionKind')
            if kind=='completed_round_at_own_mark':
                need(prev is not None,'A first motion requires a real initial hold')
                verify_direct(row,s,prev);direct+=1
            else:
                need(kind=='real_matched_hold_end','Unknown standing start admission')
                walked+=int(verify_held(row,s,prev,old['WALK_ROUTES'][station][first_role[i]],holds,full_ids))
            pair[role]=s
        a,b=pair['initiator'],pair['receiver']
        old['check_walked_marks'](point(a,'anchor'),point(b,'anchor'),a['heading'],b['heading'])
        need(abs(a['sentAt']-b['sentAt'])<=old['ADAPTER_UPDATE_SECONDS'] and a['phaseDeadline']==b['phaseDeadline'],'Partners started on different updates or deadlines')
    return dict(people=2,stations=1,rounds=4,cycles=2,distinctRoleEnds=8,verifiedSwapArrivals=len(returns),
                realMatchedHolds=len(holds),directRoleHandoffs=direct,witnessedReturnRoutes=walked,
                continuousRoleStarts=8,continuousRoleEnds=8,framesPerRole=304,minimumObservedPlaySeconds=min(durations),
                maximumObservedPlaySeconds=max(durations),verifiedUnchangedControllerRequests=8,visualReview='pending')
