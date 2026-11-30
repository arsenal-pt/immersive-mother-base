"""Split the qualified kick/watch round at measured low-speed recovery points.
Shared strictly increasing clocks; untouched source strike/fall contact; no clip reversal.
"""
from pathlib import Path
import copy,hashlib,json,math,runpy,sys
import numpy as np
CUTS=[0,318,574,719,966]
WINDOW=8
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main(source,station,dest):
 assert sha(source)=="a25ec5a1bf760be84fa3f5e902a89b6efa1e14af41c70ba160f997907f58a245"
 assert sha(station)=="99a605d32e7fe7dd6ba6fa47cef2428609fa7c9463b66ecbc518ed737c44aab0"
 original=json.loads(source.read_bytes());lib=runpy.run_path(str(station))
 def edge(t):return t*t*t*(6-8*t+3*t*t)
 def clock(f):
  for cut in CUTS[1:-1]:
   if abs(f-cut)<=WINDOW:
    d=f-cut;return cut+math.copysign(WINDOW*edge(abs(d)/WINDOW),d) if d else float(cut)
  return float(f)
 clocks=[clock(f) for f in range(967)]
 assert all(a<b for a,b in zip(clocks,clocks[1:])) and clocks[135:209]==list(range(135,209))
 def sample(rows,t):
  lo=int(math.floor(t));hi=min(966,lo+1);u=t-lo
  if u==0:return copy.deepcopy(rows[lo])
  a,b=lib["arrays"](rows[lo]),lib["arrays"](rows[hi])
  return {"controls":[(lib["slerp"](v,z,u) if len(v)==4 else lib["lerp"](v,z,u)).tolist() for v,z in zip(a,b)]}
 data=copy.deepcopy(original)
 for role in ("kick","fall"):
  data["actors"][role]["frames"]=[dict(frame=f,controls=sample(original["actors"][role]["frames"],t)["controls"]) for f,t in enumerate(clocks)]
 center=np.array(data["swapPhysicalCenter"])
 def flip(row):return {"controls":[v.tolist() for v in lib["swapped"](row,center)]}
 for one,two in (("kick","fall"),("fall","kick")):
  rows=copy.deepcopy(data["actors"][one]["frames"])+[flip(r) for r in data["actors"][two]["frames"]][1:]
  rows[-1]={"controls":rows[0]["controls"]}
  data["cycles"][one]["frames"]=[dict(frame=f,controls=r["controls"]) for f,r in enumerate(rows)]
 labels=["entry_kick_fall_settle","watch_grounded_recovery","watch_recovery_to_kneeling_support","rise_and_reciprocal_steps"]
 phases=[]
 for ix,(first,last,label) in enumerate(zip(CUTS,CUTS[1:],labels),1):
  phases.append(dict(index=ix,label=label,first=first,last=last,frames=last-first,secondsAt30=(last-first)/30,
   marginBelow12=12-(last-first)/30,
   actors={role:dict(frames=[dict(frame=f,controls=r["controls"]) for f,r in enumerate(data["actors"][role]["frames"][first:last+1])]) for role in ("kick","fall")}))
 assert len(phases)==4 and max(v["secondsAt30"] for v in phases)==10.6
 for x,y in zip(phases,phases[1:]):
  for role in ("kick","fall"):assert x["actors"][role]["frames"][-1]["controls"]==y["actors"][role]["frames"][0]["controls"]
 data["phases"]=phases
 data["phaseTiming"]=dict(cuts=CUTS,easeHalfWindow=WINDOW,referenceOutputClock=clocks,selectedRate=30,deadlineUnchanged=12,
   minimumNominalMarginSeconds=1.4,originalContactOutput=[135,208],contactClockUnchanged=True,
   clockMeaning="Reference watch-round output clock; original receiver source=2251+reference outside original end eases.",
   sharedClock=True,strictlyForward=True,reversePlayback=False,perPhaseRebase=False)
 data["phaseOracle"]=dict(path=str(source.parent.parent/"solve/TWO-ROUND-WORLD.f32"),
  sha256="da527d60b449ea0539058655c37a2436124d372436953f57a81c0b4ac154f56c")
 dest.mkdir()
 with (dest/"PHASE-CONTROLS.PRIVATE.json").open("x",encoding="utf8") as f:json.dump(data,f,separators=(",",":"))
 with (dest/"PHASE-TIME-MAP.PRIVATE.json").open("x",encoding="utf8") as f:
  json.dump(dict(**data["phaseTiming"],phases=[{k:v for k,v in r.items() if k!="actors"} for r in phases],
   commonAnchor=dict(round1="A,H unchanged for every phase",round2="A2=A+RotateY(H,C), H2=H+pi; swap roles; every phase keeps this round basis",C=center.tolist()),
   authoredEaseQualification="Only ±8 output samples around cuts318/574/719 are retimed; all original strike/contact times and total intervals remain exact."),f,indent=2)
 print("Four phase pairs",[(r["frames"],r["secondsAt30"]) for r in phases],flush=True)
if __name__=="__main__":main(*(Path(v) for v in sys.argv[1:]))
