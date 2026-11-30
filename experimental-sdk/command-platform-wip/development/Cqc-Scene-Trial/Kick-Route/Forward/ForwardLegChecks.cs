using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;

static partial class PairCheck
{
    private readonly record struct RouteJoint(Vector3 Position,Quaternion Rotation);
    private static RouteJoint[] RoutePose(GaniAnimation ani,int frame,Func<GaniAnimation,int,Matrix4x4[]> solve)
    {
        var rotation=Quaternion.Normalize(ani.ChannelBySeg(0)!.SampleRot(frame));
        var root=ani.ChannelBySeg(1)!.SampleVec(frame);
        return solve(ani,frame).Select(m=>new RouteJoint(
            Vector3.Transform(m.Translation,rotation)+root,
            Quaternion.Normalize(rotation*Quaternion.CreateFromRotationMatrix(m)))).ToArray();
    }
    private static int CheckRoute(JsonElement ctl,GaniSegmentType[] types,int[] bones,
        Func<byte[],GaniAnimation> decode,Func<GaniAnimation,int,Matrix4x4[]> solve)
    {
        var metrics=new Dictionary<string,object>();
        var snapshots=new Dictionary<string,float[][][]>();
        bool allPassed=true;
        foreach(var entry in ctl.GetProperty("actors").EnumerateObject())
        {
            string name=entry.Name;
            var frames=entry.Value.GetProperty("frames").EnumerateArray().ToArray();
            Expect(frames.Length==97,"complete forward transition");
            var bytes=WriteBody(frames,types);
            var anim=decode(bytes);
            Expect(anim.FrameCount==96 && anim.Tracks.Count==18,"ordinary Soldier2 curve layout");
            var poses=Enumerable.Range(0,97).Select(f=>RoutePose(anim,f,solve)).ToArray();
            Expect(poses.All(p=>p.Length==96),"complete model pose");
            double vectorError=0,angleError=0,maximumAnkleTargetError=0,minKnee=180,maxSupportSlip=0,maxSupportVertical=0;
            double endpointPosition=0,endpointRotation=0,rootStep=0,allBoneStep=0,minToe=1;
            for(int f=0;f<97;f++)
            {
                var values=frames[f].GetProperty("controls");
                for(int slot=0;slot<56;slot++)
                {
                    var channel=anim.ChannelBySeg(slot)!;
                    if(channel.IsRot)angleError=Math.Max(angleError,RotationError(channel.SampleRot(f),Q(values[slot])));
                    else vectorError=Math.Max(vectorError,Vector3.Distance(channel.SampleVec(f),V(values[slot])));
                }
                foreach(var (hip,knee,ankle,toe,effector) in new[]{(13,14,15,16,16),(17,18,19,20,19)})
                {
                    var p=poses[f];
                    var a=Vector3.Normalize(p[hip].Position-p[knee].Position);
                    var b=Vector3.Normalize(p[ankle].Position-p[knee].Position);
                    minKnee=Math.Min(minKnee,Math.Acos(Math.Clamp(Vector3.Dot(a,b),-1,1))*180/Math.PI);
                    minToe=Math.Min(minToe,p[toe].Position.Y);
                    maximumAnkleTargetError=Math.Max(maximumAnkleTargetError,Vector3.Distance(p[ankle].Position,V(values[effector])));
                }
                if(f>0)
                {
                    rootStep=Math.Max(rootStep,Vector3.Distance(anim.ChannelBySeg(1)!.SampleVec(f-1),anim.ChannelBySeg(1)!.SampleVec(f)));
                    for(int b=0;b<96;b++)allBoneStep=Math.Max(allBoneStep,Vector3.Distance(poses[f][b].Position,poses[f-1][b].Position));
                }
            }
            foreach(var interval in entry.Value.GetProperty("supportIntervals").EnumerateArray())
            {
                int first=interval.GetProperty("first").GetInt32(),last=interval.GetProperty("last").GetInt32();
                int ankle=interval.GetProperty("support").GetString()=="left"?15:19;
                for(int f=first;f<=last;f++)foreach(int b in new[]{ankle,ankle+1})
                {
                    Vector3 d=poses[f][b].Position-poses[first][b].Position;
                    maxSupportSlip=Math.Max(maxSupportSlip,Math.Sqrt(d.X*d.X+d.Z*d.Z));
                    maxSupportVertical=Math.Max(maxSupportVertical,Math.Abs(d.Y));
                }
            }
            foreach(int endpoint in new[]{0,96})
            {
                var frame=frames[endpoint];
                var reference=decode(WriteBody(Enumerable.Repeat(frame,97).ToArray(),types));
                var direct=RoutePose(reference,0,solve);
                foreach(int b in bones)
                {
                    endpointPosition=Math.Max(endpointPosition,Vector3.Distance(poses[endpoint][b].Position,direct[b].Position));
                    endpointRotation=Math.Max(endpointRotation,RotationError(poses[endpoint][b].Rotation,direct[b].Rotation));
                }
            }
            bool passed=angleError<.35 && vectorError<.000002 && endpointPosition<.000002 && endpointRotation<.001
                && maximumAnkleTargetError<.006 && minKnee>35 && maxSupportSlip<.005 && maxSupportVertical<.005;
            metrics[name]=new{passed,frames=anim.FrameCount,samples=frames.Length,bytes=bytes.Length,sha256=Sha(bytes),
                angleErrorDegrees=angleError,vectorErrorMetres=vectorError,maximumAnkleTargetErrorMetres=maximumAnkleTargetError,
                minimumKneeDegrees=minKnee,maximumSupportLateralMetres=maxSupportSlip,maximumSupportVerticalMetres=maxSupportVertical,
                minimumToePivotY=minToe,maximumRootStepMetres=rootStep,maximumBoneStepMetres=allBoneStep,
                endpointPositionErrorMetres=endpointPosition,endpointRotationErrorDegrees=endpointRotation};
            snapshots[name]=poses.Select(p=>p.Select(j=>new[]{j.Position.X,j.Position.Y,j.Position.Z,j.Rotation.X,j.Rotation.Y,j.Rotation.Z,j.Rotation.W}).ToArray()).ToArray();
            if(passed)
            {
                using var stream=File.Open("010040-"+name+".gani.body",FileMode.CreateNew);
                stream.Write(bytes);
            }
            allPassed &= passed;
        }
        using(var stream=File.Open("FORWARD-LEG-READBACK.PRIVATE.json",FileMode.CreateNew))
            JsonSerializer.Serialize(stream,new{status=allPassed?"FORWARD_LEG_CANDIDATES_VERIFIED_OFFLINE":"CANDIDATE_NEEDS_CORRECTION",
                passed=allPassed,principalBones=bones.Length,modelBones=96,roles=metrics,
                supportScope="Decoded ankle/toe pivots and IK targets. Full weighted boot geometry and native floor remain separate.",nativeGameplay=false},Pretty);
        using(var stream=File.Open("FORWARD-LEG-POSES.PRIVATE.json",FileMode.CreateNew))
            JsonSerializer.Serialize(stream,snapshots);
        Console.WriteLine(JsonSerializer.Serialize(metrics));
        return allPassed?0:2;
    }
}