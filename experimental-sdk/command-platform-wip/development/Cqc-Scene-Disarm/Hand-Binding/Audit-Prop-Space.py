"""Read the actual root-coordinate flags, not just the sampled proximity."""
from pathlib import Path
from bisect import bisect_right
import json,hashlib,importlib.util,math
H=Path(__file__).resolve().parent;A=H.parent/'motherbase-scene-asset-identification-20261118'
def module(n,p):
 s=importlib.util.spec_from_file_location(n,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
def main():
 d=json.loads((H/'INPUT-DISCOVERY.PRIVATE.json').read_bytes());reader=module('reader',A/'010040-dd-pair-qualification/measure_dd_move_r2.py');reader.CAP=512*1024
 qmath=module('q',A/'gani-compatibility-check/compare_gani_layout.py');source=A/'r2/p51_010040_000_final.fsm';before=source.stat();rows=[]
 with source.open('rb')as f:
  for packet in d['selectedPackets']:
   offsets,flags,bounds,base,header=reader.parse_packet(f,packet)
   for p in [t for t in d['targets']if t['name'].startswith('HM_bl00')]:
    for label,key in [('MOVE','sandMove'),('SKEL_ROOT','sandSkel')]:
     for c in p[key]['units'][0]['segments']:
      if c['type']!=3:continue
      flag=flags[c['id']];row={'frame':packet['startFrame'],'prop':p['name'],'channel':label,'segment':c['id'],'flags':flag,'base':base}
      if not flag&2:
       off=offsets[c['id']];end=bounds[bisect_right(bounds,off)];raw=reader.read_at(f,packet['offset']+off,end-off);keys=reader.decode_vec(raw,flag,packet['frameCount'])
       row.update(first=keys[0],last=keys[-1],maxVectorNorm=max(math.sqrt(sum(v*v for v in k[1:]))for k in keys),range=[packet['offset']+off,len(raw)],sha256=hashlib.sha256(raw).hexdigest())
      rows.append(row)
 after=source.stat();assert(before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_ino,after.st_size,after.st_mtime_ns)
 result={'privateFsmReadBytes':reader.READ,'cap':reader.CAP,'rows':rows,'qualification':'Stored coordinate flags/values. Matrix composition is the same parent-local reconstruction used by the reviewed scene preview, not a native attachment contract.'}
 p=H/'PROP-SPACE-AUDIT.PRIVATE.json'
 with p.open('x',encoding='utf-8')as f:json.dump(result,f,indent=2)
 print('SKEL_ROOT',json.dumps([r for r in rows if r['channel']=='SKEL_ROOT'],indent=2));print('OUTPUT',p.stat().st_size,hashlib.sha256(p.read_bytes()).hexdigest())
if __name__=='__main__':main()
