"""Author one forward, non-repeating attention interval on the retained DD ready guard.
No imported animation, clip reversal, root motion, or foot-target change.
"""
from pathlib import Path
import copy,hashlib,json,math,runpy,sys
import numpy as np

BASE_SHA="ebf3ca6bb6a22f3251847f2e6d8ff61d55a8877e3ceb26cb1561fdb4b95ff4ca"
STATION_SHA="99a605d32e7fe7dd6ba6fa47cef2428609fa7c9463b66ecbc518ed737c44aab0"
# frame, pelvis XYZ mm, spine pitch/yaw/roll deg, neck pitch, head yaw/pitch,
# guard lift/close mm, wrist adjustment deg. Unequal intervals and unique gestures.
KNOTS=[
 [315,0,0,0,0,0,0,0,0,0,0,0,0],
 [350,2,-.5,1,.2,.1,.15,1,2,1.5,3,2,.5],
 [416,5,-1.5,2,.6,.4,.35,2.2,5,4,6,3,1.5],
 [491,1.5,-2,1,.3,-.2,-.2,1.3,-2.5,2.2,2,0,-.8],
 [574,-4.5,-1,0,.2,-.5,-.3,2.7,-5.5,4.5,7,4,1],
 [658,-1,-2.5,-1,.7,.2,.1,1.7,1,2,4,1,.3],
 [736,4,-.5,1.5,.4,.5,.25,.6,4.5,.8,8,2,1.8],
 [810,2,-1,1,.2,.1,.1,.3,1.7,.3,2,1,.2],
 [870,0,0,0,0,0,0,0,0,0,0,0,0]]
CHANGED_SLOTS=(3,4,5,6,7,9,10,13,14)
FIXED_FOOT_SLOTS=(16,17,18,19,20,21,22,23)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main(source,station,binding,dest):
 assert sha(source)==BASE_SHA and sha(station)==STATION_SHA
 assert sha(binding)=="667c057c64f12633ab47ceeb9d2952ee626a77c05cff7530c5c3510232f46ffc"
 original=json.loads(source.read_bytes());data=copy.deepcopy(original)
 lib=runpy.run_path(str(station));mul,rotate,unit=(lib[k] for k in ("mul","rotate","unit"))
 base=[np.array(v,dtype=float) for v in original["actors"]["kick"]["frames"][315]["controls"]]
 assert all(r["controls"]==original["actors"]["kick"]["frames"][315]["controls"] for r in original["actors"]["kick"]["frames"][315:871])
 def axis(axis,degrees):
  v=np.zeros(4);a=math.radians(degrees)/2;v[axis]=math.sin(a);v[3]=math.cos(a);return v
 def qxyz(x,y,z):
  return unit(mul(mul(axis(1,y),axis(0,x)),axis(2,z)))
 def at(frame):
  ix=next(i for i in range(len(KNOTS)-1) if KNOTS[i][0]<=frame<=KNOTS[i+1][0])
  a,b=np.array(KNOTS[ix],float),np.array(KNOTS[ix+1],float)
  t=(frame-a[0])/(b[0]-a[0]);t=t*t*t*(10+t*(-15+6*t))
  return a[1:]+(b[1:]-a[1:])*t
 changed=[]
 for frame in range(316,870):
  v=at(frame);row=[x.copy() for x in base]
  pelvis=v[:3]/1000;pitch,yaw,roll=v[3:6];neck,headyaw,headpitch=v[6:9];lift,close,wrist=v[9:12]
  row[3]+=pelvis
  row[4]=unit(mul(row[4],qxyz(pitch*.45,yaw*.4,roll*.4)))
  row[5]=unit(mul(row[5],qxyz(pitch*.55,yaw*.6,roll*.6)))
  row[6]=unit(mul(row[6],qxyz(neck,headyaw*.2,0)))
  row[7]=unit(mul(row[7],qxyz(headpitch,headyaw*.8,0)))
  for hand,orientation,sign in ((9,10,1),(13,14,-1)):
   offset=pelvis+np.array([-sign*close,lift,-.45*lift])/1000
   row[hand]+=rotate(row[0],offset)
   row[orientation]=unit(mul(row[orientation],qxyz(wrist*.6,sign*wrist*.3,sign*wrist)))
  for slot in (0,1,*FIXED_FOOT_SLOTS):assert np.array_equal(row[slot],base[slot])
  data["actors"]["kick"]["frames"][frame]["controls"]=[v.tolist() for v in row]
  changed.append(frame)
 center=np.array(data["swapPhysicalCenter"])
 def flip(row):return {"controls":[v.tolist() for v in lib["swapped"](row,center)]}
 for first,second in (("kick","fall"),("fall","kick")):
  rows=copy.deepcopy(data["actors"][first]["frames"])+[flip(r) for r in data["actors"][second]["frames"]][1:]
  rows[-1]={"controls":rows[0]["controls"]}
  data["cycles"][first]["frames"]=[{"frame":i,"controls":r["controls"]} for i,r in enumerate(rows)]
 # The complete original receiver, source actions and swaps remain unchanged.
 assert data["actors"]["fall"]==original["actors"]["fall"]
 for f in list(range(316))+list(range(870,967)):
  assert data["actors"]["kick"]["frames"][f]==original["actors"]["kick"]["frames"][f]
 assert data["swaps"]==original["swaps"] and data["cycles"]["kick"]["frames"][0]["controls"]==data["cycles"]["kick"]["frames"][-1]["controls"]
 info=dict(kind="AUTHORED_NONREPEATING_READY_WATCH",outputRange=[315,870],modifiedInteriorFrames=changed,
  animationImported=False,sourceClipReversal=False,independentEyeChannels=False,changedSlots=list(CHANGED_SLOTS),
  fixedStationRootSlots=[0,1],fixedFootSlots=list(FIXED_FOOT_SLOTS),keyposes=KNOTS,
  knotColumns=["outputFrame","pelvisXmm","pelvisYmm","pelvisZmm","spinePitchDeg","spineYawDeg","spineRollDeg",
   "neckPitchDeg","headYawDeg","headPitchDeg","guardLiftMm","guardCloseMm","wristDeg"],
  interpolation="quintic smoothstep between unique forward-time keyposes; zero velocity at intentional gesture stops and boundaries",
  basis="010060 frame402 DD ready guard already fitted by the immutable kick route; authored connection, not a stock idle",
  sourceExactContact=True,parentSha256=BASE_SHA)
 data["authoredWatch"]=info;dest.mkdir()
 with (dest/"RECIPROCAL-KICK-CONTROLS.PRIVATE.json").open("x",encoding="utf8") as f:json.dump(data,f,separators=(",",":"))
 with (dest/"READY-WATCH-RECIPE.PRIVATE.json").open("x",encoding="utf8") as f:json.dump(info,f,indent=2)
 time_map=dict(roundIntervals=966,cycleIntervals=1932,selectedIntervalsPerSecond=30,nativeRateProven=False,
  authoredWatchClock=list(range(315,871)),secondRoundWatch=[1281,1836],sourceContactUnchanged=[2386,2459],
  contactOutputFirstRound=[135,208],contactOutputSecondRound=[1101,1174],swapsUnchanged=[[870,966],[1836,1932]],
  externalAnimation=False,sourceFramesReversed=False,parentTimeMap=str(source.parent/"RECIPROCAL-TIME-MAP.PRIVATE.json"))
 with (dest/"FORWARD-WATCH-TIME-MAP.PRIVATE.json").open("x",encoding="utf8") as f:json.dump(time_map,f,indent=2)
 donors=json.loads(binding.read_bytes())
 with (dest/"RETAINED-DONOR-CHECK.PRIVATE.json").open("x",encoding="utf8") as f:
  json.dump(dict(source=str(binding),sha256=sha(binding),scope="Only the five already qualified named donor entries; no catalogue or archive search",
   entries=[{k:r[k] for k in ("virtualPath","entryOrdinal","bodySha256","clipFrames")} for r in donors["namedEntries"]],
   conclusion="No retained qualified long guard-watch action. The one-interval idle supplies no established long watch; the unarmed alias has an earlier wrong-pose rejection. Authored guard attention chosen."),f,indent=2)
 print("554 authored interior samples, fixed root and all foot controls, original contact retained",flush=True)
if __name__=="__main__":main(*(Path(v) for v in sys.argv[1:]))
