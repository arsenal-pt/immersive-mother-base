"""Recover only the pinned DDS3 parts member to a NEW private directory.
Usage: python -B Read-Selected-DD-Parts.py C:/.../fresh-replay
Runs the existing pinned FoxTool once; never installs or modifies originals.
"""
from pathlib import Path
import hashlib,json,subprocess,sys,xml.etree.ElementTree as ET
C=Path(r"C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e")
D=Path(__file__).resolve().parent
if __name__=="__main__":
 assert len(sys.argv)==2,"Supply a new private output directory"
 out=Path(sys.argv[1]).resolve();assert out.is_relative_to(C) and not out.exists()
 info=json.loads((D/"SELECTED-PARTS.PRIVATE.json").read_text())
 index=Path(info["indexPath"]).read_bytes();assert hashlib.sha256(index).hexdigest()==info["indexSHA256"]
 rows=[json.loads(s) for s in index.decode("utf-8-sig").splitlines()]
 row=next(x for x in rows if x.get("name")==info["selectedVirtualPath"])
 assert (row["ordinal"],row["offset"],row["declared_size"])==(23,153216,24464)
 source=Path(info["sourcePack"]);assert source.stat().st_size==540976
 pack=source.read_bytes();assert hashlib.sha256(pack).hexdigest()==info["sourcePackSHA256"]
 body=pack[row["offset"]:row["offset"]+row["declared_size"]];assert hashlib.sha256(body).hexdigest()==info["sha256"]
 pins=json.loads((D/"TOOL-PINS.PRIVATE.json").read_text())
 for p,expect in pins.items():
  b=Path(p).read_bytes();assert len(b)==expect["bytes"] and hashlib.sha256(b).hexdigest()==expect["sha256"]
 exe=next(p for p in pins if p.endswith("FoxTool.exe"))
 out.mkdir();part=out/"dds3_main0_def_v00.parts";part.write_bytes(body)
 r=subprocess.run([exe,"-d",str(part)],cwd=out,capture_output=True,timeout=60,creationflags=0x08000000)
 (out/"stdout.txt").write_bytes(r.stdout);(out/"stderr.txt").write_bytes(r.stderr)
 xml=part.with_name(part.name+".xml").read_bytes();ET.fromstring(xml)
 assert r.returncode==0 and hashlib.sha256(xml).hexdigest()=="7f85457a570b146370e2af165c46b2820e22cd27a12eb3c1093b67d8a221cbcc"
 print(json.dumps(dict(partsSHA256=hashlib.sha256(body).hexdigest(),xmlSHA256=hashlib.sha256(xml).hexdigest(),originalsReadOnly=True)))
