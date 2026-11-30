"""Run the existing grounded, kick, punch and walked-return exercises against a new soldier controller."""
import argparse
from contextlib import redirect_stdout
import hashlib
import json
from pathlib import Path
import re
import runpy

def normalized(value):
    if isinstance(value, str):
        return re.sub(r"(NativeCqcTraining\.lua|NpcLifeCore\.lua|NpcLife\.lua|CqcDrillSession\.lua):\d+:", r"\1:", value)
    if isinstance(value, dict):
        return {k: normalized(v) for k, v in value.items()}
    if isinstance(value, list):
        return [normalized(v) for v in value]
    return value

def read(path):
    return json.loads(path.read_bytes())

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def run(candidate, prior, root, libraries, inputs, output):
    if output.exists():
        raise FileExistsError(output)
    inputs = read(inputs)
    paths = {k: Path(v) for k, v in inputs.items()}
    facing = root / "imb-cqc-facing-20261118"
    counter = root / "imb-counter-controller9-20261119/Test-Counter-Station-r4.py"
    kick = root / "imb-kick-handoff-20261119/Test-Walked-Training-Routes.py"
    punch = root / "imb-punch-integration-20261119/controller-test/Test-Walked-Punch-Routes.py"
    return_test = prior / "Test-Walked-Role-Exchange.py"
    output.mkdir(parents=True)
    with (output/"run.log").open("x", encoding="utf-8") as log, redirect_stdout(log):
        runpy.run_path(str(counter))["run"](candidate, facing, libraries, output/"normal-grounded.json")
        runpy.run_path(str(kick))["main"](candidate, paths["kickRoutes"], paths["phases"], facing,
                                           libraries, output/"normal-kick.json")
        punch_args = (candidate, paths["punchRoutes"], paths["punchHarness"], facing, paths["opening"],
                      paths["reply"], paths["returns"], libraries)
        runpy.run_path(str(punch))["main"](*punch_args, output/"normal-punch.json")
        runpy.run_path(str(return_test))["run"](candidate, punch, *punch_args[1:], output/"exchanges")
    outcomes = {}
    for name, group, count in (("normal-grounded.json","cases",24),("normal-kick.json","scenarios",15),
                               ("normal-punch.json","cases",3),("exchanges/WALKED-ROLE-EXCHANGE.PRIVATE.json","cases",7)):
        older = prior / (name if not name.startswith("exchanges/") else "exchange-tests-r1/WALKED-ROLE-EXCHANGE.PRIVATE.json")
        current = output/name
        old, new = read(older), read(current)
        if new.get("failures") or len(new[group]) != count or set(old[group]) != set(new[group]):
            raise ValueError("The expected completed test cases changed: " + name)
        changed = [case for case in old[group] if normalized(old[group][case]) != normalized(new[group][case])]
        if changed:
            raise ValueError("Existing drill behavior changed in "+name+": "+", ".join(changed))
        outcomes[name] = {"cases": count, "currentSHA256":digest(current), "previousSHA256":digest(older)}
    nlab = candidate/"core/GameDir/mod/nlab"
    result = {"status":"EXISTING_TRAINING_COMMANDS_PASSED","cases":outcomes, "nativeGameplay":False,
              "controllerSHA256":digest(nlab/"NativeCqcTraining.lua"), "sessionSHA256":digest(nlab/"CqcDrillSession.lua"),
              "ordinaryProviderSHA256":digest(nlab.parent/"modules/NpcLife.lua")}
    report=output/"EXISTING-TRAINING-COMMANDS.PRIVATE.json"
    with report.open("x", encoding="utf-8") as dest:
        json.dump(result, dest, indent=2)
    print("24 grounded, 15 kick, 3 punch and 7 walked-return cases passed",digest(report))

if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("candidate","prior","root","libraries","inputs","output"):
        parser.add_argument(name,type=Path)
    run(**{key:value.resolve() for key,value in vars(parser.parse_args()).items()})
