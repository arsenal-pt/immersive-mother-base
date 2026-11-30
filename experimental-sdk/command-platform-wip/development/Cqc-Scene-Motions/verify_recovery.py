"""Build and run the same independent stock decoder on the long receiver-only continuation."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import sys

pair,work=map(Path,sys.argv[1:3]);original=pair/"soldier2-binding/inverse-controls/forward-oracle"
target=work/"recover-oracle";target.mkdir()
def sha(b):return hashlib.sha256(b).hexdigest()
def git_oid(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\x00"+b).hexdigest()
baseline=json.loads((original/"UPSTREAM-SOURCES.json").read_bytes())
assert baseline["ref"]=="e889474b7aa80a2dacc08e2cca6a997baad2f013"
for row in baseline["files"]:
    src=original/row["name"];raw=src.read_bytes(); assert git_oid(raw)==row["sha"],row["name"]
    (target/src.name).write_bytes(raw)
for name in ("PairCheck.csproj","NuGet.Config"):shutil.copyfile(original/name,target/name)
old=(original/"PairCheck.cs").read_bytes()
assert sha(old)=="8ad716aaef69d7c1a0b73a8c83b89c5e7eb318f00ae2ace8cf32ba54594c5407"
s=old.decode("utf8")
def swap(a,b):
    global s
    assert s.count(a)==1,a
    s=s.replace(a,b)
swap("frames.Length==74","frames.Length==663")
swap("pair fixed source contract","recovery complete source contract")
swap("../GANI2-FULL-CONTROLS.PRIVATE.json","../RECOVERY-CONTROLS.PRIVATE.json")
swap("390441b7f814365a22d475fbe34fb7993e832bef116e9038161cc0920d2e89e0","1b218755be8235c371bb7d9bc2a402908a8b54d0e5c55d2e01c5959fa27cc6ff")
swap("../../../DDS3-RIG-JOIN.PRIVATE.json",(pair/"DDS3-RIG-JOIN.PRIVATE.json").as_posix())
swap("../../SOLDIER2-BINDING-COMPARISON.PRIVATE.json",(pair/"soldier2-binding/SOLDIER2-BINDING-COMPARISON.PRIVATE.json").as_posix())
swap("decoded.FrameCount==73","decoded.FrameCount==662")
swap("bool valid=true;",'''bool valid=true;
        var fall=GaniFile.DecodeV2Gani(VerifiedBytes(@"'''+(original/"010040-fall.gani.body").as_posix()+'''","7d78757e48f73a80d3e0db973e09e596574f5be1f489662ed6b72b336f5e1f90"),header!,layout,skel);
        Expect(fall.FrameCount==73 && fall.Tracks.Count==18,"verified fall terminal");
        double joinRotation=0,joinVector=0;''')
swap("double worstKeyAngle=0,worstKeyVector=0;",'''for(int i=0;i<56;i++)
            {
                var head=decoded.ChannelBySeg(i)!;
                var tail=fall.ChannelBySeg(i)!;
                Expect(head.IsRot==tail.IsRot,"join track type");
                if(head.IsRot) joinRotation=Math.Max(joinRotation,RotationError(head.SampleRot(0),tail.SampleRot(73)));
                else joinVector=Math.Max(joinVector,Vector3.Distance(head.SampleVec(0),tail.SampleVec(73)));
            }
            Expect(joinRotation<0.00001 && joinVector<1e-8,"packed fall-to-recovery alignment");
            double worstKeyAngle=0,worstKeyVector=0;''')
swap("offlinePairedBodyOnlyPassed=valid","offlineRecoveryBodyPassed=valid")
swap("emittedPair=valid","emittedRecovery=valid,fallTerminalToFirstRecovery=new {channels=56,joinRotation,joinVector}")
swap("GANI2-PAIR-FORWARD-COMPARISON.PRIVATE.json","GANI2-RECOVERY-FORWARD-COMPARISON.PRIVATE.json")
swap("No native sidecars, floor/world anchor, ready stance, receiver recovery, runtime dispatch or native verification.","Source-derived receiver recovery through an upright state. Loaded floor, paired dispatch and ordinary gameplay remain unverified.")
(target/"PairCheck.cs").write_text(s,encoding="utf8",newline="\n")
env=dict(os.environ,DOTNET_CLI_HOME=str(target/".dotnet-home"),DOTNET_NOLOGO="1",DOTNET_SKIP_FIRST_TIME_EXPERIENCE="1",DOTNET_CLI_TELEMETRY_OPTOUT="1",DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1",MSBUILDDISABLENODEREUSE="1")
def action(cmd,name):
    with (target/name).open("xb") as log:
        done=subprocess.run(cmd,cwd=target,stdout=log,stderr=subprocess.STDOUT,env=env,timeout=150)
    if done.returncode:
        print((target/name).read_text(encoding="utf-8-sig",errors="replace")[-1700:]);raise SystemExit(done.returncode)
action(["dotnet","build","PairCheck.csproj","-c","Release","--configfile","NuGet.Config","--disable-build-servers","--nologo","-v","quiet","-p:UseSharedCompilation=false","-m:1"],"build.log")
action(["dotnet",str(target/"bin/Release/net10.0/PairCheck.dll")],"comparison.log")
j=json.loads((target/"GANI2-RECOVERY-FORWARD-COMPARISON.PRIVATE.json").read_bytes())
q=j["roles"]["recovery"];print("RECOVERY",j["emittedRecovery"],q["frames"],q["bytes"],q["sha256"],j["fallTerminalToFirstRecovery"],"errors",q["primaryPose"]["maxPosition"],q["primaryPose"]["maxAngleDegrees"],flush=True)
