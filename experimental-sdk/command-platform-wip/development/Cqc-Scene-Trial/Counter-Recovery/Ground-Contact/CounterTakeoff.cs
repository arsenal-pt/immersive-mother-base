using System.Numerics;
using System.Security.Cryptography;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;

internal static class CurveCli { static void Main(string[] a)=>CounterTransfer.CheckTakeoff(a); }

internal static partial class CounterTransfer
{
    // Fit the native cubic tangent at each integer key, keeping all its stored positions.
    // The normal matrix is tridiagonal because only neighbouring tangents affect an interval.
    static Vector3[] FitTangents(Vector3[] keys,Vector3[] targets,float[] heights,int sub,float groundWeight)
    {
        int n=keys.Length;
        float[] w0=new float[n],w1=new float[n];var rhs=new Vector3[n];
        for(int i=1;i<n;i++)w0[i]=.00001f;
        for(int i=0;i<n-1;i++)for(int k=1;k<sub;k++)
        {
            float u=(float)k/sub;
            int sample=i*sub+k;
            float a=FoxVectormath.HermiteGame(u,Vector3.Zero,Vector3.Zero,Vector3.UnitX,Vector3.Zero).X;
            float b=FoxVectormath.HermiteGame(u,Vector3.Zero,Vector3.Zero,Vector3.Zero,Vector3.UnitX).X;
            var basePoint=FoxVectormath.HermiteGame(u,keys[i],keys[i+1],Vector3.Zero,Vector3.Zero);
            var d=targets[sample]-basePoint;
            float w=1+(groundWeight-1)*Math.Clamp((.025f-heights[sample])/.025f,0,1);
            if(i==0){w0[1]+=w*(a+b)*(a+b);rhs[1]+=w*(a+b)*d;continue;}
            w0[i]+=w*a*a;w0[i+1]+=w*b*b;w1[i]+=w*a*b;
            rhs[i]+=w*a*d;rhs[i+1]+=w*b*d;
        }
        for(int i=2;i<n;i++)
        {
            float scale=w1[i-1]/w0[i-1];w0[i]-=scale*w1[i-1];rhs[i]-=scale*rhs[i-1];
        }
        var tangents=new Vector3[n];tangents[^1]=rhs[^1]/w0[^1];
        for(int i=n-2;i>0;i--)tangents[i]=(rhs[i]-w1[i]*tangents[i+1])/w0[i];
        tangents[0]=tangents[1];
        return tangents;
    }

    static byte[] AnkleCurve(byte[] source,Layout layout,int slot,Vector3[] positions,Vector3[] tangents)
    {
        var mini=TrackMiniHeader.Read(new LeReader(source,0),layout.Header.UnitCount,layout.Header.SegmentCount);
        int flagsAt=TrackMiniHeader.BaseSize+mini.ParamCount*8;
        int tableAt=LeReader.Align(flagsAt+layout.Header.UnitCount,4);
        int unit=0,firstSlot=0;
        while(firstSlot+layout.Units[unit].Segments.Count<=slot)firstSlot+=layout.Units[unit++].Segments.Count;
        var vectors=layout.Units[unit].Segments.Count(s=>s.TdType is GaniSegmentType.Vector3 or GaniSegmentType.VectorDiff);
        Require(vectors==1 && mini.SegmentHeaders[slot].ComponentBitSize==32,"Unambiguous ankle control");
        int[] starts=mini.SegmentHeaders.Select((h,i)=>tableAt+4*i+h.DataOffset).ToArray();
        Require(starts.Zip(starts.Skip(1),(a,b)=>a<b).All(x=>x),"Increasing original clip offsets");
        using var result=new MemoryStream();using var w=new BinaryWriter(result);
        w.Write(source,0,starts[0]);result.Position=flagsAt+unit;
        w.Write((byte)(source[flagsAt+unit]|2));result.Position=starts[0];
        void Vector(Vector3 v){w.Write(v.X);w.Write(v.Y);w.Write(v.Z);}
        for(int s=0;s<starts.Length;s++)
        {
            int start=checked((int)result.Position),entry=tableAt+4*s,offset=start-entry;
            Require(offset>0 && offset<0x1000000,"Finite motion segment offset");
            result.Position=entry+1;w.Write((byte)offset);w.Write((byte)(offset>>8));w.Write((byte)(offset>>16));
            result.Position=start;
            if(s==slot)
            {
                Vector(positions[0]);
                for(int i=1;i<positions.Length;i++){w.Write((byte)1);Vector(positions[i]);Vector(tangents[i]);}
                if((result.Position&1)!=0)w.Write((byte)0);
            }
            else w.Write(source,starts[s],(s+1<starts.Length?starts[s+1]:source.Length)-starts[s]);
        }
        w.Write(new byte[(16-(int)result.Length%16)%16]);return result.ToArray();
    }

    public static void CheckTakeoff(string[] args)
    {
        string ground=args[0],stock=args[1],pair=args[2],bankFile=args[3];
        var weights=JsonDocument.Parse(File.ReadAllBytes(Path.Combine(ground,"SOLE-WEIGHTS.PRIVATE.json"))).RootElement;
        Require(weights.GetProperty("bodySha").GetString()=="284f02d73a6f8ed4aa51ed28655edbe5e8b1c49f7992dd8bc8d17b3ba2bebcb0","Ordinary DDS3 geometry");
        var soles=new[]{"left","right"}.Select(side=>weights.GetProperty("feet").GetProperty(side).EnumerateArray().Select(v=>
            v.EnumerateArray().Select(i=>new SkinWeight(i.GetProperty("bone").GetInt32(),i.GetProperty("weight").GetSingle(),StepVec(i.GetProperty("local")))).ToArray()).ToArray()).ToArray();
        var bank=ReadPinned(bankFile,"aa2204f1e453fcde568460a676c8cb44129a66177393d2cc8ef9f81834ef77cf");
        var info=Record(Path.Combine(pair,"soldier2-binding","SOLDIER2-BINDING-COMPARISON.PRIVATE.json"),"667c057c64f12633ab47ceeb9d2952ee626a77c05cff7530c5c3510232f46ffc");
        var layout=Layout.Read(bank,info.GetProperty("commonInfoNodes")[0].GetProperty("offset").GetInt32());
        var model=Skeleton(Record(Path.Combine(pair,"DDS3-RIG-JOIN.PRIVATE.json"),"d4f92e666997e888fa4605fa786c456adc8c884e8b89d9189ec5048725b369b6"),96);
        var rig=FrigFile.Parse(ReadPinned(Path.Combine(stock,"player2-rig-index-check","human_finger.frig"),"634c585c6b04c8d3b6118e72c4f4112c3385e927132977c96295095c5ff9d183"));
        var ids=model.Bones.Select(b=>b.NameIndex).ToArray();var drives=rig.ResolveBoneDrives(model.Names,ids,18,out int mapped);
        var ik=rig.ResolveIkJobs(model.Names,ids,18);var ops=SoldierHelpers(pair).Operators;
        Require(mapped==53 && ik.Count==4 && ops.Count==27,"Complete source rig");
        RiseJoint[] Pose(GaniAnimation clip,float t)
        {
            AnimSkinner.BuildPalette(model,clip,t,drives,ikJobs:ik,frig:rig,helpBones:ops);
            var h=Quaternion.Normalize(clip.ChannelBySeg(0)!.SampleRot(t));var p=clip.ChannelBySeg(1)!.SampleVec(t);
            return AnimSkinner.LastAnimWorld!.Select(m=>new RiseJoint(Vector3.Transform(m.Translation,h)+p,
                Quaternion.Normalize(h*Quaternion.CreateFromRotationMatrix(m)))).ToArray();
        }
        var src=layout.Decode(ReadPinned(Path.Combine(stock,"stock-counter-pose-check","soldier.gani"),"79455e7e3bb927d11511cbd70c8537b4a65b9f80d0e17f493e8695190e3f6c6e"));
        var g=JsonDocument.Parse(File.ReadAllBytes(Path.Combine(ground,"GROUND-FIT-READBACK.PRIVATE.json"))).RootElement;
        var bytes=ReadPinned(Path.Combine(ground,"dd-ground-fall.gani.body"),g.GetProperty("outputs").GetProperty("fall").GetProperty("bodySha").GetString()!);
        var linear=layout.Decode(bytes);
        const int slot=19,sub=16;int n=src.FrameCount+1,size=(n-1)*sub+1;
        var key=Enumerable.Range(0,n).Select(i=>linear.ChannelBySeg(slot)!.SampleVec(i)).ToArray();
        var targets=new Vector3[size];var floor=new float[size];var sourceShoe=new Vector3[size][];
        for(int k=0;k<size;k++)
        {
            float t=(float)k/sub;var pose=Pose(src,t);
            sourceShoe[k]=SkinSole(soles[1],pose);
            floor[k]=sourceShoe[k].Min(v=>v.Y);
            targets[k]=src.ChannelBySeg(slot)!.SampleVec(t)+Vector3.UnitY*Math.Max(0,-.0015f-floor[k]);
        }
        var outcomes=new Dictionary<string,object>();
        foreach(float weight in new[]{0f,1f,8f,32f})
        {
            string label=weight==0?"linear":"cubic"+weight;
            var raw=weight==0?bytes:AnkleCurve(bytes,layout,slot,key,FitTangents(key,targets,floor,sub,weight));
            var output=layout.Decode(raw);
            Require(output.FrameCount==n-1 && output.ChannelBySeg(slot)!.IsHermite==(weight!=0),"Independent native-curve readback");
            var all=Enumerable.Range(0,96).ToArray();var endpoint=new RiseError();
            endpoint.Compare(Pose(linear,0),Pose(output,0),all,0);endpoint.Compare(Pose(linear,n-1),Pose(output,n-1),all,n-1);
            float dip=0,hover=0,nearXZ=0,airY=0,anyXZ=0,nonfoot=0,maxAngle=0,maxExtraSpeed=0,prevOld=0,prevNew=0;
            int hoverAt=0,dipAt=0,lateralAt=0;
            var unaffected=Enumerable.Range(0,56).Where(i=>i!=slot).ToArray();
            for(int k=0;k<size;k++)
            {
                float t=(float)k/sub;var pose=Pose(output,t);var current=SkinSole(soles[1],pose);
                float lo=current.Min(v=>v.Y);var prior=sourceShoe[k];float before=floor[k];
                if(lo<dip){dip=lo;dipAt=k;}
                if(before<.0025f && lo-Math.Max(0,before)>hover){hover=lo-Math.Max(0,before);hoverAt=k;}
                if(before>.025f)airY=Math.Max(airY,Math.Abs(lo-before));
                if(k>0)maxExtraSpeed=Math.Max(maxExtraSpeed,Math.Abs(lo-prevNew)-Math.Abs(before-prevOld));
                prevNew=lo;prevOld=before;
                for(int v=0;v<prior.Length;v++)
                {
                    float d=new Vector2(current[v].X-prior[v].X,current[v].Z-prior[v].Z).Length();anyXZ=Math.Max(anyXZ,d);
                    if(before<.0025f && prior[v].Y<=before+.02f && d>nearXZ){nearXZ=d;lateralAt=k;}
                }
                foreach(int i in unaffected)
                {
                    var a=linear.ChannelBySeg(i)!;var b=output.ChannelBySeg(i)!;
                    if(a.IsRot)maxAngle=Math.Max(maxAngle,(float)Angle(a.SampleRot(t),b.SampleRot(t)));
                    else nonfoot=Math.Max(nonfoot,Vector3.Distance(a.SampleVec(t),b.SampleVec(t)));
                }
            }
            if(weight>0){using var fp=File.Open(label+"-fall.gani.body",FileMode.CreateNew);fp.Write(raw);}
            outcomes[label]=new{rightAnkleOnly=true,sha256=Convert.ToHexString(SHA256.HashData(raw)).ToLowerInvariant(),
                samples=size,endpoint,dip,hover,nearXZ,anyXZ,airY,maxExtraSpeed,nonfoot,maxAngle,
                hoverAt=(float)hoverAt/sub,dipAt=(float)dipAt/sub,lateralAt=(float)lateralAt/sub};
        }
        SaveStepRecord("TAKEOFF-CURVES.PRIVATE.json",new{outcomes,sourceIntervals=n-1,control=slot,timedKeysPreserved=true,gameplay=false});
    }
}
