"""Fresh finite revision of the measured partner support handoffs; R1/R2 retained."""
from pathlib import Path
H=Path(__file__).resolve().parent
def main():
 s=(H/'Build-Punch-Footwork-r2.py').read_text().replace("fit-r2","fit-r3").replace('Build-Punch-Footwork-r2-generated.py','Build-Punch-Footwork-r3-generated.py')
 marker='s=s.replace(needle,replacement)'
 assert s.count(marker)==1
 extra='''
 replacements={"'left':[(25,40,.080),(66,81,.080),(127,142,.090),(187,208,.085)]":"'left':[(18,40,.080),(66,81,.080),(123,139,.090),(187,208,.085)]",
 "'right':[(0,18,.080),(43,59,.105),(116,127,.085),(143,183,.105)]":"'right':[(0,18,.080),(43,59,.105),(112,123,.085),(139,183,.105)]"}
 for old,new in replacements.items():
  assert s.count(old)==1;s=s.replace(old,new)
'''
 s=s.replace(marker,marker+extra)
 p=H/'Build-Punch-Footwork-r3-generator.py'
 with p.open('x',encoding='utf8')as f:f.write(s)
 exec(compile(s,str(p),'exec'),{'__name__':'__main__','__file__':str(p)})
if __name__=='__main__':main()
