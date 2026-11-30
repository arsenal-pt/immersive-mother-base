"""Visibility-qualified summaries from frozen sampled transforms; no new FSM read."""
from pathlib import Path
from collections import Counter
import json,hashlib,math,importlib.util
H=Path(__file__).resolve().parent
def main():
 data=json.loads((H/'HAND-PROP-MEASUREMENTS.PRIVATE.json').read_bytes())
 frames=json.loads((H/'HAND-PROP-FRAMES.PRIVATE.json').read_bytes())['frames']
 rows=json.loads((H/'HAND-PROP-COMPARISONS.PRIVATE.json').read_bytes())
 inputs=json.loads((H/'INPUT-DISCOVERY.PRIVATE.json').read_bytes())
 ev=inputs['bladeEvents'];visible={}
 for prop in data['props']:
  visible[prop]=sorted((time[0],e['ints'][0])for e in ev if e['evtType']=='VisibleModel'and e['strings'][0]['sameSceneFOX2Name']==prop for time in e['times'])
 def flag(prop,f):
  state=None
  for time,value in visible[prop]:
   if time<=f:state=value
  return state
 closest={}
 for prop in data['props']:
  r=[r for r in rows if r['prop']==prop and flag(prop,r['frame'])==1]
  counts=Counter(x['comparisons'][0]['actorBone']for x in r if x['comparisons'])
  closest[prop]={'visibleModelSampleCount':len(r),'nearestBoneFrames':dict(counts),
   'nearestRuns':[], 'visibilityModel':visible[prop]}
  for x in r:
   if not x['comparisons']:continue
   y=x['comparisons'][0];old=closest[prop]['nearestRuns']
   if old and old[-1]['actorBone']==y['actorBone']and old[-1]['span'][1]==x['frame']-1:
    old[-1]['span'][1]=x['frame'];old[-1]['minDistanceM']=min(old[-1]['minDistanceM'],y['distance']);old[-1]['maxDistanceM']=max(old[-1]['maxDistanceM'],y['distance'])
   else:old.append({'span':[x['frame'],x['frame']],'actorBone':y['actorBone'],'minDistanceM':y['distance'],'maxDistanceM':y['distance']})
 selected=[s for s in data['statistics']if s['actorBone'].split(':')[0]in('HM_dds3_main0_demo1','HM_dds3_main0_demo10')]
 snapshots=[]
 for frame in [2487,2490,2520,2585,2700,2915,3120,3214,3250,3264,3265,3300,3396,3397]:
  for row in rows:
   if row['frame']==frame:snapshots.append({'frame':frame,'prop':row['prop'],'visibleModelFlag':flag(row['prop'],frame),'nearest':row['comparisons'][:4]})
 out={'scope':'Stored source transform reconstruction, not a native parent/owner contract','closestVisibleModel':closest,'fighterStatistics':selected,
 'snapshots':snapshots,'unknownChannels':data['unknownChannels'],'meshEvents':inputs['meshEvents']}
 p=H/'VISIBILITY-RELATIONS.PRIVATE.json'
 with p.open('x',encoding='utf-8')as f:json.dump(out,f,indent=2)
 print('CLOSEST',json.dumps(closest,indent=2))
 print('FIGHTERS',json.dumps([{k:s[k]for k in ['prop','actorBone','minDistanceM','maxDistanceM','within20cmSpans']}|{'bestRun':s['stableRuns'][0]}for s in selected],indent=2))
 print('UNKNOWN',data['unknownChannels'])
 print('SNAPSHOTS',json.dumps([{'frame':r['frame'],'prop':r['prop'],'flag':r['visibleModelFlag'],'nearest':[(x['actorBone'],round(x['distance'],6))for x in r['nearest']]}for r in snapshots],indent=2))
 print('OUTPUT',p.stat().st_size,hashlib.sha256(p.read_bytes()).hexdigest())
if __name__=='__main__':main()
