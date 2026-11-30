using System.Numerics;
using System.Security.Cryptography;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;

internal static partial class CounterTransfer
{
    static void Require(bool value, string reason)
    {
        if (!value) throw new InvalidDataException(reason);
    }

    static byte[] ReadPinned(string path, string hash)
    {
        byte[] data = File.ReadAllBytes(path);
        Require(Convert.ToHexString(SHA256.HashData(data)).Equals(hash, StringComparison.OrdinalIgnoreCase), path);
        return data;
    }

    static JsonElement Record(string path, string hash) => JsonDocument.Parse(ReadPinned(path, hash)).RootElement;

    static Vector4 V4(JsonElement a) => new(a[0].GetSingle(), a[1].GetSingle(), a[2].GetSingle(), a[3].GetSingle());

    static AnimSkeleton Skeleton(JsonElement binding, int count)
    {
        var model = new AnimSkeleton();
        foreach (var row in binding.GetProperty("fmdlBoneHierarchy").EnumerateArray())
        {
            int i = row.GetProperty("boneIndex").GetInt32(), parent = row.GetProperty("parentIndex").GetInt32();
            Require(i == model.Bones.Count && parent < i, "Bone ordering");
            model.Names.Add(Convert.ToUInt64(row.GetProperty("nameHash64").GetString(), 16));
            model.Bones.Add(new(i, parent, V4(row.GetProperty("localPosition4f")), V4(row.GetProperty("modelPosition4f"))));
        }
        Require(model.Bones.Count == count, "Bone count");
        return model;
    }

    sealed record Layout(TrackHeader Header, List<TrackUnit> Units, List<string> Names)
    {
        public static Layout Read(byte[] bytes, int offset = 0)
        {
            var (h, u, n) = GaniFile.ReadCommonInfoV2(bytes, offset);
            Require(h != null && h.SegmentCount == 56 && u.Count == 18, "18-unit body layout");
            return new(h!, u, n);
        }

        public GaniAnimation Decode(byte[] body) => GaniFile.DecodeV2Gani(body, Header, Units, Names);
        public string Signature() => string.Join("|", Units.Select(u => $"{u.Name:x8}:" +
            string.Join(",", u.Segments.Select(s => (int)s.TdType))));
    }

    static double Angle(Quaternion a, Quaternion b)
    {
        a = Quaternion.Normalize(a); b = Quaternion.Normalize(b);
        var x = new Vector4(a.X, a.Y, a.Z, a.W);
        var y = new Vector4(b.X, b.Y, b.Z, b.W);
        return 4 * Math.Asin(Math.Min(1, Math.Min((x-y).Length(), (x+y).Length()) * .5)) * 180 / Math.PI;
    }

    static object Channels(GaniAnimation from, GaniAnimation to, Layout layout)
    {
        Require(from.FrameCount == to.FrameCount, "Decoded timeline");
        var kinds = layout.Units.SelectMany(u => u.Segments.Select(s => s.TdType)).ToArray();
        double maxPosition = 0, maxRotation = 0;
        int samples = 0;
        for (int slot = 0; slot < kinds.Length; slot++)
        {
            var a = from.ChannelBySeg(slot);
            var b = to.ChannelBySeg(slot);
            Require(a != null && b != null, "Missing control " + slot);
            Require(a!.SegIndex==b!.SegIndex && a.SegType==b.SegType && a.IsRot==b.IsRot &&
                    a.IsStatic==b.IsStatic && a.IsHermite==b.IsHermite && a.FrameScale==b.FrameScale &&
                    a.QuatKeys.SequenceEqual(b.QuatKeys) && a.VecKeys.SequenceEqual(b.VecKeys) &&
                    a.TanKeys.SequenceEqual(b.TanKeys) && a.Durations.SequenceEqual(b.Durations) &&
                    a.InvDur.SequenceEqual(b.InvDur), "Decoded key or timing mismatch " + slot);
            for (int q = 0; q <= from.FrameCount * 4; q++)
            {
                float t = q * .25f;
                if (kinds[slot] is GaniSegmentType.Quat or GaniSegmentType.QuatDiff)
                    maxRotation = Math.Max(maxRotation, Angle(a!.SampleRot(t), b!.SampleRot(t)));
                else
                {
                    Require(kinds[slot] is GaniSegmentType.Vector3 or GaniSegmentType.VectorDiff, "Vector slot type");
                    maxPosition = Math.Max(maxPosition, Vector3.Distance(a!.SampleVec(t), b!.SampleVec(t)));
                }
                samples++;
            }
        }
        Require(maxPosition == 0 && maxRotation == 0, $"Body changed across layouts at {maxPosition}, {maxRotation}");
        return new { samples, controls = kinds.Length, quarterFrameTimes = 4*from.FrameCount+1, maxPosition, maxRotation };
    }

    static object Solve(string label, AnimSkeleton model, GaniAnimation clip, FrigFile rig,
                        IReadOnlyList<FrdvFile.Op>? helpers, JsonElement? prior, bool player)
    {
        int[] idx = model.Bones.Select(b => b.NameIndex).ToArray();
        var drives = rig.ResolveBoneDrives(model.Names, idx, 18, out int mapped);
        var jobs = rig.ResolveIkJobs(model.Names, idx, 18);
        Require(mapped == 53 && jobs.Count == 4, "Actor rig binding");
        var refs = prior is null ? new Dictionary<int, JsonElement>() :
            prior.Value.GetProperty("selectedSamples").EnumerateArray().ToDictionary(r=>r.GetProperty("rawFrame").GetInt32());
        string file = label + ".world.f32";
        using var output = new BinaryWriter(File.Open(file, FileMode.CreateNew, FileAccess.Write));
        double maxReferencePosition = 0, maxReferenceDegrees = 0;
        int validated = 0;
        for (int t = 0; t <= clip.FrameCount; t++)
        {
            AnimSkinner.BuildPalette(model, clip, t, drives, ikJobs: jobs, frig: rig, helpBones: helpers);
            var mats = AnimSkinner.LastAnimWorld!;
            Require(mats.Length == model.Bones.Count, "Full skeleton");
            Quaternion root = Quaternion.Normalize(clip.ChannelBySeg(0)!.SampleRot(t));
            Vector3 origin = clip.ChannelBySeg(1)!.SampleVec(t);
            bool havePrior = refs.TryGetValue(t, out var previous);
            for (int j = 0; j < mats.Length; j++)
            {
                Vector3 p = mats[j].Translation;
                Quaternion q = Quaternion.CreateFromRotationMatrix(mats[j]);
                if (havePrior)
                {
                    var pp = previous.GetProperty(player ? "positions" : "pivotPositions")[j];
                    var qq = previous.GetProperty(player ? "q" : "pivotOrientations")[j];
                    maxReferencePosition = Math.Max(maxReferencePosition, Vector3.Distance(p, new(pp[0].GetSingle(), pp[1].GetSingle(), pp[2].GetSingle())));
                    maxReferenceDegrees = Math.Max(maxReferenceDegrees, Angle(q,new(qq[0].GetSingle(), qq[1].GetSingle(), qq[2].GetSingle(), qq[3].GetSingle())));
                    validated++;
                }
                p = Vector3.Transform(p, root) + origin;
                q = Quaternion.Normalize(root*q);
                foreach (float v in new[]{p.X,p.Y,p.Z,q.X,q.Y,q.Z,q.W})
                {
                    Require(float.IsFinite(v), "Nonfinite pose"); output.Write(v);
                }
            }
        }
        Require(validated == refs.Count * model.Bones.Count && maxReferencePosition < 1e-6 && maxReferenceDegrees < .002, "Independent previous pose mismatch");
        return new { label, file, frames = clip.FrameCount+1, bones = model.Bones.Count, mapped, ikJobs = jobs.Count,
                     helpers = helpers?.Count ?? 0, driven = drives.Keys.Order().ToArray(),
                     validated, maxReferencePosition, maxReferenceDegrees };
    }

    static FrdvFile SoldierHelpers(string pair)
    {
        var facts = Record(Path.Combine(pair, "DDS3-RIG-JOIN.PRIVATE.json"),
                           "d4f92e666997e888fa4605fa786c456adc8c884e8b89d9189ec5048725b369b6");
        string pack = facts.GetProperty("stockFPK").GetString()!;
        byte[] bytes = ReadPinned(pack, "a81a2bd05a5dfa009335b238e5c0df6b7084f359bb39de06aa22be23abd95682");
        byte[] member = bytes.AsSpan(1363216,3584).ToArray();
        Require(Convert.ToHexString(SHA256.HashData(member)).ToLowerInvariant() ==
                "2b820db39517550c643c50a12e157abbc2146a99d2f8cca053320df83d45691a", "DDS3-specific deformation member");
        var result = FrdvFile.TryParse(member);
        Require(result != null && result.Operators.Count > 0, "Parsed DDS3 deformation helpers");
        return result!;
    }

    static void Main(string[] args)
    {
        if (args.Length == 5 && args[3] == "action")
        {
            BuildRise(args[0],args[1],args[2],args[4]); return;
        }
        if (args.Length == 5 && args[3] == "mounted")
        {
            FindMountedRecovery(args[0],args[1],args[2],args[4]); return;
        }
        if (args.Length == 4 && args[3] == "rise")
        {
            ScreenRecovery(args[0], args[1], args[2]); return;
        }
        string source = args[0], pair = args[1], soldierBank = args[2];
        string player = Path.Combine(source, "player2-rig-index-check"), stock = Path.Combine(source, "stock-counter-pose-check");
        var inputs = Record(Path.Combine(stock,"COUNTER-INPUTS.PRIVATE.json"), "cbdf3b73dad5a3f98de2e8a94e6e109a9cd52c82ffa7d5cacc12e62b34ce3877");
        var rows = inputs.GetProperty("selected").EnumerateArray().ToDictionary(x=>x.GetProperty("role").GetString()!);
        byte[] Part(string role, string field)
        {
            var r = rows[role].GetProperty(field);
            return ReadPinned(Path.Combine(stock,r.GetProperty("file").GetString()!),r.GetProperty("sha256").GetString()!);
        }
        var playerLayout = Layout.Read(Part("player","common"));
        var partnerLayout = Layout.Read(Part("soldier","common"));
        var table = Record(Path.Combine(pair,"soldier2-binding","SOLDIER2-BINDING-COMPARISON.PRIVATE.json"),"667c057c64f12633ab47ceeb9d2952ee626a77c05cff7530c5c3510232f46ffc");
        var bankLayout = Layout.Read(ReadPinned(soldierBank,"aa2204f1e453fcde568460a676c8cb44129a66177393d2cc8ef9f81834ef77cf"),
                                     table.GetProperty("commonInfoNodes")[0].GetProperty("offset").GetInt32());
        Require(playerLayout.Signature() == partnerLayout.Signature() && partnerLayout.Signature() == bankLayout.Signature(), "Bone slot identity");
        byte[] body = Part("player","body"), partnerBody = Part("soldier","body");
        var nativePlayer = playerLayout.Decode(body); var nativePartner = partnerLayout.Decode(partnerBody);
        var dd = bankLayout.Decode(body); var partner = bankLayout.Decode(partnerBody);
        Require(dd.FrameCount == 167 && partner.FrameCount == 182, "Independent raw timelines");
        var formerPlayerChannels = Channels(nativePlayer,dd,bankLayout);
        var partnerChannels = Channels(nativePartner,partner,bankLayout);
        var ddStock = Skeleton(Record(Path.Combine(pair,"DDS3-RIG-JOIN.PRIVATE.json"),"d4f92e666997e888fa4605fa786c456adc8c884e8b89d9189ec5048725b369b6"),96);
        var snake = Skeleton(Record(Path.Combine(player,"PLAYER2-STOCK-RIG-BINDING.PRIVATE.json"),"33458857d8e2649ee1f714b52eea2bb3e8b581559942cc36e5760657b3376dbd"),153);
        var rig = FrigFile.Parse(ReadPinned(Path.Combine(player,"human_finger.frig"),"634c585c6b04c8d3b6118e72c4f4112c3385e927132977c96295095c5ff9d183"));
        var details = FrdvFile.TryParse(ReadPinned(Path.Combine(player,"sna0_main0_def.frdv"),"22f2a52857888c90d6fa92ce82d31ad6328522ce3c8ecfb95fa3515bf9f07d51"));
        Require(details != null && details.Operators.Count == 43, "Snake helper operators");
        var playerPrior = JsonDocument.Parse(File.ReadAllBytes(Path.Combine(player,"PLAYER2-COUNTER-READBACK.PRIVATE.json"))).RootElement;
        var ddPrior = JsonDocument.Parse(File.ReadAllBytes(Path.Combine(stock,"COUNTER-READBACK.PRIVATE.json"))).RootElement
                              .GetProperty("roles").GetProperty("soldier").GetProperty("stockDds3Pose");
        var ownOps = SoldierHelpers(pair).Operators;
        var oldReference = Solve("baseline-partner-without-helpers",ddStock,partner,rig,null,ddPrior,false);
        var clips = new[]{
            Solve("stock-player",snake,nativePlayer,rig,details!.Operators,playerPrior,true),
            Solve("new-dd-counter",ddStock,dd,rig,ownOps,null,false),
            Solve("stock-dd-counterpart",ddStock,partner,rig,ownOps,null,false)
        };
        using var result = File.Open("BODY-TRANSFER.PRIVATE.json",FileMode.CreateNew, FileAccess.Write);
        JsonSerializer.Serialize(result,new{formerPlayerChannels,partnerChannels,clips,oldReference,
            motionPointOrPropTransferred=false,originalTimelineAlignmentProven=false},new JsonSerializerOptions{WriteIndented=true});
    }
}
