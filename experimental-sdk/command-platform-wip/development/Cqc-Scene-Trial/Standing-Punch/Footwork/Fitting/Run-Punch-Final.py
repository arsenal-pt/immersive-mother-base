"""Run the finite private R3 correction, physical review and full-cycle visual sequentially."""
from pathlib import Path
import os,subprocess,sys
H=Path(__file__).resolve().parent
def main():
 out=H/'final-run';out.mkdir();temp=out/'tmp';temp.mkdir()
 env=dict(os.environ,TEMP=str(temp),TMP=str(temp),PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
 stages=[('fit',['Build-Punch-Footwork-r3.py'],300),('review',['Review-Packed-Punch.py','fit-r3/positions','CORRECTED-PUNCH-REVIEW.PRIVATE.json'],90),('verify',['Check-Punch-Footwork.py'],90),('render',['Render-Punch-Comparison.py'],240)]
 for name,args,limit in stages:
  path=out/(name+'.log')
  with path.open('xb')as log:r=subprocess.run([sys.executable,'-B',*args],cwd=H,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=limit)
  print(name,'exit',r.returncode,path.read_text(encoding='utf8',errors='replace')[-6000:],flush=True)
  if r.returncode:return r.returncode
 return 0
if __name__=='__main__':raise SystemExit(main())
