using System.Numerics;
using System.Security.Cryptography;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;

internal static class CounterReadback
{
    static void Require(bool ok, string msg)
    {
        if (!ok) throw new InvalidDataException(msg);
    }

    static string Sha(byte[] data) => Convert.ToHexString(SHA256.HashData(data)).ToLowerInvariant();

    static byte[] Pinned(string path, string pin)
    {
        byte[] value = File.ReadAllBytes(path);
        Require(Sha(value) == pin, "Input changed: " + path);
        return value;
    }

    static byte[] Staged(JsonElement row, string part)
    {
        var known = row.GetProperty(part);
        byte[] data = Pinned(known.GetProperty("file").GetString()!, known.GetProperty("sha256").GetString()!);
        Require(data.Length == known.GetProperty("bytes").GetInt32(), "Stage bytes");
        return data;
    }

    static float[] V(Vector3 v) => new[] { v.X, v.Y, v.Z };
    static float[] Q(Quaternion q) => new[] { q.X, q.Y, q.Z, q.W };
    static Vector4 Vec4(JsonElement j)
    {
        return new(j[0].GetSingle(), j[1].GetSingle(), j[2].GetSingle(), j[3].GetSingle());
    }

    static object ReadMtp(byte[] data, JsonElement row)
    {
        var h = TrackHeader.Read(new LeReader(data));
        Require(h.FrameCount == row.GetProperty("frameCount").GetInt32(), "MTP duration");
        var byOffset = new List<(int Unit, TrackUnit Data, int Segment, int KeyStart)>();
        var pointIds = row.GetProperty("actualMtpUnits").EnumerateArray().ToArray();
        Require(pointIds.Length == h.UnitCount, "MTP unit count");
        for (int i = 0; i < h.UnitCount; ++i)
        {
            int unitAt = h.UnitOffsets[i];
            var u = TrackUnit.Read(new LeReader(data, unitAt));
            Require(u.Name.ToString("x8") == pointIds[i].GetProperty("nameHash").GetString(), "MTP unit identity");
            Require(u.UnitFlags == pointIds[i].GetProperty("flags").GetInt32(), "MTP unit flags");
            for (int n = 0; n < u.Segments.Count; ++n)
            {
                var sg = u.Segments[n];
                int start = unitAt + TrackUnit.BaseSize + TrackData.EntrySize*n + sg.DataOffset;
                Require(sg.DataOffset > 0 && start < data.Length, "MTP segment address");
                var meta = pointIds[i].GetProperty("segments")[n];
                Require(start == meta.GetProperty("dataOffset").GetInt32() &&
                        (int)sg.TdType == meta.GetProperty("type").GetInt32() &&
                        sg.ComponentBitSize == meta.GetProperty("bits").GetInt32(), "MTP segment descriptor");
                byOffset.Add((i, u, n, start));
            }
        }
        Require(byOffset.Count == h.SegmentCount, "MTP segment count");
        int[] bounds = byOffset.Select(x => x.KeyStart).Distinct().Order().Append(data.Length).ToArray();
        var decoded = new List<object>();
        foreach(var item in byOffset)
        {
            var sd = item.Data.Segments[item.Segment];
            int end = bounds.First(x => x > item.KeyStart);
            Require(sd.TdType is GaniSegmentType.Quat or GaniSegmentType.Vector3, "Unknown motion-point type");
            byte[] bytes = data[item.KeyStart..end];
            var keys = AnimBitReader.DecodeSegment(bytes, 0, sd.TdType, sd.ComponentBitSize,
                                                    item.Data.IsStatic, (item.Data.UnitFlags & 2) != 0, h.FrameCount);
            int rawFrames = keys.Deltas.Sum();
            Require(rawFrames == (item.Data.IsStatic ? 0 : h.FrameCount), "MTP temporal coverage");
            var values = sd.TdType == GaniSegmentType.Quat ? keys.Quats.Select(Q).ToArray() : keys.Vecs.Select(V).ToArray();
            Require(values.Length == keys.Count && values.SelectMany(x => x).All(float.IsFinite), "MTP values");
            decoded.Add(new { nameHash=item.Data.Name.ToString("x8"),
                              parentHash=pointIds[item.Unit].GetProperty("parentHash").GetString(),
                              slot=item.Segment, segmentType=sd.TdType.ToString(), bits=sd.ComponentBitSize,
                              keyStart=item.KeyStart, keyEndExclusive=end, keyExtentSha256=Sha(bytes),
                              flags=item.Data.UnitFlags, rawFrames, deltas=keys.Deltas, values });
        }
        return new { unitCount=h.UnitCount, segmentCount=h.SegmentCount, storedScale=h.FrameScaleByte,
                     rawFrameCount=h.FrameCount, decoded };
    }

    static object SoldierPose(GaniAnimation gan)
    {
        string rigMapPath=@"C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e/motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification/DDS3-RIG-JOIN.PRIVATE.json";
        var rigMap=JsonDocument.Parse(Pinned(rigMapPath,"d4f92e666997e888fa4605fa786c456adc8c884e8b89d9189ec5048725b369b6")).RootElement;
        const string fpk=@"C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e/motherbase-cutscene-training-20261026/selected-cinematic-packages-01/f30050_d000.fpk";
        byte[] frigBytes=new byte[2648];
        using (var file=File.OpenRead(fpk)) { file.Position=3696; file.ReadExactly(frigBytes); }
        string frigSha=Sha(frigBytes);
        Require(frigSha=="634c585c6b04c8d3b6118e72c4f4112c3385e927132977c96295095c5ff9d183","Exact human_finger FRIG");
        var frig=FrigFile.Parse(frigBytes);
        Require(frig.RigUnitCount==18 && frig.SegmentCount==56,"Expected Soldier FRIG dimensions");

        var model=new AnimSkeleton();
        foreach (var node in rigMap.GetProperty("fmdlBoneHierarchy").EnumerateArray())
        {
            int i=node.GetProperty("boneIndex").GetInt32();
            int p=node.GetProperty("parentIndex").GetInt32();
            Require(i==model.Bones.Count && p<i,"Expected parent-first verified FMDL hierarchy");
            model.Names.Add(Convert.ToUInt64(node.GetProperty("nameHash64").GetString()!,16));
            model.Bones.Add(new(i,p,Vec4(node.GetProperty("localPosition4f")),Vec4(node.GetProperty("modelPosition4f"))));
        }
        Require(model.Bones.Count==96,"Expected DDS3 hierarchy");
        var indices=model.Bones.Select(x=>x.NameIndex).ToArray();
        var drives=frig.ResolveBoneDrives(model.Names,indices,18,out int match);
        var jobs=frig.ResolveIkJobs(model.Names,indices,18);
        Require(match==53 && jobs.Count==4,"Original DDS3 rig projection");

        var samples=new List<object>();
        var points=new[] {0,9,15,30,41,52,65,77,100,105,110,130,143,166,181,182};
        double largestDelta=0;
        Matrix4x4[]? prev=null;
        for (int i=0; i<=gan.FrameCount; ++i)
        {
            AnimSkinner.BuildPalette(model,gan,i,drives,ikJobs:jobs,frig:frig);
            var pose=AnimSkinner.LastAnimWorld!;
            Require(pose.Length==96,"Pose shape");
            Require(pose.All(m=>V(m.Translation).Concat(Q(Quaternion.CreateFromRotationMatrix(m))).All(float.IsFinite)),
                    "Nonfinite pose at raw frame " + i);
            if(prev is not null)
                foreach(int n in drives.Keys)
                    largestDelta=Math.Max(largestDelta,Vector3.Distance(pose[n].Translation,prev[n].Translation));
            prev=pose.ToArray();
            if(points.Contains(i))
                samples.Add(new { rawFrame=i, pivotPositions=pose.Select(m=>V(m.Translation)).ToArray(),
                                  pivotOrientations=pose.Select(m=>Q(Quaternion.CreateFromRotationMatrix(m))).ToArray() });
        }
        return new { rigMapPath, rigMapSha256=rigMapPath.Length>0?Sha(File.ReadAllBytes(rigMapPath)):"",
                     modelFmdlSha256="284f02d73a6f8ed4aa51ed28655edbe5e8b1c49f7992dd8bc8d17b3ba2bebcb0",
                     frigSourceFpk=fpk, frigByteOffset=3696, frigSha256=frigSha, modelBoneCount=model.Bones.Count,
                     drivenBones=match, ikJobs=jobs.Count, framesInclusive=gan.FrameCount+1,
                     maxPrimaryPivotStep=largestDelta, selectedSamples=samples };
    }

    static void Main()
    {
        var doc=JsonDocument.Parse(Pinned("COUNTER-INPUTS.PRIVATE.json","cbdf3b73dad5a3f98de2e8a94e6e109a9cd52c82ffa7d5cacc12e62b34ce3877")).RootElement;
        var results=new Dictionary<string, object>();
        foreach (var src in doc.GetProperty("selected").EnumerateArray())
        {
            string role=src.GetProperty("role").GetString()!;
            var (h, units, skel)=GaniFile.ReadCommonInfoV2(Staged(src,"common"));
            Require(h is not null && h.SegmentCount==56 && units.Count==18,"Shared layout shape");
            GaniAnimation body=GaniFile.DecodeV2Gani(Staged(src,"body"), h!, units, skel);
            Require(body.FrameCount==src.GetProperty("frameCount").GetInt32(),"GANI duration");
            var slotTypes=units.Select(u=>new { nameHash=u.Name.ToString("x8"),
                           segments=u.Segments.Select(s=>(int)s.TdType).ToArray() }).ToArray();
            var rawChannels=body.Tracks.SelectMany(t=>t.Channels).Count();
            Require(rawChannels>0,"No decoded body channels");
            var mtp=ReadMtp(Staged(src,"motionPoint"),src);
            var pose=role=="soldier"? SoldierPose(body) : null;
            results.Add(role,new { rawFrames=body.FrameCount, rawChannels, slotTypes, mtp,
                                   stockDds3Pose=pose, playerOwnRigDecoded=false });
            Console.WriteLine("{0}: {1} raw frames, {2} body channels, {3}",role,body.FrameCount,rawChannels,
                              pose is not null?"DDS3 bone solver passed":"player own rig held");
        }
        using FileStream f=File.Open("COUNTER-READBACK.PRIVATE.json",FileMode.CreateNew,FileAccess.Write);
        JsonSerializer.Serialize(f,new { source="Fox_Parser independent GANI2 and bit reader",
             noNativePlayback=true, storedScaleIsNotAFpsClaim=true,
             mtpTransformBasis="Stored point-local relative channels, exact named-parent hashes retained. No world parent frame or attachment controller inferred.",
             roles=results },new JsonSerializerOptions { WriteIndented=true });
    }
}
