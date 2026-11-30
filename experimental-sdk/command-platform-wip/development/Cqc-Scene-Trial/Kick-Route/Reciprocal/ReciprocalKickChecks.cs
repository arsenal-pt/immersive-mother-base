using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;

static partial class PairCheck
{
    private readonly record struct J(Vector3 P,Quaternion Q);
    private static J[] World(GaniAnimation a,int f,Func<GaniAnimation,int,Matrix4x4[]> solve)
    {
        Quaternion rq=Quaternion.Normalize(a.ChannelBySeg(0)!.SampleRot(f));
        Vector3 rp=a.ChannelBySeg(1)!.SampleVec(f);
        return solve(a,f).Select(m=>new J(Vector3.Transform(m.Translation,rq)+rp,
            Quaternion.Normalize(rq*Quaternion.CreateFromRotationMatrix(m)))).ToArray();
    }
    private static double Compare(J[] a,J[] b,out double degrees)
    {
        degrees=0;double p=0;
        for(int i=0;i<96;i++){p=Math.Max(p,Vector3.Distance(a[i].P,b[i].P));degrees=Math.Max(degrees,RotationError(a[i].Q,b[i].Q));}
        return p;
    }
    private static int CheckReciprocal(JsonElement ctl,GaniSegmentType[] types,int[] principal,
        Func<byte[],GaniAnimation> decode,Func<GaniAnimation,int,Matrix4x4[]> solve)
    {
        var roles=new Dictionary<string,object>();
        var poses=new Dictionary<string,J[][]>();
        var animations=new Dictionary<string,GaniAnimation>();
        bool valid=true;
        foreach(var (section,prefix) in new[]{("swaps","swap_"),("actors","round_"),("cycles","cycle_")})
        foreach(var entry in ctl.GetProperty(section).EnumerateObject())
        {
            string name=prefix+entry.Name;
            var frames=entry.Value.GetProperty("frames").EnumerateArray().ToArray();
            int last=frames.Length-1;
            Expect(last==(section=="swaps"?96:section=="actors"?966:1932),"bounded chronological curve length");
            byte[] body=WriteBody(frames,types);
            var animation=decode(body);animations.Add(name,animation);
            Expect(animation.FrameCount==last && animation.Tracks.Count==18,"decoded native Soldier2 layout");
            var world=new J[last+1][];
            double vectorError=0,rotationError=0,ikError=0,minimumKnee=180,supportXZ=0,supportY=0;
            for(int f=0;f<=last;f++)
            {
                world[f]=World(animation,f,solve);
                Expect(world[f].Length==96,"all 96 stock model bones");
                var controls=frames[f].GetProperty("controls");
                for(int j=0;j<56;j++)
                {
                    var ch=animation.ChannelBySeg(j)!;
                    if(ch.IsRot)rotationError=Math.Max(rotationError,RotationError(ch.SampleRot(f),Q(controls[j])));
                    else vectorError=Math.Max(vectorError,Vector3.Distance(ch.SampleVec(f),V(controls[j])));
                }
                if(section=="swaps")
                foreach(var (hip,knee,ankle,effector) in new[]{(13,14,15,16),(17,18,19,19)})
                {
                    var p=world[f];
                    ikError=Math.Max(ikError,Vector3.Distance(p[ankle].P,V(controls[effector])));
                    minimumKnee=Math.Min(minimumKnee,Math.Acos(Math.Clamp(Vector3.Dot(
                        Vector3.Normalize(p[hip].P-p[knee].P),Vector3.Normalize(p[ankle].P-p[knee].P)),-1,1))*180/Math.PI);
                }
            }
            poses.Add(name,world);
            if(section=="swaps")
            foreach(var interval in entry.Value.GetProperty("supportIntervals").EnumerateArray())
            {
                int first=interval.GetProperty("first").GetInt32(),end=interval.GetProperty("last").GetInt32();
                int ankle=interval.GetProperty("support").GetString()=="left"?15:19;
                for(int f=first;f<=end;f++)foreach(int b in new[]{ankle,ankle+1})
                {
                    var d=world[f][b].P-world[first][b].P;
                    supportXZ=Math.Max(supportXZ,Math.Sqrt(d.X*d.X+d.Z*d.Z));supportY=Math.Max(supportY,Math.Abs(d.Y));
                }
            }
            bool pass=vectorError<.000003 && rotationError<.35 &&
                (section!="swaps" || ikError<.006 && minimumKnee>35 && supportXZ<.005 && supportY<.005);
            valid &= pass;
            roles.Add(name,new{passed=pass,frames=last,samples=frames.Length,bytes=body.Length,sha256=Sha(body),
                peakVectorEncodingError=vectorError,peakRotationEncodingDegrees=rotationError,
                maxAnkleTargetError=ikError,minimumKneeDegrees=minimumKnee,supportLateral=supportXZ,supportVertical=supportY});
            using var output=File.Open("010040-"+name+".gani.body",FileMode.CreateNew);
            output.Write(body);
        }
        var turn=new Quaternion(0,1,0,0);var offset=V(ctl.GetProperty("swapPhysicalCenter"));
        J[] Flip(J[] frame)=>frame.Select(j=>new J(Vector3.Transform(j.P,turn)+offset,Quaternion.Normalize(turn*j.Q))).ToArray();
        var seams=new List<object>();double maxPosition=0,maxDegrees=0;
        void Join(string label,J[] a,J[] b)
        {
            double pos=Compare(a,b,out double deg);maxPosition=Math.Max(maxPosition,pos);maxDegrees=Math.Max(maxDegrees,deg);
            seams.Add(new{label,maximumPosition=pos,maximumDegrees=deg});
        }
        foreach(var (one,two) in new[]{("kick","fall"),("fall","kick")})
        {
            var r=poses["round_"+one];var s=poses["swap_"+one];var cycle=poses["cycle_"+one];
            Join(one+" rise/walkout-to-swap",r[870],s[0]);
            Join(one+" next opposite-role hold",r[966],Flip(poses["round_"+two][0]));
            Join(one+" two-round wrap",cycle[^1],cycle[0]);
            Join(one+" internal same-footprint swap",cycle[966],r[966]);
            double peakP=0,peakR=0;
            for(int f=0;f<=966;f++)
            {
                peakP=Math.Max(peakP,Compare(cycle[f],r[f],out double deg));peakR=Math.Max(peakR,deg);
                peakP=Math.Max(peakP,Compare(cycle[966+f],Flip(poses["round_"+two][f]),out deg));peakR=Math.Max(peakR,deg);
            }
            maxPosition=Math.Max(maxPosition,peakP);maxDegrees=Math.Max(maxDegrees,peakR);
            seams.Add(new{label=one+" complete two-round decoder comparison",maximumPosition=peakP,maximumDegrees=peakR});
        }
        // Every original contact sample remains identical to the previously accepted source body.
        foreach(var (role,pin) in new[]{
            ("kick","732ed476bc51a6832631a27e824271ae8de3c018e12a474cb6601b45223b6fd4"),
            ("fall","7d78757e48f73a80d3e0db973e09e596574f5be1f489662ed6b72b336f5e1f90")})
        {
            var path=ctl.GetProperty("originalContactBodies").GetProperty(role).GetString()!;
            var contact=decode(VerifiedBytes(path,pin));
            double p=0,q=0;
            for(int f=0;f<=73;f++)
            {
                p=Math.Max(p,Compare(poses["round_"+role][135+f],World(contact,f,solve),out double degrees));
                q=Math.Max(q,degrees);
            }
            seams.Add(new{label=role+" original source contact every sample",maximumPosition=p,maximumDegrees=q});
            maxPosition=Math.Max(maxPosition,p);maxDegrees=Math.Max(maxDegrees,q);
        }
        valid &= maxPosition<.00001 && maxDegrees<.001 && principal.Length==53;
        // Compact, replayable 96-bone poses for the complete actual decoded two-round pair.
        using(var stream=File.Open("TWO-ROUND-WORLD.f32",FileMode.CreateNew))
        using(var writer=new BinaryWriter(stream))
        foreach(string role in new[]{"kick","fall"})
        foreach(var frame in poses["cycle_"+role])
        foreach(var j in frame)
        foreach(float f in new[]{j.P.X,j.P.Y,j.P.Z,j.Q.X,j.Q.Y,j.Q.Z,j.Q.W})writer.Write(f);
        var result=new{status=valid?"RECIPROCAL_KICK_TWO_ROUND_DECODED":"CORRECTION_REQUIRED",passed=valid,
            modelBones=96,principalBones=principal.Length,cycleIntervals=1932,roundIntervals=966,roles,seams,
            maxSeamPosition=maxPosition,maxSeamDegrees=maxDegrees,worldBinaryOrder="person,frame,bone,XYZ-XYZW",
            worldBinaryShape=new[]{2,1933,96,7},nativeGameplay=false};
        using(var stream=File.Open("RECIPROCAL-READBACK.PRIVATE.json",FileMode.CreateNew))JsonSerializer.Serialize(stream,result,Pretty);
        Console.WriteLine(JsonSerializer.Serialize(result));
        return valid?0:2;
    }
}