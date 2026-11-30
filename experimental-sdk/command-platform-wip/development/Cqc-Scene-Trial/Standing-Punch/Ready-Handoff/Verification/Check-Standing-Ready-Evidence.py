"""Exercise positive direct and walked handoffs and reject corrupted native evidence."""
import copy,json,runpy,sys
from pathlib import Path


def run(leaf,paths,dest):
    verify=runpy.run_path(str(leaf))['terminal_evidence']
    out=[]
    for path in paths:
        raw=json.loads(path.read_bytes())
        packet=next(row['terminal'] for row in raw['terminals'] if row['terminal']['rehearsal']=='punch_counter')
        for item in packet['pairSessions']:
            original=item['last']
            def check(case):
                return verify(case,'punch_counter',case['epoch'],'0.3.0-counter-no-overrides',local_pair=True)
            valid=check(original);failures={}
            direct_actor=next((x for x in original['rehearsal']['continuousStarts']
                               if x.get('admissionKind')=='completed_round_at_own_mark'),None)
            if direct_actor is not None:
                target=(direct_actor['round'],direct_actor['id'])
                for name in ('stale_previous_command','false_hold','role_changed','displaced_mark','extra_action',
                             'wrong_first_frame','wrong_pose_end','end_missing','different_staff','stale_mark',
                             'wrong_prior_path','wrong_direct_row','wrong_prior_pose'):
                    trial=copy.deepcopy(original);rows=trial['rehearsal'];key=lambda row:(row['round'],row['id'])==target
                    start=next(r for r in rows['continuousStarts'] if key(r));end=next(r for r in rows['ends'] if key(r))
                    swap=next(r for r in rows['returns'] if key(r))
                    if name=='stale_previous_command':start['priorEndCommandId']+=1
                    elif name=='false_hold':start['holdCommandId']=891
                    elif name=='role_changed':start['role']='receiver' if start['role']=='initiator' else 'initiator'
                    elif name=='displaced_mark':start['markAdmission']['physicalMark']['x']+=.12
                    elif name=='extra_action':start['motionRequests']+=1;end['motionRequests']+=1
                    elif name=='wrong_first_frame':start['startFrame']=304
                    elif name=='wrong_pose_end':end['sourceTerminal']['x']+=.93
                    elif name=='end_missing':rows['ends'].remove(end)
                    elif name=='different_staff':start['staff']+=42
                    elif name=='stale_mark':start['markAdmission']['observedAt']-=10
                    elif name=='wrong_prior_path':start['priorEndPath']+='unrelated'
                    elif name=='wrong_direct_row':swap['priorEndCommandId']+=17
                    elif name=='wrong_prior_pose':start['priorEndPosition']['x']+=.1
                    try:check(trial)
                    except (ValueError,KeyError,TypeError) as exc:failures[name]=str(exc)
                    else:raise AssertionError('Incorrectly accepted '+name)
            for candidate in original['rehearsal']['returns']:
                if not candidate.get('walkedReturn'):continue
                target=(candidate['round'],candidate['id'])
                for name in ('foreign_walk_route','walked_mark_missing','foreign_hold_id','unconfirmed_arrival','stale_walk_in_next_motion'):
                    trial=copy.deepcopy(original);rows=trial['rehearsal'];match=lambda row:(row['round'],row['id'])==target
                    swap=next(r for r in rows['returns'] if match(r));start=next(r for r in rows['continuousStarts'] if match(r))
                    if name=='stale_walk_in_next_motion':start['walkedReturn']['issued']-=1
                    elif name=='foreign_walk_route':swap['walkedReturn']['route']='different'
                    elif name=='walked_mark_missing':del swap['walkedReturn']
                    elif name=='foreign_hold_id':start['holdCommandId']=start['commandId']
                    elif name=='unconfirmed_arrival':swap['walkedReturn']['arrived']['x']+=.12
                    try:check(trial)
                    except (ValueError,KeyError,TypeError) as exc:failures[name]=str(exc)
                    else:raise AssertionError('Incorrectly accepted '+name)
                break
            out.append({'raw':path.name,'station':item['station'],'valid':valid,'rejected':failures})
    if not any(row['valid']['witnessedReturnRoutes'] for row in out):raise AssertionError('Missing a real walking correction')
    if not any(row['valid']['directRoleHandoffs'] for row in out):raise AssertionError('Missing a direct role switch')
    with dest.open('x',encoding='utf-8') as f:json.dump({'native':False,'cases':out},f,indent=2)
    print(len(out),'station tests;',sum(len(r['rejected']) for r in out),'adverse inputs rejected')


if __name__=='__main__':
    run(Path(sys.argv[1]),[Path(x) for x in sys.argv[3:]],Path(sys.argv[2]))
