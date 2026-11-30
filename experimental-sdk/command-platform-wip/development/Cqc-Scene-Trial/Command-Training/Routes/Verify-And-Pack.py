#!/usr/bin/env python3
"""Read-only FoxLib plus independent raw validation; pack selected FPK only."""
from pathlib import Path
import json,subprocess,shutil,sys,importlib.util,hashlib
ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('checks',ROOT/'Build-Approaches.py');checks=importlib.util.module_from_spec(spec);spec.loader.exec_module(checks)
def main():
 out=ROOT/'verified';checks.need(not out.exists(),'fresh private output');out.mkdir();t=ROOT/'tools';source=ROOT/'original/nlab_training_fpk'/checks.MEMBER;candidate=ROOT/'original-builder/nlab_routes.frt'
 raw=checks.read(source);body=checks.read(candidate);checks.need(checks.sha(raw)==checks.PIN and checks.sha(body)=='8167477bb43d1cedaf829a0d63b4bd986b8ad4d6c65901cad00fd0a28cf26e92','pinned candidate/source')
 a=['C:/Windows/Microsoft.NET/Framework64/v4.0.30319/csc.exe','/nologo','/out:'+str(t/'Verify-Approaches.exe'),'/reference:System.Web.Extensions.dll']+['/reference:'+str(t/n) for n in ['FoxLib.dll','FSharp.Core.dll']]+[str(ROOT/'Verify-Approaches.cs')]
 r=subprocess.run(a,capture_output=True,timeout=30);(out/'compile.stdout').write_bytes(r.stdout);(out/'compile.stderr').write_bytes(r.stderr);checks.need(r.returncode==0,'reader compile')
 with (out/'foxlib.stdout').open('wb') as o,(out/'foxlib.stderr').open('wb') as e:
  r=subprocess.run([str(t/'Verify-Approaches.exe'),str(source),str(candidate),str(out/'foxlib-readback.json')],cwd=t,stdin=subprocess.DEVNULL,stdout=o,stderr=e,timeout=150)
 checks.need(r.returncode==0,'FoxLib typed readback');fox=json.loads(checks.read(out/'foxlib-readback.json',8*1024*1024));plan=json.loads(checks.read(ROOT/'APPROACH-PLAN.PRIVATE.json'));result=checks.verify(raw,body,plan,fox);print('TYPED_AND_INDEPENDENT_RAW_PASS',flush=True)
 for name,payload in [('control',raw),('candidate',body)]:
  d=out/name;d.mkdir();member=d/'nlab_training_fpk'/checks.MEMBER;member.parent.mkdir(parents=True);member.write_bytes(payload);index=d/'nlab_training.fpk.xml';shutil.copyfile(ROOT/'original/nlab_training.fpk.xml',index);checks.tool_run(t/'GzsTool.exe',index,d/'pack')
 checks.need(checks.read(out/'control/nlab_training.fpk')==checks.read(ROOT/'original/nlab_training.fpk'),'exact control FPK')
 reopen=out/'reopen';reopen.mkdir();shutil.copyfile(out/'candidate/nlab_training.fpk',reopen/'nlab_training.fpk');checks.tool_run(t/'GzsTool.exe',reopen/'nlab_training.fpk',reopen/'unpack')
 checks.need(checks.read(reopen/'nlab_training_fpk'/checks.MEMBER)==body,'reopened FRT exact');checks.need(checks.read(reopen/'nlab_training.fpk.xml')==checks.read(ROOT/'original/nlab_training.fpk.xml'),'one-member ordinal/path/reference XML exact');actual=sorted(x.relative_to(reopen/'nlab_training_fpk').as_posix() for x in (reopen/'nlab_training_fpk').rglob('*') if x.is_file());checks.need(actual==[checks.MEMBER.as_posix()],'only expected member')
 original=Path('E:/MGSV Modding/Private-Trials/scdeck15-20261118/pack/00_dat/3f5b15890f88e.fpk');checks.need(checks.read(original)==checks.read(ROOT/'original/nlab_training.fpk'),'original preserved')
 def info(f):
  b=checks.read(f,8*1024*1024);return {'path':str(f),'bytes':len(b),'sha256':checks.sha(b)}
 decoded=[]
 for q in plan:
  d=next(x for x in checks.parse(body)['rows'] if x['hash']==q['hash']);v=dict(q);v.update(ordinal=d['ordinal'],decodedNode0XYZ=list(d['nodes'][0]['xyz']),decodedNode1XYZ=list(d['nodes'][1]['xyz']),decodedYawWord=bytes.fromhex(d['nodes'][1]['events'][0])[8:12].hex());decoded.append(v)
 result.update(status='EIGHT_APPROACH_ROUTES_OFFLINE_VERIFIED_NATIVE_OPEN',oldTypedDerivedParametersExact=True,sourceFPK=info(original),sourceFRT=info(source),candidateFRT=info(candidate),candidateFPK=info(out/'candidate/nlab_training.fpk'),reopenedFRT=info(reopen/'nlab_training_fpk'/checks.MEMBER),controlFPKExactOriginal=True,sourceOriginalsPreserved=True,FPKMemberCount=1,FPKReferences=[],logicalMount='/Assets/tpp/pack/mission2/nlab/nlab_training.fpk',innerMember='/'+checks.MEMBER.as_posix(),outerArchiveSlot='3f5b15890f88e.fpk',outerOrdinalFromExistingXML=1610,outerHash='5921096277152561294',companionFPKDUnchanged=True,outerDATReadOrWritten=False,sourceReportedArchiveSHA256='318b8010a55f25c3a1d9dfaf3a10c65f960a8858f9e5c6ba5796167d15677a28',sourceReportedArchiveHashNotRecomputed=True,routes=decoded,nativeFloorArrivalFacingUnverified=True,constructorQualification='Exact historical LifeRoutes.cs path completed; two authored clone-constructor variants timed out inside Write. A unique cause was not isolated.')
 (out/'ROUTE-READBACK.PRIVATE.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k!='routes'},indent=2));print('DECODED',json.dumps([{k:q[k] for k in ['name','drill','site','side','hash','ordinal','routePoint','terminalPoint','decodedNode0XYZ','decodedNode1XYZ']} for q in decoded]))
if __name__=='__main__':main()
