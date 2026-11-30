"""Clarify ancestor groups without altering the frozen hand/prop packet."""
from pathlib import Path
import sys,json,hashlib
H=Path(__file__).resolve().parent;BASE=H.parent;C=BASE.parent
DEC=C/'asset-tool-stable-execution-20261026/prepared-shared233-r2/public/tools/asset-reference-pipeline/decoder'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(name,data):
 with(H/name).open('x',encoding='utf-8')as f:json.dump(data,f,indent=2)
def main():
 sys.path.insert(0,str(DEC));import FmdlReader
 p=C/'motherbase-cutscene-training-20261026/selected-members-01/f30050_d000--12--bl00_blod0_cov.fmdl'
 assert sha(p)=='1aa0ce6fc2554f6112c6b6bb0f0f223b496b371df5f62aa625360be829bf313f'
 m=FmdlReader.read_fmdl(p);d=json.loads((BASE/'INPUT-DISCOVERY.PRIVATE.json').read_bytes());groups=m['meshGroups'];chains=[]
 event_groups={int(e['strings'][1]['storedHash'],16):e for e in d['meshEvents']if e['strings'][0]['sameSceneFOX2Name']=='HM_bl00_blod0_cov'and e['times'][0][0]==0}
 for group,count,first,*_ in m['meshGroupEntries']:
  for mesh in range(first,first+count):
   seen=set();i=group;chain=[]
   while i>=0:
    assert i not in seen and i<len(groups);seen.add(i);g=groups[i];e=event_groups.get(g['nameHash'])
    chain.append({'groupIndex':i,'nameHash':hex(g['nameHash']),'parentIndex':g['parent'],'storedHidden':g['hidden'],'frame0EventFlag':e['ints'][0]if e else None});i=g['parent']
   chains.append({'mesh':mesh,'chainFromLeaf':chain,'hasAncestorWithFrame0HideFlag':any(x['frame0EventFlag']==0 for x in chain)})
 result={'status':'CLOSED_ANCESTOR_GROUP_QUALIFICATION','sourceModel':{'path':str(p),'bytes':p.stat().st_size,'sha256':sha(p)},'meshChains':chains,
  'allGeometryLeavesDescendFromEventHiddenGroups':all(x['hasAncestorWithFrame0HideFlag']for x in chains),
  'qualification':'The base BLOODY-MODEL-VISIBILITY allGeometryGroupsConfiguredHidden=false checked direct leaf flags only, not effective inherited visibility. These exact chains show the event-hidden parent groups. Under a hierarchy-propagating interpretation they suppress the descendants. Native visibility/FOVA/material behavior remains untested; neither fully visible nor invisible blood was visually accepted.',
  'previewQualification':'Bloody overlay is omitted from the diagnostic references. The references qualify clean-blade transforms/hand association, not native blood/material appearance.',
  'unchanged':['all actor/prop coordinates','typed track identities','hand-relative measurements','source visibility event bytes','rendered clean-blade geometry','base packet and ACK'],
  'baseReceiptSHA256':sha(BASE/'CLOSED-BLADE-HAND-RESULT.PRIVATE.json'),'baseAckSHA256':sha(BASE/'WRITER-ACK.PRIVATE.json')}
 write('BLOOD-HIERARCHY-QUALIFICATION.PRIVATE.json',result)
 text='# Bloody-model hierarchy qualification\n\nThe frozen base leaf-only predicate is not effective visibility. Each of the four geometry leaves has an event-hidden ancestor, as traced from the actual9168-byte BL00 overlay model. The parent hashes are392adc276f82 and633f21e29598, commanded0 at frame0; later model show3265 alone does not resolve inherited/native visibility. Treat suppression as a hierarchy interpretation, not native FOVA/material proof. The clean-blade diagnostic intentionally omits this overlay. All hand/prop transforms, same-object limits and base artifacts remain unchanged. See the exact per-leaf chains in BLOOD-HIERARCHY-QUALIFICATION.PRIVATE.json.\n'
 with(H/'QUALIFICATION.md').open('x',encoding='utf-8')as f:f.write(text)
 ack={'writer':'animation_library_references','closed':True,'noFurtherWritesPlanned':True,'receiptSHA256':sha(H/'BLOOD-HIERARCHY-QUALIFICATION.PRIVATE.json'),'noteSHA256':sha(H/'QUALIFICATION.md'),'sourceSHA256':sha(Path(__file__)),'basePreserved':True}
 write('WRITER-ACK.PRIVATE.json',ack);print(json.dumps({'result':result,'ack':ack,'ackSHA256':sha(H/'WRITER-ACK.PRIVATE.json')},indent=2))
if __name__=='__main__':main()
