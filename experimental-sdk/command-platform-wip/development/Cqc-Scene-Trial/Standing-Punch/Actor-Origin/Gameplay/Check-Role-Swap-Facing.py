"""Bound scene.22 commanded role-facing seams using frozen decoded endpoints.
The localized receiver is an algebraic re-expression of the prior readback;
its independent packed-FK residual is added to every affected seam bound.
No new GANI decode, native transform, or source skeleton read is performed.
"""
from pathlib import Path
import argparse, collections, hashlib, json, math, struct

N=Path('C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e')
PREFIX='/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_'
PINS={
 'controller': '72d29a0c3f3ed88440d8f32227df8b6cbe870b3571bdf0e2dcc5c8a80ea900be',
 'roles':'c599b163e0b2a7b7464f8e1fe32f6c00751b4a54fe71a2f04910eee28b542258',
 'receiver':'ff8c239ec4fa120935e93cf5179c8bc666bba337df3d005891a145aef152b122',
 'oldSeams':'7821f8dab5b4177bffea504a5ad21a9514f648310725eb39cc31391446877eba',
 'rig':'d4f92e666997e888fa4605fa786c456adc8c884e8b89d9189ec5048725b369b6',
 'fullManifest':'827146ea500544cf6c1cb89ec64eb06b3b4ed5915546b3e8e23e104cd4fd1589',
 'holdManifest':'c8031ed4bc9b0902fef9b85b10a4f9eb3db04f6525951e6a18b1be94e30f7897',
 'common_origin':'5ae27abe44e447947fa35b8ee1cbc4098ac9e4d675eee65d4d949196ddc207d7',
 'encoded_endpoint':'2136c882d03b6043f9f0b175fa6b5313d55c7007878cceedb8e6f163cca427e5'}
inputs=[]

def sha(p):
 with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def pin(p, expected):
 got=sha(p)
 if got!=expected: raise ValueError('Input changed: '+str(p))
 inputs.append({'path':str(p),'bytes':p.stat().st_size,'sha256':got})
 return p

def load(p, expected): return json.loads(pin(p,expected).read_bytes())
def vsub(a,b): return tuple(x-y for x,y in zip(a,b))
def norm(v): return math.sqrt(sum(x*x for x in v))
def normalized(v):
 d=norm(v)
 if d<1e-12: raise ValueError('Undefined direction')
 return tuple(x/d for x in v)
def dot(a,b): return sum(x*y for x,y in zip(a,b))
def angle(a,b):
 a=normalized(a);b=normalized(b)
 return math.degrees(2*math.atan2(norm(vsub(a,b)),norm(tuple(x+y for x,y in zip(a,b)))))
def qgap(a,b):
 a=normalized(a);b=normalized(b)
 if dot(a,b)<0: b=tuple(-x for x in b)
 return math.degrees(4*math.atan2(norm(vsub(a,b)),norm(tuple(x+y for x,y in zip(a,b)))))
def yawvec(p,h):
 c=math.cos(h);s=math.sin(h)
 return (c*p[0]+s*p[2],p[1],-s*p[0]+c*p[2])
def yawq(q,h):
 s=math.sin(h/2);c=math.cos(h/2)
 return normalized((c*q[0]+s*q[2],c*q[1]+s*q[3],c*q[2]-s*q[0],c*q[3]-s*q[1]))

def endpoints(path, frames, shape, expected):
 # Only first/last records are deserialized. Whole-file hash binds prior decoded data.
 pin(path,expected);count=math.prod(shape);block=count*4
 if path.stat().st_size!=(frames*4+1)*block: raise ValueError('Wrong buffer dimensions')
 result=[]
 with path.open('rb') as f:
  for at in (0,frames*4):
   f.seek(at*block); result.append(struct.unpack('<'+'f'*count,f.read(block)))
 return result

def main(output):
 if output.exists(): raise FileExistsError(output)
 controller=N/'imb-stage-actor-local-20261120/scene.22/core/GameDir/mod/nlab/NativeCqcTraining.lua'
 pin(controller,PINS['controller'])
 roles=load(N/'imb-standing-role-anchor-20261120/paired-roles/ROLE-BINDINGS.PRIVATE.json',PINS['roles'])
 old=load(N/'imb-punch-command-seams-20261119/CLOSED-PUNCH-COMMAND-SEAMS.PRIVATE.json',PINS['oldSeams'])
 receiver=load(N/'imb-punch-receiver-origin-20261120/CLOSED-RECEIVER-ORIGIN.PRIVATE.json',PINS['receiver'])
 rig=load(N/'motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification/DDS3-RIG-JOIN.PRIVATE.json',PINS['rig'])
 offset=tuple(receiver['offsetHorizontalMetres']) if isinstance(receiver['offsetHorizontalMetres'],list) else tuple(receiver['offsetXYZ'])
 if offset!=(0.4806535840034485,0,0.8024905920028687):
  # Raw receipt serializes float32 decimals less verbosely; authoritative exact value is old root.
  offset=tuple(roles['before']['drill_partner']['firstRoot']);offset=(offset[0],0.,offset[2])
 assert roles['after']['drill_partner']['sha256']=='7b7b03d12823b734fc9031ccac7326284551368af1e00935c59bb4ee2d880837'
 for name,row in roles['physicalRoles'].items(): pin(Path(row['afterPath']),row['afterSha'])
 assets={}
 for kind,folder,mname in [('full',N/'imbpunch11/fit-r7/positions','PACKED-PUNCH-SHOES.PRIVATE.json'),('hold',N/'imb-punch-command-seams-20261119/hold-readback/positions','PACKED-PUNCH-HOLDS.PRIVATE.json')]:
  manifest=load(folder/mname,PINS['fullManifest' if kind=='full' else 'holdManifest'])
  assert manifest['order']==['left','right'] and manifest['positionsPerSole']==142
  for row in manifest['records']:
   name=row['name'];assert row['sourceSha256']==roles['before'][name]['sha256']
   world=endpoints(folder/(name+'.world.f32'),row['frames'],(96,7),row['worldSha256'])
   soles=endpoints(folder/(name+'.soles.f32'),row['frames'],(2,142,3),row['sampleSha256'])
   w=[[tuple(a[i*7:(i+1)*7]) for i in range(96)] for a in world]
   f=[[tuple(a[i*3:(i+1)*3]) for i in range(284)] for a in soles]
   if name=='drill_partner':
    # This is a proxy with a measured residual bound, NOT fresh current decoded output.
    w=[[vsub(b[:3],offset)+b[3:] for b in pose] for pose in w]
    f=[[vsub(b,offset) for b in pose] for pose in f]
   assets[name]={'world':w,'soles':f}

 def place(name,cmd,last):
  a=assets[name];index=1 if last else 0;h=cmd['startRot'];o=tuple(cmd['startPos'][k] for k in ('x','y','z'))
  def pos(p):return tuple(x+y for x,y in zip(yawvec(p,h),o))
  return ([pos(b[:3]) for b in a['world'][index]], [yawq(b[3:],h) for b in a['world'][index]], [pos(p) for p in a['soles'][index]])
 def compare(a,b):
  pa,qa,fa=a;pb,qb,fb=b
  rep={}
  # Both symmetric shoulder and hip branches; explicit hashes prevent guessed aliases.
  for i in (6,10,13,17,15,19):
   rep[str(i)]={'positionMm':norm(vsub(pa[i],pb[i]))*1000,'orientationDegrees':qgap(qa[i],qb[i])}
  return {'boneMm':max(norm(vsub(a,b)) for a,b in zip(pa,pb))*1000,
          'rotationDegrees':max(qgap(a,b) for a,b in zip(qa,qb)),
          'leftSoleMm':max(norm(vsub(a,b)) for a,b in zip(fa[:142],fb[:142]))*1000,
          'rightSoleMm':max(norm(vsub(a,b)) for a,b in zip(fa[142:],fb[142:]))*1000,
          'shoulderAxisDegrees':angle(vsub(pa[6],pa[10]),vsub(pb[6],pb[10])),
          'hipAxisDegrees':angle(vsub(pa[13],pa[17]),vsub(pb[13],pb[17])),
          'torsoAxisDegrees':angle(vsub(pa[3],pa[0]),vsub(pb[3],pb[0])),
          'representatives':rep}
 def maxima(rows):
  return {k:max(r[k] for r in rows) for k in ('boneMm','rotationDegrees','leftSoleMm','rightSoleMm','shoulderAxisDegrees','hipAxisDegrees','torsoAxisDegrees')}
 models={};examples=[]
 for model in ('common_origin','encoded_endpoint'):
  raw=load(N/('imb-actor-local-walk-regression-20261120/results-r1/'+model+'-RAW.PRIVATE.json'),PINS[model])
  assert raw['native'] is False
  term=[r['terminal'] for r in raw['terminals'] if r['terminal'].get('rehearsal')=='punch_counter'];assert len(term)==1
  starts=term[0]['continuousStarts'];station={r['id']:r['slot'] for r in starts}
  seqs=collections.defaultdict(list)
  for row,c in enumerate(raw['commands']):
   path=c.get('path','');name=path[len(PREFIX):-5] if path.startswith(PREFIX) and path.endswith('.gani') else None
   if c['id']=='SpecialAction' and not c.get('disabled') and name in assets:
    assert c['startFrame']==0;seqs[c['actor']].append((name,c,row))
  assert len(seqs)==4
  joins=[];swaps=[];direct=[];wrong=[];peractor=[]
  for actor,seq in sorted(seqs.items()):
   assert len(seq)==8 and all(x[0].startswith('hold')==(i%2==0) for i,x in enumerate(seq))
   for i,((an,ac,ar),(bn,bc,br)) in enumerate(zip(seq,seq[1:])):
    r=compare(place(an,ac,True),place(bn,bc,False));joins.append(r)
    if not an.startswith('hold'):
     d=math.remainder(bc['startRot']-ac['startRot'],math.tau)
     assert abs(abs(d)-math.pi)<1e-12
     swaps.append(r)
     bad=dict(bc,startRot=ac['startRot']);wrong.append(compare(place(an,ac,True),place(bn,bad,False)))
     dc=compare(place(an,ac,True),place(seq[i+2][0],seq[i+2][1],False));direct.append(dc)
     if model=='common_origin' and actor in (1,2) and len([e for e in examples if e['actor']==actor])==0:
      examples.append({'actor':actor,'station':station[actor],'sourceCommandRows':[ar,br,seq[i+2][2]],'from':an,'hold':bn,'next':seq[i+2][0],
       'outgoingCommandYawDegrees':math.degrees(ac['startRot']),'incomingCommandYawDegrees':math.degrees(bc['startRot']),
       'commandBasisTurnDegrees':math.degrees(d),'exitToHold':r,'exitToNextFull':dc,
       'reconstructedRootWorldOrientationsXYZW':[place(an,ac,True)[1][0],place(bn,bc,False)[1][0],place(seq[i+2][0],seq[i+2][1],False)[1][0]]})
   peractor.append({'actor':actor,'station':station[actor],'fullRounds':4,'roleSwapJoins':3,'basisTurnAbsDegrees':180.})
  assert len(joins)==28 and len(swaps)==12 and len(direct)==12
  models[model]={'all28CommandJoins':maxima(joins),'twelveExitToOppositeHoldJoins':maxima(swaps),'twelveExitToOppositeFullJoins':maxima(direct),
    'wrongUnchangedYawControlMinimumBoneRotationDegrees':min(r['rotationDegrees'] for r in wrong),'perActor':peractor}
 assert all(m['all28CommandJoins']['boneMm']<0.01 and m['all28CommandJoins']['rotationDegrees']<.001 for m in models.values())
 # Triangle-inequality bound: at most one adjacent full clip is the re-expressed receiver.
 residual=roles['movementMetrics'];bounded={}
 for name,m in models.items():
  a=m['all28CommandJoins']
  bounded[name]={'boneMm':a['boneMm']+residual['maximumBoneMm'],
   'rotationDegrees':a['rotationDegrees']+residual['maximumRotationDegrees'],
   'weightedSoleMm':max(a['leftSoleMm'],a['rightSoleMm'])+residual['maximumWeightedSoleMm'],
   'scope':'Conservative actual-current endpoint bound, proxy seam residual plus full305-pose independently decoded receiver re-expression maximum; no new current-FK run.'}
 report={'status':'COMMANDED_ROLE_BASIS_PRESERVES_RECONSTRUCTED_BODY_FACING_WITH_REUSED_CURRENT_FK_BOUND','writer':'CLOSED','noFurtherWrites':True,
  'nativeGameplay':False,'freshCurrentReceiverDecode':False,'sourceControllerSHA256':PINS['controller'],'decodedRoleBindingSHA256':PINS['roles'],
  'priorCompletedProof':{'path':str(N/'imb-punch-command-seams-20261119/CLOSED-PUNCH-COMMAND-SEAMS.PRIVATE.json'),'sha256':PINS['oldSeams'],'scope':'All96 posed orientations and both weighted boots across actual earlier ±pi role bases; older receiver coordinates.'},
  'coordinateRule':'XYZ metres; Y vertical; quaternion XYZW. Stored poses include GANI root. World p=startPos+Ry(startRot)*p_motion; world q=Yaw(startRot)*q_motion, exactly once.',
  'currentReceiverProxy':'From actual pinned older decoded receiver positions subtract its exact horizontal source root (0.4806535840034485,0,0.8024905920028687); rotations untouched. Reused independently decoded current-physical-body equivalence residual is stated separately.',
  'bodyPins':{k:v['sha256'] for k,v in roles['after'].items()},'models':models,'actualCurrentConservativeBounds':bounded,'representativeOppositeRoleDirections':examples,
  'representativeRigBranches':[{'denseIndex':i,'hash32':rig['fmdlBoneHierarchy'][i]['nameHash32'],'parent':rig['fmdlBoneHierarchy'][i]['parentIndex'],'region':region} for i,region in [(6,'positive-X shoulder/upper-arm pivot'),(10,'negative-X shoulder/upper-arm pivot'),(13,'positive-X hip'),(17,'negative-X hip'),(15,'positive-X ankle'),(19,'negative-X ankle')]],
  'sidedness':'Both symmetric shoulder/hip/ankle branches are measured by dense index and source hash; sole sidedness left/right comes directly from the pinned weighted-material manifests, not inferred bone aliases.',
  'conclusion':'A numeric pi change of the command role basis does not introduce a reconstructed half-turn or tilt: the opposite local role pose cancels it. No suspected posed spin is supported at these authored endpoints. Native actor heading/blending remains unobserved.',
  'limits':['No current receiver world/sole buffer persisted; proxy geometry is explicitly bounded by the separately decoded physical .22 receiver proof, not claimed as fresh current FK.',
   'These command transforms come from two saved Lua tests with modeled engine position reports; no actual native actor yaw or animation blend is read.',
   'Walked off-mark returns deliberately move the soldier; their intermediate ordinary-walk skeleton and walk-to-hold blend are unavailable here.',
   'C0 endpoint equality does not prove velocity continuity, no pause, floor collision or native playing behavior. Initial walking and final duty skeletal boundaries remain unobserved.',
   'The 0.0013283-degree provisional whole-receiver angular diagnostic is retained, not waived; this conservative join bound is qualified spatial equivalence, not native acceptance.'],
  'inputs':inputs,'authoringSource':{'path':str(Path(__file__).resolve()),'sha256':sha(Path(__file__))}}
 for row in inputs: assert sha(Path(row['path']))==row['sha256']
 with output.open('x',encoding='utf-8') as f: json.dump(report,f,indent=2,allow_nan=False)
 print(json.dumps({'receipt':str(output),'sha256':sha(output),'bytes':output.stat().st_size,'models':models,'bounded':bounded},indent=2))

if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
 args=parser.parse_args()
 try: main(args.output)
 except Exception:
  import traceback;traceback.print_exc();raise SystemExit(1)
