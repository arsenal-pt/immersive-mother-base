using System.Numerics;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;
internal static class RecoveryEdgeCli {
 public static int Main(string[] args) {try{CounterTransfer.CompareGunRecoveryEdges(args);return 0;}
 catch(Exception error){Console.Error.WriteLine(error);return 1;}}
}
internal static partial class CounterTransfer {
 static object RecoveryFeet(GunPose from,GunPose to,AnimSkeleton model,IReadOnlyList<FrigFile.IkJob> ik) {
  Vector3 Point(GunPose pose,int bone) {
   Require(Matrix4x4.Invert(pose.Model[0],out var inverse),"Pelvis frame invertible");
   return Vector3.Transform(pose.Model[bone].Translation,inverse);
  }
  Quaternion LocalQ(GunPose pose,int bone) => Quaternion.Normalize(
   Quaternion.Conjugate(Quaternion.CreateFromRotationMatrix(pose.Model[0]))*
   Quaternion.CreateFromRotationMatrix(pose.Model[bone]));
  var bones=ik.Where(j=>j.Type==FrigFile.RigUnitType.TwoBone).Select(j=>j.Effector).ToArray();
  Require(bones.Length==2&&bones.SequenceEqual(new[]{15,19}),"Actual retained two leg IK effectors");
  var result=bones.Select(bone=>{
   var a=Point(from,bone);var b=Point(to,bone);
   return new {bone,hash64="0x"+model.Names[model.Bones[bone].NameIndex].ToString("x12"),
    fromPelvisXYZ=new[]{a.X,a.Y,a.Z},toPelvisXYZ=new[]{b.X,b.Y,b.Z},
    pelvisRelativeDisplacementMetres=Vector3.Distance(a,b),
    pelvisRelativeOrientationDegrees=Angle(LocalQ(from,bone),LocalQ(to,bone))};
  }).ToArray();
  var wrists=new[]{8,12}.Select(bone=>{
   var a=Point(from,bone);var b=Point(to,bone);
   return new {bone,fromPelvisXYZ=new[]{a.X,a.Y,a.Z},toPelvisXYZ=new[]{b.X,b.Y,b.Z},
    pelvisRelativeDisplacementMetres=Vector3.Distance(a,b),
    pelvisRelativeOrientationDegrees=Angle(LocalQ(from,bone),LocalQ(to,bone))};
  }).ToArray();
  return new {pelvisBone=0,pelvisHash64="0x"+model.Names[model.Bones[0].NameIndex].ToString("x12"),
   legIkEffectors=result,wrists,
   footSeparationFromMetres=Vector3.Distance(from.Model[15].Translation,from.Model[19].Translation),
   footSeparationToMetres=Vector3.Distance(to.Model[15].Translation,to.Model[19].Translation),
   qualification="Bone origins/orientations in the actual pelvis-bone frame; no boot-sole contact, floor support or arbitrary placement implied."};
 }
 public static void CompareGunRecoveryEdges(string[] args) {
  Require(args.Length==2,"Pinned config and hash");
  var config=Record(args[0],args[1]);string output=config.GetProperty("output").GetString()!;
  byte[] Bytes(string key) {
   var row=config.GetProperty("inputs").GetProperty(key);
   return ReadPinned(row.GetProperty("path").GetString()!,row.GetProperty("sha256").GetString()!);
  }
  var layout=Layout.Read(Bytes("soldierCommon"));
  var model=Skeleton(JsonDocument.Parse(Bytes("ddRig")).RootElement,96);
  var rig=FrigFile.Parse(Bytes("frig"));
  var helper=FrdvFile.TryParse(Bytes("ddHelpers"));Require(helper!=null&&helper.Operators.Count==27,"Actual DD helper bytes");
  var drives=rig.ResolveBoneDrives(model.Names,model.Bones.Select(b=>b.NameIndex).ToArray(),18,out int mapped);
  var ik=rig.ResolveIkJobs(model.Names,model.Bones.Select(b=>b.NameIndex).ToArray(),18);
  Require(mapped==53&&ik.Count==4,"Retained ordinary DD rig");
  var clips=new Dictionary<string,(GunPose Entry,GunPose Exit,int Intervals)>();
  var records=new List<object>();
  foreach(var row in config.GetProperty("clips").EnumerateArray()) {
   string id=row.GetProperty("id").GetString()!;
   var action=layout.Decode(ReadPinned(row.GetProperty("path").GetString()!,row.GetProperty("sha256").GetString()!));
   int intervals=row.GetProperty("intervals").GetInt32();Require(action.FrameCount==intervals,"Actual candidate interval "+id);
   var entry=GunPoseAt(model,action,0,rig,drives,ik,helper!.Operators);
   var exit=GunPoseAt(model,action,intervals,rig,drives,ik,helper.Operators);
   clips.Add(id,(entry,exit,intervals));
   var files=new[]{Path.Combine(output,id+".model.pq.f32"),Path.Combine(output,id+".local.pq.f32"),Path.Combine(output,id+".motion.pq.f32")};
   using(var mw=new BinaryWriter(new FileStream(files[0],FileMode.CreateNew,FileAccess.Write)))
   using(var lw=new BinaryWriter(new FileStream(files[1],FileMode.CreateNew,FileAccess.Write)))
   using(var ww=new BinaryWriter(new FileStream(files[2],FileMode.CreateNew,FileAccess.Write))) {
    foreach(var pose in new[]{entry,exit})for(int bone=0;bone<96;bone++) {
     var m=pose.Model[bone];var local=pose.Local[bone];
     GunPQ(mw,m.Translation,Quaternion.Normalize(Quaternion.CreateFromRotationMatrix(m)));
     GunPQ(lw,local.Translation,Quaternion.Normalize(Quaternion.CreateFromRotationMatrix(local)));
     GunPQ(ww,Vector3.Transform(m.Translation,pose.RootQ)+pose.RootP,
      Quaternion.Normalize(pose.RootQ*Quaternion.CreateFromRotationMatrix(m)));
    }
   }
   records.Add(new{id,intervals,entryRoot=GunRoot(entry),exitRoot=GunRoot(exit),files=files.Select(GunFile).ToArray()});
  }
  GunPose Endpoint(string id,string end)=>end=="entry"?clips[id].Entry:clips[id].Exit;
  var edges=new List<object>();
  foreach(var row in config.GetProperty("edges").EnumerateArray()) {
   string label=row.GetProperty("label").GetString()!;
   var a=Endpoint(row.GetProperty("from").GetString()!,row.GetProperty("fromEnd").GetString()!);
   var b=Endpoint(row.GetProperty("to").GetString()!,row.GetProperty("toEnd").GetString()!);
   edges.Add(new{label,kind=row.GetProperty("kind").GetString(),
    jointAndRoot=GunMismatch(label,a,b,model,drives,ik),feetAndHands=RecoveryFeet(a,b,model,ik)});
  }
  GunJson(Path.Combine(output,"RECOVERY-EDGE-READBACK.PRIVATE.json"),new{
   status="RETAINED_FORWARD_ENDPOINT_COMPARISON_ONLY",boneCount=96,mapped,ikJobs=ik.Count,helpers=27,
   clips=records,edges,rigidPlacementAuthored=false,sourceTimeChanged=false,bodyWrites=false,
   clock=config.GetProperty("clock"),
   basis="FOX Y up/metres;53 evaluated bone-parent local rotations; feet/wrists in dense pelvis-bone0 frame. Raw action-root deltas retained separately, with no gun/candidate station mapping applied.",
   limits=new[]{"Fixed endpoints only; no search for similar interior frames","Raw root deltas are not navigation distances between marks",
    "Legacy return chains include authored native-source/hold clocks; no claim of original pair synchronization",
    "No native, visual, contact, prop-transfer, floor, blending or recovery feasibility proof from pose proximity alone"}});
  Console.WriteLine("Ten retained clips:20 endpoint solves; fixed gun-to-recovery, internal-forward and next-ready edges only; no corrected motion or anchor.");
 }
}

