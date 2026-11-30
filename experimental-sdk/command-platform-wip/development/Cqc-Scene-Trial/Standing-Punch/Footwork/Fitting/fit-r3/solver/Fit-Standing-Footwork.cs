using System.Numerics;
using System.Security.Cryptography;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;

internal static partial class CounterTransfer
{
    // Compare a real material point in the horizontal plane and the lowest point of its boot vertically.
    static Vector3 MeasureContact(SkinWeight[][] shoe, RiseJoint[] pose, int vertex)
    {
        var material = SkinSole(shoe, pose);
        var position = material[vertex];
        position.Y = material.Min(point => point.Y);
        return position;
    }

    static Vector3 FootIncrement(Vector3 jx, Vector3 jy, Vector3 jz, Vector3 residual)
    {
        // Damped least squares keeps near-extended knees finite.
        const float damping = .001f;
        var a = new Vector3(Vector3.Dot(jx,jx)+damping, Vector3.Dot(jx,jy), Vector3.Dot(jx,jz));
        var b = new Vector3(a.Y, Vector3.Dot(jy,jy)+damping, Vector3.Dot(jy,jz));
        var c = new Vector3(a.Z, b.Z, Vector3.Dot(jz,jz)+damping);
        var d = new Vector3(Vector3.Dot(jx,residual), Vector3.Dot(jy,residual), Vector3.Dot(jz,residual));
        var bc = Vector3.Cross(b,c);
        float det = Vector3.Dot(a,bc);
        Require(float.IsFinite(det) && det > 0f, "Finite calibrated ankle response");
        return new Vector3(Vector3.Dot(d,bc),Vector3.Dot(a,Vector3.Cross(d,c)),Vector3.Dot(a,Vector3.Cross(b,d)))/det;
    }

    static byte[] FitPlantedFeet(string name, byte[] raw, Func<byte[],GaniAnimation> decode, Func<GaniAnimation,float,RiseJoint[]> pose,
        SkinWeight[][][] shoes, JsonElement plan, string output, int[] upper)
    {
        var source = decode(raw);
        int n = source.FrameCount;
        string sourceHash = Convert.ToHexString(SHA256.HashData(raw)).ToLowerInvariant();
        Require(n == plan.GetProperty("frames").GetInt32() && sourceHash == plan.GetProperty("sourceBody").GetString(),
            "Footwork plan source and duration");
        int first = plan.TryGetProperty("first",out var low) ? low.GetInt32() : 0;
        int last = plan.TryGetProperty("last",out var high) ? high.GetInt32() : n;
        Require(first >= 0 && first < last && last <= n, "Authored standing interval");
        var fit = decode(raw);
        var bytes = raw.ToArray();
        bool[] changedRegion = new bool[raw.Length];
        string[] sides = { "left","right" };
        var maxAdjustment = new float[2];
        var residuals = new float[2];
        for (int side = 0; side < 2; side++)
        {
            int slot = side == 0 ? 16 : 19;
            int start = Payload(raw,slot);
            var channel = fit.ChannelBySeg(slot)!;
            var keys = channel.VecKeys;
            var rows = plan.GetProperty("sides").GetProperty(sides[side]).GetProperty("targets").EnumerateArray().ToArray();
            Require(rows.Length == n+1 && keys.Length == n+1 && raw[28+slot*4] == 32 &&
                    channel.Durations.All(d => d == channel.FrameScale), "Complete linear ankle controls");
            for (int f = 0; f <= n; f++)
            {
                if (f < first || f > last) continue;
                int vertex = rows[f].GetProperty("vertex").GetInt32();
                var target = StepVec(rows[f].GetProperty("target"));
                var originalKey = keys[f];
                Vector3 Evaluate() => MeasureContact(shoes[side],pose(fit,f),vertex);
                var measured = Evaluate();
                if (f == first || f == last)
                {
                    Require(Vector3.Distance(target,measured)<.0001f, "Fixed original entry and exit");
                    continue;
                }
                for (int pass = 0; pass < 16; pass++)
                {
                    var error = target-measured;
                    if (error.Length() < .00012f) break;
                    var key = keys[f];
                    const float eps = .001f;
                    Vector3 Derivative(Vector3 axis)
                    {
                        keys[f] = key+axis*eps;
                        return (Evaluate()-measured)/eps;
                    }
                    var x = Derivative(Vector3.UnitX);
                    var y = Derivative(Vector3.UnitY);
                    var z = Derivative(Vector3.UnitZ);
                    keys[f] = key;
                    var update = FootIncrement(x,y,z,error);
                    if (update.Length() > .045f) update = Vector3.Normalize(update)*.045f;
                    bool improved = false;
                    for (int backtrack=0; backtrack<5; backtrack++)
                    {
                        var proposed = key+update*MathF.Pow(.5f,backtrack);
                        if (Vector3.Distance(proposed,originalKey)>.25f) continue;
                        keys[f]=proposed;
                        var tested=Evaluate();
                        if (Vector3.Distance(target,tested)<error.Length())
                        {
                            measured=tested;
                            improved=true;
                            break;
                        }
                    }
                    if (!improved) { keys[f]=key; break; }
                }
                maxAdjustment[side] = Math.Max(maxAdjustment[side],Vector3.Distance(originalKey,keys[f]));
                residuals[side] = Math.Max(residuals[side],Vector3.Distance(target,measured));
                int offset = start+13*f;
                SetStationVector(bytes,offset,keys[f]);
                Array.Fill(changedRegion,true,offset,12);
            }
        }
        int changedBytes=0;
        for (int i=0;i<raw.Length;i++)
        {
            if (raw[i]==bytes[i]) continue;
            Require(changedRegion[i],"Every changed byte belongs to an interior ankle key");
            changedBytes++;
        }
        Require(changedBytes>0,"Footwork correction changed the actual packed motion");
        var final=decode(bytes);
        double bodyEndMm=0,bodyEndDegrees=0,upperMm=0,upperDegrees=0;
        var decodedResidual=new float[2];
        var differencePerJoint = new float[96];
        using (var world = new BinaryWriter(new FileStream(Path.Combine(output,name=="ddwalk_counter"?"corrected-lead.world.f32":name+".world.f32"),FileMode.CreateNew,FileAccess.Write)))
        for (int q=0;q<=4*n;q++)
        {
            float t=q*.25f;
            var a=pose(source,t); var b=pose(final,t);
            if(q<=4*first || q>=4*last) Delta(a,b,ref bodyEndMm,ref bodyEndDegrees);
            foreach(int bone in new int[]{0,1,2,3,4,5,6,7,8,9,10,11,12,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50,51,52,53,54,55,56,57,58,59,60,61,62,63,64,65,66,67,68,69,70,71,72,73,74,75,76,77,78,79,80,81,82,85,88,90,91,92,93,94,95}) Require(Vector3.Distance(a[bone].P,b[bone].P)<.000001f,"All83 nonleg world positions preserved");
            foreach(int bone in upper)
            {
                upperMm=Math.Max(upperMm,1000.0*Vector3.Distance(a[bone].P,b[bone].P));
                upperDegrees=Math.Max(upperDegrees,OrientationError(a[bone].Q,b[bone].Q));
            }
            for (int j=0;j<96;j++) differencePerJoint[j]=Math.Max(differencePerJoint[j],Vector3.Distance(a[j].P,b[j].P));
            if(q%4!=0) continue;
            foreach(var joint in b)
            {
                world.Write(joint.P.X);world.Write(joint.P.Y);world.Write(joint.P.Z);
                world.Write(joint.Q.X);world.Write(joint.Q.Y);world.Write(joint.Q.Z);world.Write(joint.Q.W);
            }
            if(q/4<first || q/4>last) continue;
            for(int side=0;side<2;side++)
            {
                var target=plan.GetProperty("sides").GetProperty(sides[side]).GetProperty("targets")[q/4];
                var measured=MeasureContact(shoes[side],b,target.GetProperty("vertex").GetInt32());
                var error=measured-StepVec(target.GetProperty("target")); if(error.Length()>.0005f) Console.WriteLine($"TARGET_MISS name={name} t={t} side={side} error={error}"); decodedResidual[side]=Math.Max(decodedResidual[side],Vector3.Distance(measured,StepVec(target.GetProperty("target"))));
            }
        }
        Console.WriteLine(JsonSerializer.Serialize(new { name, bodyEndMm, bodyEndDegrees, upperMm, upperDegrees, maxAdjustment, residuals, decodedResidual }));
        Require(decodedResidual.All(v=>v<.0005f),"Weighted material reaches authored contact targets within0.5mm");
        Require(bodyEndMm<.001 && bodyEndDegrees<.001 && upperMm<.05 && upperDegrees<.02,
            "Matched original clock, complete entry and exit, torso, head, arms and hands");
        using(var stream=new FileStream(Path.Combine(output,name+".gani.body"),FileMode.CreateNew,FileAccess.Write)) stream.Write(bytes);
        var result = new { name, first, last, fromSha=sourceHash, toSha=Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant(), n,
            unchangedChannels=54, originalKeyTimesPreserved=true, changedBytes, maxControlAdjustmentM=maxAdjustment,
            fitResidualM=residuals, physicalResidualM=decodedResidual, bodyEndMm, bodyEndDegrees, upperMm, upperDegrees,
            upperJointIds=upper, protectedNonlegPositionCount=83, legDependentRotationHelperIds=new[]{82,85}, changedJoints=Enumerable.Range(0,96).Where(i=>differencePerJoint[i]>.00001f).ToArray() };
        using var receipt=new FileStream(Path.Combine(output,"STANDING-FOOTWORK-FIT.PRIVATE.json"),FileMode.CreateNew,FileAccess.Write);
        JsonSerializer.Serialize(receipt,result,new JsonSerializerOptions{WriteIndented=true});
        return bytes;
    }
}
