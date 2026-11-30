"""Replay R4 with a reachable4mm left touchdown at139; preserve R5's unreachable1mm result."""
from pathlib import Path
H=Path(__file__).resolve().parent
def main():
 s=(H/'Refine-Punch-Takeoff-r4.py').read_text()
 marker='   for frame in range(140,149):'
 assert s.count(marker)==1
 extra="   for frame in (139,140):\n    target=d['sides']['left']['targets'][frame]['target'];target[1]=min(target[1],.004)\n"
 s=s.replace(marker,extra+marker).replace('fit-r4','fit-r6').replace('-r4.py','-r6.py').replace('REVIEW-R4','REVIEW-R6')
 s=s.replace("'Refine-Punch-Takeoff-r6.py'","'Refine-Punch-Touchdown-r6.py'")
 p=H/'Refine-Punch-Touchdown-r6-generated.py'
 with p.open('x',encoding='utf8')as f:f.write(s)
 exec(compile(s,str(p),'exec'),{'__name__':'__main__','__file__':str(p)})
if __name__=='__main__':main()
