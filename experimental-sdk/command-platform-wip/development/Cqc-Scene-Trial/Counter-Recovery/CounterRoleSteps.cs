using System.Numerics;
using System.Security.Cryptography;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;

internal static class RoleSwapCli
{
    static void Main(string[] args) => CounterTransfer.RunRoleSteps(args);
}

internal static partial class CounterTransfer
{
    static readonly JsonSerializerOptions StepJson = new() { WriteIndented = true };
    static Vector3 StepVec(JsonElement a) => new(a[0].GetSingle(),a[1].GetSingle(),a[2].GetSingle());
    static void SaveStepRecord(string name, object result)
    {
        using var output=File.Open(name,FileMode.CreateNew,FileAccess.Write);
        JsonSerializer.Serialize(output,result,StepJson);
    }

    static GaniAnimation ControlMotion(GaniAnimation anim, JsonElement frames)
    {
        var rows=frames.EnumerateArray().Select(r=>r.GetProperty("controls")).ToArray();
        Require(rows.Length==97 && rows.All(r=>r.GetArrayLength()==56),"Full forward step keys");
        anim.FrameCount=rows.Length-1;
        foreach(var track in anim.Tracks)
        {
            track.IsStatic=false;
            foreach(var ch in track.Channels)
            {
                int i=ch.SegIndex;
                ch.FrameScale=1;ch.IsStatic=false;ch.IsHermite=false;
                ch.Durations=Enumerable.Repeat(1f,rows.Length-1).ToArray();
                ch.InvDur=Enumerable.Repeat(1f,rows.Length-1).ToArray();
                if(ch.IsRot)
                    ch.QuatKeys=rows.Select(r=>{var q=V4(r[i]);return Quaternion.Normalize(new(q.X,q.Y,q.Z,q.W));}).ToArray();
                else
                    ch.VecKeys=rows.Select(r=>StepVec(r[i])).ToArray();
            }
        }
        return anim;
    }

    public static void RunRoleSteps(string[] args)
    {
        var (mode,work,source,pair,bankPath)=(args[0],args[1],args[2],args[3],args[4]);
        var bank=ReadPinned(bankPath,"aa2204f1e453fcde568460a676c8cb44129a66177393d2cc8ef9f81834ef77cf");
        var table=Record(Path.Combine(pair,"soldier2-binding","SOLDIER2-BINDING-COMPARISON.PRIVATE.json"),"667c057c64f12633ab47ceeb9d2952ee626a77c05cff7530c5c3510232f46ffc");
        var layout=Layout.Read(bank,table.GetProperty("commonInfoNodes")[0].GetProperty("offset").GetInt32());
        const string riseSha="b23788ebd0962824f37498272545d406b35301a7a2de6fd91637aa782f8a3341";
        var recoveryBody=ReadPinned(Path.Combine(work,"authored-rise","dd-counter-rise-and-ready.gani.body"),riseSha);
        var rise=layout.Decode(recoveryBody);
        Require(rise.FrameCount==229,"Full second get-up action");
        if(mode=="anchor")
        {
            var controls=Enumerable.Range(0,56).Select(i=>{
                var c=rise.ChannelBySeg(i)!;
                if(c.IsRot){var q=c.SampleRot(rise.FrameCount);return new[]{q.X,q.Y,q.Z,q.W};}
                var v=c.SampleVec(rise.FrameCount);return new[]{v.X,v.Y,v.Z};
            }).ToArray();
            SaveStepRecord("RISE-END.PRIVATE.json",new{sha256=riseSha,frame=rise.FrameCount,controls});
            return;
        }
        Require(mode=="bake","Recognized forward-step operation");
        var cfg=JsonDocument.Parse(File.ReadAllBytes("STEP-CONTROLS.PRIVATE.json")).RootElement;
        var pivot=StepVec(cfg.GetProperty("mirroredStationTranslation"));
        var turn=new Quaternion(0,1,0,0);
        var punch=layout.Decode(ReadPinned(Path.Combine(source,"stock-counter-pose-check","player.gani"),"8a983053f1bf9e1b7021fcc5b6c5d7e80e5107b9d10e4a7b0b322c17a7bc45f6"));
        var fall=layout.Decode(ReadPinned(Path.Combine(source,"stock-counter-pose-check","soldier.gani"),"79455e7e3bb927d11511cbd70c8537b4a65b9f80d0e17f493e8695190e3f6c6e"));
        var skeleton=Skeleton(Record(Path.Combine(pair,"DDS3-RIG-JOIN.PRIVATE.json"),"d4f92e666997e888fa4605fa786c456adc8c884e8b89d9189ec5048725b369b6"),96);
        var rig=FrigFile.Parse(ReadPinned(Path.Combine(source,"player2-rig-index-check","human_finger.frig"),"634c585c6b04c8d3b6118e72c4f4112c3385e927132977c96295095c5ff9d183"));
        var ops=SoldierHelpers(pair).Operators;
        var indices=skeleton.Bones.Select(b=>b.NameIndex).ToArray();
        var drives=rig.ResolveBoneDrives(skeleton.Names,indices,18,out int driveCount);
        var ik=rig.ResolveIkJobs(skeleton.Names,indices,18);
        Require(driveCount==53 && ops.Count==27 && ik.Count==4,"Actual DDS3 body deformation");
        RiseJoint[] Pose(GaniAnimation clip,float t)
        {
            AnimSkinner.BuildPalette(skeleton,clip,t,drives,ikJobs:ik,frig:rig,helpBones:ops);
            var heading=Quaternion.Normalize(clip.ChannelBySeg(0)!.SampleRot(t));
            var root=clip.ChannelBySeg(1)!.SampleVec(t);
            return AnimSkinner.LastAnimWorld!.Select(m=>new RiseJoint(Vector3.Transform(m.Translation,heading)+root,
                Quaternion.Normalize(heading*Quaternion.CreateFromRotationMatrix(m)))).ToArray();
        }
        var all=Enumerable.Range(0,96).ToArray();
        var receipts=new Dictionary<string,object>();
        foreach(var (name,previous,next) in new[]{("counter",punch,fall),("risen",rise,punch)})
        {
            var actor=cfg.GetProperty("actors").GetProperty(name);
            var keys=ControlMotion(layout.Decode(recoveryBody),actor.GetProperty("frames"));
            var body=RiseBody(keys,layout,Enumerable.Range(0,97).Select(i=>(float)i).ToArray(),Quaternion.Identity,Vector3.Zero);
            var baked=layout.Decode(body);
            Require(baked.FrameCount==96 && baked.Tracks.Count==18,"Complete role-change action");
            var entry=new RiseError();var exit=new RiseError();
            entry.Compare(Pose(previous,previous.FrameCount),Pose(baked,0),all,0);
            var target=Pose(next,0).Select(j=>new RiseJoint(pivot+Vector3.Transform(j.P,turn),Quaternion.Normalize(turn*j.Q))).ToArray();
            exit.Compare(target,Pose(baked,96),all,96);
            var whole=new RiseError();
            using var w=new BinaryWriter(File.Open(name+"-step.world.f32",FileMode.CreateNew));
            for(int quarter=0;quarter<=384;quarter++)
            {
                float t=.25f*quarter;
                var pose=Pose(baked,t);
                var expected=Pose(keys,t);
                whole.Compare(expected,pose,all,quarter);
                foreach(var j in pose)
                {
                    w.Write(j.P.X);w.Write(j.P.Y);w.Write(j.P.Z);
                    w.Write(j.Q.X);w.Write(j.Q.Y);w.Write(j.Q.Z);w.Write(j.Q.W);
                }
            }
            using(var motion=File.Open("dd-counter-step-"+name+".gani.body",FileMode.CreateNew))
                motion.Write(body);
            receipts[name]=new{entry,exit,readback=whole,bytes=body.Length,quarters=385,
                sha256=Convert.ToHexString(SHA256.HashData(body)).ToLowerInvariant()};
        }
        SaveStepRecord("STEP-BODIES.PRIVATE.json",new{motions=receipts,roles=2,intervals=96,quarterPoses=385,
            bones=96,drives=driveCount,ikJobs=ik.Count,deformation=ops.Count,nativeGameplay=false});
    }
}
