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
    private static int CheckPhases(JsonElement ctl,GaniSegmentType[] types,int[] principal,
        Func<byte[],GaniAnimation> decode,Func<GaniAnimation,int,Matrix4x4[]> solve)
    {
        var resultRows=new List<object>();var seams=new List<object>();
        var rounds=new Dictionary<string,List<J[]>>{{"kick",new()},{"fall",new()}};
        bool valid=principal.Length==53;double maxP=0,maxQ=0;
        void Join(string label,J[] a,J[] b) {double p=Compare(a,b,out double q);maxP=Math.Max(maxP,p);maxQ=Math.Max(maxQ,q);seams.Add(new{label,position=p,degrees=q});}
        foreach(var phase in ctl.GetProperty("phases").EnumerateArray())
        foreach(string role in new[]{"kick","fall"})
        {
            int first=phase.GetProperty("first").GetInt32(),last=phase.GetProperty("last").GetInt32();
            var frames=phase.GetProperty("actors").GetProperty(role).GetProperty("frames").EnumerateArray().ToArray();
            Expect(frames.Length==last-first+1 && last-first<=318,"finite under-deadline phase");
            var body=WriteBody(frames,types);var ani=decode(body);Expect(ani.FrameCount==last-first && ani.Tracks.Count==18,"native phase layout");
            var poses=new List<J[]>();double ve=0,qe=0;
            for(int f=0;f<frames.Length;f++){
                var world=World(ani,f,solve);Expect(world.Length==96,"96 bones");poses.Add(world);
                var controls=frames[f].GetProperty("controls");
                for(int j=0;j<56;j++){var ch=ani.ChannelBySeg(j)!;
                    if(ch.IsRot)qe=Math.Max(qe,RotationError(ch.SampleRot(f),Q(controls[j])));
                    else ve=Math.Max(ve,Vector3.Distance(ch.SampleVec(f),V(controls[j])));}
            }
            var r=rounds[role];if(r.Count>0)Join(role+" phase "+phase.GetProperty("index").GetInt32(),r[^1],poses[0]);
            r.AddRange(poses.Skip(r.Count==0?0:1));
            valid &= ve<.000003 && qe<.35;
            string name="010040-"+role+"_phase"+phase.GetProperty("index").GetInt32()+".gani.body";
            using(var stream=File.Open(name,FileMode.CreateNew))stream.Write(body);
            resultRows.Add(new{name,first,last,frames=last-first,bytes=body.Length,sha256=Sha(body),vectorError=ve,rotationErrorDegrees=qe});
        }
        Expect(rounds.Values.All(x=>x.Count==967),"joined full round");
        var oracle=ctl.GetProperty("phaseOracle");byte[] raw=VerifiedBytes(oracle.GetProperty("path").GetString()!,oracle.GetProperty("sha256").GetString()!);
        Expect(raw.Length==2*1933*96*7*4,"oracle extent");
        J[] Old(int actor,int frame){var row=new J[96];for(int b=0;b<96;b++){
            int o=((actor*1933+frame)*96+b)*28;
            float F(int k)=>BitConverter.ToSingle(raw,o+k*4);
            row[b]=new(new(F(0),F(1),F(2)),new(F(3),F(4),F(5),F(6)));
        }return row;}
        var cuts=new[]{318,574,719};double unchangedP=0,unchangedQ=0;
        foreach(var (role,actor) in new[]{("kick",0),("fall",1)})
        for(int f=0;f<=966;f++)if(!cuts.Any(c=>Math.Abs(f-c)<8)){
            unchangedP=Math.Max(unchangedP,Compare(rounds[role][f],Old(actor,f),out double q));unchangedQ=Math.Max(unchangedQ,q);
        }
        valid &= unchangedP<.000002 && unchangedQ<.0005;
        foreach(var (role,pin) in new[]{("kick","732ed476bc51a6832631a27e824271ae8de3c018e12a474cb6601b45223b6fd4"),("fall","7d78757e48f73a80d3e0db973e09e596574f5be1f489662ed6b72b336f5e1f90")}){
            var src=decode(VerifiedBytes(ctl.GetProperty("originalContactBodies").GetProperty(role).GetString()!,pin));
            for(int f=0;f<=73;f++)Join(role+" original contact "+f,rounds[role][135+f],World(src,f,solve));
        }
        var turn=new Quaternion(0,1,0,0);var offset=V(ctl.GetProperty("swapPhysicalCenter"));
        J[] Flip(J[] row)=>row.Select(x=>new J(Vector3.Transform(x.P,turn)+offset,Quaternion.Normalize(turn*x.Q))).ToArray();
        foreach(var (one,two) in new[]{("kick","fall"),("fall","kick")}){Join(one+" role swap",rounds[one][966],Flip(rounds[two][0]));Join(one+" two-round wrap",Flip(rounds[two][966]),rounds[one][0]);}
        using(var stream=File.Open("TWO-ROUND-WORLD.f32",FileMode.CreateNew))
        using(var writer=new BinaryWriter(stream))
        foreach(var (one,two) in new[]{("kick","fall"),("fall","kick")})
        foreach(var row in rounds[one].Concat(rounds[two].Skip(1).Select(Flip)))
        foreach(var j in row)foreach(float v in new[]{j.P.X,j.P.Y,j.P.Z,j.Q.X,j.Q.Y,j.Q.Z,j.Q.W})writer.Write(v);
        valid &= maxP<.000002 && maxQ<.0005;
        var result=new{status=valid?"FOUR_NATIVE_PHASE_PAIRS_DECODED":"CORRECTION_REQUIRED",passed=valid,
            phases=resultRows,seams,maximumJoinMetres=maxP,maximumJoinDegrees=maxQ,unchangedOutsideEasePosition=unchangedP,
            unchangedOutsideEaseDegrees=unchangedQ,roundIntervals=966,cycleIntervals=1932,unchangedDeadlineSeconds=12,
            minimumNominalMarginSeconds=1.4,nativeGameplay=false};
        using(var stream=File.Open("PHASE-READBACK.PRIVATE.json",FileMode.CreateNew))JsonSerializer.Serialize(stream,result,Pretty);
        Console.WriteLine(JsonSerializer.Serialize(result));return valid?0:2;
    }
}
