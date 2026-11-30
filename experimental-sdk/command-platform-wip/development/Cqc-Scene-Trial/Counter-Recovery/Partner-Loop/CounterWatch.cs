using System.Numerics;
using System.Security.Cryptography;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;

internal static class CounterWatchCli
{
    static void Main(string[] args) => CounterTransfer.BuildWatch(args);
}

internal static partial class CounterTransfer
{
    // Authored attention, not a claimed stock idle. Columns: local pelvis XYZ mm,
    // chest pitch/yaw/roll, neck pitch, head yaw/pitch, hand lift/close mm, wrist degrees.
    static readonly float[][] WatchKnots = {
        new float[]{0, 0,0,0, 0,0,0, 0,0,0, 0,0,0},
        new float[]{34, 1,-.5f,.5f, .3f,-.2f,.15f, 1.5f,2.5f,3, 3,1,.5f},
        new float[]{91, -2,-1.2f,1, .8f,-.6f,-.25f, 2.5f,-4,7, 7,3,1.1f},
        new float[]{155, .5f,-.8f,0, .4f,.3f,.1f, 1.3f,3,5, 3,1,-.6f},
        new float[]{221, 2,-1.5f,-1, .7f,.5f,.25f, 2.8f,5,9, 8,4,1.6f},
        new float[]{287, -2.5f,-.7f,.8f, .2f,-.4f,-.2f, 1.6f,-3.5f,4.5f, 4,2,.3f},
        new float[]{352, .8f,-1,1.2f, .6f,.1f,.15f, .7f,1.5f,2, 6,1,1},
        new float[]{407, 1,-.4f,.4f, .2f,.1f,.05f, .4f,2,.7f, 2,.5f,.2f},
        new float[]{451, 0,0,0, 0,0,0, 0,0,0, 0,0,0}
    };

    static Quaternion WatchEuler(float x,float y,float z) => Quaternion.Normalize(
        Quaternion.CreateFromAxisAngle(Vector3.UnitY,y*MathF.PI/180) *
        Quaternion.CreateFromAxisAngle(Vector3.UnitX,x*MathF.PI/180) *
        Quaternion.CreateFromAxisAngle(Vector3.UnitZ,z*MathF.PI/180));

    static float[] WatchAt(int f)
    {
        int i=0;while(i<WatchKnots.Length-2 && f>WatchKnots[i+1][0])i++;
        var a=WatchKnots[i];var b=WatchKnots[i+1];
        float u=(f-a[0])/(b[0]-a[0]);u=u*u*u*(10+u*(-15+6*u));
        return Enumerable.Range(1,12).Select(k=>a[k]+u*(b[k]-a[k])).ToArray();
    }

    public static void BuildWatch(string[] args)
    {
        var (contact,pair,rigFile,bankFile,weightPath)=(args[0],args[1],args[2],args[3],args[4]);
        Record(Path.Combine(contact,"CONTACT-CANDIDATE.PRIVATE.json"),"1330b780ab9e878f82a9ea25c6d9daff4a63a5dddc106e5ab2169a3bc676edda");
        var reference=Record(Path.Combine(contact,"FORWARD-CONTACT-READBACK.PRIVATE.json"),"b834885fd33355441d9afd0d326262f34ed6797ab9da16ba1799dc8fbb10c93e");
        var bank=ReadPinned(bankFile,"aa2204f1e453fcde568460a676c8cb44129a66177393d2cc8ef9f81834ef77cf");
        var binding=Record(Path.Combine(pair,"soldier2-binding/SOLDIER2-BINDING-COMPARISON.PRIVATE.json"),"667c057c64f12633ab47ceeb9d2952ee626a77c05cff7530c5c3510232f46ffc");
        var layout=Layout.Read(bank,binding.GetProperty("commonInfoNodes")[0].GetProperty("offset").GetInt32());
        var raw=ReadPinned(Path.Combine(contact,"dd-contact-counter.gani.body"),"09256ef6db9e229193e1b9352b7c7866632cf32fb1edcf47f38dd1f117aaa64f");
        var counter=layout.Decode(raw);
        var step=layout.Decode(ReadPinned(Path.Combine(contact,"dd-contact-step_counter.gani.body"),"936cb89a716b9fad67da73321b667afffe6fce8f354db23479eadbf2f3ef89d5"));
        Require(counter.FrameCount==167 && step.FrameCount==96,"Current exact standing and walked return inputs");
        var lengths=reference.GetProperty("outputs");
        int remain=lengths.GetProperty("fall").GetProperty("authoredIntervals").GetInt32()-counter.FrameCount;
        int cut=remain+lengths.GetProperty("recover_a").GetProperty("authoredIntervals").GetInt32();
        int total=cut+lengths.GetProperty("recover_b").GetProperty("authoredIntervals").GetInt32();
        Require(remain==18 && cut==221 && total==451,"Bound authored common-start wait clock");
        var model=Skeleton(Record(Path.Combine(pair,"DDS3-RIG-JOIN.PRIVATE.json"),"d4f92e666997e888fa4605fa786c456adc8c884e8b89d9189ec5048725b369b6"),96);
        var rig=FrigFile.Parse(ReadPinned(rigFile,"634c585c6b04c8d3b6118e72c4f4112c3385e927132977c96295095c5ff9d183"));
        var ids=model.Bones.Select(b=>b.NameIndex).ToArray();
        var drives=rig.ResolveBoneDrives(model.Names,ids,18,out int mapped);
        var ik=rig.ResolveIkJobs(model.Names,ids,18);var helpers=SoldierHelpers(pair).Operators;
        Require(mapped==53 && ik.Count==4 && helpers.Count==27,"Ordinary DD native rig basis, not Snake helpers");
        RiseJoint[] Pose(GaniAnimation clip,float t)
        {
            AnimSkinner.BuildPalette(model,clip,t,drives,ikJobs:ik,frig:rig,helpBones:helpers);
            var q=Quaternion.Normalize(clip.ChannelBySeg(0)!.SampleRot(t));var p=clip.ChannelBySeg(1)!.SampleVec(t);
            return AnimSkinner.LastAnimWorld!.Select(m=>new RiseJoint(Vector3.Transform(m.Translation,q)+p,
                Quaternion.Normalize(q*Quaternion.CreateFromRotationMatrix(m)))).ToArray();
        }
        var anim=layout.Decode(raw);anim.FrameCount=total;
        var rot=new Dictionary<int,Quaternion[]>();var vec=new Dictionary<int,Vector3[]>();
        foreach(var track in anim.Tracks)
        {
            track.IsStatic=false;
            foreach(var ch in track.Channels)
            {
                var src=counter.ChannelBySeg(ch.SegIndex)!;
                ch.IsStatic=false;ch.IsHermite=false;ch.FrameScale=1;
                ch.Durations=Enumerable.Repeat(1f,total).ToArray();ch.InvDur=Enumerable.Repeat(1f,total).ToArray();
                if(ch.IsRot)rot[ch.SegIndex]=ch.QuatKeys=Enumerable.Repeat(src.SampleRot(counter.FrameCount),total+1).ToArray();
                else vec[ch.SegIndex]=ch.VecKeys=Enumerable.Repeat(src.SampleVec(counter.FrameCount),total+1).ToArray();
            }
        }
        var baselineRot=rot.ToDictionary(k=>k.Key,k=>k.Value[0]);var baselineVec=vec.ToDictionary(k=>k.Key,k=>k.Value[0]);
        for(int f=1;f<total;f++)
        {
            var a=WatchAt(f);var pelvis=new Vector3(a[0],a[1],a[2])*.001f;
            vec[3][f]+=pelvis;
            rot[4][f]=Quaternion.Normalize(rot[4][f]*WatchEuler(a[3]*.45f,a[4]*.4f,a[5]*.4f));
            rot[5][f]=Quaternion.Normalize(rot[5][f]*WatchEuler(a[3]*.55f,a[4]*.6f,a[5]*.6f));
            rot[6][f]=Quaternion.Normalize(rot[6][f]*WatchEuler(a[6],a[7]*.2f,0));
            rot[7][f]=Quaternion.Normalize(rot[7][f]*WatchEuler(a[8],a[7]*.8f,0));
            foreach(var (hand,wrist,sign) in new[]{(9,10,1),(13,14,-1)})
            {
                var offset=pelvis+new Vector3(-sign*a[10],a[9],-.45f*a[9])*.001f;
                vec[hand][f]+=Vector3.Transform(offset,rot[0][f]);
                rot[wrist][f]=Quaternion.Normalize(rot[wrist][f]*WatchEuler(a[11]*.6f,sign*a[11]*.3f,sign*a[11]));
            }
        }
        int[] fixedSlots={0,1,16,17,18,19,20,21,22,23};
        foreach(int slot in fixedSlots)
            Require(rot.ContainsKey(slot)?rot[slot].All(q=>q==baselineRot[slot]):vec[slot].All(v=>v==baselineVec[slot]),"Fixed actor root/heading and leg controls "+slot);
        var all=Enumerable.Range(0,96).ToArray();var joins=new Dictionary<string,RiseError>();
        var sourceSeam=new RiseError();sourceSeam.Compare(Pose(counter,counter.FrameCount),Pose(step,0),all,0);joins["existingCounterToStep"]=sourceSeam;
        var outputs=new List<object>();var clips=new List<GaniAnimation>();var encoding=new RiseError();
        foreach(var (name,first,last) in new[]{("dd-counter-watch_a",0,cut),("dd-counter-watch_b",cut,total)})
        {
            var body=RiseBody(anim,layout,Enumerable.Range(first,last-first+1).Select(i=>(float)i).ToArray(),Quaternion.Identity,Vector3.Zero);
            var decoded=layout.Decode(body);Require(decoded.FrameCount==last-first,"Forward action length");clips.Add(decoded);
            using(var f=File.Open(name+".gani.body",FileMode.CreateNew))f.Write(body);
            for(int q=0;q<=4*decoded.FrameCount;q++)encoding.Compare(Pose(anim,first+q*.25f),Pose(decoded,q*.25f),all,first*4+q);
            outputs.Add(new{name,first,last,intervals=decoded.FrameCount,selectedSeconds=decoded.FrameCount/30.0,
                bytes=body.Length,sha256=Convert.ToHexString(SHA256.HashData(body)).ToLowerInvariant()});
        }
        void CheckJoin(string label,RiseJoint[] a,RiseJoint[] b){var e=new RiseError();e.Compare(a,b,all,0);joins[label]=e;}
        CheckJoin("counterToWatch",Pose(counter,167),Pose(clips[0],0));
        CheckJoin("watchAtoB",Pose(clips[0],cut),Pose(clips[1],0));
        CheckJoin("watchToActualStep",Pose(clips[1],total-cut),Pose(step,0));
        Require(joins.Values.All(e=>e.MaxMetres<.00001 && e.MaxDegrees<.001),"Seam tolerance on all96 bones");
        using(var full=new BinaryWriter(File.Open("watch.quarter.world.f32",FileMode.CreateNew)))
        using(var integer=new BinaryWriter(File.Open("watch.world.f32",FileMode.CreateNew)))
        {
            for(int q=0;q<=total*4;q++)
            {
                float t=q*.25f;var pose=t<=cut?Pose(clips[0],t):Pose(clips[1],t-cut);
                foreach(var j in pose)
                {
                    float[] row={j.P.X,j.P.Y,j.P.Z,j.Q.X,j.Q.Y,j.Q.Z,j.Q.W};
                    foreach(float v in row){full.Write(v);if(q%4==0)integer.Write(v);}
                }
            }
        }
        var controls=Enumerable.Range(0,total+1).Select(f=>Enumerable.Range(0,56).Select(s=>rot.ContainsKey(s)?
            new[]{rot[s][f].X,rot[s][f].Y,rot[s][f].Z,rot[s][f].W}:new[]{vec[s][f].X,vec[s][f].Y,vec[s][f].Z}).ToArray()).ToArray();
        SaveStepRecord("WATCH-CONTROLS.PRIVATE.json",new{frames=controls});
        SaveStepRecord("WATCH-READBACK.PRIVATE.json",new{kind="AUTHORED_COUNTER_ENDPOINT_ATTENTION",outputs,joins,encoding,
            bones=96,principalBones=53,helpers=27,ikJobs=4,intervals=total,cut,remainingFallIntervals=remain,
            keyposes=WatchKnots,changedSlots=new[]{3,4,5,6,7,9,10,13,14},fixedSlots,
            clock="Authored common-start/30 intervals per second; original paired gameplay clock not proved",
            provenance="New endpoint-conditioned authored motion, using prior Command-Training ready-watch control method; no stock idle imported",
            staticMotionRoot=true,sourceContactModified=false,walkingReturnModified=false,externalContent=false,
            nativeGameplay=false,visualAccepted=false,independentEyeChannels=false});
        Console.WriteLine(JsonSerializer.Serialize(new{outputs,joins,encoding}));
    }
}
