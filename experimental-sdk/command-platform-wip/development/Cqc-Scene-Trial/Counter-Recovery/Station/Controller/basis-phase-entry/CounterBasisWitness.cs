using System.Numerics;
using System.Security.Cryptography;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;
internal static class CounterBasisCli {static int Main(string[] a){try{CounterTransfer.CounterBasis(a);return 0;}catch(Exception e){Console.Error.WriteLine(e);return 1;}}}
internal static partial class CounterTransfer
{
    static float[] BVec(Vector3 p)=>new[]{p.X,p.Y,p.Z};
    static float[] BQuat(Quaternion q)=>new[]{q.X,q.Y,q.Z,q.W};
    static float RootYaw(Quaternion q){var f=Vector3.Transform(Vector3.UnitZ,Quaternion.Normalize(q));return MathF.Atan2(f.X,f.Z);}
    public static void CounterBasis(string[] a)
    {
        string input=a[0],pair=a[1],rigPath=a[2],bankPath=a[3];
        var cfg=JsonDocument.Parse(File.ReadAllBytes(input)).RootElement;
        var rows=cfg.GetProperty("motions").EnumerateArray().ToArray();
        var bank=ReadPinned(bankPath,"aa2204f1e453fcde568460a676c8cb44129a66177393d2cc8ef9f81834ef77cf");
        var info=Record(Path.Combine(pair,"soldier2-binding/SOLDIER2-BINDING-COMPARISON.PRIVATE.json"),"667c057c64f12633ab47ceeb9d2952ee626a77c05cff7530c5c3510232f46ffc");
        var layout=Layout.Read(bank,info.GetProperty("commonInfoNodes")[0].GetProperty("offset").GetInt32());
        var bytes=rows.ToDictionary(r=>r.GetProperty("alias").GetString()!,r=>ReadPinned(r.GetProperty("path").GetString()!,r.GetProperty("sha256").GetString()!));
        var source=bytes.ToDictionary(r=>r.Key,r=>layout.Decode(r.Value));
        var frames=new Dictionary<string,(Vector3 offset,float yaw,Quaternion q)>();
        foreach(string role in new[]{"lead","partner"})
        {
            var r=rows.First(r=>r.GetProperty("role").GetString()==role);var x=source[r.GetProperty("alias").GetString()!];
            var v=x.ChannelBySeg(1)!.SampleVec(0);var q=x.ChannelBySeg(0)!.SampleRot(0);float yaw=RootYaw(q);
            frames[role]=(new Vector3(v.X,0,v.Z),yaw,Quaternion.CreateFromAxisAngle(Vector3.UnitY,yaw));
        }
        var transforms=frames.ToDictionary(k=>k.Key,k=>(object)new{entryXZ=BVec(k.Value.offset),entryYawRadians=k.Value.yaw,entryYawDegrees=k.Value.yaw*180/Math.PI,
            yawQuaternion=BQuat(k.Value.q),inverseYawQuaternion=BQuat(Quaternion.Conjugate(k.Value.q)),
            rule="common vectors R(-entryYaw)*(x-entryXZ), root quaternion inverseYaw*q; fixed for all four phases and opening hold",
            commonVectorSlots=new[]{1,9,13,16,19},commonQuaternionSlot=0,otherQuaternionSlotsUnchanged=true});
        SaveStepRecord("ROLE-FRAMES.PRIVATE.json",new{status="UNPACKED_ROLE_LOCAL_WITNESS",transforms,
            dispatch="startPos=physical walked point, startRot=common scene yaw + role entry yaw (must match genuinely observed facing); native walked yaw not observed here",
            originalSourceBodyWritten=false,futureAliasesOnly=true});
        var model=Skeleton(Record(Path.Combine(pair,"DDS3-RIG-JOIN.PRIVATE.json"),"d4f92e666997e888fa4605fa786c456adc8c884e8b89d9189ec5048725b369b6"),96);
        var rig=FrigFile.Parse(ReadPinned(rigPath,"634c585c6b04c8d3b6118e72c4f4112c3385e927132977c96295095c5ff9d183"));
        var ids=model.Bones.Select(b=>b.NameIndex).ToArray();var drives=rig.ResolveBoneDrives(model.Names,ids,18,out int mapped);
        var ik=rig.ResolveIkJobs(model.Names,ids,18);var helpers=SoldierHelpers(pair).Operators;Require(mapped==53&&ik.Count==4&&helpers.Count==27,"Actual DD basis");
        RiseJoint[] Pose(GaniAnimation x,float t)
        {
            AnimSkinner.BuildPalette(model,x,t,drives,ikJobs:ik,frig:rig,helpBones:helpers);
            var q=Quaternion.Normalize(x.ChannelBySeg(0)!.SampleRot(t));var p=x.ChannelBySeg(1)!.SampleVec(t);
            return AnimSkinner.LastAnimWorld!.Select(m=>new RiseJoint(Vector3.Transform(m.Translation,q)+p,Quaternion.Normalize(q*Quaternion.CreateFromRotationMatrix(m)))).ToArray();
        }
        GaniAnimation Local(byte[] raw,string role,bool rigid,bool wrongAllQuat=false)
        {
            var x=layout.Decode(raw);var frame=frames[role];var inv=rigid?Quaternion.Conjugate(frame.q):Quaternion.Identity;
            foreach(int slot in new[]{1,9,13,16,19})
            {
                var ch=x.ChannelBySeg(slot)!;Require(!ch.IsHermite,"Proven non-Hermite common vector");
                ch.VecKeys=ch.VecKeys.Select(p=>Vector3.Transform(p-frame.offset,inv)).ToArray();
            }
            foreach(var ch in x.Tracks.SelectMany(t=>t.Channels).Where(ch=>ch.IsRot&&(ch.SegIndex==0||wrongAllQuat)))
                ch.QuatKeys=ch.QuatKeys.Select(q=>Quaternion.Normalize(inv*q)).ToArray();
            return x;
        }
        var all=Enumerable.Range(0,96).ToArray();var primary=drives.Keys.ToArray();var output=new List<object>();
        var cache=new Dictionary<string,(RiseJoint[] first,RiseJoint[] last)>();var wrong=new RiseError();var phaseFrames=new List<object>();
        foreach(var r in rows)
        {
            string alias=r.GetProperty("alias").GetString()!,role=r.GetProperty("role").GetString()!;var original=source[alias];var f=frames[role];
            var result=new Dictionary<string,object>();
            foreach(bool rigid in new[]{false,true})
            {
                var x=Local(bytes[alias],role,rigid);var full=new RiseError();var main=new RiseError();int count=0;
                var sample=new SortedSet<float>(Enumerable.Range(0,original.FrameCount+1).Select(t=>(float)t));
                foreach(float t in new[]{.25f,.5f,.75f,original.FrameCount-.75f,original.FrameCount-.5f,original.FrameCount-.25f})sample.Add(t);
                foreach(float t in sample)
                {
                    var expected=Pose(original,t);var actual=Pose(x,t);var q=rigid?f.q:Quaternion.Identity;
                    var restored=actual.Select(j=>new RiseJoint(Vector3.Transform(j.P,q)+f.offset,Quaternion.Normalize(q*j.Q))).ToArray();
                    full.Compare(expected,restored,all,count);main.Compare(expected,restored,primary,count);count++;
                }
                var p0=x.ChannelBySeg(1)!.SampleVec(0);var pn=x.ChannelBySeg(1)!.SampleVec(x.FrameCount);
                result[rigid?"rigidRoleLocal":"translationOnly"]=new{fkSamples=count,all96=full,primary53=main,localizedEntryRoot=BVec(p0),localizedEndRoot=BVec(pn),
                    localizedEntryRootYaw=RootYaw(x.ChannelBySeg(0)!.SampleRot(0)),sameFixedFrameForEveryPhase=true};
                if(rigid)cache[alias]=(Pose(x,0),Pose(x,x.FrameCount));
            }
            if(r.GetProperty("phase").GetInt32()==1)
            {
                var bad=Local(bytes[alias],role,true,true);var actual=Pose(bad,0);var expected=Pose(original,0);
                var restore=actual.Select(j=>new RiseJoint(Vector3.Transform(j.P,f.q)+f.offset,Quaternion.Normalize(f.q*j.Q))).ToArray();wrong.Compare(expected,restore,all,r.GetProperty("phase").GetInt32());
            }
            var pStart=original.ChannelBySeg(1)!.SampleVec(0);var pEnd=original.ChannelBySeg(1)!.SampleVec(original.FrameCount);
            var qStart=original.ChannelBySeg(0)!.SampleRot(0);var qEnd=original.ChannelBySeg(0)!.SampleRot(original.FrameCount);
            float phaseYaw=RootYaw(qStart);var phaseQ=Quaternion.CreateFromAxisAngle(Vector3.UnitY,phaseYaw);var phaseOffset=new Vector3(pStart.X,0,pStart.Z);
            frames[role]=(phaseOffset,phaseYaw,phaseQ);var phaseLocal=Local(bytes[alias],role,true);frames[role]=f;
            var phaseError=new RiseError();var phasePrimary=new RiseError();int phaseSamples=0;
            var ts=new SortedSet<float>(Enumerable.Range(0,original.FrameCount+1).Select(t=>(float)t));
            foreach(float t in new[]{.25f,.5f,.75f,original.FrameCount-.75f,original.FrameCount-.5f,original.FrameCount-.25f})ts.Add(t);
            foreach(float t in ts)
            {
                var expected=Pose(original,t);var actual=Pose(phaseLocal,t);
                var restored=actual.Select(j=>new RiseJoint(Vector3.Transform(j.P,phaseQ)+phaseOffset,Quaternion.Normalize(phaseQ*j.Q))).ToArray();
                phaseError.Compare(expected,restored,all,phaseSamples);phasePrimary.Compare(expected,restored,primary,phaseSamples);phaseSamples++;
            }
            result["rigidPhaseLocal"]=new{fkSamples=phaseSamples,all96=phaseError,primary53=phasePrimary,
                localizedEntryRoot=BVec(phaseLocal.ChannelBySeg(1)!.SampleVec(0)),localizedEndRoot=BVec(phaseLocal.ChannelBySeg(1)!.SampleVec(phaseLocal.FrameCount)),
                localizedEntryRootYaw=RootYaw(phaseLocal.ChannelBySeg(0)!.SampleRot(0)),sameFixedFrameForThisWholePhase=true};
            double[] DV(Vector3 v)=>new[]{(double)v.X,(double)v.Y,(double)v.Z};double[] DQ(Quaternion v)=>new[]{(double)v.X,(double)v.Y,(double)v.Z,(double)v.W};
            phaseFrames.Add(new{alias,role,phase=r.GetProperty("phase").GetInt32(),intervals=original.FrameCount,
                entryXZ=DV(phaseOffset),entryYawRadians=(double)phaseYaw,entryYawFloat32Bits=BitConverter.SingleToInt32Bits(phaseYaw),
                entryYawQuaternion=DQ(phaseQ),inverseEntryYawQuaternion=DQ(Quaternion.Conjugate(phaseQ)),
                sourceRootQuaternionAtEntry=DQ(qStart),sourceRootQuaternionAtEnd=DQ(qEnd),sourceEntryRoot=DV(pStart),sourceEndRoot=DV(pEnd),
                sourceEndYaw=(double)RootYaw(qEnd),phaseLocalEndRoot=DV(phaseLocal.ChannelBySeg(1)!.SampleVec(phaseLocal.FrameCount)),
                phaseLocalEndYaw=(double)RootYaw(phaseLocal.ChannelBySeg(0)!.SampleRot(phaseLocal.FrameCount)),
                commonVectorSlots=new[]{1,9,13,16,19},commonQuaternionSlots=new[]{0},otherQuaternionsStayCenteredBodySpace=true,
                runtimePolicy="Current coherent measured position/yaw must match previous animated terminal; request that same measured transform. Never substitute the old walk/nav point.",
                packedParticipantLocalAssetAvailable=false});
            output.Add(new{alias,role,phase=r.GetProperty("phase").GetInt32(),intervals=original.FrameCount,sourceSha=r.GetProperty("sha256").GetString(),variants=result});
        }
        var approachInfo=cfg.GetProperty("approaches");var approaches=Record(approachInfo.GetProperty("path").GetString()!,approachInfo.GetProperty("sha256").GetString()!);
        var dispatches=new List<object>();
        foreach(var station in approaches.GetProperty("stations").EnumerateArray())for(int round=1;round<=4;round++)for(int side=0;side<2;side++)
        {
            bool reverse=round%2==0;string role=(side==0)^reverse?"lead":"partner";var frame=frames[role];
            var mark=station.GetProperty("marks")[side];var mp=mark.GetProperty("xyz");var markPos=new Vector3(mp[0].GetSingle(),mp[1].GetSingle(),mp[2].GetSingle());
            var op=station.GetProperty(reverse?"oppositeWorldOrigin":"openingWorldOrigin");var origin=new Vector3(op[0].GetSingle(),op[1].GetSingle(),op[2].GetSingle());
            float common=station.GetProperty(reverse?"oppositeYawRadians":"openingYawRadians").GetSingle();var commonQ=Quaternion.CreateFromAxisAngle(Vector3.UnitY,common);
            float heading=MathF.Atan2(MathF.Sin(common+frame.yaw),MathF.Cos(common+frame.yaw));
            var expectedMark=Vector3.Transform(frame.offset,commonQ)+origin;
            var alias=rows.First(r=>r.GetProperty("role").GetString()==role).GetProperty("alias").GetString()!;
            var rawPose=Pose(source[alias],0);var locPose=cache[alias].first;var hq=Quaternion.CreateFromAxisAngle(Vector3.UnitY,heading);
            var e=new RiseError();e.Compare(rawPose.Select(j=>new RiseJoint(Vector3.Transform(j.P,commonQ)+origin,Quaternion.Normalize(commonQ*j.Q))).ToArray(),
                locPose.Select(j=>new RiseJoint(Vector3.Transform(j.P,hq)+markPos,Quaternion.Normalize(hq*j.Q))).ToArray(),all,round);
            dispatches.Add(new{station=station.GetProperty("station").GetInt32(),round,physicalSide=side+1,role,
                route=mark.GetProperty("name").GetString(),routePoint=0,physicalMark=BVec(markPos),fixedSourceOffset=BVec(frame.offset),sourceEntryYaw=frame.yaw,
                commonOrigin=BVec(origin),commonYaw=common,requestedStartPos=BVec(markPos),requestedStartRot=heading,
                actualNativeWalkedFacing="UNKNOWN_NOT_QUERIED",encodedRouteYawDegrees=mark.GetProperty("routeYawDegrees").GetDouble(),
                sourceExpectedMarkErrorMetres=Vector3.Distance(expectedMark,markPos),openingAll96=e,
                wrongSharedOriginPlacementShiftMetres=Vector3.Distance(origin,markPos),wrongWalkMarkWithRawRootShiftMetres=frame.offset.Length()});
        }
        SaveStepRecord("PHASE-ENTRY-TRANSFORMS.PRIVATE.json",new{status="EXACT_FLOAT32_PHASE_FRAMES_UNPACKED",phaseFrames,
            equation="xLocal=R(-entryYaw)*(x-entryXZ); rootQlocal=Yaw(-entryYaw)*rootQ. Inverse restore x=R(entryYaw)*xLocal+entryXZ.",
            actualNativePoseAvailable=false,packedLocalBodiesWritten=false});
        SaveStepRecord("BASIS-FK-RESTORATION.PRIVATE.json",new{status="UNPACKED_CONTROLS_OFFLINE_ONLY",output,transforms,dispatches,
            commonVectorSlots=new[]{1,9,13,16,19},commonQuaternionSlots=new[]{0},
            unchangedBodyOrientationSlots="Every other quaternion, including model-space absolute Orientation/Arm/TwoBone and pole controls. The pinned FK consumes those in the centered body frame, not the external scene frame.",
            wrongRotateAllOtherQuaternions=wrong,rigDrivers=drives.Select(k=>new{bone=k.Key,track=k.Value.Track,type=k.Value.Type.ToString(),channel=k.Value.Channel,segmentRotation=k.Value.SegRot,segmentPosition=k.Value.SegPos,modelSpaceAbsolute=FrigFile.IsWorldSpace(k.Value.Type)}),
            originalSharedClockProven=false,rawAssetsWritten=false,packedLocalBodiesWritten=false,gameplay=false,visualAccepted=false});
    }
}
