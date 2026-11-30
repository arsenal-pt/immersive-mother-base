using System.Numerics;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;

internal static class VerifyLocalPhasesCli
{
    static int Main(string[] args)
    {
        try { CounterTransfer.VerifyLocalPhases(args); return 0; }
        catch (Exception e) { Console.Error.WriteLine(e); return 1; }
    }
}

internal static partial class CounterTransfer
{
    static RiseJoint[] IntoScene(RiseJoint[] poses, Vector3 origin, Quaternion yaw)
    {
        return poses.Select(j=>new RiseJoint(Vector3.Transform(j.P,yaw)+origin,
            Quaternion.Normalize(yaw*j.Q))).ToArray();
    }

    static void Delta(RiseJoint[] a, RiseJoint[] b, ref double distanceMm, ref double angle)
    {
        Require(a.Length==96 && b.Length==96,"Complete ordinary DD skeleton");
        for(int i=0;i<a.Length;i++)
        {
            distanceMm=Math.Max(distanceMm,1000.0*Vector3.Distance(a[i].P,b[i].P));
            angle=Math.Max(angle,OrientationError(a[i].Q,b[i].Q));
        }
    }

    public static void VerifyLocalPhases(string[] args)
    {
        Require(args.Length==5,"Expected packed phases folder, DD model folder, FRIG, source MTAR and shoe weights");
        var folder=args[0]; var pair=args[1];
        var coordinateReport=JsonDocument.Parse(File.ReadAllBytes(Path.Combine(folder,"PACKED-LOCAL-COORDINATES.PRIVATE.json"))).RootElement;
        Require(coordinateReport.GetProperty("frameKind").GetString()=="section","Selected phase-local output");
        var sources=JsonDocument.Parse(File.ReadAllBytes(Path.Combine(folder,"SOURCES.PRIVATE.json"))).RootElement
            .EnumerateArray().ToDictionary(x=>x.GetProperty("name").GetString()!);
        var bank=ReadPinned(args[3],"aa2204f1e453fcde568460a676c8cb44129a66177393d2cc8ef9f81834ef77cf");
        var info=Record(Path.Combine(pair,"soldier2-binding/SOLDIER2-BINDING-COMPARISON.PRIVATE.json"),
            "667c057c64f12633ab47ceeb9d2952ee626a77c05cff7530c5c3510232f46ffc");
        var layout=Layout.Read(bank,info.GetProperty("commonInfoNodes")[0].GetProperty("offset").GetInt32());
        var model=Skeleton(Record(Path.Combine(pair,"DDS3-RIG-JOIN.PRIVATE.json"),
            "d4f92e666997e888fa4605fa786c456adc8c884e8b89d9189ec5048725b369b6"),96);
        var rig=FrigFile.Parse(ReadPinned(args[2],"634c585c6b04c8d3b6118e72c4f4112c3385e927132977c96295095c5ff9d183"));
        var ids=model.Bones.Select(b=>b.NameIndex).ToArray();
        var drives=rig.ResolveBoneDrives(model.Names,ids,18,out int mapped);
        var ik=rig.ResolveIkJobs(model.Names,ids,18); var helpers=SoldierHelpers(pair).Operators;
        Require(mapped==53 && ik.Count==4 && helpers.Count==27,"Retained DD drives, IK jobs and twist helpers");
        var weights=JsonDocument.Parse(File.ReadAllBytes(args[4])).RootElement;
        Require(weights.GetProperty("bodySha").GetString()=="284f02d73a6f8ed4aa51ed28655edbe5e8b1c49f7992dd8bc8d17b3ba2bebcb0",
            "Ordinary DD body shoe weights");
        var shoes=new[]{"left","right"}.Select(side=>weights.GetProperty("feet").GetProperty(side)
            .EnumerateArray().Select(v=>v.EnumerateArray().Select(i=>new SkinWeight(i.GetProperty("bone").GetInt32(),
                i.GetProperty("weight").GetSingle(),StepVec(i.GetProperty("local")))).ToArray()).ToArray()).ToArray();
        Require(shoes.All(x=>x.Length==142),"Both complete shoe soles");
        RiseJoint[] Pose(GaniAnimation clip,float t)
        {
            AnimSkinner.BuildPalette(model,clip,t,drives,ikJobs:ik,frig:rig,helpBones:helpers);
            var q=Quaternion.Normalize(clip.ChannelBySeg(0)!.SampleRot(t));
            var root=clip.ChannelBySeg(1)!.SampleVec(t);
            return AnimSkinner.LastAnimWorld!.Select(m=>new RiseJoint(Vector3.Transform(m.Translation,q)+root,
                Quaternion.Normalize(q*Quaternion.CreateFromRotationMatrix(m)))).ToArray();
        }
        var results=new List<object>();
        var poses=new Dictionary<string,(RiseJoint[] first,RiseJoint[] last)>();
        var origins=new Dictionary<string,Vector3>();
        int totalSamples=0;
        double worstCurve=0,worstOrientation=0,worstSole=0,worstEntry=0;
        foreach(var row in coordinateReport.GetProperty("results").EnumerateArray())
        {
            var name=row.GetProperty("name").GetString()!;
            var refRow=sources[name];
            var old=layout.Decode(ReadPinned(refRow.GetProperty("path").GetString()!,refRow.GetProperty("sha256").GetString()!));
            string newSha=row.GetProperty("sha256").GetString()!;
            var actual=layout.Decode(ReadPinned(Path.Combine(folder,row.GetProperty("file").GetString()!),newSha));
            var frame=StepVec(row.GetProperty("actor"));
            var yaw=Quaternion.CreateFromAxisAngle(Vector3.UnitY,row.GetProperty("actorYawRadians").GetSingle());
            int n=old.FrameCount;
            Require(n==actual.FrameCount && n==row.GetProperty("intervals").GetInt32(),"Motion duration");
            var start=actual.ChannelBySeg(1)!.SampleVec(0);
            var facing=Vector3.Transform(Vector3.UnitZ,actual.ChannelBySeg(0)!.SampleRot(0));
            double entryError=1000*Math.Sqrt(start.X*start.X+start.Z*start.Z);
            double entryYawDegrees=Math.Atan2(facing.X,facing.Z)*180/Math.PI;
            double distanceMm=0,angle=0,soleErrorMm=0;
            RiseJoint[] first=Array.Empty<RiseJoint>(),last=Array.Empty<RiseJoint>();
            for(int s=0;s<=n*4;s++)
            {
                float t=s*.25f;
                var baseline=Pose(old,t); var restored=IntoScene(Pose(actual,t),frame,yaw);
                Delta(baseline,restored,ref distanceMm,ref angle);
                foreach(var shoe in shoes)
                {
                    var a=SkinSole(shoe,baseline); var b=SkinSole(shoe,restored);
                    for(int i=0;i<a.Length;i++) soleErrorMm=Math.Max(soleErrorMm,1000.0*Vector3.Distance(a[i],b[i]));
                }
                if(s==0) first=restored;
                if(s==4*n) last=restored;
            }
            poses.Add(name,(first,last)); origins[name]=frame;
            totalSamples+=4*n+1; worstCurve=Math.Max(worstCurve,distanceMm);
            worstOrientation=Math.Max(worstOrientation,angle); worstSole=Math.Max(worstSole,soleErrorMm);
            worstEntry=Math.Max(worstEntry,entryError);
            results.Add(new{name,intervals=n,sha256=newSha,samples=4*n+1,entryHorizontalMm=entryError,entryYawDegrees,
                allBoneErrorMm=distanceMm,allBoneOrientationDegrees=angle,weightedSoleErrorMm=soleErrorMm});
        }
        var pivot=origins["ddwalk_counter"]+origins["ddwalk_fall"];
        var halfTurn=new Quaternion(0,1,0,0);
        var seams=new List<object>(); double maxJoin=0,maxSwap=0;
        void Join(string a,string b,bool swap)
        {
            var left=poses["ddwalk_"+a].last; var right=poses["ddwalk_"+b].first;
            if(swap) right=IntoScene(right,pivot,halfTurn);
            double p=0,q=0; Delta(left,right,ref p,ref q);
            seams.Add(new{from=a,to=b,swapsPhysicalRole=swap,maxBoneMm=p,maxOrientationDegrees=q});
            maxJoin=Math.Max(maxJoin,p); if(swap) maxSwap=Math.Max(maxSwap,p);
        }
        Join("ready_lead","counter",false); Join("counter","watch_a",false);
        Join("watch_a","watch_b",false); Join("watch_b","step_lead",false);
        Join("step_lead","fall",true); Join("ready_partner","fall",false);
        Join("fall","recover_a",false); Join("recover_a","recover_b",false);
        Join("recover_b","step_partner",false); Join("step_partner","counter",true);
        SaveStepRecord("REOPENED-PHASE-SKELETONS.PRIVATE.json",new{results,seams,totalSamples,verifiedBones=96,
            weightedVerticesPerSole=142,worstRestoredBoneMm=worstCurve,worstRestoredOrientationDegrees=worstOrientation,
            worstWeightedSoleMm=worstSole,worstHorizontalEntryMm=worstEntry,largestActionJoinMm=maxJoin,
            roleSwapMaxBoneMm=maxSwap,wrongMarkPelvisJumpMm=Vector3.Distance(origins["ddwalk_counter"],origins["ddwalk_fall"])*1000,
            newAssetSource="Ten paths reopened from staged GANI files",gameplay=false,installed=false});
        Console.WriteLine($"source samples {totalSamples}; bone {worstCurve:F5} mm, rotation {worstOrientation:F5} degrees, sole {worstSole:F5} mm, swap {maxSwap:F5} mm, actions {maxJoin:F5} mm");
    }
}
