#!/usr/bin/env python3
"""Replay only the selected private FRT append/readback into a fresh child."""
from pathlib import Path
import argparse,json,shutil,subprocess,importlib.util
ROOT=Path(__file__).resolve().parent
s=importlib.util.spec_from_file_location('checks',ROOT/'Build-Approaches.py');c=importlib.util.module_from_spec(s);s.loader.exec_module(c)
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,required=True);a=ap.parse_args();o=a.output.resolve();c.need(o.parent==ROOT and not o.exists(),'fresh child only');o.mkdir();t=o/'tools';t.mkdir();src=ROOT/'original/nlab_training_fpk'/c.MEMBER;c.need(c.sha(c.read(src))==c.PIN,'source pin');plan=ROOT/'APPROACH-PLAN.PRIVATE.json';c.need(c.sha(c.read(plan))=='29ebc37dcc8accdfc4c063a492987e0a882209a8ff49f9293d7d9baf795fb4a2','plan pin')
 for name,pin in [('FoxLib.dll','eaeb00940bffd333a717aca7c3585f6702ff0f520d07cec12b8fe1d5626332da'),('FSharp.Core.dll','2eee5b134a56e6316f3b1e903492dad41450968d201e2dccf751cc3c462c02c9')]:
  b=c.read(ROOT/'tools'/name);c.need(c.sha(b)==pin,'library pin');(t/name).write_bytes(b)
 def compile(source,exe):
  args=['C:/Windows/Microsoft.NET/Framework64/v4.0.30319/csc.exe','/nologo','/out:'+str(t/exe),'/reference:System.Web.Extensions.dll']+['/reference:'+str(t/n) for n in ['FoxLib.dll','FSharp.Core.dll']]+[str(ROOT/source)];r=subprocess.run(args,capture_output=True,timeout=30);c.need(r.returncode==0,'compile '+source)
 def run(args,stem):
  with (o/(stem+'.stdout')).open('wb') as so,(o/(stem+'.stderr')).open('wb') as se:r=subprocess.run([str(x) for x in args],cwd=t,stdin=subprocess.DEVNULL,stdout=so,stderr=se,timeout=150)
  c.need(r.returncode==0,'run '+stem)
 c.need(c.sha(c.read(ROOT/'LifeRoutes.reference.cs'))=='85a69b03df611ef67c583ce0f273925ad6fe8221f70dc2d942f4bb4c2a4bb27d','writer source pin');compile('LifeRoutes.reference.cs','LifeRoutes.exe');run([t/'LifeRoutes.exe',src,plan,o/'nlab_routes.frt'],'append');body=c.read(o/'nlab_routes.frt');c.need(c.sha(body)=='8167477bb43d1cedaf829a0d63b4bd986b8ad4d6c65901cad00fd0a28cf26e92','replayed candidate pin')
 compile('Verify-Approaches.cs','Verify.exe');run([t/'Verify.exe',src,o/'nlab_routes.frt',o/'foxlib.json'],'readback');result=c.verify(c.read(src),body,json.loads(c.read(plan)),json.loads(c.read(o/'foxlib.json',8*1024*1024)));(o/'READBACK.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
