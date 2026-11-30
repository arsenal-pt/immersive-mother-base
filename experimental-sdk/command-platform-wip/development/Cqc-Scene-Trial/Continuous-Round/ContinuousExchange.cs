using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;

static partial class PairCheck
{
    static int CheckContinuous(string[] args, JsonElement ctl, GaniSegmentType[] types,
        Func<byte[],GaniAnimation> decode, Func<GaniAnimation,int,Matrix4x4[]> solve)
    {
        var list=JsonDocument.Parse(File.ReadAllBytes(args[1])).RootElement.EnumerateArray();
        var previous=new Dictionary<string,GaniAnimation>();
        foreach(var row in list) {
            string name=row.GetProperty("name").GetString()!;
            previous.Add(name,decode(VerifiedBytes(row.GetProperty("path").GetString()!,row.GetProperty("sha256").GetString()!)));
        }
        var roles=new Dictionary<string,object>();
        var tests=new Dictionary<string,object>();
        var bodies=new Dictionary<string,byte[]>();
        foreach (var (name,punch,answer,back) in new[]{
            ("drill_lead","punch","stagger","return_stagger"),("drill_partner","recoil","counter","return_counter")})
        {
            var keys=ctl.GetProperty("actors").GetProperty(name).GetProperty("frames").EnumerateArray().ToArray();
            var bytes=WriteBody(keys,types);
            var motion=decode(bytes);
            Expect(motion.FrameCount==304 && motion.Tracks.Count==18 && keys.Length==305,"one complete round");
            double maxGap=0,maxDegrees=0,maxVec=0,maxChannelDegrees=0;
            var world=new List<float[][]>();
            var roots=new List<float[]>();
            for(int f=0; f<=304; f++)
            {
                var pose=InWorld(motion,f,solve);
                Expect(pose.Length==96,"actual solver geometry");
                for(int slot=0;slot<56;slot++) {
                    var c=motion.ChannelBySeg(slot)!;
                    var original=keys[f].GetProperty("controls")[slot];
                    if (c.IsRot) maxChannelDegrees=Math.Max(maxChannelDegrees,RotationError(c.SampleRot(f),Q(original)));
                    else maxVec=Math.Max(maxVec,Vector3.Distance(c.SampleVec(f),V(original)));
                }
                if(f==0 || (f>=10 && f<=198) || f>=208) {
                    var original=f<=61?previous[punch]:f<=208?previous[answer]:previous[back];
                    int i=f<=61?f:f<=208?f-61:f-208;
                    var expected=InWorld(original,i,solve);
                    for(int b=0;b<pose.Length;b++){
                        maxGap=Math.Max(maxGap,Vector3.Distance(pose[b].Position,expected[b].Position));
                        maxDegrees=Math.Max(maxDegrees,RotationError(pose[b].Rotation,expected[b].Rotation));
                    }
                }
                world.Add(pose.Select(Raw).ToArray());
                roots.Add(Raw(new Joint(motion.ChannelBySeg(1)!.SampleVec(f),Quaternion.Normalize(motion.ChannelBySeg(0)!.SampleRot(f)))));
            }
            Expect(maxGap<.00001 && maxDegrees<.001 && maxVec<.000002 && maxChannelDegrees<.35,"decoded interior, joins and controls");
            string hash=Sha(bytes);
            tests[name]=new{frames=304,samples=305,bones=96,maxUnretimedPoseMm=1000*maxGap,maxUnretimedDegrees=maxDegrees,
                maxChannelDegrees,maxVectorError=maxVec,sha256=hash,bytes=bytes.Length};
            roles[name]=new{frames=304,sha256=hash,roots,world};
            bodies.Add(name,bytes);
        }
        foreach(var item in bodies) {
            using var file=File.Open("010040-"+item.Key+".gani.body",FileMode.CreateNew);file.Write(item.Value);
        }
        using(var file=File.Open("CONTINUOUS-BODIES.PRIVATE.json",FileMode.CreateNew))
            JsonSerializer.Serialize(file,new{roles=tests,nativeGameplay=false},Pretty);
        using(var file=File.Open("CONTINUOUS-POSES.PRIVATE.json",FileMode.CreateNew))JsonSerializer.Serialize(file,roles);
        Console.WriteLine(JsonSerializer.Serialize(tests));return 0;
    }
}
