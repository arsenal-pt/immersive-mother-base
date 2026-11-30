"""Independently pack and solve a pair of return motions in the stock Soldier2 layout."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

PIN = "e889474b7aa80a2dacc08e2cca6a997baad2f013"
HARNESS = "8ad716aaef69d7c1a0b73a8c83b89c5e7eb318f00ae2ace8cf32ba54594c5407"
BASE_CONTROL = "390441b7f814365a22d475fbe34fb7993e832bef116e9038161cc0920d2e89e0"

def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Unexpected harness text at {old}")
    return text.replace(old, new)

def verify(pair, controls, opening, reply, output):
    output.mkdir()
    oracle = pair / "soldier2-binding/inverse-controls/forward-oracle"
    upstream = json.loads((oracle / "UPSTREAM-SOURCES.json").read_bytes())
    assert upstream["ref"] == PIN and len(upstream["files"]) == 12
    for row in upstream["files"]:
        data = (oracle / row["name"]).read_bytes()
        git_hash = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        assert git_hash == row["sha"], row["name"]
        (output / row["name"]).write_bytes(data)
    for name in ("PairCheck.csproj", "NuGet.Config", "UPSTREAM-SOURCES.json"):
        shutil.copyfile(oracle / name, output / name)
    raw = (oracle / "PairCheck.cs").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == HARNESS
    head, separator, _ = raw.decode().partition("        var passByRole=new Dictionary<string,object>();")
    assert separator
    for old, new in (
        ("static class PairCheck", "static partial class PairCheck"),
        ("static int Main()", "static int Main(string[] args)"),
        ("frames.Length==74", "frames.Length==97"),
        ('"../GANI2-FULL-CONTROLS.PRIVATE.json"', "args[0]"),
        (BASE_CONTROL, hashlib.sha256(controls.read_bytes()).hexdigest()),
        ("../../../DDS3-RIG-JOIN.PRIVATE.json", (pair/"DDS3-RIG-JOIN.PRIVATE.json").as_posix()),
        ("../../SOLDIER2-BINDING-COMPARISON.PRIVATE.json", (pair/"soldier2-binding/SOLDIER2-BINDING-COMPARISON.PRIVATE.json").as_posix())):
        head = replace_once(head, old, new)
    tail = """        return CheckReturn(args,ctl,segTypes,checkedBones,
            body => GaniFile.DecodeV2Gani(body,header!,layout,skel),
            (ani,frame) => {
                AnimSkinner.BuildPalette(model,ani,frame,drives,ikJobs:joints,frig:frig);
                return AnimSkinner.LastAnimWorld!.ToArray();
            });
    }
}
"""
    (output/"PairCheck.cs").write_text(head+tail, encoding="utf8")
    shutil.copyfile(Path(__file__).with_name("StationReturnChecks.cs"), output/"StationReturnChecks.cs")
    temp = output/"temp"
    temp.mkdir()
    env = dict(os.environ, TEMP=str(temp), TMP=str(temp), DOTNET_CLI_HOME=str(output/"dotnet-home"),
               DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1", DOTNET_CLI_TELEMETRY_OPTOUT="1",
               DOTNET_NOLOGO="1", DOTNET_SKIP_FIRST_TIME_EXPERIENCE="1", MSBUILDDISABLENODEREUSE="1",
               DOTNET_PROCESSOR_COUNT="2")
    for stage, args in (("compile",["dotnet","build","PairCheck.csproj","-c","Release","--configfile","NuGet.Config",
                          "--disable-build-servers","--nologo","-v","quiet","-p:UseSharedCompilation=false","-m:1"]),
                        ("solve",["dotnet","bin/Release/net10.0/PairCheck.dll",str(controls),str(opening),str(reply)])):
        result = subprocess.run(args,cwd=output,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=150)
        (output/(stage+".log")).write_bytes(result.stdout)
        print(stage,result.returncode,result.stdout.decode(errors="replace")[-3200:])
        if result.returncode:
            raise SystemExit(result.returncode)
if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("pair","controls","opening","reply","output"):
        parser.add_argument(name,type=lambda x:Path(x).resolve())
    verify(**vars(parser.parse_args()))
