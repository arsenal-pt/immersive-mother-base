using System.Numerics;
using System.Security.Cryptography;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;

internal static class ParticipantLocalCli
{
    static int Main(string[] args)
    {
        try { CounterTransfer.MakeParticipantLocal(args); return 0; }
        catch (Exception error) { Console.Error.WriteLine(error); return 1; }
    }
}

internal static partial class CounterTransfer
{
    // The other effector channels and bend directions remain in their original rig space.
    static bool StationVector(int slot) => slot is 1 or 9 or 13 or 16 or 19;

    static double OrientationError(Quaternion a, Quaternion b)
    {
        double x=a.X, y=a.Y, z=a.Z, w=a.W;
        double u=b.X, v=b.Y, s=b.Z, t=b.W;
        double d=Math.Abs(x*u+y*v+z*s+w*t) /
            Math.Sqrt((x*x+y*y+z*z+w*w)*(u*u+v*v+s*s+t*t));
        return 2*Math.Acos(Math.Clamp(d,0,1))*180/Math.PI;
    }

    static float[] Row(Vector3 p) => new[]{p.X,p.Y,p.Z};
    static float[] Row(Quaternion p) => new[]{p.X,p.Y,p.Z,p.W};

    static void SetStationVector(byte[] data,int byteAt,Vector3 value)
    {
        BitConverter.TryWriteBytes(data.AsSpan(byteAt,4),value.X);
        BitConverter.TryWriteBytes(data.AsSpan(byteAt+4,4),value.Y);
        BitConverter.TryWriteBytes(data.AsSpan(byteAt+8,4),value.Z);
    }

    static (Vector3 position,Quaternion rotation,float yaw) EntryFrame(GaniAnimation clip)
    {
        var p=clip.ChannelBySeg(1)!.SampleVec(0);
        var q=Quaternion.Normalize(clip.ChannelBySeg(0)!.SampleRot(0));
        var forward=Vector3.Transform(Vector3.UnitZ,q);
        Require(float.IsFinite(p.X+p.Y+p.Z) && forward.X*forward.X+forward.Z*forward.Z>0.5f,
            "Planar heading at a supported entry pose");
        float yaw=MathF.Atan2(forward.X,forward.Z);
        return (new Vector3(p.X,0,p.Z),Quaternion.CreateFromAxisAngle(Vector3.UnitY,yaw),yaw);
    }

    public static void MakeParticipantLocal(string[] args)
    {
        Require(args.Length==4 && (args[3]=="role" || args[3]=="section"),"Expected manifest, DD rig, bank and role/section frame");
        var document=JsonDocument.Parse(File.ReadAllBytes(args[0])).RootElement;
        var binding=Record(Path.Combine(args[1],"soldier2-binding/SOLDIER2-BINDING-COMPARISON.PRIVATE.json"),
            "667c057c64f12633ab47ceeb9d2952ee626a77c05cff7530c5c3510232f46ffc");
        var bank=ReadPinned(args[2],"aa2204f1e453fcde568460a676c8cb44129a66177393d2cc8ef9f81834ef77cf");
        var layout=Layout.Read(bank,binding.GetProperty("commonInfoNodes")[0].GetProperty("offset").GetInt32());
        var rows=document.EnumerateArray().ToArray();
        Require(rows.Length==10,"Two opening holds and eight scheduled actions");
        var origins=new Dictionary<string,(Vector3 position,Quaternion rotation,float yaw)>();
        var results=new List<object>();
        foreach(var row in rows.Where(r=>r.GetProperty("opening").GetBoolean()))
        {
            string role=row.GetProperty("role").GetString()!;
            var clip=layout.Decode(ReadPinned(row.GetProperty("path").GetString()!,row.GetProperty("sha256").GetString()!));
            var actorFrame=EntryFrame(clip);
            Require(Math.Abs(clip.ChannelBySeg(1)!.SampleVec(0).Y)<1e-6,"Opening root at deck level");
            origins.Add(role,actorFrame);
        }
        Require(origins.Count==2,"One physical opening frame per role");
        foreach(var row in rows)
        {
            string role=row.GetProperty("role").GetString()!, name=row.GetProperty("name").GetString()!;
            var raw=ReadPinned(row.GetProperty("path").GetString()!,row.GetProperty("sha256").GetString()!);
            var original=layout.Decode(raw);
            var roleFrame=origins[role];
            var frame=args[3]=="section"?EntryFrame(original):roleFrame;
            var inverse=Quaternion.Conjugate(frame.rotation);
            int n=original.FrameCount;
            Require(n==row.GetProperty("intervals").GetInt32() && n>=6 && n<=230,"Qualified positive duration");
            var bytes=(byte[])raw.Clone();
            for(int slot=0;slot<56;slot++)
            {
                var ch=original.ChannelBySeg(slot)!;
                Require(ch.FrameScale==layout.Header.FrameScaleByte && !ch.IsStatic && !ch.IsHermite &&
                    (ch.IsRot?ch.QuatKeys.Length:ch.VecKeys.Length)==n+1 &&
                    ch.Durations.Length==n && ch.Durations.All(d=>d==ch.FrameScale),"Retained key schedule");
                if(slot!=0 && !StationVector(slot)) continue;
                int table=28+slot*4, at=Payload(bytes,slot);
                Require(bytes[table]==(slot==0?12:32),"Opening coordinate descriptor");
                for(int key=0;key<=n;key++)
                {
                    if(slot==0)
                    {
                        if(frame.yaw!=0)
                            AnimBitWriter.WriteQuat(bytes,at*8+key*47,12,
                                Quaternion.Normalize(inverse*ch.QuatKeys[key]));
                    }
                    else
                        SetStationVector(bytes,at+key*13,Vector3.Transform(ch.VecKeys[key]-frame.position,inverse));
                }
            }
            var changed=layout.Decode(bytes);
            Require(changed.FrameCount==n && raw.Length==bytes.Length &&
                raw.AsSpan(0,28+56*4).SequenceEqual(bytes.AsSpan(0,28+56*4)),"Unchanged motion table, duration and allocation");
            for(int slot=0;slot<56;slot++)
            {
                if(slot==0 || StationVector(slot)) continue;
                int from=Payload(raw,slot);
                int to=slot==55?raw.Length:Payload(raw,slot+1);
                Require(raw.AsSpan(from,to-from).SequenceEqual(bytes.AsSpan(from,to-from)),"Rig-local curve bytes");
            }
            double maxPos=0, maxAngle=0;
            int samples=16*n+1;
            for(int s=0;s<samples;s++)
            {
                float t=s/16f;
                var originalQ=original.ChannelBySeg(0)!.SampleRot(t);
                var restored=frame.rotation*changed.ChannelBySeg(0)!.SampleRot(t);
                maxAngle=Math.Max(maxAngle,OrientationError(originalQ,restored));
                foreach(int slot in new[]{1,9,13,16,19})
                {
                    var old=original.ChannelBySeg(slot)!.SampleVec(t);
                    var value=changed.ChannelBySeg(slot)!.SampleVec(t);
                    var world=Vector3.Transform(value,frame.rotation)+frame.position;
                    maxPos=Math.Max(maxPos,Vector3.Distance(world,old));
                }
            }
            string file=name+".gani.body";
            using(var output=File.Open(file,FileMode.CreateNew)) output.Write(bytes);
            results.Add(new {name,role,intervals=n,source=row.GetProperty("sha256").GetString(),
                file,bytes=bytes.Length,sha256=Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant(),
                actor=Row(frame.position),actorYawRadians=frame.yaw,actorQuaternion=Row(frame.rotation),
                roleOpening=Row(roleFrame.position),roleOpeningYaw=roleFrame.yaw,
                entryLocalRoot=Row(changed.ChannelBySeg(1)!.SampleVec(0)),
                exitLocalRoot=Row(changed.ChannelBySeg(1)!.SampleVec(n)),
                entryLocalRotation=Row(changed.ChannelBySeg(0)!.SampleRot(0)),
                exitLocalRotation=Row(changed.ChannelBySeg(0)!.SampleRot(n)),
                checkedTimes=samples,maxRestoredTargetErrorMm=maxPos*1000,maxRestoredRootDegrees=maxAngle,
                unchangedRigLocalChannels=50,exactLocalCurves=true});
        }
        SaveStepRecord("PACKED-LOCAL-COORDINATES.PRIVATE.json",new {
            purpose="Localize motion offline to a fixed planar frame, preserving all source root and effector travel.",
            frameKind=args[3],
            frame="FOX Y up", changedVectorSlots=new[]{1,9,13,16,19}, changedRotationSlot=0, results,
            physicalActorMoved=false,nativeTest=false,additionalFKCheckRequired=true});
    }
}
