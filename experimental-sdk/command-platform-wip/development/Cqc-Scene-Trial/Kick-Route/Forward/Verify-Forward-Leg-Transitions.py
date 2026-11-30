"""Reuse the pinned independent Soldier2 decoder/solver for the three private leg candidates."""
from pathlib import Path
import hashlib,json,os,shutil,subprocess,sys
pair,controls,out=map(Path,sys.argv[1:])
original=pair/"soldier2-binding/inverse-controls/forward-oracle"
def sha(b):return hashlib.sha256(b).hexdigest()
up=json.loads((original/"UPSTREAM-SOURCES.json").read_bytes())
assert up["ref"]=="e889474b7aa80a2dacc08e2cca6a997baad2f013" and len(up["files"])==12
out.mkdir()
for row in up["files"]:
    data=(original/row["name"]).read_bytes()
    assert hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()==row["sha"]
    (out/row["name"]).write_bytes(data)
for name in ("PairCheck.csproj","NuGet.Config","UPSTREAM-SOURCES.json"):shutil.copyfile(original/name,out/name)
raw=(original/"PairCheck.cs").read_bytes()
assert sha(raw)=="8ad716aaef69d7c1a0b73a8c83b89c5e7eb318f00ae2ace8cf32ba54594c5407"
head,mark,_=raw.decode().partition("        var passByRole=new Dictionary<string,object>();")
assert mark
for old,new in (
    ("static class PairCheck","static partial class PairCheck"),("static int Main()","static int Main(string[] args)"),
    ("frames.Length==74","frames.Length==97"),('"../GANI2-FULL-CONTROLS.PRIVATE.json"',"args[0]"),
    ("390441b7f814365a22d475fbe34fb7993e832bef116e9038161cc0920d2e89e0",sha(controls.read_bytes())),
    ("../../../DDS3-RIG-JOIN.PRIVATE.json",(pair/"DDS3-RIG-JOIN.PRIVATE.json").as_posix()),
    ("../../SOLDIER2-BINDING-COMPARISON.PRIVATE.json",(pair/"soldier2-binding/SOLDIER2-BINDING-COMPARISON.PRIVATE.json").as_posix()),
):
    assert head.count(old)==1,old
    head=head.replace(old,new)
tail="""        return CheckRoute(ctl,segTypes,checkedBones,
            body => GaniFile.DecodeV2Gani(body,header!,layout,skel),
            (ani,frame) => {
                AnimSkinner.BuildPalette(model,ani,frame,drives,ikJobs:joints,frig:frig);
                return AnimSkinner.LastAnimWorld!.ToArray();
            });
    }
}
"""
(out/"PairCheck.cs").write_text(head+tail,encoding="utf8")
shutil.copyfile(Path(__file__).with_name("ForwardLegChecks.cs"),out/"ForwardLegChecks.cs")
(out/"temp").mkdir()
env=dict(os.environ,TEMP=str(out/"temp"),TMP=str(out/"temp"),DOTNET_CLI_HOME=str(out/"dotnet-home"),
         DOTNET_CLI_TELEMETRY_OPTOUT="1",DOTNET_SKIP_FIRST_TIME_EXPERIENCE="1",
         DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1",DOTNET_PROCESSOR_COUNT="2",MSBUILDDISABLENODEREUSE="1")
for label,cmd in (
    ("build",["dotnet","build","PairCheck.csproj","-c","Release","--configfile","NuGet.Config","--disable-build-servers",
              "--nologo","-v","quiet","-p:UseSharedCompilation=false","-m:1"]),
    ("check",["dotnet","bin/Release/net10.0/PairCheck.dll",str(controls)]),
):
    p=subprocess.run(cmd,cwd=out,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=150)
    (out/(label+".log")).write_bytes(p.stdout)
    print(label,p.returncode,p.stdout.decode(errors="replace")[-4000:],flush=True)
    if p.returncode:raise SystemExit(p.returncode)