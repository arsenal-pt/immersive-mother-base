"""Close one private, finite 010040 hand/prop source investigation."""
from pathlib import Path
from collections import Counter
import hashlib,json,struct,sys
H=Path(__file__).resolve().parent;C=H.parent;A=C/'motherbase-scene-asset-identification-20261118'
DEC=C/'asset-tool-stable-execution-20261026/prepared-shared233-r2/public/tools/asset-reference-pipeline/decoder'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(name):return json.loads((H/name).read_bytes())
def write(name,obj):
 with(H/name).open('x',encoding='utf-8')as f:json.dump(obj,f,indent=2)
def main():
 sys.stdout.reconfigure(encoding='utf-8');sys.path.insert(0,str(DEC));import FmdlReader
 d=load('INPUT-DISCOVERY.PRIVATE.json');measure=load('HAND-PROP-MEASUREMENTS.PRIVATE.json');intervals=load('QUALIFIED-INTERVALS.PRIVATE.json');fixture=load('STATIC-RIGHT-HAND-FIXTURE.PRIVATE.json');alternate=load('ALTERNATE-HAND-CONTROLS.PRIVATE.json')
 visual=load('visual-r4/VISUAL-RECEIPT.PRIVATE.json');old_visual=load('visual-r3/VISUAL-RECEIPT.PRIVATE.json');space=load('PROP-SPACE-AUDIT.PRIVATE.json')
 # Exact third model, reusing its existing immutable loose member, not an archive extraction.
 bloodpath=C/'motherbase-cutscene-training-20261026/selected-members-01/f30050_d000--12--bl00_blod0_cov.fmdl'
 assert sha(bloodpath)=='1aa0ce6fc2554f6112c6b6bb0f0f223b496b371df5f62aa625360be829bf313f'
 blood=FmdlReader.read_fmdl(bloodpath);raw=bloodpath.read_bytes();table=struct.unpack_from('<Q',raw,8)[0];nf,_,base,_,_,_=struct.unpack_from('<6I',raw,32);ft={}
 for j in range(nf):typ,over,n,off=struct.unpack_from('<BBHI',raw,table+8*j);ft[typ]=(base+off,n+(over<<16))
 bo,nb=ft[0];ho,_=ft[22];assert nb==1;ni,parent=struct.unpack_from('<Hh',raw,bo);code=struct.unpack_from('<Q',raw,ho+8*ni)[0];pivot=struct.unpack_from('<4f',raw,bo+32)
 assert code==0x1ceef08b256e and parent==-1 and pivot==(0.,0.,0.,1.)
 groups=blood['meshGroups'];mesh_states=[];seen=set()
 for group,count,first,*_ in blood['meshGroupEntries']:
  state=not groups[group]['hidden'];events=[]
  for e in d['meshEvents']:
   if e['strings'][0]['sameSceneFOX2Name']=='HM_bl00_blod0_cov'and int(e['strings'][1]['storedHash'],16)==groups[group]['nameHash']:
    for at,_ in e['times']:
     if at<=3397:state=e['ints'][0]!=0;events.append({'frame':at,'flag':e['ints'][0]})
  for mi in range(first,first+count):
   assert mi not in seen;seen.add(mi);mesh_states.append({'mesh':mi,'group':group,'groupHash':hex(groups[group]['nameHash']),'configuredVisibleThrough3397':state,'events':events})
 assert seen==set(range(len(blood['meshes'])))
 blood_audit={'path':str(bloodpath),'bytes':len(raw),'sha256':sha(bloodpath),'rootBoneHash':hex(code),'rootModelPivot4f':pivot,'meshStates':mesh_states,'allGeometryGroupsConfiguredHidden':all(not s['configuredVisibleThrough3397']for s in mesh_states),'qualification':'Stored model/group configuration, not a native FOVA/material/visibility observation.'}
 write('BLOODY-MODEL-VISIBILITY.PRIVATE.json',blood_audit)
 roots=[r for r in space['rows']if r['channel']=='SKEL_ROOT'and 'first'in r]
 root_space={'storedRootVectorRecords':len(roots),'maxStoredRootVectorNorm':max(r['maxVectorNorm']for r in roots),'flags':dict(Counter(r['flags']for r in roots))}
 unknown=Counter(str(r[2])for r in alternate['unknownChannels'])
 rig=d['rig']['fmdlBoneHierarchy'];bone_ids={int(b['nameHash32'],16):b for b in rig}
 meshbones=[]
 for code in intervals['dd10VisibleMeshTarget']['weightedBoneHashes']:
  b=next(b for b in rig if int(b['nameHash64'],16)==int(code,16));meshbones.append({'hash':code,'boneIndex':b['boneIndex'],'parentIndex':b['parentIndex']})
 fixture_limits='The bone-to-prop witness uses the exact scene bone. The separately pinned DDS3 CNP declaration supplies an inert socket-coordinate reference; this task does not prove its original cinematic or native attachment use.'
 findings={'status':'CLOSED_RECONSTRUCTED_SOURCE_ATTACHMENT_REFERENCE_NOT_NATIVE','sourceFrameIntervalInclusive':[2487,3397],
 'scope':{'dds3Actors':17,'bodyControlsPerActor':['SKL_023_RHAND','SKL_013_LHAND','SKL_000_WAIST'],'integerSamplesPerActor':911,'bladeTargets':3,'alternateOwnModelControls':2,'sourceObjectsChanged':0},
 'strongCandidate':{'actor':'HM_dds3_main0_demo10','bone':'SKL_023_RHAND','prop':'HM_bl00_main0_def1','framesInclusive':[2712,2839],
  'samples':128,'maximumFixedTransformPredictionM':fixture['maximumPredictionErrorM'],'maximumFixedTransformPredictionDegrees':fixture['maximumPredictionRotationErrorDegrees'],
  'wrongLeftSocketMinimumErrorM':fixture['leftSocketWrongRoleMinimumErrorM'],'wrongClockPlus12MaximumErrorM':fixture['rightSocketWrongClockPlus12MaximumErrorM'],'qualification':'Measured kinematic association with a stock held-pose tail, not an original engine attachment declaration.'},
 'releaseCandidate':{'sourceFramesInclusive':[3099,3171],'lastReviewedNearRightHandSample':3123,'firstReviewedClearlySeparatedSample':3135,'claim':'Paired source interval with blade separation, not a verified disarm cause or receiving owner.'},
 'distinctBlades':intervals['distinctPropComparisons'],'dd10MeshEvent':intervals['dd10VisibleMeshTarget'],'dd10MeshSkinBoneIndices':meshbones,
 'propRootCoordinateAudit':root_space,'bloodModelVisibility':blood_audit,'frame3397Command':intervals['frame3397UnresolvedCommand'],'frame3397ExactBoneMatches':intervals['exactModelBoneHashMatchesInCommand'],
 'alternateControlUnknownKinds':dict(unknown),'alternateRigModels':[{'name':r['name'],'modelSHA256':r['modelSHA256'],'member':r['member'],'namedBoneIndices':r['namedBoneIndices']}for r in alternate['rigs']],
 'physicalOriginalFsmSHA256Historical':measure['sourceFsmHistoricalSHA256'],'freshWholeFsmHash':False,
 'reads':{'handSweepPrivateFsmBytes':measure['readBytes'],'coordinateAuditPrivateFsmBytes':space['privateFsmReadBytes'],'alternatePrivatePackBytes':alternate['privatePackReadBytes'],'alternatePrivateFsmBytes':alternate['privateFsmReadBytes'],'successfulR3VisualPrivateFsmBytes':old_visual['freshPrivateFsmBytes'],'successfulR4VisualPrivateFsmBytes':visual['freshPrivateFsmBytes'],'failedR2VisualActualReadBytes':'not persisted; source cap4MiB; no original game/archive source opened'},
 'visualReview':{'kind':'Assistant inspected all29 rendered R4 samples in three two-view contact sheets, plus the three R3/R4 thumbnails. Reconstructed full characters, chosen6fps, not native footage.','reviewedSheets':load('REVIEW-SHEETS.PRIVATE.json'),'observations':['White MOVE20 follows DD10 right hand in the selected2712–2839 samples; the latter portion is a held stock pose.','At3123 MOVE20 remains near DD10 right hand; at3135 it is clearly separate in both reconstructed views.','The later green MOVE18 is near DD1 right hand while white MOVE20 stays a separate object. Diagnostic anchor markers may show occluded points.'],'nativeOrVideoFrameAcceptance':False},
 'inertSocketFixtureQualification':fixture_limits,'nativeAttachmentVerified':False,'sameBladeDD10ToDD1TransferVerified':False,'ordinarySoldier2PropAPIQualified':False,
 'nextSpecificInput':'Decode the operation/typed target behind the exact3397 ExecCommand, or establish a real ordinary-Soldier2 accessory/attachment contract before any native prop use. The existing bone/prop world arrays and inert2712–2839 fixture support offline body/prop comparison now.',
 'limits':['Nearest distance alone is not ownership;20cm and1cm/3degree diagnostic thresholds are authored. All main interval measurements are integer source samples.','Ocelot/DDS9 could not be evaluated where source pose channels are absent; no carried pose or native idle was invented. Player hands are outside this sweep.','Clean/overlay tracks have no fresh MOVE before3214; early missing data is not extrapolated.','No complete native FOVA/material/physics solve, gameplay timing, attachment command, visible ownership transfer or weapon behavior is proved.','The pose/control solver is the reviewed source parent-composition reconstruction, not a new independent native pose oracle.'],
 'sources':{'FSMFormat':{'url':'https://github.com/mgsvmoddingwiki/mgsvmoddingwiki.github.io/blob/2326cdf753a6fcfefb1867dd66ed97a078d4d114/wiki/FSM.md','sha256':'feb6de4bc6084cb1eaa7b0656f6058e808b89687c3e2784487abe18f323082ad','source':'MGSV MCP cached primary repository; accessed this task'},
 'quaternionImplementation':'https://github.com/captainzero93/Fox_Parser/blob/e889474b7aa80a2dacc08e2cca6a997baad2f013/MgsvModBldr.Tools.Anim/AnimBitReader.cs',
 'sandLayout':'https://github.com/kapuragu/FoxEngineTemplates/blob/14e1396e109a81d99f96f6e873663c3a8e28a9ed/sand.bt',
 'eventLayout':'https://github.com/kapuragu/FoxEngineTemplates/blob/14e1396e109a81d99f96f6e873663c3a8e28a9ed/common/anim_common.bt',
 'sameSceneNames':'https://github.com/Atvaark/FoxTool/blob/be69b04acfaa26725864de1908e2059e7b923676/FoxTool/Fox/FoxStringLookupLiteral.cs',
 'FoxREBaseline':'https://github.com/WannabeCoderLuc/foxre-wiki/blob/f14a8a1575671e483d66a613b9a8d2c2c42d3d72/docs/explain/game-data.md',
 'sourceQualification':'Decoder, SAND/event and FoxTool provenance reused from the pinned retained case. Two attempts to open the pinned FMDL template via web returned cache miss; no fresh template interpretation is claimed.'}}
 source_paths=[A/'fpkd-companions/TARGET-BINDINGS-R2.PRIVATE.json',A/'r2/010040-STRUCTURE.PRIVATE.json',A/'weapon-handoff-check/DISARM-SOURCE-CHECK.PRIVATE.json',A/'weapon-handoff-check/SCENE-WEAPON-EVENTS.PRIVATE.json',A/'010040-dd-pair-qualification/DDS3-RIG-JOIN.PRIVATE.json',A/'010040-dd-pair-qualification/measure_dd_move_r2.py',A/'010040-dd-pair-qualification/render_dds3_pair_r2.py',A/'gani-compatibility-check/compare_gani_layout.py',DEC/'FmdlReader.py',Path(FmdlReader.native_materials.__file__)]
 findings['inputSourcePins']=[{'path':str(p),'bytes':p.stat().st_size,'sha256':sha(p)}for p in source_paths]
 text=f'''# Private 010040 blade / hand source result

The source supports a **DD10 right-hand blade-follow reference**, followed by blade separation. It does **not** establish a same-blade transfer from DD10 to DD1 or a native Soldier2 accessory API. All visuals are reconstructed owned assets, not game/video captures.

| Target | Exact tracks | Measured result |
| --- | --- | --- |
| HM_bl00_main0_def1 | SKEL19 / MOVE20 | Within20cm of DD10-right at every integer sample2531–3125. The tighter2712–2839 span preserves one hand-relative transform within4.134mm/1.750° while the hand travels0.558m and turns129.79°. The span ends in a substantial stock held pose. |
| HM_bl00_main0_def | SKEL17 / MOVE18 | Stored MOVE begins3214, configured model show3265. Near DD1 waist first, then DD1-right at3307–3397 (89.53–142.52mm from the hand-bone origin). Relative rotation changes179.05° there: the whole91-frame interval is not one fixed rigid grip. |
| HM_bl00_blod0_cov | SKEL15 / MOVE16 | Exactly coincident with MOVE18 in all184 available samples. Its actual geometry-group configuration is recorded in BLOODY-MODEL-VISIBILITY.PRIVATE.json; model show alone is insufficient to infer visible overlay. |

DD1 is SKEL23/MOVE25; DD10 SKEL26/MOVE28. Both actual hands plus the waist were evaluated on all17 DDS3 actors at911 integer source frames2487–3397. Actual low32 hand-bone identities are right38b1433c / left3e2d77e5. The prop anchor is the real BL00 model root f08b256e at zero model pivot, composed through its stored SKEL and MOVE. No grip point was guessed. The coordinate audit finds {root_space['storedRootVectorRecords']} stored prop-root vector records, maximum norm {root_space['maxStoredRootVectorNorm']:.9g}; missing channels remain unknown. See HAND-PROP-MEASUREMENTS.PRIVATE.json and PROP-SPACE-AUDIT.PRIVATE.json for offsets/flags and exact selected-byte hashes.

At2487 DD10's mesh hashccf6adde1f33 is commanded hidden as def1 is shown. That exact hash is DDS3 group13, structurally assigned to mesh25; its two skin-bone identities and indices are retained in the receipt. It is an actor mesh/configuration transition, not an owner-transfer command. At3397 an opaque ExecCommand includes the exact BL00 root-bone literal; its operation and other target arguments remain unresolved. Clean/overlay and def1 stay at least983.44mm apart over their184 overlapping stored samples. No same-object receiving-hand interval is established.

**Useful next paired source window:3099–3171.** At the reviewed3123 sample the white MOVE20 blade remains near DD10-right; by3135 it is clearly separate in both views. The source shows separation, not its game-logic cause or a receiving owner. Ocelot and DDS9 were checked on their own exact retained FMDL hierarchies; {len(alternate['unknownChannels'])} actor/frame records remain unknown ({dict(unknown)}), without invented carried/native poses. Player hands are not covered.

The inert STATIC-RIGHT-HAND-FIXTURE.PRIVATE.json exports exact bone-to-prop and separately referenced CNP_RIGHT_HAND transforms calibrated at2712. Across128 source samples the fixed prediction is within4.134mm/1.750°. The wrong left socket misses by at least954.56mm; shifting the correct hand12 source frames yields up to1172.58mm error. {fixture_limits}

Private visuals: [hand-follow](visual-r4/DD10-right-hand-follow.titled.gif), [separation](visual-r4/DD10-blade-separation-marked.titled.gif), [DD1 distinct blade](visual-r4/DD1-distinct-blade-marked.titled.gif). Each has a clean render sequence, thumbnail and two-view review sheet. All29 R4 rendered samples were inspected. White=MOVE20; green=MOVE18; colored hand/prop markers are diagnostic and can show occluded anchors. Same-package heads are appearance references; native FOVA/material/physics and frame rate are not reproduced. The selected sequence display rate is6fps, not measured native timing.

Reproduce in a fresh private sibling case with these authored sources: Inspect-Inputs.py → Measure-Blade-Hands.py → Analyse-Measured-Relations.py / Qualify-Intervals.py / Audit-Prop-Space.py / Check-Alternate-Hands.py → Render-Blade-Hand-References-r4.py → Make-Final-Review.py. Run with the already used C:/Python314/python.exe -B; each output refuses overwrite. The final renderer reuses the same67-unit /96-bone scene parent solve and compares its named hands against the first pass. This is a consistency check, not a new native oracle. R1's before-execution SyntaxError and R2's camera-closure failure are preserved; R3/R4 succeeded CPU-only without Blender/GPU.

Credits/provenance: Konami owned game data remains private; [kapuragu layout sources]({findings['sources']['sandLayout']}), [captainzero93 decoder]({findings['sources']['quaternionImplementation']}), [Atvaark name reader]({findings['sources']['sameSceneNames']}), [MGSV wiki/MCP FSM baseline]({findings['sources']['FSMFormat']['url']}) and [FoxRE baseline]({findings['sources']['FoxREBaseline']}). Exact local input/output hashes are in the closed receipt. The full FSM identity is the earlier verified88699033…; this task checks selected payload/header bytes and stable private-file identity, without claiming a fresh whole-FSM/DAT hash. No original game source, installation, native state, canonical file, Git or public artifact was changed.

Next required input: the exact3397 operation/typed binding, or a demonstrated ordinary-Soldier2 accessory attachment contract. The current world matrices and static fixture are ready for further **offline** body/prop comparison. Keep native dispatch and visible transfer unproved.
'''
 with(H/'HANDOFF.md').open('x',encoding='utf-8')as f:f.write(text)
 with(H/'MODLOG.md').open('x',encoding='utf-8')as f:f.write('2026-11-19: closed one selected010040 scene hand/prop investigation. Exact matrices/visibility, moving-hand candidate, separate-object and wrong-clock controls, six private two-view references. No native game, archive, canonical or Git writes. See HANDOFF.md and CLOSED-BLADE-HAND-RESULT.PRIVATE.json.\n')
 findings['artifactPins']=[{'path':p.relative_to(H).as_posix(),'bytes':p.stat().st_size,'sha256':sha(p)}for p in H.rglob('*')if p.is_file()]
 write('CLOSED-BLADE-HAND-RESULT.PRIVATE.json',findings)
 ack={'writer':'animation_library_references','closed':True,'noFurtherWritesPlanned':True,'receipt':{'path':str(H/'CLOSED-BLADE-HAND-RESULT.PRIVATE.json'),'sha256':sha(H/'CLOSED-BLADE-HAND-RESULT.PRIVATE.json')},'handoff':{'path':str(H/'HANDOFF.md'),'sha256':sha(H/'HANDOFF.md')},'scope':'Private authored evidence and reconstructed references only; no native or shared changes.'}
 write('WRITER-ACK.PRIVATE.json',ack)
 print(json.dumps({'receipt':ack['receipt'],'handoff':ack['handoff'],'ackSHA256':sha(H/'WRITER-ACK.PRIVATE.json'),'bloodModel':blood_audit,'propRootSpace':root_space,'alternateUnknown':dict(unknown),'staticFixtureSHA256':sha(H/'STATIC-RIGHT-HAND-FIXTURE.PRIVATE.json'),'visualR4ReceiptSHA256':sha(H/'visual-r4/VISUAL-RECEIPT.PRIVATE.json'),'replaySourceSHA256':sha(H/'Measure-Blade-Hands.py'),'renderSourceSHA256':sha(H/'Render-Blade-Hand-References-r4.py')},indent=2))
if __name__=='__main__':main()
