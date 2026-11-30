"""Compare the two paired standing loops through the ordinary controller's saved command stream."""
from pathlib import Path
import hashlib
import json
import math


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def point(value):
    v=tuple(value[key] for key in 'xyz')
    if not all(isinstance(n,(int,float)) and math.isfinite(n) for n in v):
        raise ValueError('Invalid station point')
    return v


def standing(raw):
    cases=[row['terminal'] for row in raw['terminals'] if row['terminal']['rehearsal']=='punch_counter']
    if len(cases)!=1:raise ValueError('Expected one standing class')
    return {item['station']:item['last']['rehearsal'] for item in cases[0]['pairSessions']}


def assess(reference, measured):
    before,after=standing(reference),standing(measured)
    if set(before)!={1,2} or set(after)!=set(before):
        raise ValueError('Missing standing station')
    durations=[]; actors=set(); full_count=0
    for station in sorted(before):
        original,cur=before[station],after[station]
        olds={(s['round'],s['id']):s for s in original['continuousStarts']}
        news={(s['round'],s['id']):s for s in cur['continuousStarts']}
        ends={s['commandId']:s for s in cur['ends']}
        if len(news)!=8 or set(olds)!=set(news) or len(ends)!=8:
            raise ValueError('Full round coverage changed')
        pair_actors={i for rnd,i in news};actors.update(pair_actors)
        if len(pair_actors)!=2:raise ValueError('A soldier changed in the pair')
        for (rnd,i),s in news.items():
            prior=olds[rnd,i]
            for field in ('id','staff','identity','role','path','frames','startFrame','interpFrame'):
                if s[field]!=prior[field]:raise ValueError('Standing command changed '+field)
            if s['frames']!=304 or s['startFrame']!=0 or s['interpFrame']!=0:
                raise ValueError('Playback contract changed')
            if math.dist(point(s['anchor']),point(prior['anchor']))>1e-5 or abs(math.remainder(s['heading']-prior['heading'],2*math.pi))>1e-5:
                raise ValueError('The physical station changed')
            end=ends[s['commandId']]
            if end['id']!=i or end['round']!=rnd or end['path']!=s['path'] or end['receivedAt']<s['sentAt']+303/30-1e-4:
                raise ValueError('A complete full motion must finish first')
            matching=[c for c in measured['commands'] if c.get('id')=='SpecialAction' and c.get('actor')==i
                      and c.get('path')==s['path'] and ('action' not in c or c['action']=='PlayMotion')
                      and c.get('disabled') is False and abs(c['at']-s['sentAt'])<1e-5]
            if len(matching)!=1:raise ValueError('Missing or duplicate native command in the modeled stream')
            command=matching[0]
            if (command.get('startFrame'),command.get('interpFrame'))!=(0,0):
                raise ValueError('Command used a different playback window')
            if math.dist(point(command['startPos']),point(s['anchor']))>1e-5 or abs(math.remainder(command['startRot']-s['heading'],math.tau))>1e-5:
                raise ValueError('Command used another station mark or heading')
            full_count+=1
        for rnd in (2,3,4):
            previous=[ends[news[rnd-1,i]['commandId']]['receivedAt'] for i in pair_actors]
            started=[news[rnd,i]['sentAt'] for i in pair_actors]
            if max(started)-min(started)>1e-5 or min(started)<max(previous)-1e-5:
                raise ValueError('Partners did not start together after both full motions')
            original_end={s['commandId']:s for s in original['ends']}
            old_gap=min(olds[rnd,i]['sentAt'] for i in pair_actors)-max(original_end[olds[rnd-1,i]['commandId']]['receivedAt'] for i in pair_actors)
            durations.append({'station':station,'round':rnd,'previousSeconds':old_gap,'currentSeconds':min(started)-max(previous)})
    if len(actors)!=4 or full_count!=16:raise ValueError('Incomplete two-pair test')
    return {'actors':len(actors),'roundsPerPair':4,'cyclesPerPair':2,'verifiedFullCommands':full_count,'handoffs':durations}
