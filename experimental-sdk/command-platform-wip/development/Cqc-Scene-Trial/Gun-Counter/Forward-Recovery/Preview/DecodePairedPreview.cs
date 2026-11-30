using System.Numerics;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;

internal static class DecodePairedPreviewCli
{
    public static int Main(string[] args)
    {
        try { CounterTransfer.DecodePairedPreview(args); return 0; }
        catch(Exception error) { Console.Error.WriteLine(error); return 1; }
    }
}

internal static partial class CounterTransfer
{
    public static void DecodePairedPreview(string[] args)
    {
        Require(args.Length==3, "Expected a pinned private input and output directory");
        var config=Record(args[0],args[1]);
        var shared=config.GetProperty("shared");
        byte[] Load(JsonElement item)=>ReadPinned(item.GetProperty("path").GetString()!,item.GetProperty("sha256").GetString()!);
        var layout=Layout.Read(Load(shared.GetProperty("soldierCommon")));
        var rig=shared.GetProperty("ddRig");
        var model=Skeleton(Record(rig.GetProperty("path").GetString()!,rig.GetProperty("sha256").GetString()!),96);
        var frig=FrigFile.Parse(Load(shared.GetProperty("frig")));
        var helpers=FrdvFile.TryParse(Load(shared.GetProperty("ddHelpers")))!.Operators;
        var ids=model.Bones.Select(b=>b.NameIndex).ToArray();
        var drives=frig.ResolveBoneDrives(model.Names,ids,18,out int mapped);
        var jobs=frig.ResolveIkJobs(model.Names,ids,18);
        Require(mapped==53 && helpers.Count==27 && jobs.Count==4 && AnimSkinner.UseGameIk &&
            AnimSkinner.DiagIkRootMode==1 && !AnimSkinner.DiagConjugate &&
            !AnimSkinner.DiagNoWorldSpace && AnimSkinner.DiagBoneOverride==null, "Expected the checked DD rig");
        var results=new List<object>();
        foreach(var actor in config.GetProperty("roles").EnumerateObject())
        {
            string path=Path.Combine(args[2],actor.Name+".cycle.world.f32");
            var joins=new RiseError();
            int frame=0;
            RiseJoint[]? previous=null;
            using(var writer=new BinaryWriter(new FileStream(path,FileMode.CreateNew))) {
                foreach(var phase in actor.Value.EnumerateArray()) {
                    var clip=layout.Decode(Load(phase));
                    Require(clip.FrameCount==phase.GetProperty("intervals").GetInt32(),"Encoded phase duration differs");
                    for(int t=0;t<=clip.FrameCount;t++) {
                        var body=GunPoseAt(model,clip,t,frig,drives,jobs,helpers);
                        var joints=body.Model.Select(m=>new RiseJoint(Vector3.Transform(m.Translation,body.RootQ)+body.RootP,
                            Quaternion.Normalize(body.RootQ*Quaternion.CreateFromRotationMatrix(m)))).ToArray();
                        if(t==0 && previous!=null) {
                            joins.Compare(previous,joints,Enumerable.Range(0,96),frame-1);
                            continue;
                        }
                        foreach(var j in joints) GunPQ(writer,j.P,j.Q);
                        previous=joints; frame++;
                    }
                }
            }
            Require(frame==593 && joins.MaxMetres==0 && joins.MaxDegrees==0,"Unexpected duration or discontinuous seam");
            results.Add(new {role=actor.Name,frames=frame,joins,file=GunFile(path)});
        }
        GunJson(Path.Combine(args[2],"DECODED-PAIR-FRAMES.PRIVATE.json"),new {roles=results, nativeGameplay=false});
    }
}
