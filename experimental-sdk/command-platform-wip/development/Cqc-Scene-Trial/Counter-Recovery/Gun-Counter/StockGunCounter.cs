using System.Numerics;
using System.Security.Cryptography;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;
internal static class GunCounterCli {
 public static int Main(string[] args) { try { CounterTransfer.ExportStockGunCounter(args); return 0; }
  catch(Exception error) { Console.Error.WriteLine(error); return 1; } }
}
internal static partial class CounterTransfer {
 sealed record GunPose(Matrix4x4[] Model,Matrix4x4[] Local,Quaternion RootQ,Vector3 RootP);
 sealed record GunClipResult(string Label,object Report,GunPose Entry,GunPose Exit);
 static object GunFile(string file) {
  var bytes=File.ReadAllBytes(file);
  return new { path=file,bytes=bytes.Length,sha256=Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant() };
 }
 static void GunJson(string file,object value) {
  using var output=new FileStream(file,FileMode.CreateNew,FileAccess.Write);
  JsonSerializer.Serialize(output,value,new JsonSerializerOptions{WriteIndented=true,IncludeFields=true});
 }
 static GunPose GunPoseAt(AnimSkeleton model,GaniAnimation clip,float t,FrigFile rig,
   IReadOnlyDictionary<int,FrigFile.BoneDrive> drives,IReadOnlyList<FrigFile.IkJob> ik,IReadOnlyList<FrdvFile.Op> helpers) {
  AnimSkinner.BuildPalette(model,clip,t,drives,ikJobs:ik,frig:rig,helpBones:helpers);
  var mats=AnimSkinner.LastAnimWorld!.ToArray();
  Require(mats.Length==model.Bones.Count,"Full skeleton array");
  var local=new Matrix4x4[mats.Length];
  for(int i=0;i<mats.Length;i++) {
   int parent=model.Bones[i].ParentIndex;
   if(parent<0) local[i]=mats[i];
   else { Require(Matrix4x4.Invert(mats[parent],out var inverse),"Invertible parent basis");local[i]=mats[i]*inverse; }
  }
  return new(mats,local,Quaternion.Normalize(clip.ChannelBySeg(0)!.SampleRot(t)),clip.ChannelBySeg(1)!.SampleVec(t));
 }
 static void GunPQ(BinaryWriter writer,Vector3 p,Quaternion q) {
  foreach(float value in new[]{p.X,p.Y,p.Z,q.X,q.Y,q.Z,q.W}) {
   Require(float.IsFinite(value),"Finite pose components");writer.Write(value);
  }
 }
 static void GunMatrix(BinaryWriter writer,Matrix4x4 m) {
  foreach(float value in new[]{m.M11,m.M12,m.M13,m.M14,m.M21,m.M22,m.M23,m.M24,
   m.M31,m.M32,m.M33,m.M34,m.M41,m.M42,m.M43,m.M44}) {
   Require(float.IsFinite(value),"Finite native matrix");writer.Write(value);
  }
 }
 static GunClipResult GunExport(string label,AnimSkeleton model,GaniAnimation clip,FrigFile rig,
   IReadOnlyDictionary<int,FrigFile.BoneDrive> drives,IReadOnlyList<FrigFile.IkJob> ik,
   IReadOnlyList<FrdvFile.Op> helpers,string output) {
  string prefix=Path.Combine(output,label);
  var files=new[]{prefix+".model.m44.f32",prefix+".motion.pq.f32",prefix+".local.pq.f32",prefix+".root.pq.f32"};
  GunPose? entry=null,exit=null;
  using(var mw=new BinaryWriter(new FileStream(files[0],FileMode.CreateNew,FileAccess.Write)))
  using(var pw=new BinaryWriter(new FileStream(files[1],FileMode.CreateNew,FileAccess.Write)))
  using(var lw=new BinaryWriter(new FileStream(files[2],FileMode.CreateNew,FileAccess.Write)))
  using(var rw=new BinaryWriter(new FileStream(files[3],FileMode.CreateNew,FileAccess.Write))) {
   for(int frame=0;frame<=clip.FrameCount;frame++) {
    var pose=GunPoseAt(model,clip,frame,rig,drives,ik,helpers);
    if(frame==0)entry=pose;if(frame==clip.FrameCount)exit=pose;
    GunPQ(rw,pose.RootP,pose.RootQ);
    for(int bone=0;bone<model.Bones.Count;bone++) {
     var m=pose.Model[bone];var lm=pose.Local[bone];
     GunMatrix(mw,m);
     GunPQ(pw,Vector3.Transform(m.Translation,pose.RootQ)+pose.RootP,
      Quaternion.Normalize(pose.RootQ*Quaternion.CreateFromRotationMatrix(m)));
     GunPQ(lw,lm.Translation,Quaternion.Normalize(Quaternion.CreateFromRotationMatrix(lm)));
    }
   }
  }
  var bones=model.Bones.Select((bone,i)=>new{index=i,parent=bone.ParentIndex,
   hash64="0x"+model.Names[bone.NameIndex].ToString("x12"),
   hash32="0x"+((uint)model.Names[bone.NameIndex]).ToString("x8"),
   driven=drives.ContainsKey(i)}).ToArray();
  var controls=Enumerable.Range(0,56).Select(slot=>{
   var c=clip.ChannelBySeg(slot)!;Require(c!=null,"All body controls");
   return new {slot,type=c.SegType.ToString(),c.IsRot,c.IsStatic,c.IsHermite,c.FrameScale,
    keys=c.IsRot?c.QuatKeys.Length:c.VecKeys.Length,
    summedKeyIntervals=c.FrameScale==0?(double?)null:c.Durations.Sum()/c.FrameScale};
  }).ToArray();
  object report=new {label,intervals=clip.FrameCount,inclusiveSamples=clip.FrameCount+1,sampleStep=1,
   bones=model.Bones.Count,mapped=drives.Count,ikJobs=ik.Count,helperOperators=helpers.Count,
   files=files.Select(GunFile).ToArray(),boneOrder=bones,controls,
   matrixConvention="System.Numerics row vectors; model matrices before viewShift; local=world*inverse(parentWorld)",
   poseConvention="FOX Y up/metres; PQ fields XYZ+quaternion XYZW. Motion poses apply source root segment0 rotation and segment1 translation with external placement identity.",
   placementOrContactProof=false};
  GunJson(prefix+".POSES.PRIVATE.json",report);
  return new(label,report,entry!,exit!);
 }
 static object GunRoot(GunPose pose) {
  var z=Vector3.Transform(Vector3.UnitZ,pose.RootQ);
  return new {translation=new[]{pose.RootP.X,pose.RootP.Y,pose.RootP.Z},
   quaternionXYZW=new[]{pose.RootQ.X,pose.RootQ.Y,pose.RootQ.Z,pose.RootQ.W},
   mathematicalReferenceZHeadingDegrees=Math.Atan2(z.X,z.Z)*180/Math.PI};
 }
 static object GunMismatch(string label,GunPose from,GunPose to,AnimSkeleton model,
  IReadOnlyDictionary<int,FrigFile.BoneDrive> drives,IReadOnlyList<FrigFile.IkJob> ik) {
  var localRows=new List<object>();double maxDegrees=0,sumSquares=0,maxTranslation=0;int valid=0,invalid=0;
  var fullRows=new List<(int bone,double angle,double translation,bool valid)>();
  foreach(int bone in drives.Keys.Order()) {
   var a=from.Local[bone];var b=to.Local[bone];
   var sa=Vector3.One;var sb=Vector3.One;var qa=Quaternion.Identity;var qb=Quaternion.Identity;
   bool ok=Matrix4x4.Decompose(a,out sa,out qa,out _) && Matrix4x4.Decompose(b,out sb,out qb,out _);
   if(ok)ok=Vector3.Distance(sa,Vector3.One)<.001f&&Vector3.Distance(sb,Vector3.One)<.001f;
   double degrees=ok?Angle(qa,qb):-1,translation=Vector3.Distance(a.Translation,b.Translation);
   if(ok){valid++;maxDegrees=Math.Max(maxDegrees,degrees);sumSquares+=degrees*degrees;}else invalid++;
   maxTranslation=Math.Max(maxTranslation,translation);
   fullRows.Add((bone,degrees,translation,ok));
  }
  foreach(var row in fullRows.OrderByDescending(row=>row.angle))localRows.Add(new{
   row.bone,hash64="0x"+model.Names[model.Bones[row.bone].NameIndex].ToString("x12"),
   angleDegrees=row.angle,translationMetres=row.translation,unitScaleRotationValid=row.valid});
  var effects=ik.Select(job=>new{job.Type,job.Effector,
   hash64="0x"+model.Names[model.Bones[job.Effector].NameIndex].ToString("x12"),
   modelSpaceDeltaMetres=Vector3.Distance(from.Model[job.Effector].Translation,to.Model[job.Effector].Translation)}).ToArray();
  return new {label,from=GunRoot(from),to=GunRoot(to),
   rawSourceRootDisplacementMetres=Vector3.Distance(from.RootP,to.RootP),
   rawSourceRootAngleDegrees=Angle(from.RootQ,to.RootQ),
   drivenLocalRotationDegrees=new{valid,invalid,maximum=maxDegrees,rms=valid==0?0:Math.Sqrt(sumSquares/valid)},
   maximumDrivenLocalTranslationMetres=maxTranslation,joints=localRows,ikEffectors=effects,
   qualification="Exit inclusive135 to other entry0 in the same DDS3 bone-parent basis, excluding external/source action-root placement. Root deltas reported separately. No pair placement, correction, blend, loop, prop transfer or native timing inferred."};
 }
 public static void ExportStockGunCounter(string[] args) {
  Require(args.Length==2,"Pinned private config path and SHA256");
  var config=Record(args[0],args[1]);string output=config.GetProperty("output").GetString()!;
  Require(Directory.Exists(output),"Fresh output directory prepared");
  string PathOf(string key)=>config.GetProperty(key).GetProperty("path").GetString()!;
  string HashOf(string key)=>config.GetProperty(key).GetProperty("sha256").GetString()!;
  byte[] Bytes(string key)=>ReadPinned(PathOf(key),HashOf(key));
  Require(!AnimSkinner.DiagConjugate&&!AnimSkinner.DiagNoWorldSpace&&AnimSkinner.DiagIkRootMode==1&&
   AnimSkinner.DiagBoneOverride==null&&AnimSkinner.UseGameIk,"Default reviewed solver settings");
  var playerLayout=Layout.Read(Bytes("playerCommon"));var soldierLayout=Layout.Read(Bytes("soldierCommon"));
  Require(playerLayout.Signature()==soldierLayout.Signature(),"Actual shared control slot names/types");
  var pbody=Bytes("playerBody");var sbody=Bytes("soldierBody");
  var nativePlayer=playerLayout.Decode(pbody);var playerOnDd=soldierLayout.Decode(pbody);
  var nativeSoldier=soldierLayout.Decode(sbody);var soldierOnPlayer=playerLayout.Decode(sbody);
  Require(nativePlayer.FrameCount==135&&nativeSoldier.FrameCount==135,"Exact selected native intervals");
  var playerChannels=Channels(nativePlayer,playerOnDd,soldierLayout);
  var soldierChannels=Channels(nativeSoldier,soldierOnPlayer,playerLayout);
  var dd=Skeleton(Record(PathOf("ddRig"),HashOf("ddRig")),96);
  var snake=Skeleton(Record(PathOf("playerRig"),HashOf("playerRig")),153);
  var frig=FrigFile.Parse(Bytes("frig"));
  var ddHelpers=FrdvFile.TryParse(Bytes("ddHelpers"));var snakeHelpers=FrdvFile.TryParse(Bytes("playerHelpers"));
  Require(ddHelpers!=null&&ddHelpers.Operators.Count==27&&snakeHelpers!=null&&snakeHelpers.Operators.Count==43,"Exact character helpers");
  var ddIds=dd.Bones.Select(b=>b.NameIndex).ToArray();var playerIds=snake.Bones.Select(b=>b.NameIndex).ToArray();
  var ddDrives=frig.ResolveBoneDrives(dd.Names,ddIds,18,out int ddMapped);
  var pDrives=frig.ResolveBoneDrives(snake.Names,playerIds,18,out int pMapped);
  var ddIk=frig.ResolveIkJobs(dd.Names,ddIds,18);var pIk=frig.ResolveIkJobs(snake.Names,playerIds,18);
  Require(ddMapped==53&&pMapped==53&&ddIk.Count==4&&pIk.Count==4,"Complete retained human rig binding");
  var targetHashes=dd.Bones.Select((bone,i)=>new{bone=i,hash=(uint)dd.Names[bone.NameIndex]}).GroupBy(row=>row.hash).ToDictionary(g=>g.Key,g=>g.Select(row=>row.bone).ToArray());
  var mapping=new List<object>();int unique=0,sameDrive=0;
  foreach(var (sourceBone,drive) in pDrives.OrderBy(row=>row.Key)) {
   uint hash=(uint)snake.Names[snake.Bones[sourceBone].NameIndex];var matches=targetHashes.GetValueOrDefault(hash,Array.Empty<int>());
   bool driveMatch=matches.Length==1&&ddDrives.TryGetValue(matches[0],out var targetDrive)&&
    drive.Track==targetDrive.Track&&drive.Type==targetDrive.Type&&drive.Channel==targetDrive.Channel&&
    drive.SegRot==targetDrive.SegRot&&drive.SegPos==targetDrive.SegPos;
   if(matches.Length==1)unique++;if(driveMatch)sameDrive++;
   mapping.Add(new{sourceBone,hash32="0x"+hash.ToString("x8"),targetBones=matches,drive,driveMatch});
  }
  Require(unique==53&&sameDrive==53,"Every source driven bone has one exact DD native drive counterpart");
  var ownPlayer=GunExport("player2.original-snake",snake,nativePlayer,frig,pDrives,pIk,snakeHelpers!.Operators,output);
  var ddPlayer=GunExport("player2.on-dds3",dd,playerOnDd,frig,ddDrives,ddIk,ddHelpers!.Operators,output);
  var ddSoldier=GunExport("soldier2.on-dds3",dd,nativeSoldier,frig,ddDrives,ddIk,ddHelpers.Operators,output);
  var seams=new[]{GunMismatch("player2_exit_to_soldier2_entry",ddPlayer.Exit,ddSoldier.Entry,dd,ddDrives,ddIk),
   GunMismatch("soldier2_exit_to_player2_entry",ddSoldier.Exit,ddPlayer.Entry,dd,ddDrives,ddIk)};
  GunJson(Path.Combine(output,"EXIT-ENTRY-MISMATCH.PRIVATE.json"),new{seams,nativeGame=false,correctionsAuthored=false});
  GunJson(Path.Combine(output,"GUN-COUNTER-RIG-READBACK.PRIVATE.json"),new{
   status="BOTH_SELECTED_STOCK_GUN_COUNTER_BODIES_DECODED_ON_DDS3",intervals=135,inclusiveSamples=136,
   sourceControlContracts=new{units=18,segments=56,playerChannels,soldierChannels,
    playerHeader=playerLayout.Header,soldierHeader=soldierLayout.Header},
   sourceBoneCount=153,targetBoneCount=96,sourceDirectDrives=pMapped,targetDirectDrives=ddMapped,
   uniqueNativeHashMappings=unique,identicalRigDriveMappings=sameDrive,mapping,
   targetIkJobs=ddIk,targetHelpers=27,sourcePlayerHelpers=43,
   clips=new[]{ownPlayer.Report,ddPlayer.Report,ddSoldier.Report},
   noDatOrMtarRead=true,noClipReextraction=true,nativeGame=false,pairedPlacementOrContactProof=false,
   playbackRate="Raw source frame indices only; no native seconds or playback rate asserted.",
   limits=new[]{"Original Snake basis is stock normal fatigues only; DD basis is the exact96-bone DDS3 model",
    "Pose decode is not visual/native compatibility, deck contact, synchronised pair placement or prop ownership proof",
    "Direct opposite-role switching still requires the separately reported exit/entry pose mismatch and native blend assessment"}
  });
  Console.WriteLine("Both exact135-interval bodies decoded on DDS3;136 inclusive poses per evaluation, original Player2 basis retained; no DAT/MTAR reads or placements.");
 }
}

