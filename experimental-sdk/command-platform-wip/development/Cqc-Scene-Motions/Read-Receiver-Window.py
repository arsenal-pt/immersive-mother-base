"""Recover the continuation of the two verified DDS3 scene roles from retained local assets."""
from bisect import bisect_right
from pathlib import Path
import hashlib
import importlib.util
import json
import argparse

def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result

def sha(data):
    return hashlib.sha256(data).hexdigest()

def read_window(pair, previous, first, end_exclusive, destination):
    scene_dir = pair.parent / "r2"
    structure = (scene_dir / "010040-STRUCTURE.PRIVATE.json").read_bytes()
    rig = json.loads((pair / "DDS3-RIG-JOIN.PRIVATE.json").read_bytes())
    assert sha(structure) == rig["sandStructureSha256"]
    structure = json.loads(structure)
    reader = module("read_scene_motions", pair / "measure_dd_move_r2.py")
    gani = module("source_packed_quats", pair.parent / "gani-compatibility-check" / "compare_gani_layout.py")
    bind = {int(t["skelTrack"]): t["units"] for t in rig["units"]}
    tracks = {t["id"]: t for t in structure["sand"]["tracks"]}
    old = json.loads(previous.read_bytes())
    if old["scene"] != "p51_010040_000_final" or first >= end_exclusive:
        raise ValueError("expected the low-morale pair and a nonempty interval")
    low, high = first, end_exclusive
    existing = {p["startFrame"]: p for p in old["packets"]}
    scene = scene_dir / "p51_010040_000_final.fsm"
    initial = scene.stat()
    packets = []
    reused = []
    new = []
    with scene.open("rb") as handle:
        for p in structure["fsm"]["streamDescriptors"]:
            start = p["startFrame"]
            count = p["frameCount"]
            if not (start < high and start + count > low):
                continue
            if start in existing:
                packet = existing[start]
                assert packet["chunk"] == p["chunk"] and packet["frameCount"] == count
                packets.append(packet)
                reused.append(start)
                continue
            offsets, flags, bounds, base, header_sha = reader.parse_packet(handle, p)
            def channel(c):
                seg = c["id"]
                flag = flags[seg]
                out = dict(segment=seg, type=c["type"], width=c["componentBits"], flags=flag)
                if flag & 2:
                    return dict(out, keys=None)
                off = offsets[seg]
                end = bounds[bisect_right(bounds, off)]
                data = reader.read_at(handle, p["offset"] + off, end-off)
                kind = (c["type"], c["componentBits"])
                if kind == (0,18):
                    keys = reader.q_keys(gani, data, flag, count)
                elif kind == (3,32):
                    keys = reader.decode_vec(data, flag, count)
                else:
                    raise ValueError(kind)
                return dict(out, keys=keys, extent=[off,end], sha256=sha(data))
            skeleton = {str(t): [dict(bodyBoneIndex=u["matchingBodyBoneIndices"][0], sourceUnitHash=u["nameHashHex"],
                                 channels=[channel(c) for c in u["segments"]]) for u in bind[t]] for t in (23,26)}
            move = {str(t): [channel(c) for c in tracks[t]["units"][0]["segments"]] for t in (25,28)}
            packets.append(dict(startFrame=start,frameCount=count,chunk=p["chunk"],base=base,
                                headerTableSha256=header_sha,skel=skeleton,move=move))
            new.append(start)
    end_info = scene.stat()
    assert (end_info.st_dev,end_info.st_ino,end_info.st_size,end_info.st_mtime_ns) == (initial.st_dev,initial.st_ino,initial.st_size,initial.st_mtime_ns)
    assert packets[0]["startFrame"] <= low < packets[0]["startFrame"]+packets[0]["frameCount"]
    assert packets[-1]["startFrame"]+packets[-1]["frameCount"] >= high
    assert all(a["startFrame"]+a["frameCount"]==b["startFrame"] for a,b in zip(packets,packets[1:]))
    output=dict(scene=old["scene"],windowHalfOpen=[low,high],oldWindowHalfOpen=old["windowHalfOpen"],
                tracks=old["tracks"],reusedPacketStarts=reused,newPacketStarts=new,sourceStageReads=reader.READ,
                fsmIdentityFromExistingReceipt=old["fsmIdentityFromExistingReceipt"],packets=packets)
    destination.parent.mkdir(parents=True,exist_ok=True)
    dest = destination
    with dest.open("x",encoding="utf-8",newline="\n") as wr:
        json.dump(output,wr,separators=(",",":"))
        wr.write("\n")
    print(dest.name,dest.stat().st_size,sha(dest.read_bytes()),"source bytes",reader.READ,"reused",reused,"new",new)

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("pair",type=Path,help="Local verified DDS3 rig and source reader directory")
    cli.add_argument("previous",type=Path,help="Existing two-role key cache for this scene")
    cli.add_argument("first",type=int)
    cli.add_argument("end_exclusive",type=int)
    cli.add_argument("destination",type=Path,help="New private key-cache file")
    args=cli.parse_args()
    read_window(args.pair,args.previous,args.first,args.end_exclusive,args.destination)
