"""Observe a private Command 1 training session using the player’s camera and the live game window."""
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
    "1.0.0-scene.16": {
        "case": Path("E:/MGSV Modding/Private-Trials/sc16walk-20261119"),
        "status": "PRIVATE_TRAINING_WALKED_EXCHANGE_STAGED",
        "manifest": "c5ba5643795efdee0d78464fa0b9b9a3bccab9356ea1de50c7a5c9debf3e5444",
        "controller": "a8e8df405d4bbf401e544d2a807486dfb2f2b5ca1ecbffe616eeb10f03bee0fd",
    },
    "1.0.0-scene.15": {
        "case": Path("E:/MGSV Modding/Private-Trials/sc15play-20261119"),
        "status": "PRIVATE_TRAINING_RECEIVER_CLEARANCE_STAGED",
        "manifest": "8070a50aca7a8123ededa408674d7306d595436d88c9ec2c799bb3e7d31f9200",
        "controller": "dccece3de8709a31e264de9f46c1695814d4d4c7a5b796ff84906b4460d7a50a",
    },
    "1.0.0-scene.14": {
        "case": Path("E:/MGSV Modding/Private-Trials/sc14play-20261119"),
        "status": "PRIVATE_TRAINING_AUDIENCE_STAGED",
        "manifest": "4075606762f2b58f20540a4a9394416ba9dceff0365d95d1f391298a1cd518d1",
        "controller": "dccece3de8709a31e264de9f46c1695814d4d4c7a5b796ff84906b4460d7a50a",
    },
    "1.0.0-scene.13": {
        "case": Path("E:/MGSV Modding/Private-Trials/sc13play-20261119"),
        "status": "PRIVATE_TRAINING_HANDOFF_STAGED",
        "manifest": "197b482379dec0b4934a2733d28f387e6398ecf8d796b81d49463e2c47050fcf",
        "controller": "a949ffc12fb09b3eafb78e99acf25127168c8c1e36d7fe4dbbf4a6a058806f21",
    },
    "1.0.0-scene.9": {
        "case": Path("E:/MGSV Modding/Private-Trials/sccounter32-20261119"),
        "status": "PRIVATE_COUNTER_DIAGNOSTIC_STAGED",
        "manifest": "a41bc8d976d77ec8b062e5d0d98261d2c3c207ccbd0c35faa6ac5b6ab54fb380",
    },
    "1.0.0-scene.12": {
        "case": Path("E:/MGSV Modding/Private-Trials/sck12play-20261119"),
        "status": "PRIVATE_KICK_DIAGNOSTIC_STAGED",
        "manifest": "19919d60e0322666ff4df421ae93387707e2b01cd4a5a8960d5b55108140f0eb",
    },
    "1.0.0-scene.11": {
        "case": Path("E:/MGSV Modding/Private-Trials/scp11play-20261119"),
        "status": "PRIVATE_PUNCH_DIAGNOSTIC_STAGED",
        "manifest": "33fc65c3d5bb6b10f1ec6ae5afec7d28bd4777555f273a8c5b24afa066b7be31",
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
    controller_proof = profile.get("controller", CONTROLLER_PROOF)
    if sha(proof_file) != controller_proof or receipt["controllerReceipt"] != controller_proof:
        raise ValueError("Controller receipt differs from private package")
    if manifest["version"] in ("1.0.0-scene.10", "1.0.0-scene.11", "1.0.0-scene.12", "1.0.0-scene.13", "1.0.0-scene.14", "1.0.0-scene.15", "1.0.0-scene.16"):
        if sha(package / "FOOTWORK-QA.PRIVATE.json") != FOOTWORK_PROOF or receipt["footworkReceipt"] != FOOTWORK_PROOF:
            raise ValueError("The reviewed boot contact evidence differs")
    if manifest["version"] in ("1.0.0-scene.11", "1.0.0-scene.12", "1.0.0-scene.13", "1.0.0-scene.14", "1.0.0-scene.15", "1.0.0-scene.16"):
        proof = "72e03ccf80efa11182882213c207ce86859a9d62deaa5289a72d4129dc58219f"
        if sha(package / "PUNCH-QA.PRIVATE.json") != proof or receipt["punchReceipt"] != proof:
            raise ValueError("The standing-punch motion review differs")
    if manifest["version"] in ("1.0.0-scene.12","1.0.0-scene.13", "1.0.0-scene.14", "1.0.0-scene.15", "1.0.0-scene.16"):
        kick_proof = "b35397c4ecd46a98bfb251cc2e96c0953437b63608e175e07d36d54b4dc0249e"
        if sha(package / "KICK-QA.PRIVATE.json") != kick_proof or receipt["kickReceipt"] != kick_proof:
            raise ValueError("The kick support evidence differs")
    if manifest["version"] in ("1.0.0-scene.13", "1.0.0-scene.14", "1.0.0-scene.15", "1.0.0-scene.16"):
        for filename, field, expected in (
            ("RECEIVER-QA.PRIVATE.json", "receiverReceipt", "3d967d2776b10dbaa1af31ad92f4d5fcef9bacb0d76ac8c98e084314a75e1150"),
            ("MUSTER-QA.PRIVATE.json", "musterReceipt", "e75825c29450bb5753043f710146baef912382a4126691455c00fed408f9aaef"),
            ("TRAINING-HANDOFF-QA.PRIVATE.json", "extraReceipt", "b6aaaf82a3f3bc7e61af5e3bf485abbd1001c12b882bfd75a81bd399621b1244"),
        ):
            if sha(package / filename) != expected or receipt[field] != expected:
                raise ValueError("Training handoff evidence differs at " + filename)
    if manifest["version"] in ("1.0.0-scene.14","1.0.0-scene.15", "1.0.0-scene.16"):
        for filename, field in (("AUDIENCE-QA.PRIVATE.json","audienceReceipt"), ("AUDIENCE-STATIONS-QA.PRIVATE.json","stationReceipt"),
                                ("AUDIENCE-SEATS.PRIVATE.json","seatReceipt"), ("AUDIENCE-ROUTES.PRIVATE.json","routeReceipt")):
            if sha(package/filename) != receipt[field]:
                raise ValueError("Training audience evidence differs at " + filename)
    if manifest["version"] in ("1.0.0-scene.15", "1.0.0-scene.16"):
        path = package/"PREIMPACT-QA.PRIVATE.json"
        if sha(path) != receipt["clearanceReceipt"]:
            raise ValueError("The packed receiver motion acceptance differs")
        accepted = json.loads(path.read_bytes())
        if accepted["bodySha256"] != "82c4a2294e8653f600c06538060cd04ddfe775764ea9e3f25ea2d6f4a0a510c5" or not accepted["packedShoeReviewPassed"]:
            raise ValueError("The kick receiver has an unreviewed pre-impact step")
    if manifest["version"] == "1.0.0-scene.16":
        for filename, field in (("RETURN-WALK-QA.PRIVATE.json","exchangeReceipt"), ("TRAINING-EXCHANGE-CHECKS.PRIVATE.json","drillChecks")):
            if sha(package/filename) != receipt[field]:
                raise ValueError("Walked role exchange evidence differs at " + filename)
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


def review_terminal(last, technique, epoch, controller):
    """Match the completed game session to the epoch captured while the four staff were moving."""
    if not epoch or controller != VERSION:
        raise ValueError("Missing the active epoch or the reviewed controller version")
    root = Path(__file__).resolve().parent
    if technique == "grounded_counter":
        if last.get("epoch") != epoch:
            raise ValueError("Grounded-counter session changed during observation")
        reviewer = root / "Review-Counter-Session.py"
        if not reviewer.is_file():
            reviewer = root.parents[1] / "Counter-Recovery" / "Station" / "Package" / "Review-Counter-Session.py"
        if sha(reviewer) != "391514641de829e116182574106f0ee48afdb233b4bce4888e28b5a643481e8e":
            raise ValueError("Grounded-counter reviewer differs")
        return runpy.run_path(str(reviewer))["review"](last)
    if technique != "punch_counter" or last.get("epoch", epoch) != epoch:
        raise ValueError("Unexpected standing-punch record")
    # The ordinary controller stores the epoch on each completed motion in this packet.
    reviewer = root / "Review-Walked-Punch-Session.py"
    if sha(reviewer) != "37539a6588fbe181a895bd9b4e05513615d4fe83d3c9dc1c9b4c106dffc2537a":
        raise ValueError("Standing-punch reviewer differs")
    return runpy.run_path(str(reviewer))["terminal_evidence"](last, technique, epoch, controller)


def terminal_reviewer(technique, controller, kick_profile=None):
    """Load the correct role evidence before dispatching a game command."""
    if technique in ("grounded_counter", "punch_counter"):
        return lambda last, epoch: review_terminal(last, technique, epoch, controller)
    if technique != "kick_cycle" or controller != VERSION:
        raise ValueError("Unrecognized training drill")
    folder = Path(__file__).resolve().parent
    source = folder / "Review-Kick-Session.py"
    if not source.is_file():
        source = folder.parents[1] / "Command-Training" / "Review-Kick-Session.py"
    profile = Path(kick_profile) if kick_profile else folder / "KICK-HANDOFF-MARKS.PRIVATE.json"
    if sha(source) != "61170ea1713efc0a151c8935a03aaa8d75b72ca3cf4044172a6aa16b8bfe8bcb":
        raise ValueError("Kick session reviewer changed")
    if sha(profile) != "0883277d35b693a400437b826c4dbdde1e537ce6da70c3da70edf0a8879c1c43":
        raise ValueError("Kick phase and walked mark profile changed")
    motion = json.loads(profile.read_bytes())
    review = runpy.run_path(str(source))["review"]
    return lambda last, epoch: review(last, epoch, motion)


def audience_frame(state, epoch, terminal=False):
    """Preserve same-epoch membership and observed positions for reviewing the recorded footage."""
    summary = state.get("lastTrainingAudience" if terminal else "trainingAudience")
    if not isinstance(summary, dict) or not epoch or summary.get("epoch") != epoch:
        return None
    snapshot = {key: summary.get(key) for key in ("epoch","scene","invited","arrived","turns","returned","yielded")}
    observed = {a.get("id"): a for a in state.get("actors") or [] if isinstance(a,dict)}
    members = []
    for member in summary.get("members") or []:
        record = {key: member.get(key) for key in ("id","name","staff","slot","station","arrived","turns")}
        actor = observed.get(member.get("id")) or {}
        if actor.get("name") == member.get("name") and actor.get("nativeStaffId") == member.get("staff") and actor.get("real") is True:
            record["observedPosition"] = {axis: actor.get(axis) for axis in ("x","y","z")}
        members.append(record)
    snapshot["members"] = members
    return snapshot


def observe(case, package, facing_tools, technique="grounded_counter", kick_profile=None):
    case = case.resolve()
    version = (package / "VERSION").read_text(encoding="utf-8").strip()
    if version not in PACKAGES:
        raise ValueError("Unrecognized Command training package")
    case_root = PACKAGES[version]["case"].resolve()
    if case != case_root and case.parent != case_root:
        raise ValueError("Use the private gameplay case for this package")
    controller = VERSION
    if technique != "grounded_counter" and version not in ("1.0.0-scene.11", "1.0.0-scene.12", "1.0.0-scene.13", "1.0.0-scene.14", "1.0.0-scene.15", "1.0.0-scene.16"):
        raise ValueError("This drill requires its reviewed private package")
    review = terminal_reviewer(technique, controller, kick_profile)
    installed = check_installed(package, GAME)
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
        terminal_seen = None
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
                    frame = dict(seconds=time.monotonic()-t0,tick=tick,state=a["state"],
                                 rounds=a["completedRounds"],cycles=a["completedCycles"],roles=roles)
                    if version in ("1.0.0-scene.14","1.0.0-scene.15", "1.0.0-scene.16"):
                        frame["trainingAudience"] = audience_frame(state,epoch)
                    stream.write(json.dumps(frame)+"\n")
                elif epoch:
                    last=c.get("last") or {}
                    if terminal_seen is None:
                        result["terminal"]=last
                        result["evidence"] = review(last, epoch)
                        terminal_seen = time.monotonic()
                    if version in ("1.0.0-scene.14","1.0.0-scene.15", "1.0.0-scene.16"):
                        final_audience = audience_frame(state,epoch,terminal=True)
                        if final_audience is None and time.monotonic()-terminal_seen < 4:
                            time.sleep(.25)
                            continue
                        result["trainingAudience"] = final_audience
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
    parser.add_argument("--technique", choices=("grounded_counter", "punch_counter", "kick_cycle"), default="grounded_counter")
    parser.add_argument("--kick-profile", type=Path, help="Reviewed file produced by Map-Kick-Transitions.py")
    observe(**vars(parser.parse_args()))
