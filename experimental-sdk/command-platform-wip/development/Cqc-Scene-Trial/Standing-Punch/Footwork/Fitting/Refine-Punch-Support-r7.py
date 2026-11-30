"""Keep the right shoe near the deck through the measured139.75 left landing.

Replay R4 with its early lift bump30mm rather than45mm. R5/R6 demonstrated
that forcing the left touchdown lower is not supported by the fixed body travel.
No threshold, source clock, root, orientation, stance or walking return changes.
"""
from pathlib import Path
H=Path(__file__).resolve().parent
def main():
 s=(H/'Refine-Punch-Takeoff-r4.py').read_text()
 assert s.count('.045*smooth(t/3)')==1
 s=s.replace('.045*smooth(t/3)','.030*smooth(t/3)').replace('fit-r4','fit-r7').replace('-r4.py','-r7.py').replace('REVIEW-R4','REVIEW-R7')
 s=s.replace("'Refine-Punch-Takeoff-r7.py'","'Refine-Punch-Support-r7.py'")
 p=H/'Refine-Punch-Support-r7-generated.py'
 with p.open('x',encoding='utf8')as f:f.write(s)
 exec(compile(s,str(p),'exec'),{'__name__':'__main__','__file__':str(p)})
if __name__=='__main__':main()
