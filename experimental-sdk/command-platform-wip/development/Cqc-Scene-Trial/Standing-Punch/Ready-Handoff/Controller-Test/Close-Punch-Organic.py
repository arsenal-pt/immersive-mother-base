"""Close the qualified private candidate; only evidence is written."""
from pathlib import Path
import hashlib,json
Q=Path(__file__).resolve().parent;N=Q.parent;F=Q/'final'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def pin(p):return {'path':str(p),'bytes':p.stat().st_size,'sha256':sha(p)}
def load(p):return json.loads(p.read_bytes())
def save(p,x):
 with p.open('x',encoding='utf-8',newline='\n')as f:json.dump(x,f,indent=2,allow_nan=False);f.write('\n')
def punch(x):return next(t['terminal'] for t in x['terminals'] if t['terminal'].get('rehearsal')=='punch_counter')
def main():
 result=F/'ORGANIC-PUNCH-REGRESSION.PRIVATE.json'
 assert sha(result)=='13ea321bf477e0c6623c3fd4fc0c97f4f6a54b1da2b92d517d90eb4fc68a23cd'
 r=load(result);candidate=Path(r['candidateMod'])
 assert sha(candidate/'nlab/NativeCqcTraining.lua')==r['controllerSHA256']
 packets=[];slow=[]
 for stem,model in [('candidate_faults','common_origin'),('candidate_encoded_faults','encoded_endpoint')]:
  for slot in (1,2):
   raw=Q/f'comparison-r1/{stem}.PRIVATE-punch_walked_{slot}.PRIVATE.json';x=load(raw)
   cl=next(c for c in x['classes'] if c['scene']=='punch_counter')
   out=F/f'{model}-walked-station{slot}-PUNCH-GROUP.PRIVATE.json'
   save(out,{'native':False,'originalActive':cl['originalActive'],'last':punch(x),'raw':pin(raw),'selectedWalkedStation':slot,'positionModel':model})
   packets.append(pin(out))
   raw=Q/f'comparison-r1/{stem}.PRIVATE-punch_slow_{slot}.PRIVATE.json';x=load(raw)
   ledger=[e for e in x['callbackLedger'] if e['scene']=='punch_counter' and not e['hold']]
   delayed=x['delayRecord'];assert delayed['slot']==slot and delayed['extraDelay']==.8
   own=[e for e in ledger if e['slot']==slot and e['ordinal']==1]
   other=[e for e in ledger if e['slot']==3-slot and e['ordinal']==2]
   nextown=[e for e in ledger if e['slot']==slot and e['ordinal']==2]
   assert len(own)==len(other)==len(nextown)==2
   assert max(e['issuedAt'] for e in other)<delayed['firstDeliveredAt']
   assert min(e['issuedAt'] for e in nextown)>=max(e['firstDeliveredAt'] for e in own)
   slow.append({'positionModel':model,'slowStation':slot,'delayedActor':delayed['id'],'delaySeconds':.8,
    'delayedRealCallbackAt':delayed['firstDeliveredAt'],'fastStationNextFullAt':min(e['issuedAt']for e in other),
    'slowStationNextFullAt':min(e['issuedAt']for e in nextown),'fastAdvancedBeforeOtherCallback':True,'raw':pin(raw)})
 save(F/'INDEPENDENT-STATION-TIMING.PRIVATE.json',{'native':False,'rows':slow})
 authored=[Q/f for f in ['Build-Punch-Organic-r3.py','Run-Punch-Organic-r2.py','Exercise-Punch-Organic.lua','Run-Organic-Comparison.py','Measure-Punch-Handoffs-r3.py','Review-Organic-Handoff.py','Close-Punch-Organic.py']]
 modules=[candidate/'nlab/NativeCqcTraining.lua']
 dependencies=[
 N/'imb-arm-check-package-20261119/scene.17/core/GameDir/mod/nlab/NativeCqcTraining.lua',
 N/'imb-cqc-facing-20261118/Test-Cqc-Facing.lua',
 N/'imb-standing-role-anchor-20261120/paired-roles/ROLE-BINDINGS.PRIVATE.json',
 N/'imb-scene22-role-facing-20261120/ROLE-FACING-BOUND.PRIVATE.json']
 save(F/'SOURCE-MANIFEST.PRIVATE.json',{'productionLua':list(map(pin,modules)),'authored':list(map(pin,authored)),'readOnlyDependencies':list(map(pin,dependencies)),
  'baselineMod':str(N/'imb-stage-actor-local-20261120/scene.22/core/GameDir/mod'),'lua51Libraries':'G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/python-libs',
  'onlyChangedPayload':'nlab/NativeCqcTraining.lua','all21PayloadHashes':r['candidate21LuaSHA256'],'addedInstallerTargets':0,'rawAssetsOrMediaChanged':False})
 text="""# Private on-mark punch continuation

The ordinary 0.25-second fixture's on-mark pause falls from 0.60 to 0.10 seconds. The next round requires both real full ends and fresh ordinary readiness at both own marks. It sends no inter-round hold in that direct case. First arrivals and genuine off-mark recovery retain the actual six-frame hold and acknowledgment.

Only candidate-r3/core/GameDir/mod/nlab/NativeCqcTraining.lua changes: fca6a99cc96867f5640b47b3e5bfa9b08b7f99378270c5449518f3564e0ab353. The other 20 payloads, assets, marks, spatial arguments, collision flags, 304 intervals and twelve-second deadline are unchanged. Mutations remain on ordinary updates, never inside callbacks.

At update cadences 0.10/0.25/0.50 seconds, baseline pauses are 0.35/0.60/1.35 seconds; candidate pauses are 0.05/0.10/0.35 seconds. Remaining wait is to the next ordinary update, not frame-immediate native playback.

The 28 comparison executions plus two initial normal runs pass. Both reporting models, slow stations, real modeled 120 mm walking, missing/stale/duplicate ends, foreign ownership, replacement, muster, priority, direct HoldForMuster compatibility and old kick controls are covered. Each normal run has16 unique full starts/ends,12 direct admissions and4 actual initial holds; each station completes4 rounds/2cycles and clean duty release. All full spatial command fields across all4 classes match their baselines; requested punch horizontal correction is zero in these runs.

During genuine walking, the positioned partner waits1.10s:0.85s at its previous endpoint plus0.25s through the actual short matched hold. Route issue to hold remains0.50s. This separate wait is preserved and reported. Source poses and feet are not changed or freshly decoded.

Normal and four mixed packets here contain originalActive and last from the actual executions. Direct starts record admissionKind=completed_round_at_own_mark, actual priorEndCommandId/ReceivedAt/Path/Position and markAdmission. Hold IDs/paths are absent. Real setup uses real_matched_hold_end plus actual holdCommandId/holdPath/holdEndReceivedAt and walkedReturn only where a route was really issued. There is no synthetic setup ACK.

Reproduce only in a fresh sibling under N. Copy the authored files in SOURCE-MANIFEST.PRIVATE.json, then run Build-Punch-Organic-r3.py. Run-Punch-Organic-r2.py accepts --mod, --out, --cases, --ordinary-cadence and --position-model. Run-Organic-Comparison.py runs the finite matrix. Measure-Punch-Handoffs-r3.py accepts a raw packet. Review-Organic-Handoff.py expects the two initial normal outputs named in its files map. The read-only retained source and Lua5.1 dependencies are in the manifest. Do not rerun generators into this closed folder.

Everything here is offline modeled evidence. Native feet, actual actor yaw, collision and visible blending remain unproved. Root owns package/reviewer integration, the reference render, native trial and canonical save. Old.22 and rejected copies remain immutable.
"""
 (F/'HANDOFF.md').write_text(text,encoding='utf-8',newline='\n')
 receipt={'status':'CLOSED_PRIVATE_PUNCH_ORGANIC_HANDOFF','writer':'CLOSED','noFurtherWrites':True,'native':False,
  'candidateController':pin(modules[0]),'regression':pin(result),'manifest':pin(F/'SOURCE-MANIFEST.PRIVATE.json'),'handoff':pin(F/'HANDOFF.md'),
  'independentStationTiming':pin(F/'INDEPENDENT-STATION-TIMING.PRIVATE.json'),'mixedPackets':packets,
  'normalPackets':[pin(F/'candidate025-PUNCH-GROUP.PRIVATE.json'),pin(F/'candidateEncoded-PUNCH-GROUP.PRIVATE.json')],
  'old22Unmodified':sha(N/'imb-stage-actor-local-20261120/scene.22/core/GameDir/mod/nlab/NativeCqcTraining.lua')==r['baseControllerSHA256'],
  'candidate21LuaStillExact':all(sha(candidate/k)==v for k,v in r['candidate21LuaSHA256'].items()),
  'sourceOnlyNoInstallOrArchiveChange':True}
 save(F/'CLOSED-PUNCH-ORGANIC.PRIVATE.json',receipt)
 save(F/'WRITER-ACK.PRIVATE.json',{'writer':'CLOSED','noFurtherWrites':True,'closed':pin(F/'CLOSED-PUNCH-ORGANIC.PRIVATE.json'),'nativeAuthorityExercised':False})
 print(json.dumps({'closure':pin(F/'CLOSED-PUNCH-ORGANIC.PRIVATE.json'),'ack':pin(F/'WRITER-ACK.PRIVATE.json'),'manifest':pin(F/'SOURCE-MANIFEST.PRIVATE.json'),'handoff':pin(F/'HANDOFF.md'),'slow':slow,'mixedPackets':packets,'normalRaw':r['rawNormalInputs']['candidate025']},indent=2))
if __name__=='__main__':main()
