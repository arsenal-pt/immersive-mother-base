"""Measure the standing stock boot surface relative to each ankle in neutral model space."""
from pathlib import Path
import importlib.util
import json
import sys
import numpy as np

def main(pair,out):
    spec=importlib.util.spec_from_file_location("draw",Path(__file__).with_name("Render-Station-Return.py"))
    draw=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(draw)
    m=draw.loader(pair); body=m.load_skinned(draw.BODY); feet=draw.boot_meshes(body)
    identity=np.broadcast_to(np.eye(3,dtype=np.float32),(len(m.stock),3,3))
    shapes={}
    for side,ankle,toe in (("left",15,16),("right",19,20)):
        sole=m.skinned(feet[side],identity,m.stock)
        floor=float(sole[:,1].min())
        forward=m.stock[toe]-m.stock[ankle]
        shapes[side]=dict(ankle=ankle,toe=toe,standingAnkleAboveSole=float(m.stock[ankle,1])-floor,
                          footprintReferenceDirection=forward.tolist(),referenceSoleY=floor,
                          weightedVertexCount=len(sole))
    result=dict(bodySha256=draw.PINS[draw.BODY],feet=shapes)
    with out.open("x",encoding="utf8") as dest:json.dump(result,dest,indent=2)
    print(result)
if __name__=="__main__":
    main(*(Path(x).resolve() for x in sys.argv[sys.argv.index("--")+1:]))
