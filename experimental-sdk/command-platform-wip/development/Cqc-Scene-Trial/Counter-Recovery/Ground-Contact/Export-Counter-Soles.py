"""Export just the ordinary soldier's weighted shoe samples for contact measurements."""
import hashlib
import json
from pathlib import Path
import runpy
import sys


def main(pair, tools, output):
    skin=runpy.run_path(str(tools/"Render-Station-Return.py"))
    model=skin["loader"](pair)
    body=model.load_skinned(skin["BODY"])
    sides=skin["boot_meshes"](body)
    shoedata={}
    for side,mesh in sides.items():
        rows=[]
        for ids,w,xyz in zip(mesh["target"],mesh["w"],mesh["local"]):
            row=[dict(bone=int(idx),weight=float(v),local=[float(c) for c in pt])
                 for idx,v,pt in zip(ids,w,xyz) if v>0]
            if not row or not all(0<=i["bone"]<96 for i in row):raise ValueError("Missing foot weight")
            rows.append(row)
        if len(rows)!=142:raise ValueError("Wrong ordinary soldier shoes")
        shoedata[side]=rows
    with output.open("x",encoding="utf8") as f:
        json.dump(dict(body=skin["BODY"],bodySha=hashlib.sha256((pair/skin["BODY"]).read_bytes()).hexdigest(),
                       feet=shoedata),f,separators=(",",":"),allow_nan=False)
    print("Exported 142 weighted shoe vertices per side")


if __name__=="__main__":
    main(*(Path(x).resolve() for x in sys.argv[sys.argv.index("--")+1:]))
