"""Compare actual R5 punch command seams on the reopened96-bone DDS3 pose and weighted sole material."""
from pathlib import Path
import argparse,collections,hashlib,importlib.util,json,math,sys
try:import numpy as np
except ModuleNotFoundError:
 sys.path.insert(0,'G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/python-libs');import numpy as np
Q=Path(__file__).resolve().parent;C=Q.parent
PREFIX='/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_'
PINS={'drill_lead':'f9a2eba2803a74f44c5c34e6af5478a7ee11876ee791549dbd348ecb60391033','drill_partner':'18125907a791fa3022fb90cd5f51e930334be7b73819da5ac257b4e416f61ed4','hold_punch':'92744c610850151fa09912bf9f94884121f431d4f1c131529d0811ec583150f7','hold_recoil':'7422da1bfe9308d5e1e181fa59de8c7fbf14131a6e034d800f74db69ee8e77a8'}
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def read_holds(folder):
 m=folder/'PACKED-PUNCH-HOLDS.PRIVATE.json';assert sha(m)=='c8031ed4bc9b0902fef9b85b10a4f9eb3db04f6525951e6a18b1be94e30f7897'
 d=json.loads(m.read_bytes());assert(d['samplesPerInterval'],d['selectedIntervalsPerSecond'],d['positionsPerSole'],d['helperOperators'])==(4,30,142,27)
 out={}
 for r in d['records']:
  name=r['name'];assert name in ['hold_punch','hold_recoil']and r['frames']==6 and r['samples']==25 and r['sourceSha256']==PINS[name]
  out[name]={}
  for key,pin,shape in [('world','worldSha256',(25,96,7)),('soles','sampleSha256',(25,2,142,3)),('roots','rootsSha256',(25,7))]:
   p=folder/(name+'.'+key+'.f32');assert sha(p)==r[pin];x=np.fromfile(p,dtype='<f4').reshape(shape);assert np.isfinite(x).all();out[name][key]=x
 return out,d,sha(m)
def transform(asset,cmd,indices):
 # Stored positions/rotations/sole material already include the GANI root. Add only the command frame.
 h=cmd['startRot'];origin=np.array([cmd['startPos'][k]for k in ['x','y','z']],dtype=float)
 c,s=math.cos(h),math.sin(h);R=np.array([[c,0,s],[0,1,0],[-s,0,c]])
 w=asset['world'][indices].astype(float);feet=asset['soles'][indices].astype(float)
 pos=w[...,:3]@R.T+origin;sole=feet@R.T+origin
 q=w[...,3:];half=math.sin(h/2);base=math.cos(h/2)
 rot=np.stack([base*q[...,0]+half*q[...,2],base*q[...,1]+half*q[...,3],base*q[...,2]-half*q[...,0],base*q[...,3]-half*q[...,1]],axis=-1)
 rot/=np.linalg.norm(rot,axis=-1,keepdims=True)
 return pos,rot,sole

def run(commands,full_folder,hold_folder,output):
 assert not output.exists()
 shiftClosed=C/'imb-cqc-shift-tests-20261119/CLOSED-SHIFT-INTEGRATION.PRIVATE.json';assert sha(shiftClosed)=='051eefbfb3a56321ced593bed748e30d6dc33d46d2d879aefb566b8a5d333e19'
 expected=json.loads(shiftClosed.read_bytes())['rawCasePackets']['normal']['sha256'];assert sha(commands)==expected
 raw=json.loads(commands.read_bytes());assert raw['native']is False
 fullManifest=full_folder/'PACKED-PUNCH-SHOES.PRIVATE.json';assert sha(fullManifest)=='827146ea500544cf6c1cb89ec64eb06b3b4ed5915546b3e8e23e104cd4fd1589'
 readerPath=C/'imb-punch-integration-20261119/Review-Punch-Support.py';spec=importlib.util.spec_from_file_location('accepted_punch_reader',readerPath);reader=importlib.util.module_from_spec(spec);spec.loader.exec_module(reader)
 assets,fullPin=reader.read_poses(full_folder);holds,holdManifest,holdPin=read_holds(hold_folder);assets.update(holds)
 current=C/'imbarms17/b/mv/m_mtar/Assets/tpp/motion/SI_game/fani/bodies/nlab';physical={}
 for name,pin in PINS.items():
  p=current/('nlab_p51_010040_dd_'+name+'.gani');assert sha(p)==pin;data=p.read_bytes();frames=int.from_bytes(data[:4],'little');assert frames==(6 if name.startswith('hold')else 304)
  physical[name]={'path':str(p),'sha256':pin,'bytes':len(data),'frames':frames}
 punches=[x for x in raw['classes']if x['scene']=='punch_counter'];assert len(punches)==1;cl=punches[0];identities={p['id']:p['identity']for p in cl['participants']}
 term=next(x['terminal']for x in raw['terminals']if x['correlationEpoch']==cl['epoch']);assert term['rehearsal']['technique']=='punch_counter'
 starts=term['rehearsal']['continuousStarts'];station={};start_records={}
 for r in starts:station[r['id']]=r['slot'];start_records[(r['id'],r['sentAt'],r['path'])]=r
 byActor=collections.defaultdict(list);allRows=[]
 for idx,cmd in enumerate(raw['commands']):
  if cmd['id']!='SpecialAction'or cmd['disabled']or cmd.get('path')not in {PREFIX+x+'.gani'for x in PINS}:continue
  assert cmd['actor']in identities and 'startPos'in cmd and 'startRot'in cmd and cmd['startFrame']==0
  name=cmd['path'][len(PREFIX):-5];entry={'row':idx,'cmd':cmd,'name':name,'actor':cmd['actor'],'station':station[cmd['actor']],'identity':identities[cmd['actor']]}
  if not name.startswith('hold'):
   r=start_records[(cmd['actor'],cmd['at'],cmd['path'])];assert r['anchor']==cmd['startPos']and r['heading']==cmd['startRot'];entry['commandId']=r['commandId'];entry['round']=r['round']
  byActor[cmd['actor']].append(entry);allRows.append(entry)
 assert len(allRows)==32 and len(byActor)==4
 holdChecks={}
 for name,a in holds.items():
  holdChecks[name]={key:float(np.max(np.abs(x.astype(float)-x[0].astype(float))))for key,x in a.items()}
  assert all(v==0 for v in holdChecks[name].values())
 joins=[];opening=[];exits=[];negative=[]
 for actor,seq in byActor.items():
  assert len(seq)==8 and all(seq[i]['name'].startswith('hold')==(i%2==0)for i in range(8))
  for i,e in enumerate(seq):e.setdefault('round',i//2+1)
  p,q,f=transform(assets[seq[0]['name']],seq[0]['cmd'],0)
  opening.append({'actor':actor,'station':station[actor],'firstHold':seq[0]['name'],'firstHoldWorldRoot':(np.array([seq[0]['cmd']['startPos'][k]for k in ['x','y','z']])+np.array(assets[seq[0]['name']]['roots'][0,:3])@np.array([[math.cos(seq[0]['cmd']['startRot']),0,-math.sin(seq[0]['cmd']['startRot'])],[0,1,0],[math.sin(seq[0]['cmd']['startRot']),0,math.cos(seq[0]['cmd']['startRot'])]])).tolist(),'lowestSoleYMetres':f[:,:,1].min(axis=1).tolist(),'walkingPose':'UNAVAILABLE','owner':'root native ordinary-walk observer','reason':'R5 captures actor/nav origins, no walking skeletal or boot samples.'})
  for old,new in zip(seq,seq[1:]):
   A=assets[old['name']];B=assets[new['name']]
   pa,qa,fa=transform(A,old['cmd'],-1);pb,qb,fb=transform(B,new['cmd'],0)
   bd=np.linalg.norm(pa-pb,axis=-1)*1000;fd=np.linalg.norm(fa-fb,axis=-1)*1000;ang=reader.quat_gap_degrees(qa,qb)
   d=np.array([new['cmd']['startPos'][k]-old['cmd']['startPos'][k]for k in ['x','y','z']])
   oldp,oldq,oldf=transform(A,old['cmd'],[-5,-1]);newp,newq,newf=transform(B,new['cmd'],[0,4])
   bv=(oldp[1]-oldp[0])*30;av=(newp[1]-newp[0])*30;fv=(oldf[1]-oldf[0])*30;gv=(newf[1]-newf[0])*30
   wrong=pb-d;wrongf=fb-d
   row={'actor':actor,'identity':identities[actor],'station':station[actor],'from':old['name'],'to':new['name'],'fromRound':old['round'],'toRound':new['round'],'fromCommandRow':old['row'],'toCommandRow':new['row'],'fromCommandId':old.get('commandId'),'toCommandId':new.get('commandId'),'oldCommandAt':old['cmd']['at'],'newCommandAt':new['cmd']['at'],'oldCommandFrame':{'position':old['cmd']['startPos'],'yawRadians':old['cmd']['startRot']},'newCommandFrame':{'position':new['cmd']['startPos'],'yawRadians':new['cmd']['startRot']},'commandOriginDeltaXYZMetres':d.tolist(),'commandOriginHorizontalMetres':math.hypot(d[0],d[2]),'commandOriginVerticalMetres':float(d[1]),'maximumBoneGapMm':float(bd.max()),'worstBoneIndex':int(bd.argmax()),'maximumBoneRotationGapDegrees':float(ang.max()),'maximumWeightedSoleGapMm':float(fd.max()),'weightedSoleGapMmByFoot':fd.max(axis=1).tolist(),'maximumSoleHeightGapMm':float(np.abs(fa[:,:,1]-fb[:,:,1]).max()*1000),'oldMinimumSoleYMetres':fa[:,:,1].min(axis=1).tolist(),'newMinimumSoleYMetres':fb[:,:,1].min(axis=1).tolist(),'wrongUnchangedOriginControlBoneGapMm':float(np.linalg.norm(pa-wrong,axis=-1).max()*1000),'wrongUnchangedOriginControlSoleGapMm':float(np.linalg.norm(fa-wrongf,axis=-1).max()*1000),'finiteDifferenceOneSourceFrame':{'outgoingMaxBoneMetresPerSecond':float(np.linalg.norm(bv,axis=-1).max()),'incomingMaxBoneMetresPerSecond':float(np.linalg.norm(av,axis=-1).max()),'boneVelocityDifferenceMaxMetresPerSecond':float(np.linalg.norm(bv-av,axis=-1).max()),'outgoingMaxSoleMetresPerSecond':float(np.linalg.norm(fv,axis=-1).max()),'incomingMaxSoleMetresPerSecond':float(np.linalg.norm(gv,axis=-1).max()),'soleVelocityDifferenceMaxMetresPerSecond':float(np.linalg.norm(fv-gv,axis=-1).max())},'submittedGapAfterSourceTerminalSeconds':new['cmd']['at']-old['cmd']['at']-(6 if old['name'].startswith('hold')else 304)/30,'sourceTerminalFrame':6 if old['name'].startswith('hold')else 304,'nextSourceFrame':0}
   joins.append(row)
   if row['commandOriginHorizontalMetres']>.9:negative.append(row)
  last=seq[-1];_,_,lastf=transform(assets[last['name']],last['cmd'],-1);exits.append({'actor':actor,'station':station[actor],'lastBody':last['name'],'lowestSoleYMetres':lastf[:,:,1].min(axis=1).tolist(),'nextOrdinaryDutySkeletalPose':'UNAVAILABLE','owner':'root native ordinary-duty observer'})
 assert len(joins)==28 and len(negative)>0 and min(x['wrongUnchangedOriginControlSoleGapMm']for x in negative)>900
 groups={}
 for x in joins:
  key=x['from']+' -> '+x['to'];g=groups.setdefault(key,{'joins':0,'stations':set(),'boneMm':0.,'rotationDegrees':0.,'soleMm':0.,'heightMm':0.})
  g['joins']+=1;g['stations'].add(x['station']);g['boneMm']=max(g['boneMm'],x['maximumBoneGapMm']);g['rotationDegrees']=max(g['rotationDegrees'],x['maximumBoneRotationGapDegrees']);g['soleMm']=max(g['soleMm'],x['maximumWeightedSoleGapMm']);g['heightMm']=max(g['heightMm'],x['maximumSoleHeightGapMm'])
 for g in groups.values():g['stations']=sorted(g['stations'])
 maxima={k:max(x[k]for x in joins)for k in ['maximumBoneGapMm','maximumBoneRotationGapDegrees','maximumWeightedSoleGapMm','maximumSoleHeightGapMm']}
 good=maxima['maximumBoneGapMm']<=.01 and maxima['maximumWeightedSoleGapMm']<=.01 and maxima['maximumBoneRotationGapDegrees']<=.001
 report={'status':'RECONSTRUCTED_POSE_SEAMS_WITHIN_10_MICROMETRES'if good else'POSE_DISCONTINUITY_DETECTED','nativeGameplay':False,'inputCommands':{'path':str(commands),'sha256':sha(commands),'classEpoch':cl['epoch']},'fullReadback':{'path':str(full_folder),'manifestSHA256':fullPin},'holdReadback':{'path':str(hold_folder),'manifestSHA256':holdPin},'physicalBodies':physical,'templateReader':{'path':str(readerPath),'sha256':sha(readerPath)},'coordinateRule':'All readback positions, quaternions and weighted soles already include decoded GANI root; apply exactly command Y-yaw and startPos once. Quaternions XYZW; physical units metres.','sourceSkeleton':'ordinary DDS3,96bones,53drives/4IK/27helpers;142 weighted sole material vertices per foot','samples':{'fullBodyIntervals':304,'holdIntervals':6,'samplesPerSourceInterval':4,'holds':25,'fulls':1217},'groups':groups,'maxima':maxima,'joins':joins,'openingWalkingBoundaries':opening,'finalDutyBoundaries':exits,'holdStationarity':holdChecks,'wrongOriginControl':{'joins':len(negative),'minimumWeightedSoleGapMm':min(x['wrongUnchangedOriginControlSoleGapMm']for x in negative),'meaning':'Keep the new body and yaw but incorrectly reuse the old command origin; it must expose the935mm common-origin compensation.'},'limits':['Initial ordinary-walk skeleton and final ordinary-duty skeleton are absent; no native entry/exit blending proof.','This uses actual decoded packed game-format poses and captured fake-engine command transforms. It does not observe native SpecialAction semantics, feet, floor collision or gameplay.','Finite-difference velocities are source30Hz pose derivatives, separate from submitted fake callback times and native effective animation rate.','R5 command log omits initial hold IDs and interpFrame; row/actor/path/time identify every request; full IDs are joined from actual terminal continuousStarts. Source-declared blend arguments do not add a captured blend oracle.','No claim of zero skating inside a clip is newly made; the closed R7 support audit remains the within-body evidence.']}
 with output.open('x',encoding='utf-8')as f:json.dump(report,f,indent=2,allow_nan=False)
 print(json.dumps({'status':report['status'],'maxima':maxima,'groups':groups,'wrongOrigin':report['wrongOriginControl'],'walkingBoundariesUnavailable':len(opening),'dutyBoundariesUnavailable':len(exits),'joins':len(joins),'receiptSHA256':sha(output)},indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--commands',type=Path,required=True);p.add_argument('--full-poses',type=Path,required=True);p.add_argument('--hold-poses',type=Path,required=True);p.add_argument('--output',type=Path,required=True);x=p.parse_args();run(x.commands,x.full_poses,x.hold_poses,x.output)