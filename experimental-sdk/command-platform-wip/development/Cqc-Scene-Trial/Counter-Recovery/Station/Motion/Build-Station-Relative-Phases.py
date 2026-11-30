"""Build short private Soldier2 counter actions in the coordinate frame of each walked role."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def expect(condition, message):
    if not condition:
        raise ValueError(message)


def run(command, cwd, env, log):
    try:
        proc = subprocess.run([str(v) for v in command], cwd=cwd, env=env, capture_output=True, timeout=180)
    except subprocess.TimeoutExpired as exc:
        log.write_bytes((exc.stdout or b"") + (exc.stderr or b""))
        raise
    log.write_bytes(proc.stdout + proc.stderr)
    if proc.returncode:
        raise RuntimeError(log.read_text(encoding="utf-8", errors="replace")[-3600:])


def build(parent_receipt, aligned, pair, implementation, output, frame):
    expect(sha(parent_receipt) == "c399ecb2e1df1a61b852a72ea5699d6970c94c9db7d2d60a4cf6714f8b170eed", "Station bank receipt")
    receipt = json.loads(parent_receipt.read_bytes())
    expect(sha(Path(receipt["fpkPath"])) == receipt["fpkSha256"] == "bac03929ca81e992e4f1f0e3ec19476c65bebe3002351e15eeca24d7d905da4f", "Physical parent motion bank")
    sections = [
        ("lead", "counter", "ddstation_counter185", 185),
        ("lead", "watch_a", "ddstation_watch203", 203),
        ("lead", "watch_b", "ddstation_watch230", 230),
        ("lead", "step_lead", "ddground_step_counter", 96),
        ("lead", "ready_lead", "ddstation_ready_lead", 6),
        ("partner", "fall", "ddground_fall", 185),
        ("partner", "recover_a", "ddground_recover_a", 203),
        ("partner", "recover_b", "ddground_recover_b", 230),
        ("partner", "step_partner", "ddground_step_risen", 96),
        ("partner", "ready_partner", "ddstation_ready_partner", 6),
    ]
    rows = []
    for role, name, original, frames in sections:
        virtual = "/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_" + original + ".gani"
        path = parent_receipt.parent / "mv/m_mtar" / virtual[1:]
        digest = receipt["namedMotions"][virtual]
        expect(sha(path) == digest, "Reopened source body " + name)
        rows.append(dict(name="ddwalk_" + name, role=role, opening=name in {"counter","fall"},
                         source=virtual, path=path.as_posix(), sha256=digest, intervals=frames))
    aligned_receipt = aligned / "CLOSED-ALIGNED-HANDOFF.PRIVATE.json"
    expect(sha(aligned_receipt) == "d27408ea0e737eb0648b82e5f0f8ae78dad514c50774ea70cbc15d2099c920a0", "Qualified GANI codec and fixed clock")
    previous = aligned / "run/solver"
    inputs = json.loads((aligned / "run/INPUTS.PRIVATE.json").read_bytes())
    pins = {Path(v["path"]).name: v["sha256"] for v in inputs["inputs"]}
    output.mkdir()
    home = output / "solver"
    home.mkdir()
    for source in sorted(previous.glob("*.cs")):
        expect(sha(source) == pins[source.name], "Original solver source " + source.name)
        shutil.copyfile(source, home / source.name)
    shutil.copyfile(implementation, home / implementation.name)
    proj = (previous / "Aligned.csproj").read_text(encoding="utf-8-sig")
    expect(proj.count("AlignedChannelCli") == 1, "Original CLI startup")
    (home / "ParticipantLocal.csproj").write_text(proj.replace("AlignedChannelCli","ParticipantLocalCli"), encoding="utf8")
    shutil.copyfile(previous / "NuGet.Config", home / "NuGet.Config")
    manifest = output / "SOURCES.PRIVATE.json"
    manifest.write_text(json.dumps(rows,indent=2),encoding="utf8")
    tmp = output / "tmp"
    tmp.mkdir()
    env = dict(os.environ, TEMP=str(tmp), TMP=str(tmp), DOTNET_CLI_HOME=str(output/"dotnet-home"),
               DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1", DOTNET_SKIP_FIRST_TIME_EXPERIENCE="1",
               DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1", MSBUILDDISABLENODEREUSE="1", DOTNET_PROCESSOR_COUNT="1", OMP_NUM_THREADS="1")
    run(["dotnet","build","ParticipantLocal.csproj","-c","Release","--configfile","NuGet.Config",
         "--disable-build-servers","--nologo","-v","quiet","-p:UseSharedCompilation=false","-m:1"],home,env,output/"compile.log")
    binding = json.loads((pair / "soldier2-binding/SOLDIER2-BINDING-COMPARISON.PRIVATE.json").read_bytes())
    source_bank = Path(binding["mount"]["copy"])
    run(["dotnet",home/"bin/Release/net10.0/ParticipantLocal.dll",manifest,pair,source_bank,frame],output,env,output/"readback.log")
    report = json.loads((output / "PACKED-LOCAL-COORDINATES.PRIVATE.json").read_bytes())
    expect({b["name"] for b in report["results"]} == {b["name"] for b in rows}, "All ten independent assets")
    for b in report["results"]:
        expect(sha(output / b["file"]) == b["sha256"] and b["exactLocalCurves"], "Physical local readback "+b["name"])
    print(json.dumps(dict(actions=len(rows),worstTargetErrorMm=max(x["maxRestoredTargetErrorMm"] for x in report["results"]),
                          worstRootOrientationDegrees=max(x["maxRestoredRootDegrees"] for x in report["results"]))))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("parent_receipt","aligned","pair","implementation","output"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--frame", choices=("role","section"), default="section")
    build(**vars(parser.parse_args()))
