using System.Numerics;
using System.Security.Cryptography;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;

internal static class PlayerCounterReadback
{
    static string Sha(byte[] data) => Convert.ToHexString(SHA256.HashData(data)).ToLowerInvariant();
    static void Require(bool value, string reason)
    {
        if (!value) throw new InvalidDataException(reason);
    }
    static byte[] Pinned(string path, string sha)
    {
        byte[] bytes=File.ReadAllBytes(path);
        Require(Sha(bytes)==sha,"Resource identity changed: "+path);
        return bytes;
    }
    static Vector4 V4(JsonElement v) => new(v[0].GetSingle(),v[1].GetSingle(),v[2].GetSingle(),v[3].GetSingle());
    static float[] Pos(Matrix4x4 m) => new[]{m.M41,m.M42,m.M43};
    static float[] Rot(Matrix4x4 m)
    {
        Quaternion q=Quaternion.CreateFromRotationMatrix(m);
        return new[]{q.X,q.Y,q.Z,q.W};
    }
    static bool Finite(Matrix4x4 m) =>
        new[]{m.M11,m.M12,m.M13,m.M14,m.M21,m.M22,m.M23,m.M24,m.M31,m.M32,m.M33,m.M34,m.M41,m.M42,m.M43,m.M44}.All(float.IsFinite);

    static void Main()
    {
        const string old=@"C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e/motherbase-scene-asset-identification-20261118/weapon-handoff-check/stock-counter-pose-check";
        const string binding="PLAYER2-STOCK-RIG-BINDING.PRIVATE.json";
        const string bindingSha="33458857d8e2649ee1f714b52eea2bb3e8b581559942cc36e5760657b3376dbd";
        const string archiveManifestSha="cbdf3b73dad5a3f98de2e8a94e6e109a9cd52c82ffa7d5cacc12e62b34ce3877";
        const string bodySha="8a983053f1bf9e1b7021fcc5b6c5d7e80e5107b9d10e4a7b0b322c17a7bc45f6";
        const string modelSha="9f06e0cd4e7a97bcba0884d8b27f6986ecba91d5f1a7f69ee64abf30ef7ac009";
        const string frigSha="634c585c6b04c8d3b6118e72c4f4112c3385e927132977c96295095c5ff9d183";
        const string helperSha="22f2a52857888c90d6fa92ce82d31ad6328522ce3c8ecfb95fa3515bf9f07d51";
        var proof=JsonDocument.Parse(Pinned(binding,bindingSha)).RootElement;
        _=Pinned("sna0_main0_def.fmdl",modelSha);
        var inputs=JsonDocument.Parse(Pinned(Path.Combine(old,"COUNTER-INPUTS.PRIVATE.json"),archiveManifestSha)).RootElement;
        var input=inputs.GetProperty("selected").EnumerateArray().Single(x=>x.GetProperty("role").GetString()=="player");
        var common=input.GetProperty("common");
        byte[] trk=Pinned(Path.Combine(old,common.GetProperty("file").GetString()!),common.GetProperty("sha256").GetString()!);
        var bodyPin=input.GetProperty("body");
        Require(bodyPin.GetProperty("sha256").GetString()==bodySha,"Wrong exact counter body pinned");
        byte[] body=Pinned(Path.Combine(old,bodyPin.GetProperty("file").GetString()!),bodySha);
        var (header,units,skel)=GaniFile.ReadCommonInfoV2(trk);
        Require(header is not null && units.Count==18 && header.SegmentCount==56,"Unexpected player layout");
        var anim=GaniFile.DecodeV2Gani(body,header!,units,skel);
        Require(anim.FrameCount==167 && anim.Tracks.SelectMany(t=>t.Channels).Count()==56,"Expected every original channel");

        var rig=FrigFile.Parse(Pinned("human_finger.frig",frigSha));
        var details=FrdvFile.TryParse(Pinned("sna0_main0_def.frdv",helperSha));
        Require(rig.RigUnitCount==18 && rig.SegmentCount==56,"Exact named FRIG/MTAR shape");
        Require(details is not null && details.Operators.Count>0,"Owned Snake FRDV parse");
        var skeleton=new AnimSkeleton();
        foreach (var bone in proof.GetProperty("fmdlBoneHierarchy").EnumerateArray())
        {
            int i=bone.GetProperty("boneIndex").GetInt32(),p=bone.GetProperty("parentIndex").GetInt32();
            Require(i==skeleton.Bones.Count && p<i,"Exact FMDL index/parent ordering");
            skeleton.Names.Add(Convert.ToUInt64(bone.GetProperty("nameHash64").GetString()!,16));
            skeleton.Bones.Add(new(i,p,V4(bone.GetProperty("localPosition4f")),V4(bone.GetProperty("modelPosition4f"))));
        }
        Require(skeleton.Bones.Count==153,"Wrong stock model skeleton");
        int[] indices=skeleton.Bones.Select(b=>b.NameIndex).ToArray();
        var drives=rig.ResolveBoneDrives(skeleton.Names,indices,18,out int linked);
        var ik=rig.ResolveIkJobs(skeleton.Names,indices,18);
        Require(linked==53 && ik.Count==4,"Exact FRIG-driven bones and IK jobs");

        var saved=new List<object>();
        var selected=new HashSet<int>{0,9,15,30,41,52,65,77,100,105,110,130,143,166,167};
        float maxPivotStep=0;
        float maxHelperPositionDelta=0;
        float maxHelperRotationDeg=0;
        int[] helperObservable=new int[skeleton.Bones.Count];
        Matrix4x4[]? previous=null;
        for(int frame=0;frame<=anim.FrameCount;++frame)
        {
            AnimSkinner.BuildPalette(skeleton,anim,frame,drives,ikJobs:ik,frig:rig,helpBones:details!.Operators);
            Matrix4x4[] pose=AnimSkinner.LastAnimWorld!.ToArray();
            Require(pose.Length==skeleton.Bones.Count && pose.All(Finite),"Nonfinite stock player pose "+frame);
            if(previous is not null)
                foreach(int b in drives.Keys)
                    maxPivotStep=Math.Max(maxPivotStep,Vector3.Distance(previous[b].Translation,pose[b].Translation));
            previous=pose;
            if(!selected.Contains(frame)) continue;
            saved.Add(new{rawFrame=frame,positions=pose.Select(Pos).ToArray(),q=pose.Select(Rot).ToArray()});

            AnimSkinner.BuildPalette(skeleton,anim,frame,drives,ikJobs:ik,frig:rig);
            Matrix4x4[] noHelper=AnimSkinner.LastAnimWorld!;
            for(int i=0;i<pose.Length;i++)
            {
                float dp=Vector3.Distance(noHelper[i].Translation,pose[i].Translation);
                Quaternion a=Quaternion.Normalize(Quaternion.CreateFromRotationMatrix(noHelper[i]));
                Quaternion b=Quaternion.Normalize(Quaternion.CreateFromRotationMatrix(pose[i]));
                float dr=float.RadiansToDegrees(2*MathF.Acos(Math.Clamp(Math.Abs(Quaternion.Dot(a,b)),0f,1f)));
                maxHelperPositionDelta=Math.Max(maxHelperPositionDelta,dp);
                maxHelperRotationDeg=Math.Max(maxHelperRotationDeg,dr);
                if(dp>.00001f || dr>.1f) helperObservable[i]++;
            }
        }
        var result=new { model="Stock normal fatigues Snake",bindingSha,modelSha,frigSha,helperSha,bodySha,
                         fileAndRigCompatibilityOnly=true,rawFrames=anim.FrameCount,bodyChannels=56,posesThroughTerminal=anim.FrameCount+1,
                         modelBones=skeleton.Bones.Count,frigDrivenBones=linked,ikSolverJobs=ik.Count,
                         helpBoneOps=details!.Operators.Count,
                         helperTypes=details.Operators.GroupBy(x=>x.Type).ToDictionary(g=>g.Key,g=>g.Count()),
                         helperObservableChangedBones=helperObservable.Count(x=>x>0),
                         maxHelperPositionDelta,maxHelperRotationDeg,maxPivotStep,selectedSamples=saved,
                         nativePairOrPropProof=false };
        using var target=File.Open("PLAYER2-COUNTER-READBACK.PRIVATE.json",FileMode.CreateNew,FileAccess.Write);
        JsonSerializer.Serialize(target,result,new JsonSerializerOptions{WriteIndented=true});
        Console.WriteLine("PASS: {0} poses through terminal, {1} FMDL bones, {2} mapped FRIG, {3} IK jobs, {4} FRDV operators, {5} sampled bones affected by helpers",
                          anim.FrameCount+1,skeleton.Bones.Count,linked,ik.Count,details.Operators.Count,helperObservable.Count(x=>x>0));
    }
}
