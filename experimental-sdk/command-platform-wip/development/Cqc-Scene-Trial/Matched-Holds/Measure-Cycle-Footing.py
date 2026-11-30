"""Measure the nearest actual boot skin to the deck on every frame of the full cycle."""
from pathlib import Path
import importlib.util
import json
import sys
import numpy as np

def main(pair,helper,poses,file):
    spec=importlib.util.spec_from_file_location("skin_stations",helper)
    skin=importlib.util.module_from_spec(spec);spec.loader.exec_module(skin)
    model=skin.loader(pair)
    feet=skin.boot_meshes(model.load_skinned(skin.BODY))
    with np.load(poses,allow_pickle=False) as src:
        world=src["world"];phases=src["phase"]
    heights=np.empty((len(world),2,2))
    for f in range(len(world)):
        for person in range(2):
            mats,points=skin.transforms(world[f,person])
            for s,mesh in enumerate(feet.values()):
                heights[f,person,s]=model.skinned(mesh,mats,points)[:,1].min()
    rows={}
    for phase in dict.fromkeys(phases):
        low=heights[phases==phase].min(axis=2)
        rows[str(phase)]=dict(lowestBootMinMm=float(low.min()*1000),
                              lowestBootMaxMm=float(low.max()*1000),bothSolesAbove20mm=int((low>.02).sum()))
    with file.open("x",encoding="utf8") as out:
        json.dump(dict(decks=rows,frames=len(world),people=2,ordinaryGameplay=False,
                       allMinimumMm=float(heights.min()*1000),largestBothSolesAboveFloorMm=float(heights.min(axis=2).max()*1000),
                       shoeVertices={s:len(mesh["target"]) for s,mesh in feet.items()}),out,indent=2)
    print(json.dumps(rows))
if __name__=="__main__":
    main(*(Path(x).resolve() for x in sys.argv[sys.argv.index("--")+1:]))
