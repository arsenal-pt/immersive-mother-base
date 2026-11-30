using System.Numerics;
using System.Security.Cryptography;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;

internal static partial class CounterTransfer
{
    static byte[] RiseBody(GaniAnimation original,Layout layout,float[] times,Quaternion heading,Vector3 shift)
    {
        var types=layout.Units.SelectMany(u=>u.Segments.Select(s=>s.TdType)).ToArray();
        Require(types.Length==56 && times.Length>=2 && times.Length<=319, "Finite Soldier2 action");
        using var stream=new MemoryStream();using var writer=new BinaryWriter(stream);
        writer.Write(times.Length-1);writer.Write(new byte[24+4*types.Length]);
        for(int slot=0;slot<types.Length;slot++)
        {
            long end=stream.Position;
            int table=28+slot*4, offset=checked((int)(end-table));
            var channel=original.ChannelBySeg(slot)!;
            Require(offset>0 && offset<0x1000000 && channel!=null,"Encoded body offset and slot");
            bool rot=types[slot] is GaniSegmentType.Quat or GaniSegmentType.QuatDiff;
            Require(rot==channel!.IsRot,"Slot rotation/vector parity");
            writer.Seek(table,SeekOrigin.Begin);
            writer.Write((byte)(rot?12:32));writer.Write((byte)offset);
            writer.Write((byte)(offset>>8));writer.Write((byte)(offset>>16));
            stream.Position=end;
            if(rot)
            {
                const int width=12, size=3*width+3;
                int bits=size+(times.Length-1)*(8+size);
                var payload=new byte[((bits+15)/16)*2];
                int bit=0;
                for(int i=0;i<times.Length;i++)
                {
                    if(i>0){AnimBitWriter.WriteBits(payload,bit,8,1);bit+=8;}
                    Quaternion value=Quaternion.Normalize(channel.SampleRot(times[i]));
                    if(slot==0)value=Quaternion.Normalize(heading*value);
                    AnimBitWriter.WriteQuat(payload,bit,width,value);bit+=size;
                }
                Require(bit==bits,"Quaternion curve extent");
                writer.Write(payload);
            }
            else
            {
                Require(types[slot] is GaniSegmentType.Vector3 or GaniSegmentType.VectorDiff,"Vector channel");
                for(int i=0;i<times.Length;i++)
                {
                    if(i>0)writer.Write((byte)1);
                    Vector3 value=channel.SampleVec(times[i]);
                    // Root and the four IK effectors use the fixed station frame; local offsets do not.
                    if(slot is 1 or 9 or 13 or 16 or 19)value=Vector3.Transform(value,heading)+shift;
                    writer.Write(value.X);writer.Write(value.Y);writer.Write(value.Z);
                }
                if((stream.Position&1)!=0)writer.Write((byte)0);
            }
        }
        writer.Write(new byte[(16-(int)stream.Length%16)%16]);
        return stream.ToArray();
    }

    readonly record struct RiseJoint(Vector3 P,Quaternion Q);

    sealed class RiseError
    {
        public double MaxMetres {get;private set;}
        public double MaxDegrees {get;private set;}
        public int PositionSample {get;private set;}
        public int RotationSample {get;private set;}
        public int PositionBone {get;private set;}
        public int RotationBone {get;private set;}
        public void Compare(RiseJoint[] a,RiseJoint[] b,IEnumerable<int> which,int t)
        {
            foreach(int i in which)
            {
                double d=Vector3.Distance(a[i].P,b[i].P),r=Angle(a[i].Q,b[i].Q);
                Require(double.IsFinite(d) && double.IsFinite(r),"Finite joint comparison");
                if(d>MaxMetres){MaxMetres=d;PositionBone=i;PositionSample=t;}
                if(r>MaxDegrees){MaxDegrees=r;RotationBone=i;RotationSample=t;}
            }
        }
    }

    static void BuildRise(string source,string pair,string bankFile,string inputFile)
    {
        var cfg=JsonDocument.Parse(File.ReadAllBytes(inputFile)).RootElement;
        var bank=ReadPinned(bankFile,"aa2204f1e453fcde568460a676c8cb44129a66177393d2cc8ef9f81834ef77cf");
        int start=cfg.GetProperty("bodyOffset").GetInt32(),length=cfg.GetProperty("bodyLength").GetInt32();
        var raw=bank.AsSpan(start,length).ToArray();
        Require(Convert.ToHexString(SHA256.HashData(raw)).ToLowerInvariant()=="40be2dc55703c730983f99ef19b692f400e2c3b633d733942ea30ae0bf4e75db","Exact matched get-up");
        var table=Record(Path.Combine(pair,"soldier2-binding","SOLDIER2-BINDING-COMPARISON.PRIVATE.json"),
                         "667c057c64f12633ab47ceeb9d2952ee626a77c05cff7530c5c3510232f46ffc");
        var layout=Layout.Read(bank,table.GetProperty("commonInfoNodes")[0].GetProperty("offset").GetInt32());
        var original=layout.Decode(raw);
        Require(original.FrameCount==432 && original.Tracks.Count==18,"Complete chosen source");
        var model=Skeleton(Record(Path.Combine(pair,"DDS3-RIG-JOIN.PRIVATE.json"),
                           "d4f92e666997e888fa4605fa786c456adc8c884e8b89d9189ec5048725b369b6"),96);
        var rig=FrigFile.Parse(ReadPinned(Path.Combine(source,"player2-rig-index-check","human_finger.frig"),
                          "634c585c6b04c8d3b6118e72c4f4112c3385e927132977c96295095c5ff9d183"));
        var helpers=SoldierHelpers(pair).Operators;
        var idx=model.Bones.Select(x=>x.NameIndex).ToArray();
        var drives=rig.ResolveBoneDrives(model.Names,idx,18,out int mapped);
        var ik=rig.ResolveIkJobs(model.Names,idx,18);
        Require(mapped==53 && helpers.Count==27 && ik.Count==4,"Complete target actor");
        RiseJoint[] Pose(GaniAnimation clip,float t)
        {
            AnimSkinner.BuildPalette(model,clip,t,drives,ikJobs:ik,frig:rig,helpBones:helpers);
            var q=Quaternion.Normalize(clip.ChannelBySeg(0)!.SampleRot(t));var p=clip.ChannelBySeg(1)!.SampleVec(t);
            return AnimSkinner.LastAnimWorld!.Select(m=>new RiseJoint(Vector3.Transform(m.Translation,q)+p,
                             Quaternion.Normalize(q*Quaternion.CreateFromRotationMatrix(m)))).ToArray();
        }
        var heading=Quaternion.CreateFromAxisAngle(Vector3.UnitY,cfg.GetProperty("yawRadians").GetSingle());
        var shift=new Vector3(cfg.GetProperty("shiftX").GetSingle(),0,cfg.GetProperty("shiftZ").GetSingle());
        int cut=cfg.GetProperty("cut").GetInt32();
        float[] clock=cfg.GetProperty("sourceTimes").EnumerateArray().Select(j=>j.GetSingle()).ToArray();
        Require(clock.Length==433 && clock[0]==0 && clock[^1]==432 && clock[cut]==cut &&
                clock.Zip(clock.Skip(1),(a,b)=>b>a).All(v=>v),"Strictly forward and complete");
        var originalFall=layout.Decode(ReadPinned(Path.Combine(source,"stock-counter-pose-check","soldier.gani"),
                       "79455e7e3bb927d11511cbd70c8537b4a65b9f80d0e17f493e8695190e3f6c6e"));
        var fallen=Pose(originalFall,originalFall.FrameCount);
        var all=Enumerable.Range(0,model.Bones.Count).ToArray();
        var fitAll=new RiseError();var fitPrimary=new RiseError();var fractionalAll=new RiseError();var fractionalPrimary=new RiseError();
        var floorJoin=new RiseError();var floorPrimary=new RiseError();var floorCore=new RiseError();
        var sectionJoin=new RiseError();var outputs=new List<object>();
        RiseJoint[]? prevEnd=null;
        using var poses=new BinaryWriter(File.Open("authored-getup.world.f32",FileMode.CreateNew,FileAccess.Write));
        foreach(var (name,first,last) in new[]{("settle-and-rise",0,cut),("rise-and-ready",cut,432)})
        {
            byte[] body=RiseBody(original,layout,clock[first..(last+1)],heading,shift);
            var baked=layout.Decode(body);
            Require(baked.FrameCount==last-first && baked.Tracks.SelectMany(a=>a.Channels).Count()==56,"Readback timeline");
            for(int f=first;f<=last;f++)
            {
                var expected=Pose(original,clock[f]).Select(j=>new RiseJoint(Vector3.Transform(j.P,heading)+shift,
                                                        Quaternion.Normalize(heading*j.Q))).ToArray();
                var actual=Pose(baked,f-first);
                fitAll.Compare(expected,actual,all,f);fitPrimary.Compare(expected,actual,drives.Keys,f);
                if(f==0){floorJoin.Compare(fallen,actual,all,0);floorPrimary.Compare(fallen,actual,drives.Keys,0);floorCore.Compare(fallen,actual,Landmarks,0);}
                if(f==first && prevEnd!=null){sectionJoin.Compare(prevEnd,actual,all,f);continue;}
                if(f==last)prevEnd=actual;
                foreach(var j in actual)
                    foreach(float v in new[]{j.P.X,j.P.Y,j.P.Z,j.Q.X,j.Q.Y,j.Q.Z,j.Q.W})poses.Write(v);
            }
            for(int f=first;f<last;f++)
            {
                for(int q=1;q<4;q++)
                {
                    float frac=q*.25f;
                    float t=clock[f]*(1-frac)+clock[f+1]*frac;
                    var expected=Pose(original,t).Select(j=>new RiseJoint(Vector3.Transform(j.P,heading)+shift,
                                                              Quaternion.Normalize(heading*j.Q))).ToArray();
                    var actual=Pose(baked,f-first+frac);
                    fractionalAll.Compare(expected,actual,all,4*f+q);
                    fractionalPrimary.Compare(expected,actual,drives.Keys,4*f+q);
                }
            }
            string file="dd-counter-"+name+".gani.body";
            using(var fs=File.Open(file,FileMode.CreateNew,FileAccess.Write))fs.Write(body);
            outputs.Add(new{name,file,first,last,bytes=body.Length,sha256=Convert.ToHexString(SHA256.HashData(body)).ToLowerInvariant()});
        }
        poses.Flush();
        Require(poses.BaseStream.Length==433L*96*28,"Every actual world pose through terminal");
        using var evidence=File.Open("COUNTER-RISE-ACTIONS.PRIVATE.json",FileMode.CreateNew,FileAccess.Write);
        JsonSerializer.Serialize(evidence,new{outputs,cut,samples=433,strictlyForward=true,
            constantYawRadians=cfg.GetProperty("yawRadians").GetDouble(),constantShiftXZ=new[]{shift.X,shift.Z},
            fitAll,fitPrimary,fractionalAll,fractionalPrimary,floorJoin,floorPrimary,floorCore,sectionJoin,ordinaryGameplay=false},
            new JsonSerializerOptions{WriteIndented=true});
    }
}
