"""Exercise the physically reopened mixed placement with both supported actor position reports."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(assets, candidate, output):
    assets, candidate, output = (p.resolve() for p in (assets,candidate,output))
    output.mkdir()
    package = assets/"imb-standing-ready-handoff-stage-20261120/scene.23"
    stage = package/"SCENE-TRIAL-VERIFIED.json"
    assert sha(stage) == "abb24a9f7bb3f9f5e148216be5c8bb33729b8a3d5b1fa236d0e5ab15f28b98f4"
    receipt = json.loads((candidate/"candidate.json").read_bytes())
    assert receipt["trainingVersion"] == json.loads(stage.read_bytes())["version"]
    baseline = package/"core/GameDir/mod"
    mod = output/"core/GameDir/mod"
    shutil.copytree(baseline,mod)
    target = mod/"nlab/NativeCqcTraining.lua"
    placed = candidate/"NativeCqcTraining.lua"
    assert sha(target) == receipt["baselineControllerSHA256"] and sha(placed) == receipt["controllerSHA256"]
    shutil.copyfile(placed,target)
    original_files = {f.relative_to(baseline):sha(f) for f in baseline.rglob("*") if f.is_file()}
    placed_files = {f.relative_to(mod):sha(f) for f in mod.rglob("*") if f.is_file()}
    modified = [str(name) for name in original_files if original_files[name] != placed_files[name]]
    assert set(original_files) == set(placed_files) and modified == [str(target.relative_to(mod))]
    frt = candidate/"reopen/nlab_training_fpk/Assets/tpp/level/mission2/nlab/nlab_routes.frt"
    assert sha(frt) == json.loads((candidate/"placement.json").read_bytes())["routeFRT"]
    fixture = assets/"imb-punch-station-placement-20261120/Run-Punch-Placement-Physical.py"
    assert sha(fixture) == "02c92e5226a5b0cf48c9340dc59e79f703aeca6ee055618373b9a3c9fc209f21"
    cases = ["normal","punch_walked_1","punch_walked_2","punch_slow_1","punch_slow_2"]
    records = {}
    for model in ("common_origin","encoded_endpoint"):
        work = output/model
        work.mkdir()
        result = work/"physical.json"
        args = [sys.executable,"-B",str(fixture),"--mod",str(mod),"--frt",str(frt),"--out",str(result),
                "--expected-controller-sha",receipt["controllerSHA256"],"--allow-arm-placement",
                "--position-model",model,"--cases",*cases]
        completed = subprocess.run(args,cwd=work,text=True,capture_output=True,timeout=180)
        (work/"run.log").write_text(completed.stdout+completed.stderr,encoding="utf-8")
        if completed.returncode:
            raise RuntimeError(model+": "+(completed.stderr+completed.stdout)[-1600:])
        data = json.loads(result.read_bytes())
        assert not data["errors"] and not data["native"] and data["sourceUnchangedDuringRun"]
        assert set(data["cases"]) == set(cases)
        for case in data["cases"].values():
            assert not case["foreignWrites"] and case["shift"]["completedClasses"] == 4
            assert case["shift"]["lastReason"] == "complete" and not case["native"]
        records[model] = {"result":str(result),"sha256":sha(result),"cases":cases}
    report = {"controllerSHA256":sha(target),"candidateFRT":sha(frt),"fixtureSHA256":sha(fixture),"modified":modified,
              "otherModFiles":len(original_files)-1,"results":records,"installed":False,"inGame":False}
    (output/"MIXED-PHYSICAL-CONTROLLER.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("assets","candidate","output"):
        parser.add_argument("--"+name,type=Path,required=True)
    run(**vars(parser.parse_args()))
