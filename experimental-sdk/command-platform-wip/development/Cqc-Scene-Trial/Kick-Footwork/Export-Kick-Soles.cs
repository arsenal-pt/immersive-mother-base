using System.Numerics;
using System.Security.Cryptography;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;

internal static class KickSoleCli {
 public static int Main(string[] args) {
  try { CounterTransfer.ExportKickSoles(args);return 0; }
  catch(Exception error) { Console.Error.WriteLine(error);return 1; }
 }
}
internal static partial class CounterTransfer {
 public static void ExportKickSoles(string[] args) {
  Require(args.Length==6,"Selection, DD rig, FRIG, retained layout bank, sole weights, fresh output");
  var selection=JsonDocument.Parse(File.ReadAllBytes(args[0])).RootElement;
  var records=selection.GetProperty("records").EnumerateArray().ToArray();
  Require(records.Length==10,"Exactly eight current kick actions and two ready holds");
  var bank=ReadPinned(args[3],"aa2204f1e453fcde568460a676c8cb44129a66177393d2cc8ef9f81834ef77cf");
  var info=Record(Path.Combine(args[1],"soldier2-binding/SOLDIER2-BINDING-COMPARISON.PRIVATE.json"),"667c057c64f12633ab47ceeb9d2952ee626a77c05cff7530c5c3510232f46ffc");
  var layout=Layout.Read(bank,info.GetProperty("commonInfoNodes")[0].GetProperty("offset").GetInt32());
  var model=Skeleton(Record(Path.Combine(args[1],"DDS3-RIG-JOIN.PRIVATE.json"),"d4f92e666997e888fa4605fa786c456adc8c884e8b89d9189ec5048725b369b6"),96);
  var rig=FrigFile.Parse(ReadPinned(args[2],"634c585c6b04c8d3b6118e72c4f4112c3385e927132977c96295095c5ff9d183"));
  var ids=model.Bones.Select(b=>b.NameIndex).ToArray();
  var drives=rig.ResolveBoneDrives(model.Names,ids,18,out int mapped);
  var ik=rig.ResolveIkJobs(model.Names,ids,18);var helpers=SoldierHelpers(args[1]).Operators;
  Require(mapped==53&&ik.Count==4&&helpers.Count==27,"Same qualified96-bone DD forward solve");
  var weights=Record(args[4],"741e81b8147fe32a474cc9125984c7dfb90bf0fb392ac955d9fdbd01dfa0d6d6");
  Require(weights.GetProperty("bodySha").GetString()=="284f02d73a6f8ed4aa51ed28655edbe5e8b1c49f7992dd8bc8d17b3ba2bebcb0","Actual retained DDS3 shoe geometry");
  string[] sides={"left","right"};
  var shoes=sides.Select(side=>weights.GetProperty("feet").GetProperty(side).EnumerateArray().Select(vertex=>vertex.EnumerateArray().Select(x=>new SkinWeight(x.GetProperty("bone").GetInt32(),x.GetProperty("weight").GetSingle(),StepVec(x.GetProperty("local")))).ToArray()).ToArray()).ToArray();
  Require(shoes.All(s=>s.Length==142),"Exact142 material points per sole");
  var output=new List<object>();long total=0;
  foreach(var row in records) {
   string name=row.GetProperty("name").GetString()!,path=row.GetProperty("path").GetString()!,pin=row.GetProperty("sha256").GetString()!;
   var bytes=ReadPinned(path,pin);var clip=layout.Decode(bytes);int frames=clip.FrameCount,samples=4*frames+1;
   Require(frames==row.GetProperty("frames").GetInt32(),"Actual action interval count matches current stage");
   long needed=samples*(2L*142*3+96*7+7)*4;
   Require(total+needed<=64L*1024*1024,"Finite64MiB derived-output bound before writing");total+=needed;
   string sole=Path.Combine(args[5],name+".soles.f32"),worldPath=Path.Combine(args[5],name+".world.f32"),rootPath=Path.Combine(args[5],name+".roots.f32");
   using(var sw=new BinaryWriter(new FileStream(sole,FileMode.CreateNew)))
   using(var ww=new BinaryWriter(new FileStream(worldPath,FileMode.CreateNew)))
   using(var rw=new BinaryWriter(new FileStream(rootPath,FileMode.CreateNew)))
   for(int q=0;q<samples;q++) {
    float t=q*.25f;
    AnimSkinner.BuildPalette(model,clip,t,drives,ikJobs:ik,frig:rig,helpBones:helpers);
    var aim=Quaternion.Normalize(clip.ChannelBySeg(0)!.SampleRot(t));var location=clip.ChannelBySeg(1)!.SampleVec(t);
    var world=AnimSkinner.LastAnimWorld!.Select(m=>new RiseJoint(Vector3.Transform(m.Translation,aim)+location,Quaternion.Normalize(aim*Quaternion.CreateFromRotationMatrix(m)))).ToArray();
    Require(world.Length==96&&world.All(j=>float.IsFinite(j.P.X)&&float.IsFinite(j.P.Y)&&float.IsFinite(j.P.Z)&&float.IsFinite(j.Q.W)),"Finite complete skeletal readback");
    foreach(var foot in shoes)foreach(var p in SkinSole(foot,world)){sw.Write(p.X);sw.Write(p.Y);sw.Write(p.Z);}
    foreach(var j in world){ww.Write(j.P.X);ww.Write(j.P.Y);ww.Write(j.P.Z);ww.Write(j.Q.X);ww.Write(j.Q.Y);ww.Write(j.Q.Z);ww.Write(j.Q.W);}
    rw.Write(location.X);rw.Write(location.Y);rw.Write(location.Z);rw.Write(aim.X);rw.Write(aim.Y);rw.Write(aim.Z);rw.Write(aim.W);
   }
   string Digest(string p)=>Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(p))).ToLowerInvariant();
   Require(new FileInfo(sole).Length==samples*2L*142*3*4,"Complete material samples");
   Require(Digest(path)==pin,"Source motion unchanged");
   output.Add(new{name,frames,samples,sourceSha256=pin,sampleSha256=Digest(sole),worldSha256=Digest(worldPath),rootsSha256=Digest(rootPath)});
  }
  using var manifest=new FileStream(Path.Combine(args[5],"PACKED-KICK-SHOES.PRIVATE.json"),FileMode.CreateNew);
  JsonSerializer.Serialize(manifest,new{records=output,derivedBytes=total,samplesPerInterval=4,chosenIntervalsPerSecond=30,positionsPerSole=142,order=sides,drives=mapped,ikJobs=ik.Count,helperOperators=helpers.Count,coordinates="participant-local; one fixed role basis across all four phases",nativeGameplay=false},new JsonSerializerOptions{WriteIndented=true});
  Console.WriteLine($"Reopened10 current kick bodies; {total} derived bytes;53 drives/4IK/27helpers; no game/archive/source changes.");
 }
}
