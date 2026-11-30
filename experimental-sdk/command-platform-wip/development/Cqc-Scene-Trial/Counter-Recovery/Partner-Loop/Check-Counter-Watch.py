"""Independently measure packed watch/readback and linearly skin retained boot weights.
This is offline numeric evidence, not visual or gameplay acceptance.
"""
from pathlib import Path
import hashlib,json,math,sys
import numpy as np

CASE=Path(__file__).resolve().parent
C=CASE.parent
CONTACT=C/'imb-cqc-soldier-counter-20261118/counter-ground/forward-contact'

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def angle(a,b):
    a=a.astype('f8');b=b.astype('f8')
    a/=np.linalg.norm(a,axis=-1,keepdims=True);b/=np.linalg.norm(b,axis=-1,keepdims=True)
    chord=np.minimum(np.linalg.norm(a-b,axis=-1),np.linalg.norm(a+b,axis=-1))
    return np.degrees(4*np.arcsin(np.minimum(1,chord*.5)))
def seam(a,b):return dict(maximumPositionM=float(np.linalg.norm(a[...,:3]-b[...,:3],axis=-1).max()),
                           maximumDegrees=float(angle(a[...,3:],b[...,3:]).max()),bitExact=bool(np.array_equal(a,b)))
def rotate(q,p):
    q=q/np.linalg.norm(q,axis=-1,keepdims=True)
    v=q[...,:3];w=q[...,3,None]
    return p+2*np.cross(v,np.cross(v,p)+w*p)
def sole(weights,body):
    rows=[]
    for vertex in weights:
        p=np.zeros((len(body),3))
        for i in vertex:
            j=body[:,i['bone']];local=np.asarray(i['local'],dtype='f8')
            p+=i['weight']*(rotate(j[:,3:],local)+j[:,:3])
        rows.append(p)
    return np.stack(rows,axis=1)

def main(run):
    source=json.loads((run/'INPUTS.PRIVATE.json').read_bytes())
    for r in source['inputs']:
        p=Path(r['path']);assert p.stat().st_size==r['bytes'] and sha(p)==r['sha256'],p
    r=json.loads((run/'WATCH-READBACK.PRIVATE.json').read_bytes())
    assert r['intervals']==451 and r['cut']==221 and r['remainingFallIntervals']==18
    q=np.fromfile(run/'watch.quarter.world.f32',dtype='<f4').reshape(1805,96,7).astype('f8')
    w=np.fromfile(run/'watch.world.f32',dtype='<f4').reshape(452,96,7).astype('f8')
    assert np.array_equal(q[::4],w) and np.isfinite(q).all()
    counter=np.fromfile(CONTACT/'counter-ground.world.f32',dtype='<f4').reshape(168,96,7).astype('f8')
    step=np.fromfile(CONTACT/'step_counter-ground.world.f32',dtype='<f4').reshape(97,96,7).astype('f8')
    joins=dict(counterToWatch=seam(counter[-1],w[0]),watchToActualWalk=seam(w[-1],step[0]),endToStart=seam(w[-1],w[0]))
    for k,s in joins.items():assert s['maximumPositionM']<1e-5 and s['maximumDegrees']<.001,(k,s)
    for o in r['outputs']:
        p=run/(o['name']+'.gani.body');assert sha(p)==o['sha256'] and p.stat().st_size==o['bytes']
        assert int.from_bytes(p.read_bytes()[:4],'little')==o['intervals'] and o['selectedSeconds']<12
    controls=json.loads((run/'WATCH-CONTROLS.PRIVATE.json').read_bytes())['frames']
    fixed=r['fixedSlots'];root_fixed=all(all(row[s]==controls[0][s] for row in controls) for s in fixed)
    assert root_fixed
    weightfile=CONTACT.parent/'SOLE-WEIGHTS.PRIVATE.json';d=json.loads(weightfile.read_bytes())
    feet={}
    for side in ['left','right']:
        assert len(d['feet'][side])==142
        a=sole(d['feet'][side],q);base=sole(d['feet'][side],counter[-1:])[0]
        mask=base[:,1]<=base[:,1].min()+.020;move=a[:,mask]-base[mask]
        low=a[:,:,1].min(axis=1)
        feet[side]=dict(weightedVertices=142,minimumYMetres=float(low.min()),maximumLowestYMetres=float(low.max()),
            baselineLowestYMetres=float(base[:,1].min()),horizontalDriftM=float(np.linalg.norm(move[:,:,[0,2]],axis=-1).max()),
            verticalDriftM=float(np.abs(move[:,:,1]).max()),maxHorizontalSpeedMpsAtSelected30=float(np.linalg.norm(np.diff(a[:,mask][:,:,[0,2]],axis=0),axis=-1).max()*120),
            maxVerticalSpeedMpsAtSelected30=float(np.abs(np.diff(a[:,mask,1],axis=0)).max()*120))
    bones={}
    for name,i in [('pelvis',0),('chest',2),('neck',3),('head',4),('leftWrist',8),('rightWrist',12)]:
        a=w[:,i];bones[name]=dict(index=i,maxPositionFromStartM=float(np.linalg.norm(a[:,:3]-a[0,:3],axis=-1).max()),
            maxRotationFromStartDegrees=float(angle(a[:,3:],a[0,3:]).max()),
            maxSamplePositionStepM=float(np.linalg.norm(np.diff(a[:,:3],axis=0),axis=-1).max()),
            maxSampleRotationStepDegrees=float(angle(a[1:,3:],a[:-1,3:]).max()))
    differences=np.any(w[1:]!=w[:-1],axis=(1,2));unique=len(np.unique(w.reshape(452,-1),axis=0))
    edges={}
    for label,a,b in [('sourceBeforeWatch',counter[-2],counter[-1]),('watchFirstStep',w[0],w[1]),
                      ('watchLastStep',w[-2],w[-1]),('actualWalkFirstStep',step[0],step[1])]:
        edges[label]=seam(a,b)
    split=r['joins']['watchAtoB']
    passed=(root_fixed and all(f['horizontalDriftM']<.0003 and f['verticalDriftM']<.0003 and f['minimumYMetres']>-.0035 and f['maximumLowestYMetres']<.012 for f in feet.values())
            and unique>430 and differences.sum()>430 and bones['head']['maxRotationFromStartDegrees']>6
            and bones['chest']['maxRotationFromStartDegrees']>.5 and min(bones[k]['maxPositionFromStartM'] for k in ['leftWrist','rightWrist'])>.005
            and split['MaxMetres']<1e-5 and split['MaxDegrees']<.001)
    result=dict(status='PASS_OFFLINE_NUMERIC_VISUAL_PENDING' if passed else 'FAIL',passed=bool(passed),
        kind='NEW_AUTHORED_COUNTER_WAIT_NOT_STOCK_IDLE',joins=joins,sectionJoin=split,bones=bones,feet=feet,
        distinctDecodedPoses=unique,changingAdjacentIntervals=int(differences.sum()),intervals=451,selectedRate=30,
        timing=dict(commonStart=True,standingEnds=167,fallEnds=185,recoverAEnds=388,recoverBEnds=618,
                    waitRange=[167,618],watchAPoses=[0,221],watchBPoses=[221,451],durationSeconds=451/30,
                    originalSharedGameplayClockProven=False,nativeRateProven=False),
        endpointNeighbourSteps=edges,actorRootHeadingAndAllLegControlsConstant=root_fixed,
        provenance='New nonrepeating endpoint-conditioned watch authored with the prior Command-Training ready-watch control method. No010060 pose or identified stock idle transplanted.',
        limitations=['No independent eye animation.','Boots retain their source fitted endpoint height; submillimetre skin deformation is measured, not declared zero.',
                     'No full-character preview was rendered or visually accepted in this packet.','Runtime scheduling/attachments/native play and original pair timing remain unproved.'],
        externalAssets=False,walkingBodyChanged=False,sourceContactChanged=False,gameplay=False,
        inputsSha256=sha(run/'INPUTS.PRIVATE.json'),watchReadbackSha256=sha(run/'WATCH-READBACK.PRIVATE.json'),
        ownSourceSha256=sha(Path(__file__)))
    with (run/'WATCH-QUALITY.PRIVATE.json').open('x',encoding='utf-8') as f:json.dump(result,f,indent=2)
    print(json.dumps(result,indent=2));assert passed,'Watch numeric admission failed'

if __name__=='__main__':main(Path(sys.argv[1]).resolve())
