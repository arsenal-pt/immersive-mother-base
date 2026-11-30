"""Decode both previously packed clips per actor and compare their shared pose on the stock rig."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

pair,old_oracle,reply_oracle=map(Path,sys.argv[1:])
probe=reply_oracle.parent/"seam-oracle"
source=reply_oracle/"PairCheck.cs"
assert hashlib.sha256(source.read_bytes()).hexdigest()=="e52d462e635828cd36b8dc03b5157223ee23d08e4bc7bd816aa82f27b4dc5229"
previous=pair/"soldier2-binding/inverse-controls/forward-oracle"
upstream=json.loads((previous/"UPSTREAM-SOURCES.json").read_bytes())
assert upstream["ref"]=="e889474b7aa80a2dacc08e2cca6a997baad2f013"
probe.mkdir()
for row in upstream["files"]:
    data=(reply_oracle/row["name"]).read_bytes()
    assert hashlib.sha1(b"blob "+str(len(data)).encode()+b"\x00"+data).hexdigest()==row["sha"]
    (probe/row["name"]).write_bytes(data)
for name in ("PairCheck.csproj","NuGet.Config"):
    assert (reply_oracle/name).read_bytes()==(previous/name).read_bytes()
    shutil.copyfile(previous/name,probe/name)
text=source.read_text(encoding="utf8")
split="        var passByRole=new Dictionary<string,object>();"
assert text.count(split)==1 and text.count("static int Main()")==1
setup=text.partition(split)[0].replace("static int Main()","static int Main(string[] args)")
comparison="""
        // Quaternion signs are equivalent. Chord distance stays accurate for very small angles.
        static double Angle(Quaternion a, Quaternion b)
        {
            a=Quaternion.Normalize(a); b=Quaternion.Normalize(b);
            if(Quaternion.Dot(a,b)<0) b=Quaternion.Negate(b);
            double diff=Quaternion.Subtract(a,b).Length(),sum=Quaternion.Add(a,b).Length();
            return 4*Math.Atan2(diff,sum)*180/Math.PI;
        }
        var roles=new Dictionary<string,object>();
        foreach(var (first,second,firstSHA,secondSHA) in new[] {
            ("punch","stagger","97160e8106e2fbc9a71e35111f9d38d2111a003552685c1a2ffdf1fb958340cd","1995dee0a25451d27d3e82e1a23a36e2883ae521ea1bcdc80e78caf404f67e76"),
            ("recoil","counter","f54c1f100dd99cab802e5f9fef5682c26fd9c76680ff20ad27091a5ce4abe701","aa76c1db5e591f0e402f5b5c0a37ee4429088915cb415689b4011cb0f710b836")})
        {
            var a=GaniFile.DecodeV2Gani(VerifiedBytes(Path.Combine(args[0],$"010040-{first}.gani.body"),firstSHA),header!,layout,skel);
            var b=GaniFile.DecodeV2Gani(VerifiedBytes(Path.Combine(args[1],$"010040-{second}.gani.body"),secondSHA),header!,layout,skel);
            Expect(a.FrameCount==61 && b.FrameCount==147,"independently identified body lengths");
            int end=a.FrameCount;
            double vector=0,rotation=0;
            for(int i=0;i<56;i++)
            {
                var x=a.ChannelBySeg(i)!;var y=b.ChannelBySeg(i)!;
                Expect(x.IsRot==y.IsRot,"same channel type");
                if(x.IsRot)rotation=Math.Max(rotation,Angle(x.SampleRot(end),y.SampleRot(0)));
                else vector=Math.Max(vector,Vector3.Distance(x.SampleVec(end),y.SampleVec(0)));
            }
            AnimSkinner.BuildPalette(model,a,end,drives,ikJobs:joints,frig:frig);
            Matrix4x4[] m1=AnimSkinner.LastAnimWorld!.ToArray();
            AnimSkinner.BuildPalette(model,b,0,drives,ikJobs:joints,frig:frig);
            Matrix4x4[] m2=AnimSkinner.LastAnimWorld!.ToArray();
            var q1=Quaternion.Normalize(a.ChannelBySeg(0)!.SampleRot(end));
            var q2=Quaternion.Normalize(b.ChannelBySeg(0)!.SampleRot(0));
            var p1=a.ChannelBySeg(1)!.SampleVec(end);var p2=b.ChannelBySeg(1)!.SampleVec(0);
            double maxPosition=0,maxRotation=0;
            foreach(int i in checkedBones)
            {
                var v1=Vector3.Transform(m1[i].Translation,q1)+p1;
                var v2=Vector3.Transform(m2[i].Translation,q2)+p2;
                var r1=q1*Quaternion.CreateFromRotationMatrix(m1[i]);var r2=q2*Quaternion.CreateFromRotationMatrix(m2[i]);
                maxPosition=Math.Max(maxPosition,Vector3.Distance(v1,v2));
                maxRotation=Math.Max(maxRotation,Angle(r1,r2));
            }
            Expect(vector<.000002 && rotation<.35 && maxPosition<.002 && maxRotation<.35,"decoded seam continuity");
            roles[first+"-"+second]=new {previousTerminal=end,nextFirst=0,sourceSample=2157,channels=56,
                principalBones=checkedBones.Length,maximumControlVectorDifference=vector,
                maximumControlRotationDegrees=rotation,maximumBonePositionDifference=maxPosition,
                maximumBoneRotationDegrees=maxRotation,rootPositionDifference=Vector3.Distance(p1,p2),rootRotationDegrees=Angle(q1,q2)};
        }
        var result=new {status="INDEPENDENT_DECODED_SOURCE_SEAM",sourceSample=2157,roles,ordinaryGameRun=false};
        using(var f=File.Open("REPLY-SEAM-READBACK.PRIVATE.json",FileMode.CreateNew,FileAccess.Write))
            JsonSerializer.Serialize(f,result,Pretty);
        Console.WriteLine(JsonSerializer.Serialize(result)); return 0;
    }
}
"""
(probe/"PairCheck.cs").write_text(setup+comparison,encoding="utf8",newline="\n")
env=dict(os.environ,DOTNET_CLI_HOME=str(probe/".dotnet-home"),DOTNET_NOLOGO="1",
         DOTNET_CLI_TELEMETRY_OPTOUT="1",DOTNET_SKIP_FIRST_TIME_EXPERIENCE="1",
         DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1",MSBUILDDISABLENODEREUSE="1",DOTNET_PROCESSOR_COUNT="2")
for operation,command in [
        ("build",["dotnet","build","PairCheck.csproj","-c","Release","--configfile","NuGet.Config","--disable-build-servers",
                  "--nologo","-v","quiet","-p:UseSharedCompilation=false","-m:1"]),
        ("seam",["dotnet",str(probe/"bin/Release/net10.0/PairCheck.dll"),str(old_oracle),str(reply_oracle)])]:
    log=probe/(operation+".log")
    with log.open("xb") as stream:
        child=subprocess.run(command,cwd=probe,env=env,stdout=stream,stderr=subprocess.STDOUT,timeout=150)
    if child.returncode:
        print(log.read_text(errors="replace")[-1500:])
        raise SystemExit(child.returncode)
print((probe/"REPLY-SEAM-READBACK.PRIVATE.json").read_text(encoding="utf8"))
