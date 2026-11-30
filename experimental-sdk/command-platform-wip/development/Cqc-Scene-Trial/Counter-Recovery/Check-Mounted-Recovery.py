"""Select recovery candidates from one retained Soldier2 mount by the observed ending pose."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main(work,upstream,source,pair,bank):
    driver=load("counter_transfer",Path(__file__).with_name("Check-Counter-Transfer.py"))
    verified=driver.read_pinned(bank,"aa2204f1e453fcde568460a676c8cb44129a66177393d2cc8ef9f81834ef77cf")
    parser=pair.parents[1]/"motherbase-training-repair-20261026/sc14-upright295-source-r3/MtarRangeProof.py"
    driver.read_pinned(parser,"6ff5dbdaf25ba0dbc2cfa6c27830e59e94222ed5c301eb94b5f4917e6865be4f")
    ns=load("stock_mtar_ranges",parser).NS
    stream=io.BytesIO(verified)
    head=ns["MtarHeader"].read(stream)
    if head.file_count!=1353 or (head.track_count,head.segment_count)!=(18,56):
        raise ValueError("Unexpected stock Soldier2 mount")
    rows=[]
    for i in range(head.file_count):
        item=ns["MtarTableList2"].read(stream)
        start,length=item.tracks_offset,item.tracks_data_size
        if not (0<=start<=len(verified)-length and length>0):
            raise ValueError("Stock body ranges")
        rows.append(dict(ordinal=i,code=hex(item.path),offset=start,length=length))
    manifest=work/"MOUNTED-RANGES.PRIVATE.json"
    with manifest.open("x",encoding="utf8") as out:
        json.dump(dict(bankSHA256=hashlib.sha256(verified).hexdigest(),entries=rows),out,separators=(",",":"))
    driver.main(upstream,source,pair,bank,work/"mounted-rises",inventory=manifest)


if __name__=="__main__":
    main(*(Path(a).resolve() for a in sys.argv[1:]))
