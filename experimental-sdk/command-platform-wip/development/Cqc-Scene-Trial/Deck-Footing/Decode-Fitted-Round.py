"""Use the retained pinned Fox_Parser sources to encode and independently read both fitted bodies."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(prior, controls, out):
    out.mkdir()
    manifest = json.loads((prior/"UPSTREAM-SOURCES.json").read_bytes())
    assert manifest["ref"] == "e889474b7aa80a2dacc08e2cca6a997baad2f013" and len(manifest["files"]) == 12
    for row in manifest["files"]:
        raw = (prior/row["name"]).read_bytes()
        assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest() == row["sha"]
        (out/row["name"]).write_bytes(raw)
    for name,pin in {
        "PairCheck.csproj":"528e87f625cc08517610be573f5857f4724635cb8d8e2d18476c1823e0d645e0",
        "NuGet.Config":"ef6aa6135b94418dfc22751c24338ba6784e4e1db2b07446296b8bef79bf485a",
        "StationReturnChecks.cs":"3157b9bd87c09045a34ba0bc326de17c00ddc3f8024e0be4caa8172bf073e1f1"}.items():
        assert sha(prior/name) == pin
        shutil.copyfile(prior/name,out/name)
    assert sha(prior/"PairCheck.cs") == "da3bab45963b5033ac01869a9bd7c31fb17896edae3e9614e139dc43c7720f2a"
    text = (prior/"PairCheck.cs").read_text(encoding="utf8")
    for before,after in [("7b65ac6708890ccb14188de94f895d0ccd89847bce824943c534df5157101e1d",sha(controls)),
                         ("return CheckContinuous(","return CheckDeckFit(")]:
        assert text.count(before) == 1
        text = text.replace(before, after)
    (out/"PairCheck.cs").write_text(text, encoding="utf8")
    shutil.copyfile(Path(__file__).with_name("DeckExchange.cs"),out/"DeckExchange.cs")
    temp=out/"temp"
    temp.mkdir()
    env=dict(os.environ,TEMP=str(temp),TMP=str(temp),DOTNET_CLI_HOME=str(out/"dotnet-home"),DOTNET_NOLOGO="1",
             DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1",DOTNET_CLI_TELEMETRY_OPTOUT="1",DOTNET_SKIP_FIRST_TIME_EXPERIENCE="1",
             MSBUILDDISABLENODEREUSE="1",DOTNET_PROCESSOR_COUNT="2")
    for stage,cmd in (("build",["dotnet","build","PairCheck.csproj","-c","Release","--configfile","NuGet.Config",
                              "--disable-build-servers","--nologo","-v","quiet","-p:UseSharedCompilation=false","-m:1"]),
                      ("decode",["dotnet","bin/Release/net10.0/PairCheck.dll",str(controls),str(prior)])):
        run=subprocess.run(cmd,cwd=out,env=env,capture_output=True,timeout=130)
        (out/(stage+".log")).write_bytes(run.stdout+run.stderr)
        if run.returncode:
            raise RuntimeError((run.stdout+run.stderr).decode(errors="replace")[-2800:])
    print((out/"FITTED-BODIES.PRIVATE.json").read_text(encoding="utf8"))


if __name__=="__main__":
    main(*(Path(a).resolve() for a in sys.argv[1:]))
