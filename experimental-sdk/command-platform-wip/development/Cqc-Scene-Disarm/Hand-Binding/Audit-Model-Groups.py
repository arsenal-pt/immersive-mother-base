"""Identify exact event mesh hashes in retained DDS3/BL00 FMDL tables."""
from pathlib import Path
import sys,json,hashlib,struct
H=Path(__file__).resolve().parent;C=H.parent
DEC=C/'asset-tool-stable-execution-20261026/prepared-shared233-r2/public/tools/asset-reference-pipeline/decoder'
def main():
 sys.path.insert(0,str(DEC));import FmdlReader
 srcs=[C/'motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification/dds3_main0_def.fmdl',C/'stock-counter-prop-binding-20261118/bl00_main0_def.fmdl']
 report=[]
 for p in srcs:
  m=FmdlReader.read_fmdl(p)
  groups=m['meshGroups']
  for g in groups:
   if g['nameHash']is not None:g['nameHashHex']=hex(g['nameHash'])
  report.append({'path':str(p),'sha256':m['sha256'],'bounds':m['bounds'],'meshGroups':groups,'rawMeshGroupEntries':m['meshGroupEntries'],
   'meshes':[{'nativeIndex':s['nativeIndex'],'boneGroup':s['boneGroup'],'vertices':len(s['vertices']),'triangles':len(s['faces']),'bounds':[[min(v[j]for v in s['vertices'])for j in range(3)],[max(v[j]for v in s['vertices'])for j in range(3)]]}for s in m['meshes']]})
 dest=H/'MODEL-GROUP-EVENT-IDENTITIES.PRIVATE.json'
 with dest.open('x',encoding='utf-8')as f:json.dump({'decoderPath':str(DEC/'FmdlReader.py'),'decoderSHA256':hashlib.sha256((DEC/'FmdlReader.py').read_bytes()).hexdigest(),'models':report},f,indent=2)
 print(json.dumps(report,indent=2));print('OUTPUT',hashlib.sha256(dest.read_bytes()).hexdigest())
if __name__=='__main__':main()
