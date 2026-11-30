"""Build the optional pose-matched Command 1 drill on the verified three-beat package."""
from pathlib import Path
import difflib
import hashlib
import json
import shutil
import sys

def replace_once(text,old,new):
    assert text.count(old)==1,old
    return text.replace(old,new)

def main(parent,out):
    rel=Path("core/GameDir/mod/nlab/NativeCqcTraining.lua")
    original=(parent/rel).read_bytes()
    assert hashlib.sha256(original).hexdigest()=="77e734bd12d465ba7e0f54e37043328a4e94bc7b1bf2311d9d456e9d08911f08"
    old=original.decode().replace("\r\n","\n")
    text=replace_once(old,"0.3.0-scene-return","0.3.0-scene-hold")
    marker=" local function punchScene(scene)"
    helpers=""" local holdPaths={
  initiator="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_hold_punch.gani",
  receiver="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_hold_recoil.gani"}
 local function nearMark(p,mark,horizontal,vertical)
  return (p.x-mark.x)^2+(p.z-mark.z)^2<=horizontal^2 and math.abs(p.y-mark.y)<=vertical
 end
"""
    text=replace_once(text,marker,helpers+marker)
    text=replace_once(text,"      a.exchangeOrigin=copyPoint(live)","""      if r.scene=="punch_counter" then
       a.previousReturnMark=copyPoint(assert(ended.sourceTerminal))
      end
      a.exchangeOrigin=copyPoint(live)""")
    text=replace_once(text,"     if pair.reverse then firstMark,secondMark=secondMark,firstMark end","""     if station.walkedMarks then firstMark,secondMark=station.walkedMarks[1],station.walkedMarks[2] end
     if pair.reverse then firstMark,secondMark=secondMark,firstMark end""")
    marker='      if paired and r.session.state=="ALIGNING"'
    # Preserve indentation of the host file when substituting the unique state line.
    marker=next(l for l in text.splitlines() if 'if paired and r.session.state=="ALIGNING"and not' in l)
    helper="""     -- Both participants have already walked into the surveyed station area.
     -- Fit the scene to where they came to rest, then retain those two marks for every swap.
     local function fitWalkedMarks(pair,first,second)
      if r.scene~="punch_counter" then return true end
      local firstPos,secondPos=position(first.id),position(second.id)
      local measured=formation.SceneMarks(firstPos,secondPos,punchStart)
      if not nearMark(firstPos,measured.common,.02,.025) or not nearMark(secondPos,measured.neutral,.02,.025) then
       pair.lastWalkedSample=nil
       return false
      end
      local last=pair.lastWalkedSample
      pair.lastWalkedSample={firstPos,secondPos}
      if not last or not nearMark(firstPos,last[1],.01,.01) or not nearMark(secondPos,last[2],.01,.01) then return false end
      local deck=measured.common.y
      r.stations[pair.slot].walkedMarks={copyPoint(measured.common),{x=measured.neutral.x,y=deck,z=measured.neutral.z}}
      pair.anchor,pair.heading=measured.common,measured.heading
      for i,a in ipairs({first,second})do
       local mark=i==1 and measured.common or measured.neutral
       a.expectedNeutralAnchor=copyPoint(mark)
       a.target.x,a.target.y,a.target.z=mark.x,mark.y,mark.z
       a.stanceHeading=i==1 and measured.initiatorHeading or measured.receiverHeading
      end
      return true
     end
     local function holdNextRole(a,pair,target,entering)
      local role=a.id==pair.initiator and "initiator" or "receiver"
      local cmd={id="SpecialAction",action="PlayMotion",path=holdPaths[role],autoFinish=false,override=true,
       enableMessage=true,enableFinishInterrupted=false,enableGravity=false,enableCollision=false,
       interpFrame=entering and 6 or 0,startFrame=0,startPos=Vector3(target.x,pair.anchor.y,target.z),
       startRot=pair.heading,commandId=a.alignCommand}
      if a.sceneReturn then
       a.sceneReturn.holdPath=cmd.path;a.sceneReturn.holdHeading=pair.heading
       a.sceneReturn.holdAnchor={x=target.x,y=pair.anchor.y,z=target.z}
       a.sceneReturn.previousAnimatedEnd=copyPoint(assert(a.previousReturnMark))
      end
      request(a,cmd)
     end
"""
    # These helpers depend only on the run and native position reader. Avoid allocating closures on ordinary updates.
    insertion="  local originalStop=r.session.Stop"
    # api.Update is outside api.Start. Scope helpers inside the matching branch which can access r.
    start=marker+"\n"
    text=replace_once(text,start,start+helper)
    target='          assert(a.motionOwned and arrived(a,origin),"role exchange lost the previous station mark")'
    text=replace_once(text,target,target+"""
          if r.scene=="punch_counter" then
           assert(nearMark(assert(a.previousReturnMark),target,.002,.002),"authored return ends away from next role mark")
          end""")
    line='          request(a,{id="SpecialAction",action="PlayMotion",path=assert(a.exchangePreparePath),autoFinish=false,override=true,'
    ending='           startPos=Vector3(target.x,target.y,target.z),startRot=a.stanceHeading,commandId=a.alignCommand})'
    a=text.index(line);z=text.index(ending,a)+len(ending)
    text=text[:a]+"""          if r.scene=="punch_counter" then holdNextRole(a,pair,target,false)
          else
"""+text[a:z]+"\n          end"+text[z:]
    text=replace_once(text,"elseif not pair.preparing and arrived(first)and arrived(second)then",
                      "elseif not pair.preparing and arrived(first)and arrived(second)and fitWalkedMarks(pair,first,second)then")
    line='         request(a,{id="SpecialAction",action="PlayMotion",path=aliasTrial and proof.neutralPathA or proof.recoveryPath,autoFinish=false,override=true,'
    ending='          startPos=Vector3(prepareAnchor.x,prepareAnchor.y,prepareAnchor.z),startRot=a.stanceHeading or pair.heading,commandId=a.alignCommand})'
    a=text.index(line);z=text.index(ending,a)+len(ending)
    text=text[:a]+"""         if r.scene=="punch_counter" then holdNextRole(a,pair,prepareAnchor,true)
         else
"""+text[a:z]+"\n         end"+text[z:]
    marker='   if paired and a.roleExchangeRound==r.session.roundSerial then'
    text=replace_once(text,marker,"""   if r.scene=="punch_counter" and phase=="align" and aligned then aligned=nearMark(p,target,.02,.025) end
"""+marker)
    out.mkdir()
    shutil.copytree(parent/"core",out/"core")
    result=text.replace("\n","\r\n").encode()
    (out/rel).write_bytes(result)
    base="core/GameDir/mod/nlab/NativeCqcTraining.lua"
    delta="".join(difflib.unified_diff(old.splitlines(True),text.splitlines(True),"a/"+base,"b/"+base))
    (out/"Cqc-Matched-Holds.patch").write_bytes(delta.encode())
    print(hashlib.sha256(result).hexdigest())
if __name__=="__main__":
    main(*(Path(x).resolve() for x in sys.argv[1:]))
