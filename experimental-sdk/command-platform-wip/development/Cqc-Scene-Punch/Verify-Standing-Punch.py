"""Pack and independently decode both Soldier2 motion bodies on the original reviewed stock rig."""
from pathlib import Path
import hashlib,json,os,shutil,subprocess,sys
import argparse
cli=argparse.ArgumentParser(description=__doc__)
cli.add_argument("pair",type=Path);cli.add_argument("work",type=Path)
cli.add_argument("--followthrough-output",type=Path)
args=cli.parse_args()
pair,work=args.pair,args.work
out=args.followthrough_output or work
follow=args.followthrough_output is not None
stage_tag="REPLY" if follow else "PUNCH"
frames=147 if follow else 61
roles=("counter","stagger") if follow else ("punch","recoil")
original=pair/"soldier2-binding/inverse-controls/forward-oracle"
target=out/("reply-oracle-r2" if follow else "punch-oracle");target.mkdir()
def sha(b):return hashlib.sha256(b).hexdigest()
def git_oid(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\x00"+b).hexdigest()
sources=json.loads((original/"UPSTREAM-SOURCES.json").read_bytes())
assert sources["ref"]=="e889474b7aa80a2dacc08e2cca6a997baad2f013"
for row in sources["files"]:
    data=(original/row["name"]).read_bytes()
    assert git_oid(data)==row["sha"]
    (target/row["name"]).write_bytes(data)
for name in ("PairCheck.csproj","NuGet.Config"):
    shutil.copyfile(original/name,target/name)
code=(original/"PairCheck.cs").read_bytes()
assert sha(code)=="8ad716aaef69d7c1a0b73a8c83b89c5e7eb318f00ae2ace8cf32ba54594c5407"
source=code.decode("utf-8")
controls=out/f"{stage_tag}-PAIR-CONTROLS.PRIVATE.json"
j=json.loads(controls.read_bytes())
assert j["frameCount"]==frames and j["sourceSampleRangeInclusive"]==([2157,2304] if follow else [2096,2157])
assert set(j["actors"])==set(roles) and j["referenceFrame"]["sourceFrame"]==2096
if follow:
    previous=(work/"PUNCH-PAIR-CONTROLS.PRIVATE.json").read_bytes()
    assert sha(previous)=="2f08e4ec666522073013752c793446bc7d71055d8388261cb7ab6a7bf47a9cf5"
    prior=json.loads(previous)
    assert j["firstPoseEqualsPreviousTerminal"] and j["referenceFrame"]==prior["referenceFrame"]
    for role,source_role in (("counter","recoil"),("stagger","punch")):
        assert j["actors"][role]["frames"][0]==prior["actors"][source_role]["frames"][-1]
for old,new in [("frames.Length==74",f"frames.Length=={frames+1}"),("decoded.FrameCount==73",f"decoded.FrameCount=={frames}"),
    ("../GANI2-FULL-CONTROLS.PRIVATE.json",f"../{stage_tag}-PAIR-CONTROLS.PRIVATE.json"),
    ("390441b7f814365a22d475fbe34fb7993e832bef116e9038161cc0920d2e89e0",sha(controls.read_bytes())),
    ("../../../DDS3-RIG-JOIN.PRIVATE.json",(pair/"DDS3-RIG-JOIN.PRIVATE.json").as_posix()),
    ("../../SOLDIER2-BINDING-COMPARISON.PRIVATE.json",(pair/"soldier2-binding/SOLDIER2-BINDING-COMPARISON.PRIVATE.json").as_posix()),
    ("Shared neutral source frame 2386; role offsets retained","Shared punch source frame 2096; reaction offset retained"),
    ("GANI2-PAIR-FORWARD-COMPARISON.PRIVATE.json",f"{stage_tag}-PAIR-FORWARD-COMPARISON.PRIVATE.json")]:
    if source.count(old)!=1:raise ValueError(old)
    source=source.replace(old,new)
(target/"PairCheck.cs").write_text(source,encoding="utf-8",newline="\n")
env=dict(os.environ,DOTNET_CLI_HOME=str(target/".dotnet-home"),DOTNET_NOLOGO="1",DOTNET_SKIP_FIRST_TIME_EXPERIENCE="1",DOTNET_CLI_TELEMETRY_OPTOUT="1",DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1",MSBUILDDISABLENODEREUSE="1")
for cmd,name in [(["dotnet","build","PairCheck.csproj","-c","Release","--configfile","NuGet.Config","--disable-build-servers","--nologo","-v","quiet","-p:UseSharedCompilation=false","-m:1"],"build.log"),
                 (["dotnet",str(target/"bin/Release/net10.0/PairCheck.dll")],"comparison.log")]:
    with (target/name).open("xb") as output:
        p=subprocess.run(cmd,cwd=target,env=env,stdout=output,stderr=subprocess.STDOUT,timeout=150)
    if p.returncode:
        print((target/name).read_text(encoding="utf-8-sig",errors="replace")[-1800:])
        raise SystemExit(p.returncode)
report=json.loads((target/f"{stage_tag}-PAIR-FORWARD-COMPARISON.PRIVATE.json").read_bytes())
assert report["emittedPair"] and report["observedPrimaryBoneCount"]==53
for role in roles:
    row=report["roles"][role]; body=(target/f"010040-{role}.gani.body").read_bytes()
    assert row["check"] and row["frames"]==frames and sha(body)==row["sha256"] and len(body)==row["bytes"]
    print(role,row["frames"],row["bytes"],row["sha256"],row["primaryPose"]["maxPosition"],row["primaryPose"]["maxAngleDegrees"])
