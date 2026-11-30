"""Reopen the private scene.9 motions and check their two footwear trajectories against the deck."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def checked(path, expected):
    if sha(path) != expected:
        raise ValueError(f"Input changed: {path}")


def run(argv, cwd, env, log):
    with log.open("xb") as stream:
        proc = subprocess.run([str(item) for item in argv], cwd=cwd, env=env, stdout=stream,
                              stderr=subprocess.STDOUT, timeout=360)
    if proc.returncode:
        raise RuntimeError(log.read_text(encoding="utf-8-sig",errors="replace")[-2400:])


def main(packed, pair, rig, weights, recipe, out, footwork=None):
    checked(weights, "741e81b8147fe32a474cc9125984c7dfb90bf0fb392ac955d9fdbd01dfa0d6d6")
    checked(recipe, "d5ebf1701e9a2b191a2f832d4f7f5dadafa2c1363fa96df21e7ec91a27b86e7b")
    checked(packed / "fk/REOPENED-PHASE-SKELETONS.PRIVATE.json", "b3f19a3b3ae5c22afd62a59f65748663ed6b8db375830354faa1e5816df1893e")
    checked(packed / "PACKED-LOCAL-COORDINATES.PRIVATE.json", "71b5d1146fba5d4d82c542b94a470b520b0e3d8f6a686ff174eb1397a937f52f")
    source = packed / "fk/solver"
    checked(source / "Check.csproj", "503d43b23bfddd86c5f91ae28e7a6d6b89087f6710daba8ba5b6956c3d1dc758")
    out.mkdir()
    build, sample_dir, temp = out / "solver", out / "positions", out / "tmp"
    for d in (build, sample_dir, temp):
        d.mkdir()
    env = dict(os.environ, TEMP=str(temp), TMP=str(temp), DOTNET_CLI_HOME=str(out/"dotnet-home"),
               DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1", DOTNET_SKIP_FIRST_TIME_EXPERIENCE="1",
               DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1", MSBUILDDISABLENODEREUSE="1",
               DOTNET_PROCESSOR_COUNT="1", OMP_NUM_THREADS="1")
    for path in source.glob("*.cs"):
        shutil.copyfile(path, build / path.name)
    here = Path(__file__).resolve().parent
    for filename in ("Export-Packed-Soles.cs", "Fit-Standing-Footwork.cs"):
        shutil.copyfile(here/filename, build/filename)
    shutil.copyfile(source/"NuGet.Config", build/"NuGet.Config")
    project = (source/"Check.csproj").read_text(encoding="utf-8-sig")
    if project.count("VerifyLocalPhasesCli") != 1:
        raise ValueError("Unexpected private solver project")
    (build/"Shoes.csproj").write_text(project.replace("VerifyLocalPhasesCli","PhaseSoleCli"),encoding="utf8")
    run(["dotnet","build","Shoes.csproj","-c","Release","--configfile","NuGet.Config","--disable-build-servers",
         "--nologo","-v","quiet","-p:UseSharedCompilation=false","-m:1"],build,env,out/"build.log")
    binding = json.loads((pair/"soldier2-binding/SOLDIER2-BINDING-COMPARISON.PRIVATE.json").read_bytes())
    bank = Path(binding["mount"]["copy"])
    run(["dotnet",build/"bin/Release/net10.0/Shoes.dll",packed,pair,rig,bank,weights,sample_dir] + ([footwork] if footwork else []),out,env,out/"sample.log")
    review = runpy.run_path(str(here/"Review-Packed-Sole-Contacts.py"))
    review["main"](sample_dir,recipe,out/"GROUND-CONTACT-REVIEW.PRIVATE.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for item in ("packed","pair","rig","weights","recipe","out"):
        parser.add_argument(item,type=Path)
    parser.add_argument("--footwork",type=Path)
    main(**{key:(value.resolve() if value else None) for key,value in vars(parser.parse_args()).items()})
