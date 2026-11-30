using System.Numerics;
using System.Security.Cryptography;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;
internal static class GripPoseCli {
    static int Main(string[] args) {
        try { CounterTransfer.ExportCounterHands(args); return 0; }
        catch(Exception e) { Console.Error.WriteLine(e); return 1; }
    }
}
internal static partial class CounterTransfer {
    public static void ExportCounterHands(string[] args) {
        Require(args.Length==6,"packed phases, DD pair, FRIG, retained bank, current footwork QA, fresh output");
        var coordinates=Record(Path.Combine(args[0],"PACKED-LOCAL-COORDINATES.PRIVATE.json"),"71b5d1146fba5d4d82c542b94a470b520b0e3d8f6a686ff174eb1397a937f52f");
        Require(coordinates.GetProperty("frameKind").GetString()=="section","Section-local native bodies");
        var info=Record(Path.Combine(args[1],"soldier2-binding/SOLDIER2-BINDING-COMPARISON.PRIVATE.json"),"667c057c64f12633ab47ceeb9d2952ee626a77c05cff7530c5c3510232f46ffc");
        var bank=ReadPinned(args[3],"aa2204f1e453fcde568460a676c8cb44129a66177393d2cc8ef9f81834ef77cf");
        var layout=Layout.Read(bank,info.GetProperty("commonInfoNodes")[0].GetProperty("offset").GetInt32());
        var model=Skeleton(Record(Path.Combine(args[1],"DDS3-RIG-JOIN.PRIVATE.json"),"d4f92e666997e888fa4605fa786c456adc8c884e8b89d9189ec5048725b369b6"),96);
        var rig=FrigFile.Parse(ReadPinned(args[2],"634c585c6b04c8d3b6118e72c4f4112c3385e927132977c96295095c5ff9d183"));
        var ids=model.Bones.Select(b=>b.NameIndex).ToArray();
        var drives=rig.ResolveBoneDrives(model.Names,ids,18,out int mapped);
        var ik=rig.ResolveIkJobs(model.Names,ids,18);var helpers=SoldierHelpers(args[1]).Operators;
        Require(mapped==53&&ik.Count==4&&helpers.Count==27,"Retained ordinary DD solver");
        var qa=Record(args[4],"c13d6bf735e11dab898796f6796f82abe34b533d6552769298158387ea64f8b1");
        var results=new List<object>();
        foreach(string name in new[]{"ddwalk_counter","ddwalk_fall"}) {
            var row=coordinates.GetProperty("results").EnumerateArray().Single(x=>x.GetProperty("name").GetString()==name);
            var current=qa.GetProperty("changedActions").GetProperty(name);
            var path=current.GetProperty("bodyPath").GetString()!;
            var hash=current.GetProperty("newBodySha256").GetString()!;
            var clip=layout.Decode(ReadPinned(path,hash));Require(clip.FrameCount==185,"Current paired opening duration");
            var origin=StepVec(row.GetProperty("actor"));
            var yaw=Quaternion.CreateFromAxisAngle(Vector3.UnitY,row.GetProperty("actorYawRadians").GetSingle());
            string dest=Path.Combine(args[5],name+".hands.f32");
            using(var writer=new BinaryWriter(new FileStream(dest,FileMode.CreateNew,FileAccess.Write))) {
                for(int sample=0;sample<=4*clip.FrameCount;sample++) {
                    float t=sample*.25f;
                    AnimSkinner.BuildPalette(model,clip,t,drives,ikJobs:ik,frig:rig,helpBones:helpers);
                    var aim=Quaternion.Normalize(yaw*clip.ChannelBySeg(0)!.SampleRot(t));
                    var location=Vector3.Transform(clip.ChannelBySeg(1)!.SampleVec(t),yaw)+origin;
                    foreach(int index in new[]{8,12}) {
                        var m=AnimSkinner.LastAnimWorld![index];
                        var p=Vector3.Transform(m.Translation,aim)+location;
                        var q=Quaternion.Normalize(aim*Quaternion.CreateFromRotationMatrix(m));
                        writer.Write(p.X);writer.Write(p.Y);writer.Write(p.Z);
                        writer.Write(q.X);writer.Write(q.Y);writer.Write(q.Z);writer.Write(q.W);
                    }
                }
            }
            var bytes=File.ReadAllBytes(dest);Require(bytes.Length==741*2*7*4,"Complete quarter-frame hand output");
            results.Add(new{name,bodyPath=path,bodySha256=hash,intervals=185,samples=741,sampleStep=.25,output=dest,bytes=bytes.Length,sha256=Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant()});
        }
        var report=new{status="CURRENT_PACKED_DD_HAND_FK",frame="FOX Y up, metres, restored shared authored scene frame",fieldOrder="position XYZ, quaternion XYZW",handOrder=new[]{"SKL_013_LHAND","SKL_023_RHAND"},denseIndices=new[]{8,12},mapped,ikJobs=ik.Count,helperOperators=helpers.Count,results,nativeGame=false,interpolatedSavedPoses=false};
        using var output=new FileStream(Path.Combine(args[5],"QUARTER-FRAME-HANDS.PRIVATE.json"),FileMode.CreateNew,FileAccess.Write);
        JsonSerializer.Serialize(output,report,new JsonSerializerOptions{WriteIndented=true});
        Console.WriteLine("Two current packed clips: 1482 true FK poses; hand bones only; no mesh or archive output.");
    }
}
