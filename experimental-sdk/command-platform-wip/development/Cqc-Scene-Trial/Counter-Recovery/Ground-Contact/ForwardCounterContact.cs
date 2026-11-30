using System.Numerics;
using System.Security.Cryptography;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;

internal static class ForwardContactCli
{
    static void Main(string[] args) => CounterTransfer.ForwardContact(args);
}

internal static partial class CounterTransfer
{
    readonly record struct SkinWeight(int Bone, float Weight, Vector3 Local);

    static Vector3[] SkinSole(SkinWeight[][] shoe, RiseJoint[] body)
    {
        var vertices=new Vector3[shoe.Length];
        for(int v=0;v<shoe.Length;v++)
            foreach(var influence in shoe[v])
            {
                var joint=body[influence.Bone];
                vertices[v]+=influence.Weight*(Vector3.Transform(influence.Local,joint.Q)+joint.P);
            }
        return vertices;
    }

    static void ReplaceAnkleSamples(GaniChannel channel, Vector3[] positions)
    {
        channel.IsStatic=false;
        channel.IsHermite=false;
        channel.FrameScale=1;
        channel.VecKeys=positions;
        channel.Durations=Enumerable.Repeat(1f,positions.Length-1).ToArray();
        channel.InvDur=Enumerable.Repeat(1f,positions.Length-1).ToArray();
    }

    static float SegmentGap(Vector3 p0,Vector3 p1,Vector3 q0,Vector3 q1)
    {
        var u=p1-p0; var v=q1-q0; var w=p0-q0;
        float a=u.LengthSquared(), b=Vector3.Dot(u,v), c=v.LengthSquared();
        float d=Vector3.Dot(u,w), e=Vector3.Dot(v,w), det=a*c-b*b;
        float s=det>1e-8f?Math.Clamp((b*e-c*d)/det,0,1):0;
        float t=(b*s+e)/c;
        if(t<0){t=0;s=Math.Clamp(-d/a,0,1);}
        if(t>1){t=1;s=Math.Clamp((b-d)/a,0,1);}
        return Vector3.Distance(p0+s*u,q0+t*v);
    }

    public static void ForwardContact(string[] args)
    {
        string work=args[0],source=args[1],pair=args[2],bankFile=args[3],weightPath=args[4],baseline=args[5];
        var weights=JsonDocument.Parse(File.ReadAllBytes(weightPath)).RootElement;
        Require(weights.GetProperty("bodySha").GetString()=="284f02d73a6f8ed4aa51ed28655edbe5e8b1c49f7992dd8bc8d17b3ba2bebcb0","Stock ordinary soldier shoe weights");
        var shoes=new[]{"left","right"}.Select(side=>weights.GetProperty("feet").GetProperty(side).EnumerateArray().Select(v=>
            v.EnumerateArray().Select(i=>new SkinWeight(i.GetProperty("bone").GetInt32(),i.GetProperty("weight").GetSingle(),
                                                    StepVec(i.GetProperty("local")))).ToArray()).ToArray()).ToArray();
        Require(shoes.All(shoe=>shoe.Length==142 && shoe.All(v=>Math.Abs(v.Sum(i=>i.Weight)-1)<1e-5)),"Two complete weighted feet");
        var bank=ReadPinned(bankFile,"aa2204f1e453fcde568460a676c8cb44129a66177393d2cc8ef9f81834ef77cf");
        var layoutInfo=Record(Path.Combine(pair,"soldier2-binding","SOLDIER2-BINDING-COMPARISON.PRIVATE.json"),"667c057c64f12633ab47ceeb9d2952ee626a77c05cff7530c5c3510232f46ffc");
        var layout=Layout.Read(bank,layoutInfo.GetProperty("commonInfoNodes")[0].GetProperty("offset").GetInt32());
        var model=Skeleton(Record(Path.Combine(pair,"DDS3-RIG-JOIN.PRIVATE.json"),"d4f92e666997e888fa4605fa786c456adc8c884e8b89d9189ec5048725b369b6"),96);
        var rig=FrigFile.Parse(ReadPinned(Path.Combine(source,"player2-rig-index-check","human_finger.frig"),"634c585c6b04c8d3b6118e72c4f4112c3385e927132977c96295095c5ff9d183"));
        var indices=model.Bones.Select(b=>b.NameIndex).ToArray();
        var drives=rig.ResolveBoneDrives(model.Names,indices,18,out int mapped);
        var ik=rig.ResolveIkJobs(model.Names,indices,18);
        var helpers=SoldierHelpers(pair).Operators;
        Require(mapped==53 && ik.Count==4 && helpers.Count==27,"Actual target rig");
        RiseJoint[] Pose(GaniAnimation clip,float t)
        {
            AnimSkinner.BuildPalette(model,clip,t,drives,ikJobs:ik,frig:rig,helpBones:helpers);
            var heading=Quaternion.Normalize(clip.ChannelBySeg(0)!.SampleRot(t)); var root=clip.ChannelBySeg(1)!.SampleVec(t);
            return AnimSkinner.LastAnimWorld!.Select(m=>new RiseJoint(Vector3.Transform(m.Translation,heading)+root,
                Quaternion.Normalize(heading*Quaternion.CreateFromRotationMatrix(m)))).ToArray();
        }
        var stock=Path.Combine(source,"stock-counter-pose-check");
        var rise=Path.Combine(work,"authored-rise");var steps=Path.Combine(work,"role-steps");
        var clips=new[]{
            ("counter",Path.Combine(stock,"player.gani"),"8a983053f1bf9e1b7021fcc5b6c5d7e80e5107b9d10e4a7b0b322c17a7bc45f6"),
            ("fall",Path.Combine(stock,"soldier.gani"),"79455e7e3bb927d11511cbd70c8537b4a65b9f80d0e17f493e8695190e3f6c6e"),
            ("recover_a",Path.Combine(rise,"dd-counter-settle-and-rise.gani.body"),"111fa406f30ea62814c2468446569b859d751ae5ddf410bf4c22762deaa2827e"),
            ("recover_b",Path.Combine(rise,"dd-counter-rise-and-ready.gani.body"),"b23788ebd0962824f37498272545d406b35301a7a2de6fd91637aa782f8a3341"),
            ("step_counter",Path.Combine(steps,"dd-counter-step-counter.gani.body"),"886b17764724a67b6ec57e549bcea4f1c9bbc840942b404f60d6d42fb8dd528e"),
            ("step_risen",Path.Combine(steps,"dd-counter-step-risen.gani.body"),"1a94d47168e5c4988b35345f91fb83a3638a1d7c1c45ad0e4f46a5f67b7c1580")};
        var outputs=new Dictionary<string,object>();
        var endpoints=new Dictionary<string,(RiseJoint[] first,RiseJoint[] last)>();
        var maxUpper=new RiseError(); var all=Enumerable.Range(0,96).ToArray();
        var turn=new Quaternion(0,1,0,0);
        var stepInfo=JsonDocument.Parse(File.ReadAllBytes(Path.Combine(steps,"STEP-CONTROLS.PRIVATE.json"))).RootElement;
        var shift=StepVec(stepInfo.GetProperty("mirroredStationTranslation"));
        foreach(var (name,file,sha) in clips)
        {
            var raw=ReadPinned(file,sha);
            var original=layout.Decode(raw);
            var fitted=layout.Decode(raw);
            var firstFit=layout.Decode(File.ReadAllBytes(Path.Combine(baseline,"dd-ground-"+name+".gani.body")));
            int originalFrames=original.FrameCount;
            Require(firstFit.FrameCount==originalFrames,"Existing integer-sample foot fit");
            var extra=new Dictionary<int,float>();
            // Insert a forward source pose only where a linear contact transition makes a perceptible
            // inter-frame gap. All source sample positions, including the two action ends, are retained.
            for(int f=0;f<originalFrames;f++)
            {
                float worst=.0035f;
                for(int subframe=1;subframe<16;subframe++)
                {
                    float t=f+subframe/16f;var old=Pose(original,t);var test=Pose(firstFit,t);
                    foreach(var shoe in shoes)
                    {
                        float was=SkinSole(shoe,old).Min(v=>v.Y),now=SkinSole(shoe,test).Min(v=>v.Y);
                        float hover=was<.010f?now-Math.Max(0,was):0;
                        float error=Math.Max(hover,-now);
                        if(error>worst){worst=error;extra[f]=t;}
                    }
                }
            }
            var sourceTimes=new List<float>();
            for(int f=0;f<=originalFrames;f++){sourceTimes.Add(f);if(extra.TryGetValue(f,out float t))sourceTimes.Add(t);}
            Require(sourceTimes.Count<=319 && sourceTimes.Zip(sourceTimes.Skip(1),(a,b)=>b>a).All(v=>v),"Complete monotonic finite action");
            int n=sourceTimes.Count;
            var times=Enumerable.Range(0,n).Select(i=>(float)i).ToArray();
            var durations=Enumerable.Repeat(1f,n-1).ToArray();
            foreach(var track in fitted.Tracks)
            {
                track.IsStatic=false;
                foreach(var channel in track.Channels)
                {
                    var reference=original.ChannelBySeg(channel.SegIndex)!;
                    channel.FrameScale=1;channel.IsStatic=false;channel.IsHermite=false;
                    channel.Durations=durations;channel.InvDur=durations;
                    if(channel.IsRot)channel.QuatKeys=sourceTimes.Select(t=>reference.SampleRot(t)).ToArray();
                    else channel.VecKeys=sourceTimes.Select(t=>reference.SampleVec(t)).ToArray();
                }
            }
            fitted.FrameCount=n-1;
            int[] slots={16,19};
            var keys=slots.Select(slot=>fitted.ChannelBySeg(slot)!.VecKeys).ToArray();
            var baseKeys=keys.Select(k=>k.ToArray()).ToArray();
            for(int side=0;side<2;side++)ReplaceAnkleSamples(fitted.ChannelBySeg(slots[side])!,keys[side]);
            var sourceFloor=new float[n,2];var lift=new float[n,2];
            for(int f=0;f<n;f++)
            {
                var refPose=Pose(original,sourceTimes[f]);
                for(int side=0;side<2;side++)
                    sourceFloor[f,side]=SkinSole(shoes[side],refPose).Min(v=>v.Y);
                // At a source sample, solve only the two vertical ankle controls.
                // Values at a shared boundary therefore depend on that pose, not the adjacent action.
                for(int pass=0;pass<7;pass++)
                {
                    var pose=Pose(fitted,f);
                    for(int side=0;side<2;side++)
                    {
                        if(sourceFloor[f,side]>=-.0015f)continue;
                        var current=SkinSole(shoes[side],pose).Min(v=>v.Y);
                        var step=Math.Clamp(-.0015f-current,-.035f,.035f);
                        lift[f,side]=Math.Clamp(lift[f,side]+step,0f,.09f);
                        keys[side][f]=baseKeys[side][f]+Vector3.UnitY*lift[f,side];
                    }
                }
            }
            var body=RiseBody(fitted,layout,times,Quaternion.Identity,Vector3.Zero);
            var final=layout.Decode(body);
            var floorBefore=new[]{1e3f,1e3f};var floorAfter=new[]{1e3f,1e3f};
            var ceilWhenTouching=new[]{-1e3f,-1e3f};
            var maxLateral=new[]{0f,0f};var bestWeightFit=new[]{1e3f,1e3f};
            var supportSides=new List<object>();
            var quarterSoles=new List<Vector3[][]>();
            float maxShinLoss=0,minOldShins=10,minNewShins=10,maxHover=0,addedAirTravel=0;
            float maxNewFootRise=0,maxExtraFootRise=0;
            var lastOld=new[]{0f,0f};var lastNew=new[]{0f,0f};
            using var output=new BinaryWriter(File.Open(name+"-ground.world.f32",FileMode.CreateNew));
            for(int quarter=0;quarter<=16*(n-1);quarter++)
            {
                float t=quarter/16f; int first=(int)t;
                float originalT=sourceTimes[first]+(t-first)*(sourceTimes[Math.Min(first+1,n-1)]-sourceTimes[first]);
                var prior=Pose(original,originalT);var actual=Pose(final,t);
                maxUpper.Compare(prior,actual,Enumerable.Range(0,13),quarter);
                float os=SegmentGap(prior[14].P,prior[15].P,prior[18].P,prior[19].P);
                float ns=SegmentGap(actual[14].P,actual[15].P,actual[18].P,actual[19].P);
                minOldShins=Math.Min(minOldShins,os);minNewShins=Math.Min(minNewShins,ns);maxShinLoss=Math.Max(maxShinLoss,os-ns);
                var afterBoth=new Vector3[2][];
                for(int side=0;side<2;side++)
                {
                    var a=SkinSole(shoes[side],prior);var b=SkinSole(shoes[side],actual);afterBoth[side]=b;
                    float oldLow=a.Min(v=>v.Y),newLow=b.Min(v=>v.Y);
                    floorBefore[side]=Math.Min(floorBefore[side],oldLow);floorAfter[side]=Math.Min(floorAfter[side],newLow);
                    if(quarter%16==0 && originalT==MathF.Floor(originalT))bestWeightFit[side]=Math.Min(bestWeightFit[side],oldLow);
                    if(oldLow<.0025f)
                    {
                        ceilWhenTouching[side]=Math.Max(ceilWhenTouching[side],newLow);
                        maxHover=Math.Max(maxHover,newLow-Math.Max(0,oldLow));
                        for(int i=0;i<a.Length;i++)if(a[i].Y<=oldLow+.020f)
                            maxLateral[side]=Math.Max(maxLateral[side],new Vector2(b[i].X-a[i].X,b[i].Z-a[i].Z).Length());
                    }
                    if(oldLow>.025f)addedAirTravel=Math.Max(addedAirTravel,Math.Abs(newLow-oldLow));
                    if(quarter>0)
                    {
                        float newStep=Math.Abs(newLow-lastNew[side]);
                        maxNewFootRise=Math.Max(maxNewFootRise,newStep);
                        maxExtraFootRise=Math.Max(maxExtraFootRise,newStep-Math.Abs(oldLow-lastOld[side]));
                    }
                    lastOld[side]=oldLow;lastNew[side]=newLow;
                }
                if(name.StartsWith("step_"))quarterSoles.Add(afterBoth);
                if(quarter%16==0)
                {
                    foreach(var j in actual){output.Write(j.P.X);output.Write(j.P.Y);output.Write(j.P.Z);
                        output.Write(j.Q.X);output.Write(j.Q.Y);output.Write(j.Q.Z);output.Write(j.Q.W);}
                }
            }
            if(name.StartsWith("step_"))
            {
                var role=name=="step_counter"?"counter":"risen";
                foreach(var phase in stepInfo.GetProperty("actors").GetProperty(role).GetProperty("supportIntervals").EnumerateArray())
                {
                    int a=phase.GetProperty("first").GetInt32()*16,b=phase.GetProperty("last").GetInt32()*16;
                    Require(extra.Count==0,"A measured step boundary needs explicit remapping");
                    int side=phase.GetProperty("support").GetString()=="left"?0:1;
                    var baseSole=quarterSoles[a][side];float h=baseSole.Min(v=>v.Y);
                    var ids=Enumerable.Range(0,baseSole.Length).Where(i=>baseSole[i].Y<=h+.02f).ToArray();
                    float horizontal=0,vertical=0;
                    for(int q=a;q<=b;q++) foreach(int i in ids)
                    {
                        var d=quarterSoles[q][side][i]-baseSole[i];
                        horizontal=Math.Max(horizontal,new Vector2(d.X,d.Z).Length());vertical=Math.Max(vertical,Math.Abs(d.Y));
                    }
                    supportSides.Add(new{side,firstSubsample=a,lastSubsample=b,drift=horizontal,vertical});
                }
            }
            endpoints[name]=(Pose(final,0),Pose(final,n-1));
            using(var f=File.Open("dd-contact-"+name+".gani.body",FileMode.CreateNew))f.Write(body);
            outputs[name]=new{source=sha,bodySha=Convert.ToHexString(SHA256.HashData(body)).ToLowerInvariant(),bytes=body.Length,
                sourceIntervals=originalFrames,authoredIntervals=n-1,sourceTimes=sourceTimes.ToArray(),addedForwardSamples=extra.Values.ToArray(),sixteenths=16*(n-1)+1,integerReferenceLow=bestWeightFit,floorBefore,floorAfter,
                ceilWhenTouching,maxLateral,maxHover,addedAirTravel,maxNewFootRise,maxExtraFootRise,
                minOldShins,minNewShins,maxShinLoss,supportSides,peakTargetLift=lift.Cast<float>().Max()};
        }
        var joins=new Dictionary<string,RiseError>();
        foreach(var (a,b,reverseStation) in new[]{("counter","step_counter",false),("fall","recover_a",false),
            ("recover_a","recover_b",false),("recover_b","step_risen",false),
            ("step_counter","fall",true),("step_risen","counter",true)})
        {
            var target=endpoints[b].first.Select(j=>reverseStation?
                new RiseJoint(shift+Vector3.Transform(j.P,turn),Quaternion.Normalize(turn*j.Q)):j).ToArray();
            var error=new RiseError();error.Compare(endpoints[a].last,target,all,0);joins[a+"--"+b]=error;
        }
        SaveStepRecord("FORWARD-CONTACT-READBACK.PRIVATE.json",new{outputs,joins,maxUpper,bodyBones=96,
            weightedVerticesPerFoot=142,changedChannels=new[]{16,19},sourceTimeForward=true,fixedActorTransforms=true,
            gamePlayback=false,propHandoff=false});
    }
}
