"""Measure paired skinned DD hand and forearm geometry on the authored preview clock."""
from pathlib import Path
import argparse
import json
import runpy

import numpy as np


def selected_mesh(parts, hierarchy, roots):
    selected=set(roots)
    for joint in hierarchy:
        if joint["parentIndex"] in selected:
            selected.add(joint["boneIndex"])
    result={}
    for key in ("local","w","target"):
        groups=[]
        for m in parts:
            mask=np.sum(np.isin(m["target"],tuple(selected))*m["w"],axis=1)>=.80
            if np.any(mask):
                groups.append(m[key][mask])
        result[key]=np.concatenate(groups)
    return result


def nearest(a,b):
    score=float("inf")
    for start in range(0,len(a),64):
        delta=a[start:start+64,None,:]-b
        score=min(score,float(np.einsum("ijk,ijk->ij",delta,delta).min()))
    return score**.5


def ranges(values, maximum):
    active=np.flatnonzero(np.asarray(values)<=maximum)
    return [[int(x[0]),int(x[-1])] for x in np.split(active,np.where(np.diff(active)>1)[0]+1) if len(x)]


def main(work, pair, reader, contact, watch):
    render=runpy.run_path(str(work/"Render-Counter-Cycle.py"))
    check=runpy.run_path(str(work/"Check-Counter-Cycle.py"))
    clips,_=check["load_actions"](contact,watch)
    hierarchy=json.loads((pair/"DDS3-RIG-JOIN.PRIVATE.json").read_bytes())["fmdlBoneHierarchy"]
    geometry,_,_,skinned=render["read_meshes"](pair,reader)
    # Select the original skin vertices by their .80 accumulated joint/subtree influence.
    # The same DDS3 body is used by both actors. Head meshes have no vertices in these groups.
    roles={"leftHand":(8,),"rightHand":(12,),"leftForearmAndHand":(7,),"rightForearmAndHand":(11,)}
    selection={k:selected_mesh(geometry[0],hierarchy,root) for k,root in roles.items()}
    distances={}; minimum=[]
    for frame in range(len(clips["counter"])):
        hands=[]
        for clip in ("counter","fall"):
            pose=clips[clip][frame]
            rot=render["rotations"](pose[:,3:])
            hands.append({k:skinned(m,rot,pose[:,:3]) for k,m in selection.items()})
        values=[]
        for a in ("leftHand","rightHand"):
            for b in roles:
                distance=nearest(hands[0][a],hands[1][b])*1000
                distances.setdefault(a+" to "+b,[]).append(distance)
                if b.endswith("Hand") and "Forearm" not in b:
                    values.append(distance)
        minimum.append(min(values))
    per_pair={k:dict(closestMm=min(v),closestFrame=int(np.argmin(v)),within25mm=ranges(v,25)) for k,v in distances.items()}
    out=dict(scope="Nearest selected skinned mesh vertices across the two simultaneous DD bodies on an authored preview clock.",
        originalSharedClockProved=False,nativeGameplay=False,visiblePropTransferProved=False,frames=len(minimum),
        verticesPerGroup={k:len(v["target"]) for k,v in selection.items()},
        perPair=per_pair,handToHandWithin25mm=ranges(minimum,25),handToHandWithin50mm=ranges(minimum,50),
        minimumHandToHandMm=float(min(minimum)),frameOfMinimum=int(np.argmin(minimum)),
        limits="Distances sample vertices. Individual fingers, moving props, triangle penetration and actual game event timing require additional evidence.")
    with (work/"PAIRED-HAND-PROXIMITY.PRIVATE.json").open("x",encoding="utf8") as stream:json.dump(out,stream,indent=2)
    print(json.dumps({k:out[k] for k in ("verticesPerGroup","handToHandWithin25mm","minimumHandToHandMm","frameOfMinimum")}))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("work","pair","reader","contact","watch"):p.add_argument(key,type=Path)
    main(**vars(p.parse_args()))
