using System.Numerics;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;

internal static partial class CounterTransfer
{
    static readonly int[] Landmarks = {0,2,3,4,6,7,8,10,11,12,13,14,15,16,17,18,19,20};

    sealed record RiseHit(int Ordinal,string Code,int First,int Frames,double RmsMetres,double WorstMetres,
                          double HeadingRadians,double ShiftX,double ShiftZ,double FinalHeight,string BodySHA);

    static (double rms,double worst,double yaw,double dx,double dz) MatchGround(Vector3[] from,Vector3[] to)
    {
        Complex a=0,b=0;
        foreach (int j in Landmarks)
        { a+=new Complex(from[j].X,from[j].Z); b+=new Complex(to[j].X,to[j].Z); }
        a/=Landmarks.Length;b/=Landmarks.Length;
        Complex dot=0;
        foreach (int j in Landmarks)
            dot+=Complex.Conjugate(new Complex(from[j].X,from[j].Z)-a)*(new Complex(to[j].X,to[j].Z)-b);
        if(dot.Magnitude<1e-8) return(double.PositiveInfinity,double.PositiveInfinity,0,0,0);
        Complex turn=dot/dot.Magnitude, shift=b-turn*a;
        double total=0,maximum=0;
        foreach(int j in Landmarks)
        {
            Complex p=turn*new Complex(from[j].X,from[j].Z)+shift-new Complex(to[j].X,to[j].Z);
            double dy=from[j].Y-to[j].Y;
            double length2=p.Magnitude*p.Magnitude+dy*dy;
            total+=length2;maximum=Math.Max(maximum,length2);
        }
        return(Math.Sqrt(total/Landmarks.Length),Math.Sqrt(maximum),-turn.Phase,shift.Real,shift.Imaginary);
    }

    static void FindMountedRecovery(string source,string pair,string bankFile,string inventory)
    {
        var table=Record(Path.Combine(pair,"soldier2-binding","SOLDIER2-BINDING-COMPARISON.PRIVATE.json"),
                         "667c057c64f12633ab47ceeb9d2952ee626a77c05cff7530c5c3510232f46ffc");
        var bank=ReadPinned(bankFile,"aa2204f1e453fcde568460a676c8cb44129a66177393d2cc8ef9f81834ef77cf");
        var layout=Layout.Read(bank,table.GetProperty("commonInfoNodes")[0].GetProperty("offset").GetInt32());
        var model=Skeleton(Record(Path.Combine(pair,"DDS3-RIG-JOIN.PRIVATE.json"),
                     "d4f92e666997e888fa4605fa786c456adc8c884e8b89d9189ec5048725b369b6"),96);
        var rig=FrigFile.Parse(ReadPinned(Path.Combine(source,"player2-rig-index-check","human_finger.frig"),
                              "634c585c6b04c8d3b6118e72c4f4112c3385e927132977c96295095c5ff9d183"));
        var helpers=SoldierHelpers(pair).Operators;
        int[] indices=model.Bones.Select(b=>b.NameIndex).ToArray();
        var drives=rig.ResolveBoneDrives(model.Names,indices,18,out int bound);
        var ik=rig.ResolveIkJobs(model.Names,indices,18);
        Require(bound==53 && ik.Count==4,"Complete DD binding");
        Vector3[] Position(GaniAnimation clip,int t)
        {
            var q=Quaternion.Normalize(clip.ChannelBySeg(0)!.SampleRot(t));var off=clip.ChannelBySeg(1)!.SampleVec(t);
            AnimSkinner.BuildPalette(model,clip,t,drives,ikJobs:ik,frig:rig,helpBones:helpers);
            return AnimSkinner.LastAnimWorld!.Select(x=>Vector3.Transform(x.Translation,q)+off).ToArray();
        }
        var original=ReadPinned(Path.Combine(source,"stock-counter-pose-check","soldier.gani"),
                                "79455e7e3bb927d11511cbd70c8537b4a65b9f80d0e17f493e8695190e3f6c6e");
        var originalClip=layout.Decode(original);
        var target=Position(originalClip,originalClip.FrameCount);
        var manifest=JsonDocument.Parse(File.ReadAllBytes(inventory)).RootElement;
        var entries=manifest.GetProperty("entries").EnumerateArray().ToArray();
        Require(entries.Length==1353,"Stock mount inventory");
        var hits=new List<RiseHit>(); var excluded=new Dictionary<string,int>();
        var errors=new List<object>();
        void Skip(string key) {excluded.TryGetValue(key,out var n);excluded[key]=n+1;}
        byte[] Body(JsonElement row) => bank.AsSpan(row.GetProperty("offset").GetInt32(),row.GetProperty("length").GetInt32()).ToArray();
        foreach(var row in entries)
        {
            int ordinal=row.GetProperty("ordinal").GetInt32();
            try
            {
                byte[] raw=Body(row);
                var clip=layout.Decode(raw); int n=clip.FrameCount;
                if(n<6 || clip.ChannelBySeg(0)==null || clip.ChannelBySeg(1)==null){Skip("no usable body root or too short");continue;}
                var last=Position(clip,n);
                if(last[0].Y<.72 || last[3].Y-last[0].Y<.24){Skip("does not finish upright");continue;}
                var score=double.PositiveInfinity;RiseHit? hit=null;
                void Test(int f)
                {
                    var pose=Position(clip,f);
                    if(pose[0].Y>.38)return;
                    var m=MatchGround(pose,target);
                    if(m.rms>=score)return;
                    score=m.rms;
                    hit=new(ordinal,row.GetProperty("code").GetString()!,f,n,m.rms,m.worst,m.yaw,m.dx,m.dz,last[0].Y,
                            Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(raw)).ToLowerInvariant());
                }
                // A sampled low posture is a candidate, not proof of a get-up.
                int half=n/2, stride=Math.Max(1,n/16);
                foreach(int f in Enumerable.Range(0,9).Select(i=>Math.Min(half,i*stride)).Distinct())Test(f);
                if(hit==null){Skip("no early near-floor posture at sampled instants");continue;}
                int best=hit.First;
                for(int f=Math.Max(0,best-stride); f<=Math.Min(half,best+stride); f++)Test(f);
                hits.Add(hit!);
            }
            catch(Exception ex) when(ex is not OutOfMemoryException && ex is not OperationCanceledException)
            {
                errors.Add(new{ordinal,reason=ex.GetType().Name});
            }
        }
        hits=hits.OrderBy(x=>x.RmsMetres).ToList();
        foreach(var hit in hits.Take(8))
        {
            var row=entries[hit.Ordinal];
            Require(row.GetProperty("ordinal").GetInt32()==hit.Ordinal,"Ordinals");
            var clip=layout.Decode(Body(row));
            Solve($"rise-candidate-{hit.Ordinal}",model,clip,rig,helpers,null,false);
        }
        Require(hits.Count+errors.Count+excluded.Values.Sum()==entries.Length,"Input accounting");
        using var output=File.Open("MOUNTED-RECOVERY-SCREEN.PRIVATE.json",FileMode.CreateNew,FileAccess.Write);
        JsonSerializer.Serialize(output,new{stockRows=entries.Length,excluded,errors,hits,
            constraints="Ground candidate to standing final pose; one constant horizontal placement, no vertical shift.",
            sparseSearch=true,nativeGameplay=false},new JsonSerializerOptions{WriteIndented=true});
        Console.WriteLine($"{hits.Count} floor-to-upright candidates; {errors.Count} unsupported");
        foreach(var x in hits.Take(8))Console.WriteLine($"{x.Ordinal} {x.Code} {x.First}/{x.Frames} rms {x.RmsMetres:F4} m, worst {x.WorstMetres:F4} m");
    }
}
