"""Prepare source copies, then run one bounded CPU worker only after root releases its slot."""
from pathlib import Path
import argparse
import datetime
import hashlib
import json
import os
import subprocess
import sys

CASE = Path(__file__).resolve().parent
N = CASE.parent.parent

def info(path):
    data = path.read_bytes()
    return {"path": str(path), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(value, indent=2) + "\n")

def prepare():
    solver = CASE / "solver-r1"
    output = CASE / "bridge-r1"
    solver.mkdir()
    output.mkdir()
    old = N / "imb-stock-gun-counter-motion-20261120/solver"
    pins = json.loads((old.parent / "CLOSED-STOCK-GUN-MOTION.PRIVATE.json").read_bytes())
    expected = {Path(row["path"]).name: row for row in pins["copiedSources"]}
    copied = []
    for source in old.glob("*.cs"):
        source_info = info(source)
        if source.name in expected:
            assert source_info["sha256"] == expected[source.name]["sha256"]
        else:
            assert source.name == "StockGunCounter.cs"
            expected_hash = next(row["sha256"] for row in pins["authored"] if Path(row["path"]).name == source.name)
            assert source_info["sha256"] == expected_hash
        target = solver / source.name
        with target.open("xb") as stream:
            stream.write(source.read_bytes())
        copied.append({"source": source_info, "copy": info(target)})
    with (solver / "GunForwardRecovery.cs").open("xb") as stream:
        stream.write((CASE / "GunForwardRecovery.cs").read_bytes())
    with (solver / "GunRecovery.csproj").open("x", encoding="utf-8") as stream:
        stream.write((old / "GunCounter.csproj").read_text(encoding="utf-8-sig").replace("GunCounterCli", "GunRecoveryCli"))
    with (solver / "NuGet.Config").open("xb") as stream:
        stream.write((old / "NuGet.Config").read_bytes())
    gun = json.loads((old.parent / "INPUTS.PRIVATE.json").read_bytes())
    inputs = {key: value for key, value in gun.items() if key != "output"}
    inputs["weights"] = info(N / "imb-cqc-soldier-counter-20261118/counter-ground/SOLE-WEIGHTS.PRIVATE.json")
    edges = json.loads((N / "imb-gun-counter-recovery-edges-20261120/INPUTS.PRIVATE.json").read_bytes())
    wanted = {"gun_player", "gun_soldier", "watch_a", "watch_b", "recover_a", "recover_b"}
    clips = [row for row in edges["clips"] if row["id"] in wanted]
    registrations = json.loads((CASE.parent / "YAW-ONLY-REGISTRATION.PRIVATE.json").read_bytes())
    config = {
        "output": str(output),
        "inputs": inputs,
        "clips": clips,
        "registrations": {row["from"]: row["methods"]["posed_pelvis"] for row in registrations["registrations"]}
    }
    save(CASE / "BRIDGE-INPUTS.PRIVATE.json", config)
    save(CASE / "COPIED-SOLVER-SOURCES.PRIVATE.json", copied)
    save(CASE / "PREPARATION.PRIVATE.json", {
        "preparedUtc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "config": info(CASE / "BRIDGE-INPUTS.PRIVATE.json"),
        "authored": [info(CASE / "GunForwardRecovery.cs"), info(Path(__file__))],
        "sourceCopies": info(CASE / "COPIED-SOLVER-SOURCES.PRIVATE.json"),
        "compiled": False, "workerStarted": False
    })
    print("Prepared source and exact input pins only.", flush=True)

def run():
    solver = CASE / "solver-r1"
    config = CASE / "BRIDGE-INPUTS.PRIVATE.json"
    prepared = json.loads((CASE / "PREPARATION.PRIVATE.json").read_bytes())
    assert info(config) == prepared["config"]
    for row in prepared["authored"]:
        assert info(Path(row["path"])) == row
    env = dict(
        os.environ, TEMP=str(CASE), TMP=str(CASE), DOTNET_CLI_HOME=str(CASE / "dotnet-home"),
        DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_PROCESSOR_COUNT="1",
        OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1"
    )
    commands = [
        (["dotnet", "build", "GunRecovery.csproj", "-c", "Release", "--configfile", "NuGet.Config",
          "--disable-build-servers", "--nologo", "-v", "quiet", "-p:UseSharedCompilation=false", "-m:1"], solver, 120, "BUILD"),
        (["dotnet", str(solver / "bin/Release/net10.0/GunRecovery.dll"), str(config), info(config)["sha256"]], CASE, 180, "READBACK")
    ]
    for argv, cwd, bound, label in commands:
        started = datetime.datetime.now(datetime.timezone.utc).isoformat()
        result = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, timeout=bound)
        with (CASE / (label + ".stdout.txt")).open("xb") as stream:
            stream.write(result.stdout)
        with (CASE / (label + ".stderr.txt")).open("xb") as stream:
            stream.write(result.stderr)
        save(CASE / (label + "-COMMAND.PRIVATE.json"), {
            "argv": argv, "cwd": str(cwd), "boundSeconds": bound, "startedUtc": started,
            "endedUtc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "exitCode": result.returncode, "stdout": info(CASE / (label + ".stdout.txt")),
            "stderr": info(CASE / (label + ".stderr.txt"))
        })
        print(label, result.returncode, result.stdout.decode("utf-8", "replace")[-2000:],
              result.stderr.decode("utf-8", "replace")[-2000:], flush=True)
        if result.returncode:
            raise SystemExit(result.returncode)
    print(json.dumps(info(CASE / "bridge-r1/RECOVERY-BRIDGE-READBACK.PRIVATE.json")), flush=True)

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["prepare", "run"])
    args = parser.parse_args()
    try:
        {"prepare": prepare, "run": run}[args.mode]()
    except Exception:
        import traceback
        traceback.print_exc()
        raise SystemExit(1)
