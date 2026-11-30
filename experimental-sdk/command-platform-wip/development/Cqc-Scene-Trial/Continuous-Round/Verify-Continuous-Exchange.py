"""Encode the full rehearsal once per soldier, then independently reopen it on the stock human rig."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import sys

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main(oracle,controls,roles,out):
    out.mkdir()
    upstream=json.loads((oracle/"UPSTREAM-SOURCES.json").read_bytes())
    assert upstream["ref"]=="e889474b7aa80a2dacc08e2cca6a997baad2f013" and len(upstream["files"])==12
    for row in upstream["files"]:
        raw=(oracle/row["name"]).read_bytes()
        assert hashlib.sha1(b"blob "+str(len(raw)).encode()+bytes(1)+raw).hexdigest()==row["sha"]
        (out/row["name"]).write_bytes(raw)
    for n in ["PairCheck.csproj","NuGet.Config","UPSTREAM-SOURCES.json","StationReturnChecks.cs"]:
        shutil.copyfile(oracle/n,out/n)
    assert sha(oracle/"StationReturnChecks.cs")=="3157b9bd87c09045a34ba0bc326de17c00ddc3f8024e0be4caa8172bf073e1f1"
    p=oracle/"PairCheck.cs"
    assert sha(p)=="01c0b9a18fb2a2e724f4c239ff2ad7aba059f0a21405bac8a0602e34b119bd3f"
    s=p.read_text(encoding="utf8")
    for a,b in (("frames.Length==97","frames.Length==305"),("c1ba52d6561d690c9e7b84fa4ce2c00c716614ec2937881206b1bb210d117c14",sha(controls)),
                ("CheckReturn(args,ctl,segTypes,checkedBones,","CheckContinuous(args,ctl,segTypes,")):
        assert s.count(a)==1,a
        s=s.replace(a,b)
    (out/"PairCheck.cs").write_text(s,encoding="utf8")
    shutil.copyfile(Path(__file__).with_name("ContinuousExchange.cs"),out/"ContinuousExchange.cs")
    temp=out/"temp";temp.mkdir()
    env=dict(os.environ,TEMP=str(temp),TMP=str(temp),DOTNET_CLI_HOME=str(out/"dotnet-home"),DOTNET_NOLOGO="1",
        DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1",DOTNET_CLI_TELEMETRY_OPTOUT="1",DOTNET_SKIP_FIRST_TIME_EXPERIENCE="1",
        MSBUILDDISABLENODEREUSE="1",DOTNET_PROCESSOR_COUNT="2")
    for stage,cmd in (("build",["dotnet","build","PairCheck.csproj","-c","Release","--configfile","NuGet.Config",
                       "--disable-build-servers","--nologo","-v","quiet","-p:UseSharedCompilation=false","-m:1"]),
                      ("decode",["dotnet","bin/Release/net10.0/PairCheck.dll",str(controls),str(roles)])):
        r=subprocess.run(cmd,cwd=out,env=env,capture_output=True,timeout=150)
        (out/(stage+".log")).write_bytes(r.stdout+r.stderr)
        if r.returncode:raise RuntimeError((r.stdout+r.stderr).decode(errors="replace")[-3500:])
    print((out/"CONTINUOUS-BODIES.PRIVATE.json").read_text(encoding="utf8"))
if __name__=="__main__":
    main(*(Path(x).resolve() for x in sys.argv[1:]))
