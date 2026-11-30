"""Render the selected private role bodies once, preserving the forward ending of this excerpt."""
from pathlib import Path
import ctypes
import hashlib
import json
import os
import runpy
import shutil
import subprocess
import sys


def digest(data):
    return hashlib.sha256(data).hexdigest()


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise ValueError("Reviewed renderer changed")
    return source.replace(old,new)


def render(native_root, replay, stage_adapter):
    source = native_root/"imb-gun-counter-forward-recovery-20261120/resume-20261124/Render-Forward-Recovery.py"
    original=source.read_bytes()
    if digest(original)!="d607308a99ecb6684d33ed8500935bd8900899f0f20b0bf2e16666b350700a57":
        raise ValueError("Renderer source differs")
    if digest(stage_adapter.read_bytes())!="5999391735b9218f6031c64ebb738d4280efd587178ac41b4638720142833995":
        raise ValueError("Native memory implementation differs")
    frame_dir=replay/"bridge-r1"
    info=json.loads((frame_dir/"DECODED-PAIR-FRAMES.PRIVATE.json").read_bytes())
    for row in info["roles"]:
        p=Path(row["file"]["path"])
        assert p.resolve().parent==frame_dir and row["frames"]==593 and digest(p.read_bytes())==row["file"]["sha256"]
    memory_type=runpy.run_path(str(stage_adapter))["MemoryStatus"]
    memory=memory_type();memory.length=ctypes.sizeof(memory)
    free=memory.availablePhysical if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory)) else None
    volumes={letter:shutil.disk_usage(letter+":/").free for letter in ("C","E","J")}
    passed=free is not None and free>=9*1024**3 and all(volumes[k]>=v*1024**3 for k,v in {"C":10,"E":10,"J":11}.items())
    admission={"availablePhysical":free,"volumeFree":volumes,"admitted":passed,"threads":1}
    with (replay/"RENDER-ADMISSION.PRIVATE.json").open("x",encoding="utf-8") as out:json.dump(admission,out)
    if not passed:
        print("Private render waiting for its normal resource reserve")
        return
    text=original.decode("utf-8-sig").replace("\r\n","\n")
    text=replace_once(text,"CASE = Path(__file__).resolve().parent\nN = CASE.parent.parent",
                      f"CASE = Path({str(replay)!r})\nN = Path({str(native_root)!r})")
    text=replace_once(text,"MGSV gun-counter  /  authored forward DD recovery","MGSV gun-counter  /  forward recovery to the revised landing")
    text=replace_once(text,"Offline rig · 30 FPS assumption · no weapon-transfer proof","Offline DD rig · 30 FPS preview · ends before the role swap")
    text=replace_once(text,"loop=0,optimize=False,disposal=2)","optimize=False,disposal=2)")
    check = """            if frame % 30 == 0:
                import ctypes, shutil
                mem_type = runpy.run_path(ADAPTER_PATH)["MemoryStatus"]
                mem = mem_type()
                mem.length = ctypes.sizeof(mem)
                if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem)) or mem.availablePhysical < 4*1024**3:
                    raise RuntimeError("Live memory reserve")
                if any(shutil.disk_usage(letter+":/").free < 10*1024**3 for letter in ("C","E","J")):
                    raise RuntimeError("Live volume reserve")
"""
    text=replace_once(text,"            clean = frame_at(frame)",check.replace("ADAPTER_PATH",repr(str(stage_adapter)))+"            clean = frame_at(frame)")
    wrapper=replay/"Render-Selected-Private.py"
    with wrapper.open("x",encoding="utf-8") as out:out.write(text)
    temp=replay/"tmp"
    env=dict(os.environ,TEMP=str(temp),TMP=str(temp),OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",NUMEXPR_NUM_THREADS="1")
    result=subprocess.run([sys.executable,"-B","-X","utf8",str(wrapper)],cwd=replay,env=env,capture_output=True,timeout=308)
    with (replay/"render.stdout").open("xb") as out:out.write(result.stdout)
    with (replay/"render.stderr").open("xb") as out:out.write(result.stderr)
    if result.returncode:
        print(result.stderr.decode(errors="replace")[-2200:])
        raise RuntimeError("Private render ended without a verified preview")
    from PIL import Image
    published=json.loads((replay/"preview-r1/PREVIEW.PRIVATE.json").read_bytes())
    with Image.open(published["gif"]["path"]) as gif: assert "loop" not in gif.info and gif.n_frames>=190
    assert published["frames"]==593 and published["nativeGameplay"] is False
    print(published["titled"]["path"],published["titled"]["sha256"],published["gif"]["bytes"])


if __name__=="__main__":
    render(*(Path(v).resolve() for v in sys.argv[1:]))
