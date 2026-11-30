using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;

static partial class PairCheck
{
    private readonly record struct Joint(Vector3 Position, Quaternion Rotation);
    private static readonly Quaternion Turn = new(0,1,0,0);
    private static double XZ(Vector3 vector) => Math.Sqrt(vector.X*vector.X + vector.Z*vector.Z);
    private static double Bend(Vector3 a, Vector3 b, Vector3 c)
    {
        return Math.Acos(Math.Clamp(Vector3.Dot(Vector3.Normalize(a-b),Vector3.Normalize(c-b)),-1,1))*180/Math.PI;
    }
    private static Joint[] InWorld(GaniAnimation ani, int frame, Func<GaniAnimation,int,Matrix4x4[]> solve)
    {
        Quaternion root=Quaternion.Normalize(ani.ChannelBySeg(0)!.SampleRot(frame));
        Vector3 origin=ani.ChannelBySeg(1)!.SampleVec(frame);
        return solve(ani,frame).Select(m => new Joint(Vector3.Transform(m.Translation,root)+origin,
            Quaternion.Normalize(root*Quaternion.CreateFromRotationMatrix(m)))).ToArray();
    }
    private static float[] Raw(Joint j) => new[]{j.Position.X,j.Position.Y,j.Position.Z,j.Rotation.X,j.Rotation.Y,j.Rotation.Z,j.Rotation.W};
    private static int CheckReturn(string[] args, JsonElement ctl, GaniSegmentType[] types, int[] bones,
        Func<byte[],GaniAnimation> decode, Func<GaniAnimation,int,Matrix4x4[]> solve)
    {
        Vector3 offset=V(ctl.GetProperty("nextAnchorOffset"));
        var metrics=new Dictionary<string,object>();
        var poses=new Dictionary<string,float[][][]>();
        var bodies=new Dictionary<string,byte[]>();
        var pairPositions=new List<Joint[][]>();
        bool passed=true;
        foreach(var (name,prior,next,pHash,nHash) in new[]{
            ("return_stagger","stagger","recoil","1995dee0a25451d27d3e82e1a23a36e2883ae521ea1bcdc80e78caf404f67e76","f54c1f100dd99cab802e5f9fef5682c26fd9c76680ff20ad27091a5ce4abe701"),
            ("return_counter","counter","punch","aa76c1db5e591f0e402f5b5c0a37ee4429088915cb415689b4011cb0f710b836","97160e8106e2fbc9a71e35111f9d38d2111a003552685c1a2ffdf1fb958340cd")})
        {
            var previous=decode(VerifiedBytes(Path.Combine(args[2],"010040-"+prior+".gani.body"),pHash));
            var following=decode(VerifiedBytes(Path.Combine(args[1],"010040-"+next+".gani.body"),nHash));
            var role=ctl.GetProperty("actors").GetProperty(name);
            var frames=role.GetProperty("frames").EnumerateArray().ToArray();
            var bytes=WriteBody(frames,types);var anim=decode(bytes);
            Expect(anim.FrameCount==96 && frames.Length==97 && anim.Tracks.Count==18,"two independent complete resets");
            double channelPos=0,channelRot=0,ankleError=0,minKnee=180,maxKnee=0,minToe=1,midTorsoTilt=0;
            var world=new Joint[frames.Length][];
            for(int f=0;f<frames.Length;f++)
            {
                world[f]=InWorld(anim,f,solve);
                if (f>=32 && f<=64) {
                    Vector3 spine=world[f][3].Position-world[f][0].Position;
                    midTorsoTilt=Math.Max(midTorsoTilt,Math.Atan2(XZ(spine),spine.Y)*180/Math.PI);
                }
                var controls=frames[f].GetProperty("controls");
                for(int j=0;j<56;j++)
                {
                    var channel=anim.ChannelBySeg(j)!;
                    if(channel.IsRot)channelRot=Math.Max(channelRot,RotationError(Q(controls[j]),channel.SampleRot(f)));
                    else channelPos=Math.Max(channelPos,Vector3.Distance(V(controls[j]),channel.SampleVec(f)));
                }
                foreach(var (hip,knee,ankle,toe,effector) in new[]{(13,14,15,16,16),(17,18,19,20,19)})
                {
                    var pose=world[f];
                    double bend=Bend(pose[hip].Position,pose[knee].Position,pose[ankle].Position);
                    minKnee=Math.Min(minKnee,bend);maxKnee=Math.Max(maxKnee,bend);
                    minToe=Math.Min(minToe,pose[toe].Position.Y);
                    ankleError=Math.Max(ankleError,Vector3.Distance(pose[ankle].Position,V(controls[effector])));
                }
            }
            var begin=InWorld(previous,previous.FrameCount,solve);
            var end=InWorld(following,0,solve).Select(j=>new Joint(Vector3.Transform(j.Position,Turn)+offset,
                Quaternion.Normalize(Turn*j.Rotation))).ToArray();
            double startP=0,startR=0,endP=0,endR=0,plantSlip=0,plantHeight=0,plantAngle=0;
            foreach(int i in bones)
            {
                startP=Math.Max(startP,Vector3.Distance(world[0][i].Position,begin[i].Position));
                startR=Math.Max(startR,RotationError(world[0][i].Rotation,begin[i].Rotation));
                endP=Math.Max(endP,Vector3.Distance(world[^1][i].Position,end[i].Position));
                endR=Math.Max(endR,RotationError(world[^1][i].Rotation,end[i].Rotation));
            }
            foreach(var interval in role.GetProperty("supportIntervals").EnumerateArray())
            {
                int start=interval.GetProperty("first").GetInt32(),last=interval.GetProperty("last").GetInt32();
                int ankle=interval.GetProperty("support").GetString()=="left"?15:19;
                for(int f=start;f<=last;f++)
                {
                    foreach(int bone in new[]{ankle,ankle+1})
                    {
                        var delta=world[f][bone].Position-world[start][bone].Position;
                        plantSlip=Math.Max(plantSlip,XZ(delta));plantHeight=Math.Max(plantHeight,Math.Abs(delta.Y));
                        plantAngle=Math.Max(plantAngle,RotationError(world[f][bone].Rotation,world[start][bone].Rotation));
                    }
                }
            }
            poses[name]=world.Select(frame=>frame.Select(Raw).ToArray()).ToArray();
            pairPositions.Add(world);
            bool ok=channelRot<.35 && channelPos<.000002 && startP<.002 && endP<.002 && startR<.35 && endR<.35
                && midTorsoTilt<20 && ankleError<.006 && plantSlip<.005 && plantHeight<.005 && plantAngle<.6 && minToe>=-.015 && minKnee>45;
            metrics[name]= new{ok,frames=anim.FrameCount,bytes=bytes.Length,sha256=Sha(bytes),channelPos,channelRot,
                previousEndPosition=startP,previousEndDegrees=startR,nextOpeningPosition=endP,nextOpeningDegrees=endR,
                maximumAnkleTargetError=ankleError,maximumSupportHorizontalSlip=plantSlip,maximumSupportHeightChange=plantHeight,
                maximumSupportAngularChange=plantAngle,maximumMiddleThirdTorsoInclinationDegrees=midTorsoTilt,minimumToeHeight=minToe,minimumKneeDegrees=minKnee,maximumKneeDegrees=maxKnee,
                steps=role.GetProperty("steps").GetInt32()};
            bodies[name]=bytes;passed &= ok;
        }
        double hipSpacing=Enumerable.Range(0,97).Min(i=>XZ(pairPositions[0][i][0].Position-pairPositions[1][i][0].Position));
        passed &= hipSpacing>.45;
        var result=new{status=passed?"DECODED_RETURN_CONTROLS_VERIFIED":"RETURN_NEEDS_CORRECTION",
            passed,minimumPairPelvisHorizontalSpacing=hipSpacing,samplesPerRole=97,primaryBones=bones.Length,roles=metrics,
            nativeGameplay=false,fullMeshReview="separate"};
        using(var path=File.Open("RETURN-READBACK.PRIVATE.json",FileMode.CreateNew))
            JsonSerializer.Serialize(path,result,Pretty);
        using(var path=File.Open("RETURN-POSES.PRIVATE.json",FileMode.CreateNew))
            JsonSerializer.Serialize(path,poses);
        if(passed)foreach(var (name,bytes) in bodies)
        {
            using var file=File.Open("010040-"+name+".gani.body",FileMode.CreateNew);file.Write(bytes);
        }
        Console.WriteLine(JsonSerializer.Serialize(result));return passed?0:2;
    }
}
