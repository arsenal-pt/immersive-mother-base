"""One additional loaded-left touchdown target for the measured139.75 support crossover.

R4 and its failed strict support check remain unchanged. Source clocks, horizontal
motion recipe, source orientations, root/upper body and walking return are retained.
"""
from pathlib import Path
H=Path(__file__).resolve().parent
def main():
 s=(H/'Refine-Punch-Takeoff-r4.py').read_text()
 assert s.count('((0,18),(81,123))')==1
 s=s.replace('((0,18),(81,123))','((0,18),(81,123),(139,140))')
 s=s.replace('fit-r4','fit-r5').replace('-r4.py','-r5.py').replace('REVIEW-R4','REVIEW-R5')
 # Keep the actual R3 solver source references in the closure; only plans change.
 s=s.replace("'Refine-Punch-Takeoff-r5.py'","'Refine-Punch-Touchdown-r5.py'")
 p=H/'Refine-Punch-Touchdown-r5-generated.py'
 with p.open('x',encoding='utf8')as f:f.write(s)
 exec(compile(s,str(p),'exec'),{'__name__':'__main__','__file__':str(p)})
if __name__=='__main__':main()
