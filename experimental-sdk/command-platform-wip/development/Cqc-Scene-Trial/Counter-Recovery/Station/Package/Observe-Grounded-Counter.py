"""Observe a private Command 1 counter session using the player’s camera and the live game window."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import runpy
import sys
import time
import uuid


FACING_OBSERVER = "16355b561168b3a51a235bbe5a8515001b3b627f6bad9ceace33c6a951cccb44"
VERSION = "0.3.0-counter-no-overrides"
CONTROLLER_PROOF = "dfff5cab927795b2072de6ba5e24727accc96ad2c19b3a2c1c3e8271abd0547a"
FOOTWORK_PROOF = "c13d6bf735e11dab898796f6796f82abe34b533d6552769298158387ea64f8b1"
PACKAGES = {
    "1.0.0-scene.9": {
        "case": Path("E:/MGSV Modding/Private-Trials/sccounter32-20261119"),
        "status": "PRIVATE_COUNTER_DIAGNOSTIC_STAGED",
        "manifest": "a41bc8d976d77ec8b062e5d0d98261d2c3c207ccbd0c35faa6ac5b6ab54fb380",
    },
    "1.0.0-scene.10": {
        "case": Path("E:/MGSV Modding/Private-Trials/scft10play-20261119"),
        "status": "PRIVATE_FOOTWORK_DIAGNOSTIC_STAGED",
        "manifest": "2834e32d90145b2f0412b0e7bf4ce4822038cd9bd9edaf996d3f8beba27f0685",
    },
}
GAME = Path("E:/SteamLibrary/steamapps/common/MGS_TPP")


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_payload(package, lua_root, archive):
    """Check the runtime scripts and physical archive that will supply the observation."""
    receipt = json.loads((package / "SCENE-TRIAL-VERIFIED.json").read_bytes())
    manifest_file = package / "installer/package-manifest.json"
    manifest = json.loads(manifest_file.read_bytes())
    profile = PACKAGES.get(manifest["version"])
    if profile is None or profile["manifest"] != sha(manifest_file) or receipt["manifestSha256"] != profile["manifest"]:
        raise ValueError("Expected a reviewed private Command counter package")
    if receipt["status"] != profile["status"] or receipt["version"] != manifest["version"] or len(manifest["files"]) != 21:
        raise ValueError("The staged trial receipt differs from the manifest")
    proof_file = package / "SCENE-REGRESSION.json"
    if sha(proof_file) != CONTROLLER_PROOF or receipt["controllerReceipt"] != CONTROLLER_PROOF:
        raise ValueError("Controller receipt differs from private package")
    if manifest["version"] == "1.0.0-scene.10":
        if sha(package / "FOOTWORK-QA.PRIVATE.json") != FOOTWORK_PROOF or receipt["footworkReceipt"] != FOOTWORK_PROOF:
            raise ValueError("The reviewed boot contact evidence differs")
    controller = json.loads(proof_file.read_bytes())
    for entry in manifest["files"]:
        target = entry["target"]
        if controller["luaSHA256"][target] != entry["sha256"] or sha(lua_root / target) != entry["sha256"]:
            raise ValueError("The runtime Lua differs at " + target)
    expected = manifest["localDependencies"]["master/0/00.dat"]
    if (expected["bytes"] != receipt["archiveBytes"] or expected["sha256"] != receipt["archiveSHA256"]
        or archive.stat().st_size != expected["bytes"] or sha(archive) != expected["sha256"]):
        raise ValueError("The installed Soldier2 and routes archive differs")
    return receipt


def check_installed(package, game):
    return check_payload(package, game, game / "master/0/00.dat")


def observe(case, package, facing_tools):
    case = case.resolve()
    version = (package / "VERSION").read_text(encoding="utf-8").strip()
    if version not in PACKAGES:
        raise ValueError("Unrecognized Command training package")
    case_root = PACKAGES[version]["case"].resolve()
    if case != case_root and case.parent != case_root:
        raise ValueError("Use the private grounded-counter launch case")
    controller = VERSION
    technique = "grounded_counter"
    installed = check_installed(package, GAME)
    review = runpy.run_path(str(Path(__file__).with_name("Review-Counter-Session.py")))["review"]
    original = (facing_tools / "Observe-Cqc-Facing.py").resolve()
    if hashlib.sha256(original.read_bytes()).hexdigest()!=FACING_OBSERVER:
        raise ValueError("Original ordinary observer differs.")
    known = runpy.run_path(str(original))
    base,ob = known["base"],known["ob"]
    owned = case/"owned-game.json"
    owner = ob.load_owned(owned,base.digest(base.read(owned)))
    ob.guard_owned(owner)
    if json.loads((case/"LAUNCH-RESULT.json").read_bytes())["game"] != owner:
        raise ValueError("Native owner does not match this launch.")
    launch = datetime.fromisoformat(owner["CreationDate"].replace("Z","+00:00")).timestamp()
    context = base.CONTEXT + f'local c=NpcLife.GetSnapshot().cqcTraining; assert(c.version=="{controller}" and c.automatic==false)\n'
    token = uuid.uuid4().hex
    out = case/("scene-observation-"+token)
    out.mkdir()
    result = dict(technique=technique,owner=owner,startedUtc=datetime.now(timezone.utc).isoformat(),
                  status="WAITING_FOR_FOUR_ORDINARY_STAFF",cameraControlled=False,padControlled=False,
                  archiveSHA256=installed["archiveSHA256"], manifestSHA256=installed["manifestSha256"])
    command = "cqc_"+technique
    # Mark the request before dispatch so an exception during assembly can be reconciled.
    start = context+f"""
assert(not NpcLife._CqcSceneObservation and not c.active and c.manualFourReadiness.ready)
local o={{token="{token}"}};NpcLife._CqcSceneObservation=o
NpcLife.Command("{command}")
local a=assert(NpcLife.GetSnapshot().cqcTraining.active)
assert(a.rehearsal=="{technique}" and #a.participants==4)
o.epoch=assert(a.epoch)
"""
    stop = context+f"""
local o=NpcLife._CqcSceneObservation
if o then
 assert(o.token=="{token}")
 if c.active then assert(o.epoch and c.active.epoch==o.epoch);NpcLife.Command("cqc_stop") end
 assert(not NpcLife.GetSnapshot().cqcTraining.active)
 NpcLife._CqcSceneObservation=nil
end
"""
    recorder, attempt, epoch = None, False, None
    try:
        ob.invoke(context,out,owner)
        deadline = time.monotonic()+150
        while time.monotonic()<deadline:
            snap=base.snapshot(launch)["cqcTraining"]
            if snap["version"]!=controller or snap.get("active"):
                raise ValueError("Unexpected controller or an existing practice.")
            if (snap.get("manualFourReadiness") or {}).get("ready"):
                break
            time.sleep(2)
        else:
            raise TimeoutError("Four Command soldiers did not become available.")
        if base.free_memory()<4*1024**3:
            raise RuntimeError("Native observation reserve.")
        os.environ["UM_FFMPEG_WIN"]="E:/MGSV Modding/Tools/FFmpeg/ffmpeg-master-latest-win64-gpl/bin/ffmpeg.exe"
        sys.path.insert(0,"C:/Users/Admin/.codex/plugins/cache/universal-modder/universal-modder/0.2.0")
        from um.win import Recorder
        recorder=Recorder(exe="mgsvtpp.exe",pid=owner["ProcessId"],out=str(out/"cqc"),fps=24,audio=False,max_width=1440,cq=22)
        record_clock = time.monotonic()
        recorder.start()
        time.sleep(.5)
        if recorder.video.poll() is not None:
            raise RuntimeError("The game-window recorder stopped before dispatch.")
        t0=time.monotonic();attempt=True
        result["dispatchSecondsAfterRecorderStartRequest"] = t0 - record_clock
        result["dispatch"]=ob.invoke(start,out,owner)
        result["status"]="OBSERVING"
        deadline=t0+330; last_tick=None;last_guard=0
        with (out/"phases.jsonl").open("x",encoding="utf8",buffering=1) as stream:
            while time.monotonic()<deadline:
                if time.monotonic()-last_guard>=8:
                    ob.guard_owned(owner)
                    if base.free_memory()<4*1024**3 or recorder.video.poll() is not None:
                        raise RuntimeError("Native recording or memory reserve ended.")
                    last_guard=time.monotonic()
                try:
                    state=base.snapshot(launch)
                except (ValueError,OSError):
                    time.sleep(.25);continue
                tick=state["realTime"]
                if tick==last_tick:
                    time.sleep(.25);continue
                last_tick=tick
                c=state["cqcTraining"];a=c.get("active")
                if a:
                    if a["rehearsal"]!=technique or len(a["participants"])!=4 or (epoch and a["epoch"]!=epoch):
                        raise ValueError("Another session occupied the observation.")
                    epoch=a["epoch"]
                    roles=[{k:p.get(k) for k in ("id","identity","role","motionStage","observedPosition","lastMotion","lastEnd",
                                                   "requestedStanceHeading","requestedContactHeading")} for p in a["participants"]]
                    stream.write(json.dumps(dict(seconds=time.monotonic()-t0,tick=tick,state=a["state"],
                                                 rounds=a["completedRounds"],cycles=a["completedCycles"],roles=roles))+"\n")
                elif epoch:
                    last=c.get("last") or {}
                    result["terminal"]=last
                    if last.get("epoch") != epoch:
                        raise ValueError("Terminal belongs to another counter session")
                    result["evidence"] = review(last)
                    result["status"]="GAME_TELEMETRY_VERIFIED_VISUAL_REVIEW_PENDING"
                    break
                time.sleep(.25)
            else:
                raise TimeoutError("The owned drill had no complete terminal receipt in the observation window.")
    except BaseException as e:
        result.update(status="HELD",error=str(e))
        raise
    finally:
        try:
            if recorder is not None:
                metadata=recorder.stop()
                video=Path(metadata["video"]).resolve()
                if video.parent != out or not video.is_file() or video.stat().st_size == 0:
                    raise ValueError("The owned run produced no nonempty game-window video.")
                result["recording"]={**metadata,"bytes":video.stat().st_size}
        except Exception as err:
            result.update(status="HELD",recordingError=str(err))
        finally:
            if attempt and not ob.pending_bridges(out):
                try:
                    result["release"]=ob.invoke(stop,out,owner)
                except Exception as e:
                    result.update(status="HELD",releaseError=str(e))
            result["bridgePending"]=bool(ob.pending_bridges(out))
            if result["bridgePending"]:
                result["status"]="HELD"
            result["endedUtc"]=datetime.now(timezone.utc).isoformat()
            (out/"RESULT.json").write_text(json.dumps(result,indent=2,default=str)+"\n",encoding="utf8")
            print(result["status"],out)




if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("case", "package", "facing_tools"):
        parser.add_argument(name, type=Path)
    observe(**vars(parser.parse_args()))
