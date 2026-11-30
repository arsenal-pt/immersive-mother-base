"""Compare actual quarter-frame DD hand/socket frames, without assigning prop ownership."""
from pathlib import Path
import csv,hashlib,json,math,struct
Q=Path(__file__).resolve().parent;C=Q.parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def load(p,pin=None):
 if pin and sha(p)!=pin:raise ValueError('Input changed: '+str(p))
 return json.loads(p.read_bytes())
def norm(q):
 n=math.sqrt(sum(x*x for x in q));assert n>.999 and n<1.001
 return tuple(x/n for x in q)
def mul(a,b):
 x,y,z,w=a;u,v,s,t=b
 return(x*t+w*u+y*s-z*v,y*t+w*v+z*u-x*s,z*t+w*s+x*v-y*u,w*t-x*u-y*v-z*s)
def conj(q):return(-q[0],-q[1],-q[2],q[3])
def rotate(p,q):
 x,y,z,w=norm(q);vx,vy,vz=p;tx=2*(y*vz-z*vy);ty=2*(z*vx-x*vz);tz=2*(x*vy-y*vx)
 return(vx+w*tx+y*tz-z*ty,vy+w*ty+z*tx-x*tz,vz+w*tz+x*ty-y*tx)
def angle(a,b):return math.degrees(2*math.acos(min(1,abs(sum(x*y for x,y in zip(norm(a),norm(b)))))))
def add(a,b):return tuple(x+y for x,y in zip(a,b))
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def compose(a,b):return(add(a[0],rotate(b[0],a[1])),norm(mul(a[1],b[1])))
def inverse(a):
 q=conj(norm(a[1]));return(rotate(tuple(-x for x in a[0]),q),q)
def h(value):return value if isinstance(value,int)else int(str(value).removeprefix('0x'),16)
def main():
 pair=C/'motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification'
 paths={'rig':pair/'DDS3-RIG-JOIN.PRIVATE.json','sockets':C/'stock-counter-prop-binding-20261118/DD-PROP-SOCKET-FIXTURE.PRIVATE.json','qualified':C/'imbfoot9/QUALIFY-PAIRED2.PRIVATE.json','scene21':C/'imb-training-crowd-focus-20261120/scene.21/SCENE-TRIAL-VERIFIED.json','controller':C/'imb-training-crowd-focus-20261120/scene.21/core/GameDir/mod/nlab/NativeCqcTraining.lua','counterOracle':C/'imbfoot9/paired2/positions/corrected-lead.world.f32','fallOracle':C/'imbfoot9/paired2/positions/ddwalk_fall/ddwalk_fall.world.f32'}
 rig=load(paths['rig'],'d4f92e666997e888fa4605fa786c456adc8c884e8b89d9189ec5048725b369b6')
 fixture=load(paths['sockets'],'fecde391c3c2183076d86bea7221da036fe3f75f0f4297fc50edb74536230b24')
 qa=load(paths['qualified'],'c13d6bf735e11dab898796f6796f82abe34b533d6552769298158387ea64f8b1')
 stage=load(paths['scene21'],'87c493b4f6b7854fed0d42a2453b687dd2923886d6498c91ad0bc8e2df6d077b')
 assert sha(paths['controller'])==stage['controllerSha256']=='8f89ef4c51da88393f582da231dc029efa7c1a52cea725ee86500d410c11070e'
 assert stage['footworkReceipt']==sha(paths['qualified'])
 sockets={s['name']:s for s in fixture['declaredDds3Sockets']if s['name']in ['CNP_LEFT_HAND','CNP_RIGHT_HAND']}
 mapping={}
 for name,s in sockets.items():
  found=[b for b in rig['fmdlBoneHierarchy']if h(b['nameHash32'])==int(s['parentStrCode32'],16)];assert len(found)==1
  mapping[name]={'index':found[0]['boneIndex'],'parentBone':s['parentBone'],'parentHash32':s['parentStrCode32']}
 assert mapping['CNP_LEFT_HAND']['index']==8 and mapping['CNP_RIGHT_HAND']['index']==12
 meta_path=Q/'quarter-fk/QUARTER-FRAME-HANDS.PRIVATE.json';meta=load(meta_path);assert meta['mapped']==53 and meta['ikJobs']==4 and meta['helperOperators']==27 and meta['interpolatedSavedPoses']is False
 inputs={str(p):{'bytes':p.stat().st_size,'sha256':sha(p)}for p in paths.values()};data=[];oracle_errors=[]
 for role,name,key in [('counter','ddwalk_counter','counterOracle'),('fall','ddwalk_fall','fallOracle')]:
  row=next(x for x in meta['results']if x['name']==name);body=Path(row['bodyPath']);assert sha(body)==row['bodySha256']==qa['changedActions'][name]['newBodySha256']
  p=Path(row['output']);raw=p.read_bytes();assert sha(p)==row['sha256']and len(raw)==741*14*4
  values=struct.unpack('<10374f',raw);assert all(math.isfinite(x)for x in values)
  oracle=paths[key];expect='3cb2aca03eafbe1660f0beef31e52f800f7791318a492cff5e277913d4f967be'if role=='counter'else'505c0686ceadb1f4fb571d47cc0b597f919f734b9ed281ebf4a26a037b5bf1e2';assert sha(oracle)==expect
  original=struct.unpack('<124992f',oracle.read_bytes());max_p=max_q=0.
  for f in range(186):
   for side,index in enumerate([8,12]):
    a=values[(f*4*2+side)*7:(f*4*2+side+1)*7];b=original[(f*96+index)*7:(f*96+index+1)*7]
    max_p=max(max_p,1000*math.dist(a[:3],b[:3]));max_q=max(max_q,angle(a[3:],b[3:]))
  assert max_p<.01 and max_q<.001,(role,max_p,max_q)
  oracle_errors.append({'role':role,'integerBoneSamples':372,'maxPositionMm':max_p,'maxOrientationDegrees':max_q})
  data.append(values)
  for x in [p,body]:inputs[str(x)]={'bytes':x.stat().st_size,'sha256':sha(x)}
 def bone(actor,i,name):
  side=0 if name=='CNP_LEFT_HAND'else 1;j=(i*2+side)*7;r=data[actor][j:j+7];return(r[:3],norm(r[3:]))
 def socket(actor,i,name):
  s=sockets[name];assert s['scale'][:3]==[1.,1.,1.]
  return compose(bone(actor,i,name),(s['translation'][:3],s['rotation']))
 # Actual-method controls: scale, orientation sign, relative-transform reconstruction and common rigid placement.
 q90=(0,math.sin(math.pi/4),0,math.cos(math.pi/4));assert math.dist(rotate((1,0,0),q90),(0,0,-1))<1e-12
 assert angle(q90,tuple(-x for x in q90))<1e-5
 placement=((12.3,0.,-19.8),(0,math.sin(.345),0,math.cos(.345)))
 summaries=[];rows=[];rigid_position=rigid_rotation=0.
 for left in ['CNP_RIGHT_HAND','CNP_LEFT_HAND']:
  for right in ['CNP_RIGHT_HAND','CNP_LEFT_HAND']:
   series=[]
   for i in range(741):
    a=socket(0,i,left);b=socket(1,i,right);dist=1000*math.dist(a[0],b[0]);deg=angle(a[1],b[1]);rel=compose(inverse(b),a)
    row={'frame':i/4,'secondsAtAuthored30':i/120,'counterSocket':left,'fallSocket':right,'gapMm':dist,'orientationDegrees':deg,'boneOriginGapMm':1000*math.dist(bone(0,i,left)[0],bone(1,i,right)[0])}
    row.update({'counter'+axis:a[0][j]for j,axis in enumerate('XYZ')});row.update({'fall'+axis:b[0][j]for j,axis in enumerate('XYZ')});rows.append(row);series.append((row,a,b,rel))
    aa=compose(placement,a);bb=compose(placement,b);rigid_position=max(rigid_position,abs(dist-1000*math.dist(aa[0],bb[0])));rigid_rotation=max(rigid_rotation,abs(deg-angle(aa[1],bb[1])))
   stock=series[:669];best=min(stock,key=lambda x:x[0]['gapMm']);best_angle=min(stock,key=lambda x:x[0]['orientationDegrees']);f=best[0]['frame'];anchor=best[3];window=[]
   for row,a,b,_ in stock:
    if abs(row['frame']-f)<=2:
     prediction=compose(b,anchor);window.append({'frame':row['frame'],'gapMm':1000*math.dist(a[0],prediction[0]),'orientationDegrees':angle(a[1],prediction[1])})
   predicted=compose(best[2],anchor);assert math.dist(predicted[0],best[1][0])<1e-12 and angle(predicted[1],best[1][1])<1e-5
   bands=[];inside=False
   for row,*_ in stock:
    yes=row['gapMm']<=best[0]['gapMm']+10
    if yes and not inside:bands.append([row['frame'],row['frame']]);inside=True
    elif yes:bands[-1][1]=row['frame']
    else:inside=False
   summaries.append({'counterSocket':left,'fallSocket':right,'stockRange':[0,167],'sampledMinimum':best[0],'sampledMinimumAngle':best_angle[0],'full185Minimum':min(series,key=lambda x:x[0]['gapMm'])[0],'within10MmOfMinimumFrameSpans':bands,'hypotheticalDifferentBGripAtMinimum':{'translationInFallSocketMetres':anchor[0],'quaternionXYZW':anchor[1],'notVerifiedPropMount':True,'twoFrameHalfWindow':{'first':window[0]['frame'],'last':window[-1]['frame'],'maxFollowingErrorMm':max(x['gapMm']for x in window),'maxFollowingErrorDegrees':max(x['orientationDegrees']for x in window)}},'maxQuarterFrameSocketTravelMm':max(max(1000*math.dist(series[i][actor][0],series[i-1][actor][0])for actor in [1,2])for i in range(1,669))})
 assert rigid_position<1e-8 and rigid_rotation<1e-5
 csv_path=Q/'ALL-FOUR-CNP-PAIRS.PRIVATE.csv'
 with csv_path.open('x',encoding='utf-8',newline='')as stream:
  writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
 alternate=C/'imb-010040-blade-hand-binding-20261119/STATIC-RIGHT-HAND-FIXTURE.PRIVATE.json'
 result={'status':'QUARTER_FRAME_GEOMETRY_MEASURED_TRANSFER_UNESTABLISHED','nativeGame':False,'sourceInputs':inputs,'handMapping':mapping,'solver':meta,'integerOracleComparison':oracle_errors,'scene21':{'receiptSha256':sha(paths['scene21']),'controllerSha256':sha(paths['controller']),'footworkReceiptSha256':sha(paths['qualified']),'placement':'FK buffers restore both section-local actors into the same authored scene frame. One common station rigid transform preserves all pair gaps. Moving/fixed object-report recipes do not alter the encoded first-action relative geometry; native playback remains unobserved.'},'frameConvention':'FOX Y up, metres; world quaternion XYZW; p_CNP=p_bone+q_bone.rotate(t_local); q_CNP=q_bone*q_local. Distances in mm; shortest SO(3) angle using abs quaternion dot.','scope':{'firstActionFrames':[0,185],'stockDerivedCounterFrames':[0,167],'alignedAuthoredWatchTailFrames':[168,185],'samplesPerActor':741,'quarterSourceStep':.25,'stockWindowSamplesPerPair':669,'secondsConvention':'Frame/30 is the authored mod timeline, not an independently measured native/video rate.','notProved':'Continuous-time extrema between quarter frames; finger closure/contact; actual prop mesh/grip mount; original stock shared clock/ownership; ordinary prop lifecycle; native playback.'},'pairs':summaries,'controls':{'commonRigidPositionInvariantMaxMm':rigid_position,'commonRigidOrientationInvariantMaxDegrees':rigid_rotation,'rotation90AndQuaternionSignPassed':True,'constantRelativeFrameReconstructionPassed':True},'propBinding':{'retainedBladeSha256':fixture['candidateMesh']['sha256'],'provenance':fixture['candidateMeshProvenance'],'modelGripOrSocketToPropTransform':fixture['modelGripOrSocketToPropTransform'],'ordinarySoldier2ShowHideCommands':fixture['ordinarySoldier2ShowHideCommands'],'samePropTransferProved':False},'strongestOtherSavedSource':{'path':str(alternate),'sha256':sha(alternate),'qualification':'DD10 source right-hand holder fixture only. No receiving grip or forward hand-to-hand transfer is established. No old scene-hand analysis was repeated.'},'sourceReferences':[{'url':'https://github.com/mgsvmoddingwiki/mgsvmoddingwiki.github.io/blob/2326cdf753a6fcfefb1867dd66ed97a078d4d114/wiki/FCNP.md','revision':'2326cdf753a6fcfefb1867dd66ed97a078d4d114','access':'MGSV MCP search returned the FCNP definition; fetch then returned Transport closed.'},{'url':'https://github.com/kapuragu/FoxEngineTemplates/blob/14e1396e109a81d99f96f6e873663c3a8e28a9ed/fmdl.bt','revision':'14e1396e109a81d99f96f6e873663c3a8e28a9ed','qualification':'Verified retained project FMDL hierarchy baseline. FCNP parent/local-TRS evidence is the pinned local fixture; no fresh FCNP template fetch is claimed.'}],'csv':{'path':str(csv_path),'sha256':sha(csv_path)}}
 target=Q/'COUNTER-GRIP-CONTINUITY.PRIVATE.json';target.open('x',encoding='utf-8').write(json.dumps(result,indent=2,allow_nan=False))
 print(json.dumps({'report':str(target),'sha256':sha(target),'integerOracle':oracle_errors,'pairs':[{'counter':r['counterSocket'],'fall':r['fallSocket'],'min':r['sampledMinimum'],'differentGripTracking':r['hypotheticalDifferentBGripAtMinimum']['twoFrameHalfWindow']}for r in summaries]},indent=2))
if __name__=='__main__':main()
