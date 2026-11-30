"""Decode both stock counter bodies on their original rig and the command soldier's rig."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


def read_pinned(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"File identity changed: {path}")
    return data


def main(upstream, source, pair, bank, output, rise=False, inventory=None, action=None):
    read_pinned(source / "player2-rig-index-check/PLAYER2-COUNTER-READBACK.PRIVATE.json",
                "9347387f82e867d57a234e88a35c0d102707b7333d25dbc6142b6946a16509cf")
    read_pinned(source / "stock-counter-pose-check/COUNTER-READBACK.PRIVATE.json",
                "5a15c3135490b5c15522aaa98795f9c521b9495e54ab69bbc62cc50a26ad2a60")
    manifest = json.loads((upstream / "UPSTREAM-SOURCES.json").read_bytes())
    if manifest["ref"] != "e889474b7aa80a2dacc08e2cca6a997baad2f013" or len(manifest["files"]) != 12:
        raise ValueError("Unexpected animation reader revision")
    output.mkdir()
    build = output / "solver"
    build.mkdir()
    for row in manifest["files"]:
        name = row["name"]
        if Path(name).name != name or not name.endswith(".cs"):
            raise ValueError("Source path in manifest")
        raw = (upstream / name).read_bytes()
        header = b"blob " + str(len(raw)).encode("ascii") + bytes([0])
        if hashlib.sha1(header + raw).hexdigest() != row["sha"]:
            raise ValueError(f"Upstream blob mismatch: {name}")
        (build / name).write_bytes(raw)
    shutil.copyfile(Path(__file__).with_name("CounterTransfer.cs"), build / "CounterTransfer.cs")
    shutil.copyfile(Path(__file__).with_name("CounterRecovery.cs"), build / "CounterRecovery.cs")
    shutil.copyfile(Path(__file__).with_name("FindMountedRecovery.cs"), build / "FindMountedRecovery.cs")
    shutil.copyfile(Path(__file__).with_name("CounterRiseActions.cs"), build / "CounterRiseActions.cs")
    (build / "CounterTransfer.csproj").write_text(
        '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType>'
        '<TargetFramework>net10.0</TargetFramework><ImplicitUsings>enable</ImplicitUsings>'
        '<Nullable>enable</Nullable><AllowUnsafeBlocks>true</AllowUnsafeBlocks></PropertyGroup></Project>',
        encoding="utf-8")
    (build / "NuGet.Config").write_text('<configuration><packageSources><clear /></packageSources></configuration>',encoding="utf-8")
    temp = output / "tmp"
    temp.mkdir()
    env = dict(os.environ, TEMP=str(temp), TMP=str(temp), DOTNET_CLI_HOME=str(output/"dotnet-home"),
               DOTNET_NOLOGO="1", DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_SKIP_FIRST_TIME_EXPERIENCE="1",
               DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1", MSBUILDDISABLENODEREUSE="1", DOTNET_PROCESSOR_COUNT="2")
    mode = ["mounted", str(inventory)] if inventory else (["rise"] if rise else [])
    if action: mode = ["action", str(action)]
    steps = [
        ("build", build, ["dotnet","build","CounterTransfer.csproj","-c","Release","--configfile","NuGet.Config",
                         "--disable-build-servers","--nologo","-v","quiet","-p:UseSharedCompilation=false","-m:1"]),
        ("solve", output, ["dotnet",str(build/"bin/Release/net10.0/CounterTransfer.dll"),str(source),str(pair),str(bank)]+mode)]
    for label, cwd, args in steps:
        result = subprocess.run(args, cwd=cwd, env=env, capture_output=True, timeout=150)
        log = result.stdout + result.stderr
        (output/(label+".log")).write_bytes(log)
        if result.returncode:
            raise RuntimeError(log.decode(errors="replace")[-2800:])
    if action:
        result=json.loads((output/"COUNTER-RISE-ACTIONS.PRIVATE.json").read_bytes())
        print({key:result[key] for key in ["cut","fitAll","fitPrimary","floorJoin","floorCore","sectionJoin"]})
        return
    if inventory:
        result=json.loads((output/"MOUNTED-RECOVERY-SCREEN.PRIVATE.json").read_bytes())
        print("Candidates",len(result["hits"]),"unsupported",len(result["errors"]),"best",result["hits"][:2])
        return
    if rise:
        print((output/"STOCK-RECOVERY-INPUT.PRIVATE.json").read_text()[:500])
        return
    meta = json.loads((output/"BODY-TRANSFER.PRIVATE.json").read_bytes())
    for role in meta["clips"]:
        buf = output / role["file"]
        if buf.stat().st_size != role["frames"]*role["bones"]*7*4:
            raise ValueError("Incomplete pose buffer")
        print(role["label"],role["frames"],role["bones"],role["validated"])
    print(meta["formerPlayerChannels"], meta["partnerChannels"])


if __name__=="__main__":
    paths = sys.argv[1:]
    rise = paths[:1] == ["--rise"]
    main(*(Path(arg).resolve() for arg in (paths[1:] if rise else paths)), rise=rise)
