"""Verify reopened participant-local actions against the original DD body and shoe vertices."""
from pathlib import Path
import argparse
import json
import os
import runpy
import shutil


def verify(packed, pair, rig, weights):
    common = runpy.run_path(str(Path(__file__).with_name("Build-Station-Relative-Phases.py")))
    sha, run, expect = common["sha"], common["run"], common["expect"]
    expect(sha(weights) == "741e81b8147fe32a474cc9125984c7dfb90bf0fb392ac955d9fdbd01dfa0d6d6",
           "Complete original weighted sole data")
    report = json.loads((packed / "PACKED-LOCAL-COORDINATES.PRIVATE.json").read_bytes())
    expect(report["frameKind"]=="section" and len(report["results"])==10, "Ten section-local bodies")
    check = packed / "fk"
    build = check / "solver"
    build.mkdir(parents=True)
    previous = packed / "solver"
    for f in previous.glob("*.cs"):
        shutil.copyfile(f, build / f.name)
    verifier = Path(__file__).with_suffix(".cs")
    shutil.copyfile(verifier, build / verifier.name)
    project=(previous/"ParticipantLocal.csproj").read_text(encoding="utf-8-sig")
    expect(project.count("ParticipantLocalCli")==1, "Known solver entry point")
    (build / "Check.csproj").write_text(project.replace("ParticipantLocalCli","VerifyLocalPhasesCli"),encoding="utf8")
    shutil.copyfile(previous/"NuGet.Config",build/"NuGet.Config")
    temp=check/"tmp"
    temp.mkdir()
    env=dict(os.environ, TEMP=str(temp), TMP=str(temp), DOTNET_CLI_HOME=str(check/"dotnet-home"),
             DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1", DOTNET_SKIP_FIRST_TIME_EXPERIENCE="1",
             DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1", MSBUILDDISABLENODEREUSE="1", DOTNET_PROCESSOR_COUNT="1", OMP_NUM_THREADS="1")
    run(["dotnet","build","Check.csproj","-c","Release","--configfile","NuGet.Config","--disable-build-servers",
         "--nologo","-v","quiet","-p:UseSharedCompilation=false","-m:1"],build,env,check/"build.log")
    binding=json.loads((pair/"soldier2-binding/SOLDIER2-BINDING-COMPARISON.PRIVATE.json").read_bytes())
    run(["dotnet",build/"bin/Release/net10.0/Check.dll",packed,pair,rig,Path(binding["mount"]["copy"]),weights],
        check,env,check/"proof.log")
    result=json.loads((check/"REOPENED-PHASE-SKELETONS.PRIVATE.json").read_bytes())
    expect(result["worstHorizontalEntryMm"]<0.001 and
           all(abs(row["entryYawDegrees"])<0.01 for row in result["results"]), "Every action starts over its physical anchor")
    expect(result["worstRestoredBoneMm"]<1 and result["worstWeightedSoleMm"]<1 and
           result["worstRestoredOrientationDegrees"]<0.15, "Source pose and sole trajectory within measurement tolerance")
    expect(result["roleSwapMaxBoneMm"]<0.1 and result["largestActionJoinMm"]<2,
           "Forward score and same-side role-exchange joins")
    print((check/"proof.log").read_text(encoding="utf-8").strip())


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("packed","pair","rig","weights"):
        parser.add_argument(name,type=Path)
    verify(**vars(parser.parse_args()))
