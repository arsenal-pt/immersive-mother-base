using System.Numerics;
using System.Security.Cryptography;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;

internal static class PunchSoleCli
{
    public static int Main(string[] args)
    {
        try { CounterTransfer.ExportPunchSoles(args); return 0; }
        catch(Exception error) { Console.Error.WriteLine(error); return 1; }
    }
}
internal static partial class CounterTransfer
{
    public static void ExportPunchSoles(string[] args)
    {
        Require(args.Length==6,"Supply fitted body folder, DD pair, FRIG, reference bank, weights, fresh output");
        var bank=ReadPinned(args[3],"aa2204f1e453fcde568460a676c8cb44129a66177393d2cc8ef9f81834ef77cf");
        var info=Record(Path.Combine(args[1],"soldier2-binding/SOLDIER2-BINDING-COMPARISON.PRIVATE.json"),"667c057c64f12633ab47ceeb9d2952ee626a77c05cff7530c5c3510232f46ffc");
        var layout=Layout.Read(bank,info.GetProperty("commonInfoNodes")[0].GetProperty("offset").GetInt32());
        var model=Skeleton(Record(Path.Combine(args[1],"DDS3-RIG-JOIN.PRIVATE.json"),"d4f92e666997e888fa4605fa786c456adc8c884e8b89d9189ec5048725b369b6"),96);
        var rig=FrigFile.Parse(ReadPinned(args[2],"634c585c6b04c8d3b6118e72c4f4112c3385e927132977c96295095c5ff9d183"));
        var ids=model.Bones.Select(b=>b.NameIndex).ToArray();
        var drives=rig.ResolveBoneDrives(model.Names,ids,18,out int mapped);
        var ik=rig.ResolveIkJobs(model.Names,ids,18);var helpers=SoldierHelpers(args[1]).Operators;
        Require(mapped==53&&ik.Count==4&&helpers.Count==27,"Exact ordinary96-bone DD operators");
        var weights=Record(args[4],"741e81b8147fe32a474cc9125984c7dfb90bf0fb392ac955d9fdbd01dfa0d6d6");
        Require(weights.GetProperty("bodySha").GetString()=="284f02d73a6f8ed4aa51ed28655edbe5e8b1c49f7992dd8bc8d17b3ba2bebcb0","Actual DDS3 footwear");
        string[] sides={"left","right"};
        var shoes=sides.Select(side=>weights.GetProperty("feet").GetProperty(side).EnumerateArray()
          .Select(vertex=>vertex.EnumerateArray().Select(influence=>new SkinWeight(influence.GetProperty("bone").GetInt32(),influence.GetProperty("weight").GetSingle(),StepVec(influence.GetProperty("local")))).ToArray()).ToArray()).ToArray();
        Require(shoes.All(s=>s.Length==142),"Exact142 material points per sole");
        var records=new List<object>();
        foreach(var (name,pin)in new[]{("drill_lead","58fc1a158a721d59d8d5c21ebbcf1bcb5b9983c1369e2957242694c62fa0261e"),("drill_partner","ce4b793f794a4404e2f7393a6e0482433292c2947cfc7278686045f37c1ea654")})
        {
            string path=Path.Combine(args[0],"010040-"+name+".gani.body");var raw=ReadPinned(path,pin);var clip=layout.Decode(raw);
            Require(clip.FrameCount==304,"Actual continuous punch clock");
            string sole=Path.Combine(args[5],name+".soles.f32"),worldPath=Path.Combine(args[5],name+".world.f32"),rootPath=Path.Combine(args[5],name+".roots.f32");
            using(var sw=new BinaryWriter(new FileStream(sole,FileMode.CreateNew)))
            using(var ww=new BinaryWriter(new FileStream(worldPath,FileMode.CreateNew)))
            using(var rw=new BinaryWriter(new FileStream(rootPath,FileMode.CreateNew)))
            for(int i=0;i<=4*clip.FrameCount;i++)
            {
                float t=i*.25f;
                AnimSkinner.BuildPalette(model,clip,t,drives,ikJobs:ik,frig:rig,helpBones:helpers);
                var aim=Quaternion.Normalize(clip.ChannelBySeg(0)!.SampleRot(t));var location=clip.ChannelBySeg(1)!.SampleVec(t);
                var world=AnimSkinner.LastAnimWorld!.Select(m=>new RiseJoint(Vector3.Transform(m.Translation,aim)+location,Quaternion.Normalize(aim*Quaternion.CreateFromRotationMatrix(m)))).ToArray();
                Require(world.Length==96,"Complete solved skeleton");
                foreach(var foot in shoes)foreach(var p in SkinSole(foot,world)){sw.Write(p.X);sw.Write(p.Y);sw.Write(p.Z);}
                foreach(var joint in world){ww.Write(joint.P.X);ww.Write(joint.P.Y);ww.Write(joint.P.Z);ww.Write(joint.Q.X);ww.Write(joint.Q.Y);ww.Write(joint.Q.Z);ww.Write(joint.Q.W);}
                rw.Write(location.X);rw.Write(location.Y);rw.Write(location.Z);rw.Write(aim.X);rw.Write(aim.Y);rw.Write(aim.Z);rw.Write(aim.W);
            }
            string Digest(string p)=>Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(p))).ToLowerInvariant();
            Require(new FileInfo(sole).Length==1217L*2*142*3*4,"Complete quarter-interval shoe material");
            Require(Digest(path)==pin,"Immutable physical body");
            records.Add(new{name,frames=304,samples=1217,sourceSha256=pin,sampleSha256=Digest(sole),worldSha256=Digest(worldPath),rootsSha256=Digest(rootPath)});
        }
        using(var file=new FileStream(Path.Combine(args[5],"PACKED-PUNCH-SHOES.PRIVATE.json"),FileMode.CreateNew))
          JsonSerializer.Serialize(file,new{sampleRate=120,selectedIntervalsPerSecond=30,samplesPerInterval=4,positionsPerSole=142,order=sides,records,drives=mapped,ikJobs=ik.Count,helperOperators=helpers.Count,nativeGameplay=false},new JsonSerializerOptions{WriteIndented=true});
        Console.WriteLine("Reopened two actual304-interval bodies;1217 poses each;53 drives/4IK/27helpers;142 points per foot.");
    }
}
