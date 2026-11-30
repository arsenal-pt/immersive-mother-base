using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;

static partial class PairCheck
{
    private readonly record struct HoldJoint(Vector3 Position, Quaternion Rotation);
    private static readonly int[] CommonVectorSlots = {1, 9, 13, 16, 19};

    private static HoldJoint[] WorldPose(GaniAnimation ani, int frame, Func<GaniAnimation,int,Matrix4x4[]> solve)
    {
        var root = Quaternion.Normalize(ani.ChannelBySeg(0)!.SampleRot(frame));
        var origin = ani.ChannelBySeg(1)!.SampleVec(frame);
        return solve(ani,frame).Select(m => new HoldJoint(
            Vector3.Transform(m.Translation,root)+origin,
            Quaternion.Normalize(root*Quaternion.CreateFromRotationMatrix(m)))).ToArray();
    }

    private static int CheckHolds(string[] args, JsonElement authored, GaniSegmentType[] types, int[] principal,
        Func<byte[],GaniAnimation> decode, Func<GaniAnimation,int,Matrix4x4[]> solve)
    {
        const string sourceSha = "2f08e4ec666522073013752c793446bc7d71055d8388261cb7ab6a7bf47a9cf5";
        using var sourceDoc = JsonDocument.Parse(VerifiedBytes(args[2],sourceSha));
        var src = sourceDoc.RootElement;
        var roles = new Dictionary<string,object>();
        var outputs = new Dictionary<string,byte[]>();
        foreach (var (role,openingSha) in new[] {
            ("punch","97160e8106e2fbc9a71e35111f9d38d2111a003552685c1a2ffdf1fb958340cd"),
            ("recoil","f54c1f100dd99cab802e5f9fef5682c26fd9c76680ff20ad27091a5ce4abe701") })
        {
            string holdRole = "hold_" + role;
            string originalName = Path.Combine(args[1],"010040-"+role+".gani.body");
            var openingBytes = VerifiedBytes(originalName,openingSha);
            var original = decode(openingBytes);
            Expect(original.FrameCount==61 && original.Tracks.Count==18,"original 61-frame Soldier2 body");
            var raw = src.GetProperty("actors").GetProperty(role).GetProperty("frames")[0].GetProperty("controls");
            Vector3 originalSourceRoot = V(raw[1]);
            Vector3 offset = new(originalSourceRoot.X,0,originalSourceRoot.Z);
            var frames = authored.GetProperty("actors").GetProperty(holdRole).GetProperty("frames").EnumerateArray().ToArray();
            Expect(frames.Length==7 && raw.GetArrayLength()==56,"six positive-duration intervals and a terminal sample");

            for (int f=0; f<frames.Length; f++)
            {
                Expect(frames[f].GetProperty("frame").GetInt32()==f,"forward sample order");
                var controls = frames[f].GetProperty("controls");
                for (int slot=0; slot<56; slot++)
                {
                    if (CommonVectorSlots.Contains(slot))
                        Expect(Vector3.Distance(V(controls[slot]),V(raw[slot])-offset)<0.000001,"role-local vector at slot "+slot);
                    else
                        Expect(Floats(controls[slot]).SequenceEqual(Floats(raw[slot])),"source control changed at slot "+slot);
                }
            }

            var bytes = WriteBody(frames,types);
            var hold = decode(bytes);
            Expect(hold.FrameCount==6 && hold.Tracks.Count==18,"hold duration/track layout");
            var originalPose = WorldPose(original,0,solve);
            var firstPose = WorldPose(hold,0,solve);
            Expect(originalPose.Length==96 && firstPose.Length==96 && principal.Distinct().Count()==53,
                "stock DDS3 complete and principal bone coverage");
            var primary = principal.ToHashSet();
            double primaryPos=0, primaryRot=0, allPos=0, allRot=0, solvedMotion=0, solvedSpin=0;
            double footTravel=0, rootTravel=0, rootTurn=0, controlPos=0, controlRot=0;
            var firstRoot = hold.ChannelBySeg(1)!.SampleVec(0);
            var firstTurn = hold.ChannelBySeg(0)!.SampleRot(0);
            Expect(firstRoot.X==0 && firstRoot.Z==0 && firstRoot.Y==originalSourceRoot.Y,"expected role-local root");
            for (int f=0; f<frames.Length; f++)
            {
                var now = WorldPose(hold,f,solve);
                var rotation = hold.ChannelBySeg(0)!.SampleRot(f);
                rootTravel = Math.Max(rootTravel,Vector3.Distance(firstRoot,hold.ChannelBySeg(1)!.SampleVec(f)));
                rootTurn = Math.Max(rootTurn,RotationError(firstTurn,rotation));
                for (int slot=0; slot<56; slot++)
                {
                    var old = original.ChannelBySeg(slot)!;
                    var local = hold.ChannelBySeg(slot)!;
                    if (old.IsRot)
                        controlRot = Math.Max(controlRot,RotationError(old.SampleRot(0),local.SampleRot(f)));
                    else
                    {
                        var expected = old.SampleVec(0) - (CommonVectorSlots.Contains(slot) ? offset : Vector3.Zero);
                        controlPos = Math.Max(controlPos,Vector3.Distance(expected,local.SampleVec(f)));
                    }
                }
                for (int i=0;i<now.Length;i++)
                {
                    double pos = Vector3.Distance(now[i].Position+offset,originalPose[i].Position);
                    double rot = RotationError(now[i].Rotation,originalPose[i].Rotation);
                    double travel = Vector3.Distance(now[i].Position,firstPose[i].Position);
                    double spin = RotationError(now[i].Rotation,firstPose[i].Rotation);
                    allPos=Math.Max(allPos,pos);
                    allRot=Math.Max(allRot,rot);
                    solvedMotion=Math.Max(solvedMotion,travel);
                    solvedSpin=Math.Max(solvedSpin,spin);
                    if (primary.Contains(i))
                    {
                        primaryPos=Math.Max(primaryPos,pos);
                        primaryRot=Math.Max(primaryRot,rot);
                    }
                    if (i is 15 or 16 or 19 or 20) footTravel=Math.Max(footTravel,travel);
                }
            }

            Expect(controlRot<.0001 && controlPos<.000002,"frame-zero opened control agreement");
            Expect(allPos<.00001 && allRot<.001,"frame-zero opened full-rig agreement");
            Expect(rootTravel==0 && rootTurn==0 && footTravel==0 && solvedMotion==0 && solvedSpin==0,
                "stationary full decoded pose at all seven samples");
            var resultName = "010040-"+holdRole+".gani.body";
            outputs.Add(resultName,bytes);
            roles.Add(holdRole,new{
                output=resultName,bytes=bytes.Length,sha256=Sha(bytes),originalName,
                originalBytes=openingBytes.Length,originalSha256=openingSha,sourceFrame=2096,
                horizontalOffset=new[]{offset.X,offset.Y,offset.Z},
                decodedRoot=new[]{firstRoot.X,firstRoot.Y,firstRoot.Z},
                decodedFrames=hold.FrameCount,verifiedSamples=frames.Length,segments=56,rigTracks=18,
                principalBones=principal.Length,allRigBones=originalPose.Length,
                maximumPositionErrorAllRigMetres=allPos,maximumRotationErrorAllRigDegrees=allRot,
                maximumPositionErrorPrincipalMetres=primaryPos,maximumRotationErrorPrincipalDegrees=primaryRot,
                maximumControlVectorErrorMetres=controlPos,maximumControlRotationErrorDegrees=controlRot,
                rootTravelMetres=rootTravel,rootRotationChangeDegrees=rootTurn,footAnkleToeTravelMetres=footTravel,
                maximumSolvedBoneTravelMetres=solvedMotion,maximumSolvedBoneRotationChangeDegrees=solvedSpin,
                chronologicalForwardIntervals=6
            });
        }

        foreach (var (file,bytes) in outputs)
        {
            using var stream=File.Open(file,FileMode.CreateNew);
            stream.Write(bytes);
        }
        var receipt=new{
            status="TWO_STATIONARY_OPENING_HOLDS_VERIFIED_OFFLINE",
            scene="p51_010040_000_final",sourceControlsSha256=sourceSha,commonVectorSlots=CommonVectorSlots,
            sourceActorByRole=new {hold_punch="HM_dds3_main0_demo1",hold_recoil="HM_dds3_main0_demo10"},
            decoderRevision="e889474b7aa80a2dacc08e2cca6a997baad2f013",reversal=false,nativeGameplay=false,
            frameInvariant="Every decoded pose is constant and checked against the opened original at frame zero.",
            placement="Use common station heading and anchor Y. Use each role's own station XZ mark.",
            roles
        };
        using(var stream=File.Open("ROLE-HOLD-READBACK.PRIVATE.json",FileMode.CreateNew))
            JsonSerializer.Serialize(stream,receipt,Pretty);
        Console.WriteLine(JsonSerializer.Serialize(receipt));
        return 0;
    }
}