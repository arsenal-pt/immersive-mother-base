"""Bind the tested walked role exchange to the private three-drill release and its existing archive."""
from pathlib import Path
import copy
import hashlib
import json
import re
import runpy
import shutil
import sys
import uuid

VERSION = "1.0.0-scene.16"
PARENT = "8070a50aca7a8123ededa408674d7306d595436d88c9ec2c799bb3e7d31f9200"
PARENT_REPORT = "6e331e58b0eb320e42340852d27d966bbf9f87ee67bc9fa6d631b5b6fabc447c"
ARCHIVE = "508bad4a173c0bde0a10b53ca6246758a80e199877a1f80b6fde0264d7fc415d"
INSTALLER = "5347384bd948068776729210f307b987c226c0e8b63c5859ba01b2a6d0326a12"
MODULE = "mod/nlab/NativeCqcTraining.lua"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def get(path):
    return json.loads(path.read_bytes())


def write(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, separators=(",",":"))


def reasons(value):
    if isinstance(value, str):
        return re.sub(r"(NativeCqcTraining\.lua|NpcLifeCore\.lua|NpcLife\.lua):\d+:", r"\1:", value)
    if isinstance(value, dict):
        return {k:reasons(v) for k,v in value.items()}
    if isinstance(value, list):
        return [reasons(v) for v in value]
    return value


def stage(previous, candidate, tests, old_tests, output):
    if output.exists():
        raise FileExistsError(output)
    previous_report = previous/"SCENE-TRIAL-VERIFIED.json"
    require(sha(previous_report)==PARENT_REPORT and sha(previous/"installer/package-manifest.json")==PARENT, "Previous trial")
    old = get(previous_report)
    require(old["archiveSHA256"]==ARCHIVE and old["version"]=="1.0.0-scene.15", "Receiver and audience archive")
    require(sha(previous/"installer/install.py")==INSTALLER,"Reviewed installation transaction")
    driver = runpy.run_path(str(previous/"installer/install.py"))
    engine = driver["load_engine"](previous/"installer/transaction_engine.py")
    _, prior, old_payload = driver["load_release"](engine, previous)
    manifest = copy.deepcopy(prior)
    require(len(old_payload)==21 and manifest["localDependencies"]["master/0/00.dat"]["sha256"]==ARCHIVE, "Complete parent")
    actual_sha = sha(candidate/"core/GameDir"/MODULE)
    exchange_file = tests/"exchange-tests-r1/WALKED-ROLE-EXCHANGE.PRIVATE.json"
    exchange = get(exchange_file)
    require(exchange["controllerSha256"]==actual_sha and exchange["gameCapture"] is False, "Controller under test")
    observed = get(tests/"baseline-r1/exchange-observation.json")["events"]
    require([e["kind"] for e in observed]==["displacement","first_swapped_hold"]
            and 119.99<observed[1]["distanceMm"]<120.01, "Measured original snap")
    for mode, expected in {"one":{4}, "other_pair":{1}, "both":{1,4}, "common_origin":set(), "role_entry":set()}.items():
        case = exchange["cases"][mode]
        require(case["result"]["cycles"]==2 and case["result"]["rounds"]==4 and case["result"]["cleanup"], "Full role swap "+mode)
        events = case["events"]
        require(sorted(e["actor"] for e in events if e["kind"]=="walk_order")==sorted(expected), "Ordinary route ownership "+mode)
        for actor in expected:
            own = [e for e in events if e["actor"]==actor]
            held = [e for e in own if e["kind"]=="first_swapped_hold"]
            steps = [e for e in own if e["kind"]=="route_step"]
            require(len(held)==1 and held[0]["distanceMm"]<.01 and len(steps)>=4 and held[0]["at"]-steps[-1]["at"]>=.249,
                    "Movement and settled pose "+mode)
    for mode in ("stalled","replaced"):
        c = exchange["cases"][mode]
        require(c["result"]["state"]=="INTERRUPTED" and c["result"]["startCount"]==4 and c["result"]["rounds"]==1
                and not any(e["kind"]=="first_swapped_hold" for e in c["events"]), "Interrupted handoff "+mode)
    ground = get(tests/"normal-grounded.json")
    require(not ground["failures"] and len(ground["cases"])==24 and ground["sourceSHA256"]["NativeCqcTraining.lua"]==actual_sha,
            "Grounded return model")
    require(all(ground["cases"][label]["ends"]==64 and ground["cases"][label]["transformOverrides"]==0
                for label in ("animated_endpoint","independent_pair_delay")), "Grounded action completion")
    for name, section in (("punch","cases"),("kick","scenarios")):
        current = get(tests/("normal-"+name+".json"))[section]
        baseline = get(old_tests/("RELEASE-"+name.upper()+"-ROUTES.PRIVATE.json"))[section]
        require(reasons(current)==reasons(baseline), "All existing "+name+" scenario results")
    scratch = output.with_name("exchange-stage-"+uuid.uuid4().hex)
    scratch.mkdir(parents=True)
    shutil.copytree(previous/"installer",scratch/"installer")
    shutil.copyfile(previous/"LICENSE",scratch/"LICENSE")
    for filename in previous.glob("*QA.PRIVATE.json"):
        shutil.copyfile(filename,scratch/filename.name)
    for name in ("AUDIENCE-ROUTES.PRIVATE.json","AUDIENCE-SEATS.PRIVATE.json"):
        shutil.copyfile(previous/name,scratch/name)
    shutil.copyfile(exchange_file,scratch/"RETURN-WALK-QA.PRIVATE.json")
    checks = dict(controllerSha256=actual_sha,baseSnapSha256=sha(tests/"baseline-r1/exchange-observation.json"),
                  handoffSha256=sha(exchange_file),groundedSha256=sha(tests/"normal-grounded.json"),
                  kickSha256=sha(tests/"normal-kick.json"),punchSha256=sha(tests/"normal-punch.json"),
                  cases=dict(grounded=24,kick=len(get(tests/"normal-kick.json")["scenarios"]),punch=3,returnChecks=len(exchange["cases"])),
                  nativeGameplay=False)
    write(scratch/"TRAINING-EXCHANGE-CHECKS.PRIVATE.json",checks)
    changed = []
    for row in manifest["files"]:
        path = candidate/row["source"]
        data = path.read_bytes()
        dest = scratch/row["source"]
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(data)
        if data != old_payload[row["target"]]:
            changed.append(row["target"])
            row.update(size=len(data),sha256=sha(dest))
    require(changed==[MODULE], "Only the ordinary controller should change")
    controller = dict(version=VERSION, luaSHA256={row["target"]:row["sha256"] for row in manifest["files"]},
                      parentControllerReceipt=old["controllerReceipt"], source="Ordinary Command 1 Lua under simulated engine services",
                      checks=checks, nativeGameplay=False)
    write(scratch/"SCENE-REGRESSION.json",controller)
    current_proof = sha(scratch/"SCENE-REGRESSION.json")
    runtime = get(previous/"scene-runtime.json")
    runtime.update(version=VERSION,parentManifest=PARENT,controllerProofSha256=current_proof,files=manifest["files"],walkedExchangeSha256=sha(exchange_file),
                   currentDrillChecksSha256=sha(scratch/"TRAINING-EXCHANGE-CHECKS.PRIVATE.json"),nativeAccepted=False)
    write(scratch/"scene-runtime.json",runtime)
    manifest.update(version=VERSION,sourceTreeSha256=sha(scratch/"scene-runtime.json"))
    (scratch/"installer/package-manifest.json").write_bytes(json.dumps(manifest,separators=(",",":")).encode())
    (scratch/"VERSION").write_text(VERSION+"\n",encoding="utf8")
    (scratch/"README.md").write_text("# Command 1 training\n\nTwo pairs can run the grounded counter, standing punch and kick drills. "
        "A soldier who drifts between rounds walks back to his assigned spot before the pair exchanges roles. "
        "Use `cqc_grounded_counter`, `cqc_punch_counter`, or `cqc_kick_cycle` on Command 1. "
        "Use `cqc_stop` to finish early. In-game movement review is pending.\n",encoding="utf8")
    _, loaded, contents = driver["load_release"](engine,scratch)
    require(loaded==manifest and contents[MODULE]!=old_payload[MODULE] and
            all(contents[k]==v for k,v in old_payload.items() if k!=MODULE),"Normal installer payload")
    report = dict(old,status="PRIVATE_TRAINING_WALKED_EXCHANGE_STAGED",version=VERSION,parentManifest=PARENT,
                  manifestSha256=sha(scratch/"installer/package-manifest.json"),changedLua=1,unchangedLua=20,
                  previousClearanceReport=PARENT_REPORT,controllerReceipt=current_proof,archiveReusedFromParent=True,exchangeReceipt=sha(exchange_file),
                  drillChecks=sha(scratch/"TRAINING-EXCHANGE-CHECKS.PRIVATE.json"),controllerSha256=actual_sha,
                  installed=False,nativeAccepted=False)
    report.pop("parentArchivePinRejected",None)
    write(scratch/"SCENE-TRIAL-VERIFIED.json",report)
    scratch.rename(output)
    print(VERSION,report["manifestSha256"],sha(output/"SCENE-TRIAL-VERIFIED.json"))


if __name__=="__main__":
    stage(*(Path(arg).resolve() for arg in sys.argv[1:]))
