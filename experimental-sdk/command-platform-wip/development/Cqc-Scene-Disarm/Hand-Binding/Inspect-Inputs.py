"""Bounded metadata recovery for the three owned 010040 blade tracks."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent
C=HERE.parent
A=C/'motherbase-scene-asset-identification-20261118'
def load(p):
 b=p.read_bytes();return json.loads(b),{'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def main():
 b,bp=load(A/'fpkd-companions/TARGET-BINDINGS-R2.PRIVATE.json');s=b['scenes']['010040']
 structure,sp=load(A/'r2'/s['source']['structure'][0])
 rig,rp=load(A/'010040-dd-pair-qualification/DDS3-RIG-JOIN.PRIVATE.json')
 ev,ep=load(A/'weapon-handoff-check/SCENE-WEAPON-EVENTS.PRIVATE.json');ev=ev['010040']
 target=[t for t in s['targets']if t.get('name','').startswith(('HM_dds','HM_oce','HM_bl00'))]
 tracks={t['id']:t for t in structure['sand']['tracks']}
 for t in target:
  t['sandSkel']=tracks[t['skelTrackId']]
  t['sandMove']=tracks[t['moveTrackId']]
 selected={'sourcePins':[bp,sp,rp,ep],'rigKeys':list(rig),'rig':rig,'targets':target,
 'bladeEvents':ev['resolvedWeaponEvents'],'meshEvents':ev['allVisibleMeshRecords'],
 'selectedPackets':[d for d in structure['fsm']['streamDescriptors']if d['startFrame']<=3397 and d['startFrame']+d['frameCount']>2487]}
 out=HERE/'INPUT-DISCOVERY.PRIVATE.json'
 with out.open('x',encoding='utf-8')as f:json.dump(selected,f,indent=2)
 print('RIG_KEYS',list(rig))
 for k,v in rig.items():
  print('RIG_FIELD',k,type(v).__name__,len(v)if hasattr(v,'__len__')else v)
  if isinstance(v,list):
   for row in v:
    if isinstance(row,dict)and any(x in str(row).lower()for x in ('rhand','lhand','waist')):print('HAND_OR_WAIST',json.dumps(row))
 print('TARGETS',json.dumps([{k:v for k,v in t.items()if k not in ('sandSkel','sandMove')}for t in target],indent=2))
 print('BLADE_EVENTS',json.dumps(ev['resolvedWeaponEvents'],indent=2))
 print('PACKETS',[(p['startFrame'],p['frameCount'])for p in selected['selectedPackets']])
 print('OUTPUT',len(out.read_bytes()),hashlib.sha256(out.read_bytes()).hexdigest())
if __name__=='__main__':main()
