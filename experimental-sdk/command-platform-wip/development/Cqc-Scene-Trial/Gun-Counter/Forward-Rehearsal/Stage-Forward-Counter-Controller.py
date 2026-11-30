"""Assemble the manual forward-counter rehearsal from the installed scene.23 controller sources."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ORIGINAL = {"nlab/NativeCqcTraining.lua":"fca6a99cc96867f5640b47b3e5bfa9b08b7f99378270c5449518f3564e0ab353",
            "modules/NpcLife.lua":"d1a6702c2c8cc9197dfe72b142f4ae80fe7d64a58bc9c9696cad77ec409d0cb7",
            "nlab/CqcDrillSession.lua":"0668b8991e4ea4b75579d9b8b38329f78c4e7adf7f5e71e5e9eb02b99538e232"}
SESSION = "7a72d9e11cc44f2fb922fe63d7af08cc6407de0bcb767eb809559a9efca87f94"


def checked(path, expected):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f"Unexpected Lua input at {path}")
    return raw.decode("utf-8-sig")


def once(source, needle, replacement):
    if source.count(needle) != 1:
        raise ValueError(f"Controller seam occurs {source.count(needle)} times: {needle[:90]}")
    return source.replace(needle, replacement, 1)


ADAPTER = """
  local gun
  if gunChild then
   local env = {
    owns=function(a)
     return same(a) and world.actors[a.id]==a.logicalActor and a.logicalActor.name==a.identity
      and a.logicalActor.activityOwner==r.epoch and a.info.activityOwner==r.epoch and a.info.lifeControlled==true
    end,
    position=function(a) return position(a.id) end,
    phase=function(phase) setPhase(r,phase) end,
    now=raw,
    update=function() return r.neutralUpdateSerial end,
    target=function(index,location)
     local target={}
     for k,v in next,layout.gather.sites[stationNumber].formations["2"][index] do target[k]=v end
     target.x,target.y,target.z=location.mark.x,location.mark.y,location.mark.z
     target.route,target.routePoint,target.standingNode=location.route,location.routePoint,location.terminalPoint
     target.point=nil
     return target
    end,
    walk=function(a,target)
     request(a,{id="SpecialAction",action="PlayMotion",isDisable=true})
     a.motionOwned=false
     assert(soldiers.ApplyLifeAction({actor=a.id,kind="move",target=target},world.realNow)~=false,
            "gun approach route refused")
    end,
    play=function(a,start,blend)
     local p=start.anchor
     request(a,{id="SpecialAction",action="PlayMotion",path=start.path,startPos=Vector3(p.x,p.y,p.z),
       startRot=start.heading,enableMessage=true,enableFinishInterrupted=false,autoFinish=false,override=true,
       enableGravity=false,enableCollision=false,interpFrame=blend,startFrame=0,commandId=start.commandId},start)
    end,
    pending=function()
     api.kickHandoffPending=true
     if stationOptions.Pending then stationOptions.Pending() end
    end
   }
   gun=forwardCounter.New(forwardCounter.profile,stationNumber,r,env)
   r.forwardGun=gun
  end
"""


def controller(original, profile, pair):
    src = once(original,"local stationChildKey={}",
               "local forwardCounter=(function()\n"+pair+"\nend)()\nforwardCounter.profile=(function()\n"+profile+
               "\nend)()\nlocal stationChildKey={}")
    src = once(src,'local armChild=stationChild and stationOptions.scene=="arm_check_cycle"',
               'local gunChild=stationChild and stationOptions.scene=="gun_counter"\n  local armChild=stationChild and stationOptions.scene=="arm_check_cycle"')
    src = once(src,"scenePaths.grounded_counter=counterProfile.actions[1]",
               'scenePaths.gun_counter={initiator=forwardCounter.profile.actions[1].A.path,receiver=forwardCounter.profile.actions[1].B.path,provider=forwardCounter}\n  scenePaths.grounded_counter=counterProfile.actions[1]')
    # Lua 5.1 caps closure captures at 60. Start already owns the scene registry.
    start = 'function api.Start(roster,observations,limit,validation,manual,scene,origin)'
    src = once(src, start, start+'\n  local gunChild=stationChild and scene=="gun_counter"'+
               '\n  local forwardCounter=gunChild and scenePaths.gun_counter.provider')
    src = once(src,'elseif stationChild then\n  local routes=assert(trainingApproaches[stationOptions.scene][stationNumber])',
               'elseif stationChild and not gunChild then\n  local routes=assert(trainingApproaches[stationOptions.scene][stationNumber])')
    src = once(src,'if usesMatchedHold(scene) then\n     local wide=formation.SceneMarks',
               'if gunChild then\n     local s=forwardCounter.profile.stations[stationNumber]\n     planned.common,planned.getup,planned.neutral=copyPoint(s.A.mark),copyPoint(s.A.mark),copyPoint(s.B.mark)\n    elseif usesMatchedHold(scene) then\n     local wide=formation.SceneMarks')
    src = once(src,'actionStarts=(scene=="kick_cycle" or groundedChild) and {} or nil',
               'actionStarts=(scene=="kick_cycle" or groundedChild or gunChild) and {} or nil')
    src = once(src,"local port={}\n","local port={}\n"+ADAPTER+"\n")
    src = once(src,'if arm then return arm.Observe(a,actor,p,phase,life,status,supported)end',
               'if gun then\n    local allowed=status~=TppGameObject.NPC_STATE_DISABLE and life==TppGameObject.NPC_LIFE_STATE_NORMAL\n    local observed=gun.Observe(a,p,phase,allowed,supported)\n    diagnosticTry(r,completeReadinessObservation,r,a,phase,p,a.target,observed,supported)\n    return observed\n   end\n   if arm then return arm.Observe(a,actor,p,phase,life,status,supported)end')
    src = once(src,"if arm then return arm.Arrange(round,leases,places,mode)end",
               "if gun then return gun.Arrange(round,leases,places,mode)end\n    if arm then return arm.Arrange(round,leases,places,mode)end")
    src = once(src,"if arm then return arm.Play(id,identity,role,partner,command)end",
               "if gun then return gun.Play(id,identity,role,partner,command,saved,actionIndex)end\n    if arm then return arm.Play(id,identity,role,partner,command)end")
    src = once(src,'actionScore=r.actionStarts and "kick_cycle" or nil','actionScore=gunChild and "gun_counter_10" or r.actionStarts and "kick_cycle" or nil')
    src = once(src,'rehearsalRounds=usesSceneMarks(r.scene) and 4 or nil','rehearsalRounds=(gunChild or usesSceneMarks(r.scene)) and 4 or nil')
    src = once(src,'if arm then arm.Receive(a,id,command);return end',
               'if gun then gun.Receive(a,id,command);return end\n     if arm then arm.Receive(a,id,command);return end')
    src = once(src,"if r.armAdapter then r.armAdapter.AlignUpdate()",
               "if r.forwardGun then r.forwardGun.AlignUpdate()\n     elseif r.armAdapter then r.armAdapter.AlignUpdate()")
    src = once(src,'grounded_counter="counter-phase-local-no-overrides",arm_check_cycle=',
               'gun_counter="forward-gun-fixed-walked-anchors",grounded_counter="counter-phase-local-no-overrides",arm_check_cycle=')
    src = once(src,'({arm_check_cycle="arm_",grounded_counter=', '({gun_counter="gun_",arm_check_cycle="arm_",grounded_counter=')
    src = once(src,'if scene=="arm_check_cycle"then assert(armProfile.registered',
               'if scene=="gun_counter" then assert(manual==true and not scheduled,"gun rehearsal is manual")\n     elseif scene=="arm_check_cycle"then assert(armProfile.registered')
    src = once(src,'privateBankSHA256=g.scene=="arm_check_cycle"and',
               'privateBankSHA256=g.scene=="gun_counter" and forwardCounter.profile.bankSHA256 or g.scene=="arm_check_cycle"and')
    src = once(src,'if r.armCycle then r.armCycle.state=','if r.forwardGun then last.forwardGun=diagnosticCopy(r.forwardGun.evidence,0);last.actionStarts=r.actionStarts;last.sceneEnds=r.sceneEnds end\n  if r.armCycle then r.armCycle.state=')
    src = once(src,'if run and run.armCycle then s.active.armCycle=','if run and run.forwardGun then s.active.forwardGun=diagnosticCopy(run.forwardGun.evidence,0);s.active.motionProfile="forward-gun-fixed-walked-anchors" end\n    if run and run.armCycle then s.active.armCycle=')
    return src


def main(args):
    module=Path(__file__).resolve().parent
    native=args.native.resolve()
    baseline=native/"imb-standing-ready-handoff-stage-20261120/scene.23/core/GameDir/mod"
    originals={k:checked(baseline/k,v).replace("\r\n","\n") for k,v in ORIGINAL.items()}
    report=json.loads((args.profile/"PROFILE-READBACK.PRIVATE.json").read_bytes())
    profile=checked(args.profile/"ForwardCounterProfile.lua",report["luaSHA256"])
    assert report["registeredActorPaths"]==20 and report["observedRouteNames"]==4
    session=checked(args.session,SESSION)
    pair=(module/"ForwardCounterPair.lua").read_text("utf-8")
    built=controller(originals["nlab/NativeCqcTraining.lua"],profile,pair)
    life=once(originals["modules/NpcLife.lua"],'or command=="cqc_arm_check_cycle"then',
              'or command=="cqc_arm_check_cycle"or command=="cqc_gun_counter"then')
    life=once(life,'local scene=command=="cqc_arm_check_cycle"',
              'local scene=command=="cqc_gun_counter" and "gun_counter" or command=="cqc_arm_check_cycle"')
    out=args.output.resolve()
    assert out.is_relative_to(native) and not out.exists()
    sys.path.insert(0,str(args.project.parent/"python-libs"))
    from lupa.lua51 import LuaRuntime
    vm=LuaRuntime(unpack_returned_tuples=True)
    compile_lua=vm.eval('function(s,n) return assert(loadstring(s,"@"..n)) end')
    outputs={"nlab/NativeCqcTraining.lua":built,"modules/NpcLife.lua":life,"nlab/CqcDrillSession.lua":session}
    for name,source in outputs.items():
        compile_lua(source,name)
    out.mkdir(parents=True)
    inventory={}
    for name,source in outputs.items():
        target=out/name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(source.encode("utf-8"))
        inventory[name]=hashlib.sha256(target.read_bytes()).hexdigest()
    (out/"CONTROLLER-STAGE.PRIVATE.json").write_text(json.dumps({"source":ORIGINAL,"candidate":inventory,
        "profile":report,"manualCommand":"cqc_gun_counter","automatic":False,"compiledLua51":True,
        "archivesInstalled":False,"gameplayTested":False},indent=2)+"\n",encoding="utf-8")
    print(f"Compiled all three private runtime scripts and bound the manual command at {out}")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("native","project","profile","session","output"):
        parser.add_argument(name,type=Path)
    main(parser.parse_args())
