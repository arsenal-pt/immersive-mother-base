"""Prepare figures, then close this private offline punch-footwork evidence packet."""
from pathlib import Path
import hashlib,json,sys
import numpy as np
from PIL import Image,ImageDraw,ImageFont
H=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def record(p):return {'path':str(p),'bytes':p.stat().st_size,'sha256':sha(p)}
def newjson(p,x):
 with p.open('x',encoding='utf8')as f:json.dump(x,f,indent=2,allow_nan=False)
def figures():
 out=H/'visual';stills=[out/'titled'/f'{i:04}.png'for i in(0,48,120,208,280,312,428,516,588,620)]
 canvas=Image.new('RGB',(1440,1140),(20,26,30))
 for n,p in enumerate(stills):
  with Image.open(p)as im:canvas.paste(im.resize((720,228),Image.Resampling.LANCZOS),((n%2)*720,(n//2)*228))
 with(out/'Full-role-cycle-contact-sheet.png').open('xb')as f:canvas.save(f,format='PNG')
 canvas=Image.new('RGB',(1440,940),(24,31,37));pen=ImageDraw.Draw(canvas)
 font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',17);title=ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',22)
 pen.text((18,10),'Standing punch: both actors / actual weighted soles / 120 samples per selected second',font=title,fill='white')
 pen.text((18,42),'Grey = original packed motion; blue = corrected packed motion; shaded = newly authored forward swing',font=font,fill=(209,218,224))
 proof=json.loads((H/'PUNCH-FOOTWORK-QUALIFICATION.PRIVATE.json').read_bytes());row=0
 for name in('drill_lead','drill_partner'):
  old=np.fromfile(H/'packed/positions'/(name+'.soles.f32'),dtype='<f4').reshape(1217,2,142,3)
  new=np.fromfile(H/'fit-r7/positions'/(name+'.soles.f32'),dtype='<f4').reshape(1217,2,142,3)
  for ix,side in enumerate(('left','right')):
   top=82+row*204;left=75;right=1405;bottom=top+144
   for swing in proof['roles'][name]['feet'][side]['swing']:
    a=left+(right-left)*swing['first']/208;b=left+(right-left)*swing['last']/208;pen.rectangle((a,top,b,bottom),fill=(31,49,59))
   for mm in(0,50,100,150):
    y=bottom-7-mm*.86;pen.line((left,y,right,y),fill=(61,72,78));pen.text((12,y-9),str(mm),font=font,fill=(204,213,220))
   for z,color,width in((old,(141,145,150),2),(new,(99,198,244),2)):
    y=np.minimum(160,1000*z[:833,ix,:,1].min(axis=1));points=[(left+(right-left)*i/832,bottom-7-float(v)*.86)for i,v in enumerate(y)];pen.line(points,fill=color,width=width)
   pen.text((left,top-20),name+' / '+side+' boot minimum Y (mm)',font=font,fill=(239,243,245))
   maximum=max(x['afterMaximumAnchorErrorMm']for x in proof['roles'][name]['feet'][side]['stances'])
   pen.text((left,bottom+6),f'Forward intervals0-208 | maximum selected stance material error {maximum:.3f}mm | walking208-304 remains byte/pose exact',font=font,fill=(211,221,226));row+=1
 pen.text((18,911),'Private rig/mesh reconstruction; y=0 authored reference deck. Source hand/root clocks retained. Native blend, placement and gameplay remain unproved.',font=font,fill=(207,216,222))
 with(out/'Both-actors-weighted-footing-labeled.png').open('xb')as f:canvas.save(f,format='PNG')

def close():
 proof=json.loads((H/'PUNCH-FOOTWORK-QUALIFICATION.PRIVATE.json').read_bytes())
 old=json.loads((H/'PACKED-PUNCH-REVIEW.PRIVATE.json').read_bytes());new=json.loads((H/'CORRECTED-PUNCH-REVIEW-R7.PRIVATE.json').read_bytes())
 for role in proof['roles']:
  for side in('left','right'):
   assert new['records'][role]['feet'][side]['standing']['flagged']==0,'Remaining standing skating candidate'
   assert new['records'][role]['feet'][side]['walking']['flagged']==0,'Return changed its contact classification'
 for seam in new['roleSwap']:
  assert all(not f['crossJoinFlags']for f in seam['feet']),'Unresolved across-role skating candidate'
 r2=H/'fit-r2/positions/drill_lead/drill_lead.gani.body';assert sha(r2)==proof['roles']['drill_lead']['newSha256']
 legacy=H.parent/'imb-cqc-return-20261118/deck-fit-20261118/candidate2/solver/CONTINUOUS-POSES.PRIVATE.json'
 oldworld=json.loads(legacy.read_bytes());legacyComparison={}
 for name in proof['roles']:
  a=np.asarray(oldworld[name]['world']);b=np.fromfile(H/'packed/positions'/(name+'.world.f32'),dtype='<f4').reshape(1217,96,7)[::4]
  delta=np.linalg.norm(a[:,:,:3]-b[:,:,:3],axis=2).max(axis=0)*1000
  legacyComparison[name]={'legacySha256':sha(legacy),'allBone0Through68PositionErrorMm':float(delta[:69].max()),'differentHelperPositionMm':{str(i):float(d)for i,d in enumerate(delta)if d>.001},'oldAuxiliaryPoseExportReproduced':False}
 sources=['Run-Punch-Readback.py','Export-Punch-Soles.cs','Build-Punch-Footwork.py','Build-Punch-Footwork-r2.py','Build-Punch-Footwork-r3.py','Build-Punch-Footwork-r3-generated.py','fit-r3/solver/Fit-Punch-Soles.cs','fit-r3/solver/Fit-Standing-Footwork.cs','Review-Packed-Punch.py','Check-Punch-Footwork-r7.py','Render-Punch-Comparison-r7.py','Run-Punch-Final.py','Freeze-Punch-Packet-r7.py','Read-Leg-Helpers.py','Read-Leg-Helpers.cs','Diagnose-Punch-Fit.py']
 sources += ['Refine-Punch-Takeoff-r4.py','Refine-Punch-Touchdown-r5.py','Refine-Punch-Touchdown-r6.py','Refine-Punch-Support-r7.py','Refine-Punch-Support-r7-generated.py','Render-Punch-Movement.py','Render-Punch-Movement-generated.py'];sources += ['Correct-Movement-Inset.py','Polish-Punch-Closure.py'];sourceRecords=[record(H/p)for p in sources];newjson(H/'AUTHORED-SOURCE-MANIFEST.PRIVATE.json',sourceRecords)
 results={}
 for name,r in proof['roles'].items():
  results[name]={'body':record(Path(r['body'])),'priorSha256':r['parentSha256'],'newSha256':r['newSha256'],'twoShoeSupportBeforeAfter':r['twoShoeSupportBeforeAfter'],'maxSelectedStanceMaterialErrorMm':{s:max(x['afterMaximumAnchorErrorMm']for x in r['feet'][s]['stances'])for s in('left','right')},'standingFlagsBeforeAfter':{s:[old['records'][name]['feet'][s]['standing']['flagged'],new['records'][name]['feet'][s]['standing']['flagged']]for s in('left','right')}}
 receipt={'status':'CLOSED_PRIVATE_CORRECTED_PAIR_OFFLINE','nativeGameplay':False,'mountedOrInstalled':False,'roles':results,'qualification':record(H/'PUNCH-FOOTWORK-QUALIFICATION.PRIVATE.json'),'beforeScreen':record(H/'PACKED-PUNCH-REVIEW.PRIVATE.json'),'afterScreen':record(H/'CORRECTED-PUNCH-REVIEW-R7.PRIVATE.json'),'bodySourceManifests':[record(H/p)for p in('packed/positions/PACKED-PUNCH-SHOES.PRIVATE.json','fit-r7/positions/PACKED-PUNCH-SHOES.PRIVATE.json')],'legHelperEvidence':record(H/'LEG-HELPER-DEPENDENCIES.PRIVATE.json'),'legacyPoseDecoderScope':legacyComparison,'sourceManifest':record(H/'AUTHORED-SOURCE-MANIFEST.PRIVATE.json'),'media':record(H/'visual/VISUAL-RECEIPT.PRIVATE.json'),'images':[record(H/'visual'/p)for p in('Both-actors-weighted-footing-labeled.png','Punch-before-after-contact-sheet.png','Full-role-cycle-contact-sheet.png')],'selectedMeshFramesInspected':True,'completeTwoRoundCycleRendered':True,'twoRoundsEncodedIntervals':620,'negativeHistory':['fit: rejected all83 orientation invariant; target residual30.492mm. Actual type11 leg helper rotations82/85 then qualified from DDS3 source.','fit-diagnostic: preserved exact nonleg positions, identified actual helper orientation change; not a rounding failure.','fit-r2: lead passed and exactly retained inR3; partner rejected weighted target residual90.019mm; R3 changes only measured support handoff windows.','Review-Packed-Punch-r1.py + REVIEW-R1-ERROR.txt: old JSON field shape error before any screen result.'],'limits':['Current packed solve uses53 drives/4IK/27 owned DDS3 helpers; never native evidence.','New ankle placements are authored forward motion on MGSV controls. Root,54 other channels, key times, hands/upper body, entry, complete385 quarter-sample walking return and96-bone reciprocal endpoints are preserved.','83 nonleg positions and81 orientations are exactly preserved; source-proven thigh-driven helpers82/85 may rotate.','Older auxiliary-position exports are not independently reproduced; all bone0-68 positions match and boot material confirms the same detected defects.','No engine blending, live deck/arrival, actor ownership, collision/FOVA/cloth, or native timing acceptance.']}
 receipt['negativeHistory'] += [
  'fit-r3: target fitting passed; four partner-right takeoff windows remained near137–143, up to137.960mm; two-shoe support5.817514mm at9.5 exceeded the unchanged5mm check.',
  'fit-r4: zero25mm screen flags; exactly one support sample139.75 remained5.384821mm (right6.185051mm), so strict support check was missed.',
  'fit-r5: forced1mm left touchdown at139 was unreachable; actual target residual2.990338mm, so no partner body was emitted.',
  'fit-r6: forced4mm touchdown still missed0.5mm target tolerance (0.676017mm); no partner body was emitted.',
  'fit-r7: retain left pose and soften early right-lift bump45→30mm. Every current strict numeric check passed; no further fitting.'
 ]
 receipt['qualificationFieldClarification']="Executed9055 receipt field openingAndWalkingReturn96BonesBitIdentical means only the initial frame0 pose plus all208–304 poses, not the entire opening. Leg footwork0–208 is authored;54 of56 controls (including root/hands and all rotations) remain byte-exact throughout."
 receipt['movementReview']=record(H/'visual-movement/MOVEMENT-REVIEW.PRIVATE.json')
 receipt['currentMissedNumericChecks']=[]
 receipt['supportMeaning']='Geometric proxy: the nearest of the two142-point weighted sole minima, checked at all833 standing quarter samples. This is not a measured force/weight distribution or native deck proof.'
 receipt['remainingLowPatchTravelMm']={role:{side:min(new['records'][role]['feet'][side]['standing']['largestEligible']['commonMm'],new['records'][role]['feet'][side]['standing']['largestEligible']['leastPointMm'])for side in('left','right')}for role in results}
 receipt['contactScreenThresholdMm']=25
 receipt['limits'].append('Zero25mm screen flags does not prove zero motion: eligible rotating/landing low patches still show up to22.005103mm least-point travel. Their visible acceptability remains for review; these windows are not automatically certified as true no-slip rolls.')
 logical={'drill_lead':'/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_drill_lead.gani','drill_partner':'/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_drill_partner.gani'}
 for role,path in logical.items():receipt['roles'][role]['logicalPath']=path
 receipt['inputCodePins']=record(H/'packed/INPUTS.PRIVATE.json') receipt['solverAndRecipePins']=record(H/'fit-r7/SOLVER-AND-RECIPE-PINS.PRIVATE.json') receipt['staticInsetCorrection']=record(H/'visual-movement/aspect-corrected/ASPECT-CORRECTION.PRIVATE.json') receipt['presentationCaveat']='Movement MP4/GIF foot insets expand the same crop to a fixed panel in both columns; their full-body panels retain proportions. For anatomical proportions use the unaltered two-view whole-cycle preview or aspect-corrected static details. No pose/trajectory data changed.'
 newjson(H/'CLOSED-PUNCH-FOOTWORK.PRIVATE.json',receipt)
 lines=['# Private standing-punch footwork correction','', 'Two corrected304-interval bodies (113,648 bytes each), unmounted and not native-tested. The source-derived hand/root clock and upper body are retained. Only ankle-goal keys16/19 change; forward authored steps replace low, coherent shoe sliding.','']
 for name,r in results.items():lines +=[f"- **{name}**: `{r['body']['path']}`",f"  Prior `{r['priorSha256']}` -> new `{r['newSha256']}`.",f"  Standing flagged windows L/R: {r['standingFlagsBeforeAfter']}; selected stance material bound: {r['maxSelectedStanceMaterialErrorMm']}mm."]
 lines+=['','All385 quarter-sample return poses and both source entry/endpoints are bit-identical. Both reciprocal96-bone seams pass. The complete620-interval role cycle is rendered in two views; selected mesh frames were inspected. Source-exact control clocks remain unchanged.','',f"Detailed support/footing and provenance: [closed receipt](CLOSED-PUNCH-FOOTWORK.PRIVATE.json), [physical qualification](PUNCH-FOOTWORK-QUALIFICATION.PRIVATE.json), [source pins](AUTHORED-SOURCE-MANIFEST.PRIVATE.json).",'','Actual source type11 helpers82/85 read thighs13/17; their orientations follow changed legs while83 other positions/81 orientations remain exact. R1 and R2 failures are retained. Older decoder exports differ at eight deformation-helper positions, so this result compares against the newly decoded exact original packed bytes; it does not reuse their auxiliary-pose proof.','', 'Views: `visual/Standing-punch-corrected-role-cycle.titled.gif`, `visual/Standing-punch-corrected-role-cycle.mp4`, `visual/Punch-before-after-contact-sheet.png`, `visual/Both-actors-weighted-footing-labeled.png`, `visual/Full-role-cycle-contact-sheet.png`. Native placement/blending/gameplay, cloth/FOVA and inter-actor collision remain open. No bank/archive/install/game/canonical changes were made.','']
 lines += ['Current strict checks all pass. Highest nearest weighted sole: lead3.488984mm (before3.488690), partner4.229057mm (before4.559903), across833 quarter samples per actor. Selected stance material bounds L/R: lead0.664/1.256mm; partner0.316/0.527mm. Full96-bone reciprocal seams are≤0.000304mm/0.000064degree.','',
 'This removes the large332.768/426.180mm translation defects, but zero25mm flags is not a zero-slip certificate: remaining eligible rotating/landing patches reach22.005mm least-point travel. Review the visible motion; native/gameplay acceptance remains open.','',
 'The historical9055 qualification field openingAndWalkingReturn96BonesBitIdentical means frame0 plus208–304 only. Opening/reply leg motion changes. Root, hands, all rotations and the other54/56 controls stay byte-exact. Source hand-contact clocks and the complete walked return are retained.','',
 'Continuous before/after: `visual-movement/Full-punch-walked-reset-before-after.mp4` (0–310). Quarter details: `Lead-original-worst-41-56.mp4`, `Partner-original-worst-117-123.mp4`, and `Partner-touchdown-and-lift-137-145.mp4` (135–147), under `visual-movement/`. Detail playback is explicitly4× slower display; GANI timing is unchanged. See `visual-movement/MOVEMENT-REVIEW.PRIVATE.json` for exact media identities.','',
 'Maintainable final recipe: `Build-Punch-Footwork-r3-generated.py` + `Refine-Punch-Support-r7-generated.py`; actual solver deltas are `fit-r3/solver/Fit-Punch-Soles.cs` and `fit-r3/solver/Fit-Standing-Footwork.cs`. Readback/QA: `Export-Punch-Soles.cs`, `Review-Packed-Punch.py`, `Check-Punch-Footwork-r7.py`. Views: `Render-Punch-Comparison-r7.py`, `Render-Punch-Movement.py` and its generated source. All pins and historical wrappers are in the authored-source manifest. No new Lua deployment targets, aliases or action-duration changes; root owns repacking.','']
 lines += ['Presentation note: initial before/after movie foot insets expand a fixed crop; full-body panels remain proportional. The original two-view full-cycle preview has no inset scaling. Proportion-correct static touchdown/worst-span details are in `visual-movement/aspect-corrected/`, with exact source/output pins. No additional renderer or encoder ran for that correction.','']
 with(H/'HANDOFF.md').open('x',encoding='utf8')as f:f.write('\n'.join(lines))
 ack={'writer':'animation_library_references','closed':True,'furtherWritesPlanned':False,'result':record(H/'CLOSED-PUNCH-FOOTWORK.PRIVATE.json'),'handoff':record(H/'HANDOFF.md'),'sourceManifest':record(H/'AUTHORED-SOURCE-MANIFEST.PRIVATE.json')}
 newjson(H/'WRITER-CLOSED.PRIVATE.json',ack);print(json.dumps(ack,indent=2));print(json.dumps(results,indent=2))
if __name__=='__main__':figures()if'--figures'in sys.argv else close()
