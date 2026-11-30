"""Place the four kick-route entrances between each pair's unchanged standing marks."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import runpy
import shutil
import struct

REGISTERED_PACKAGE = "9e23148d06c8804767b87a1dff7839630a61926cd8bc63aaa3ae2cfbbd1e5f7c"
MEMBER = Path("Assets/tpp/level/mission2/nlab/nlab_routes.frt")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def build(parent, output, native, project):
    original = json.loads((parent / "REGISTERED-WALK-INS.PRIVATE.json").read_bytes())
    common = runpy.run_path(str(project / "Cqc-Scene-Trial/Command-Approaches/Build-Registered-Approaches.py"))
    package = parent / "verify/nlab_training.fpk"
    xml = package.with_suffix(".fpk.xml").read_bytes()
    input_frt = (parent / "verify/nlab_training_fpk" / MEMBER).read_bytes()
    assert digest(package.read_bytes()) == original["packageSHA256"] == REGISTERED_PACKAGE
    assert digest(input_frt) == original["candidateFRT"] and original["inverseExact"]
    locations = common["read_routes"](input_frt)
    routes = original["routes"]
    assert len(routes) == 12
    data = bytearray(input_frt)
    allowed = set()
    pairs = {}
    for rec in routes:
        key = rec["hash32"]
        offset, _, _, nodes, events, ordinal = locations[key]
        assert nodes == 2 and events == 3 and rec["ordinal"] == ordinal and rec["offset"] == offset
        foot = struct.unpack_from("<3f", data, offset + 12)
        entry = struct.unpack_from("<3f", data, offset)
        assert tuple(rec["standing"]) == foot and tuple(rec["entry"]) == entry
        if rec["drill"] != "kick":
            continue
        guide = next(p for p in routes if p["drill"] == "punch" and (p["station"], p["side"]) == (rec["station"], rec["side"]))
        # The native swap walks toward this punch station. Put the kick approach
        # on that walked line so Fox turns once and finishes at its original mark.
        delta = [guide["standing"][i] - foot[i] for i in (0,2)]
        length = math.hypot(*delta)
        assert .69 < length < .72 and abs(guide["standing"][1] - foot[1]) < .01
        # Each soldier takes a small step to their own right as they turn in.
        # This gives the approaching partners separate paths on the deck.
        ux, uz = (v/length for v in delta)
        lateral = .04
        forward = math.sqrt(.60**2 - lateral**2)
        step = (forward*ux + lateral*uz, forward*uz - lateral*ux)
        for i, shift in zip((0,2), step):
            struct.pack_into("<f", data, offset + 4*i, foot[i] + shift)
            allowed.update(range(offset+4*i, offset+4*i+4))
        rec["entry"] = list(struct.unpack_from("<3f", data, offset))
        assert .5999 < math.dist(rec["entry"], foot) < .6001
        assert .09 < math.dist(rec["entry"],guide["standing"]) < .12
        pairs.setdefault(rec["station"], []).append(rec)
    assert len(pairs) == 2 and all(len(pair) == 2 for pair in pairs.values())
    assert all(math.dist(a["entry"], b["entry"]) > 1.1 for a,b in pairs.values())
    assert len(allowed) == 32 and common["read_routes"](data) == locations
    changed = {n for n,(before,after) in enumerate(zip(input_frt,data)) if before != after}
    assert changed and changed <= allowed
    restored = data.copy()
    for i in changed:
        restored[i] = input_frt[i]
    assert restored == input_frt
    output.mkdir(parents=True,exist_ok=False)
    temp=output/"temp"
    temp.mkdir()
    floor = common["verify_floor"](project,native,output,routes)
    gzs = native / "imbgr24b/tools/GzsTool.exe"
    common["checked"](gzs, "7c36a2b8bae42cea573dd38aa922c9215f1e19f90f08fa943afb6d49af87d809")
    for folder, payload in (("control", input_frt), ("candidate",data)):
        f=output/folder/"nlab_training_fpk"/MEMBER
        f.parent.mkdir(parents=True)
        f.write_bytes(payload)
        manifest=output/folder/"nlab_training.fpk.xml"
        manifest.write_bytes(xml)
        common["convert"](gzs,manifest,temp)
    assert (output/"control/nlab_training.fpk").read_bytes() == package.read_bytes()
    dest=output/"verify/nlab_training.fpk"
    dest.parent.mkdir()
    shutil.copyfile(output/"candidate/nlab_training.fpk",dest)
    common["convert"](gzs,dest,temp)
    folder=output/"verify/nlab_training_fpk"
    assert [f.relative_to(folder) for f in folder.rglob("*") if f.is_file()] == [MEMBER]
    assert (folder/MEMBER).read_bytes() == data and dest.with_suffix(".fpk.xml").read_bytes() == xml
    receipt=dict(parentFRTHash=digest(input_frt),parentFPKHash=REGISTERED_PACKAGE,routes=routes,editedBytes=len(changed),
                 changedEntrances=4,untouchedRoutes=744,inverseExact=True,candidateFRT=digest(data),
                 package=str(dest),packageBytes=dest.stat().st_size,packageSHA256=digest(dest.read_bytes()),floor=floor)
    (output/"REGISTERED-WALK-INS.PRIVATE.json").write_text(json.dumps(receipt,indent=2),encoding="utf-8")
    print("Reopened all 748 routes. Four approach entrances changed.",receipt["packageSHA256"],flush=True)


if __name__ == "__main__":
    args=argparse.ArgumentParser(description=__doc__)
    for key in ("parent","output","native","project"):
        args.add_argument("--"+key,type=Path,required=True)
    parsed=args.parse_args()
    build(parsed.parent,parsed.output,parsed.native,parsed.project)
