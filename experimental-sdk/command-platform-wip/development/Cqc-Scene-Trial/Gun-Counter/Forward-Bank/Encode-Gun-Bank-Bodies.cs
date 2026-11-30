using System.Numerics;
using System.Security.Cryptography;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;

internal static class GunBankBodiesCli
{
    public static int Main(string[] args)
    {
        try { CounterTransfer.BuildGunBankBodies(args); return 0; }
        catch (Exception error) { Console.Error.WriteLine(error); return 1; }
    }
}

internal static partial class CounterTransfer
{
    static long bankLogicalReads;
    static readonly int[] bankVectors = { 1, 9, 13, 16, 19 };
    sealed record BankFile(string path, int bytes, string sha256);
    sealed record BankBlock(int Slot, int Width, int Offset, byte[] Data);
    sealed class BankMaximum
    {
        public double positionMm, rotationDegrees;
        public float positionTime, rotationTime;
        public int positionBone = -1, rotationBone = -1;
        public int samples;
        public void Add(double p, double q, float t, int bone)
        {
            samples++;
            if (p > positionMm) { positionMm = p; positionTime = t; positionBone = bone; }
            if (q > rotationDegrees) { rotationDegrees = q; rotationTime = t; rotationBone = bone; }
        }
    }
    static byte[] BankRead(string path, string hash)
    {
        var bytes = ReadPinned(path, hash);
        bankLogicalReads += bytes.Length;
        Require(bankLogicalReads <= 8 * 1024 * 1024, "Child logical input ceiling");
        return bytes;
    }
    static BankFile BankInfo(string path, byte[] bytes) => new(path, bytes.Length,
        Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant());
    static byte[] BankInput(JsonElement config, string name)
    {
        var record = config.GetProperty("inputs").GetProperty(name);
        return BankRead(record.GetProperty("path").GetString()!, record.GetProperty("sha256").GetString()!);
    }
    static BankBlock[] BankBlocks(byte[] body, int units, int segments, out int table)
    {
        Require(body.Length >= 8, "Body mini header");
        table = LeReader.Align(8 + body[5] * 8 + units, 4);
        Require(table + 4 * segments <= body.Length, "Body segment table bounds");
        int[] offsets = new int[segments];
        int[] widths = new int[segments];
        for (int slot = 0; slot < segments; slot++)
        {
            int entry = table + 4 * slot;
            int relative = body[entry + 1] | body[entry + 2] << 8 | body[entry + 3] << 16;
            Require(relative != 0, "Typed unsupported: missing body control " + slot);
            offsets[slot] = entry + relative;
            widths[slot] = body[entry];
            Require(offsets[slot] >= table + 4 * segments && offsets[slot] < body.Length,
                "Body payload range " + slot);
        }
        var ordered = offsets.Distinct().Order().Append(body.Length).ToArray();
        return offsets.Select((offset, slot) => new BankBlock(slot, widths[slot], offset,
            body.AsSpan(offset, ordered[Array.IndexOf(ordered, offset) + 1] - offset).ToArray())).ToArray();
    }
    static byte[] BankEncode(byte[] source, GaniAnimation clip, Layout layout,
                            bool halfTurn, Vector3 offset, out object preservation)
    {
        var blocks = BankBlocks(source, layout.Units.Count, layout.Header.SegmentCount, out int table);
        var changed = new List<int>();
        var next = new List<byte[]>();
        int[] widths = blocks.Select(b => b.Width).ToArray();
        foreach (var block in blocks)
        {
            var channel = clip.ChannelBySeg(block.Slot);
            Require(channel != null, "All source controls decoded: " + block.Slot);
            byte[] bytes = block.Data.ToArray();
            if (bankVectors.Contains(block.Slot))
            {
                Require(!channel!.IsRot && !channel.IsHermite && (block.Width == 16 || block.Width == 32),
                    "Typed unsupported: absolute vector codec/flags at " + block.Slot);
                int sourceKeyBytes = 3 * block.Width / 8;
                int keyCount = channel.VecKeys.Length;
                Require(keyCount >= 1 && channel.Durations.Length == keyCount - 1, "Vector key schedule");
                int used = sourceKeyBytes + (keyCount - 1) * (sourceKeyBytes + 1);
                Require(used <= bytes.Length, "Vector source byte extent");
                using var stream = new MemoryStream();
                using var writer = new BinaryWriter(stream);
                for (int key = 0; key < keyCount; key++)
                {
                    if (key > 0)
                    {
                        byte delta = bytes[sourceKeyBytes + (key - 1) * (sourceKeyBytes + 1)];
                        Require(channel.FrameScale != 0 && delta * channel.FrameScale == channel.Durations[key - 1],
                            "Exact vector delta schedule");
                        writer.Write(delta);
                    }
                    var v = channel.VecKeys[key];
                    if (halfTurn) v = new(-v.X, v.Y, -v.Z);
                    v += offset;
                    Require(float.IsFinite(v.X) && float.IsFinite(v.Y) && float.IsFinite(v.Z), "Finite transformed vector");
                    writer.Write(v.X); writer.Write(v.Y); writer.Write(v.Z);
                }
                writer.Write(bytes.AsSpan(used)); // retain original trailing/padding bytes
                bytes = stream.ToArray();
                widths[block.Slot] = 32;
                changed.Add(block.Slot);
            }
            else if (block.Slot == 0 && halfTurn)
            {
                Require(channel!.IsRot && !channel.IsHermite && block.Width == 12,
                    "Typed unsupported: root quaternion codec/flags");
                int bits = 3 * block.Width + 3;
                int keys = channel.QuatKeys.Length;
                Require(keys > 0 && channel.Durations.Length == keys - 1, "Quaternion schedule");
                Require((bits * keys + 8 * (keys - 1) + 7) / 8 <= bytes.Length, "Quaternion byte extent");
                for (int key = 0; key < keys; key++)
                {
                    int bit = key * (bits + 8);
                    var q = Quaternion.Normalize(new Quaternion(0, 1, 0, 0) * channel.QuatKeys[key]);
                    AnimBitWriter.WriteQuat(bytes, bit, block.Width, q);
                }
                changed.Add(0);
            }
            next.Add(bytes);
        }
        int prefix = blocks.Min(b => b.Offset);
        using var output = new MemoryStream();
        output.Write(source.AsSpan(0, prefix));
        int[] destinations = new int[blocks.Length];
        for (int slot = 0; slot < blocks.Length; slot++)
        {
            destinations[slot] = checked((int)output.Position);
            output.Write(next[slot]);
        }
        while (output.Length % 16 != 0) output.WriteByte(0);
        byte[] result = output.ToArray();
        for (int slot = 0; slot < blocks.Length; slot++)
        {
            int entry = table + slot * 4;
            int relative = destinations[slot] - entry;
            Require(relative > 0 && relative < (1 << 24), "24-bit relative pointer range");
            result[entry] = (byte)widths[slot];
            result[entry + 1] = (byte)relative;
            result[entry + 2] = (byte)(relative >> 8);
            result[entry + 3] = (byte)(relative >> 16);
            Require(result.AsSpan(destinations[slot], next[slot].Length).SequenceEqual(next[slot]), "Written block identity");
            if (!changed.Contains(slot)) Require(next[slot].SequenceEqual(blocks[slot].Data), "Untouched packed control " + slot);
        }
        Require(result.AsSpan(0, table).SequenceEqual(source.AsSpan(0, table)), "Mini header/parameters/unit flags unchanged");
        Require(result.AsSpan(table + 4 * blocks.Length, prefix - table - 4 * blocks.Length)
            .SequenceEqual(source.AsSpan(table + 4 * blocks.Length, prefix - table - 4 * blocks.Length)), "Pre-payload gap unchanged");
        preservation = new { changedControlSlots = changed, untouchedControlCount = blocks.Length - changed.Count,
            sourceAllocationBytes = source.Length, outputAllocationBytes = result.Length,
            miniHeaderParametersUnitFlagsAndGapByteExact = true, untouchedControlBlocksByteExact = true,
            originalDeltaSchedulePreserved = true, outputAlignment = 16,
            vectorWidths = blocks.Where(b => bankVectors.Contains(b.Slot)).Select(b => new {slot = b.Slot, sourceBits = b.Width, outputBits = 32}),
            eventSidecarScope = "No event sidecar supplied or edited. Common layout unchanged; root owns event/container registration." };
        return result;
    }
    static (Vector3 P, Quaternion Q) BankWorld(GunPose pose, int bone) =>
        (Vector3.Transform(pose.Model[bone].Translation, pose.RootQ) + pose.RootP,
         Quaternion.Normalize(pose.RootQ * Quaternion.CreateFromRotationMatrix(pose.Model[bone])));
    static object BankRoot(GaniAnimation clip, float t)
    {
        var p = clip.ChannelBySeg(1)!.SampleVec(t);
        var q = clip.ChannelBySeg(0)!.SampleRot(t);
        return new { positionXYZ = new[] { p.X, p.Y, p.Z }, quaternionXYZW = new[] { q.X, q.Y, q.Z, q.W } };
    }
    public static void BuildGunBankBodies(string[] args)
    {
        Require(args.Length == 2, "Config path and SHA256");
        var config = JsonDocument.Parse(BankRead(args[0], args[1])).RootElement;
        string output = config.GetProperty("output").GetString()!;
        Require(Directory.Exists(output), "Fresh private output");
        var manifestRecord = config.GetProperty("fixedFrameManifest");
        var manifest = JsonDocument.Parse(BankRead(manifestRecord.GetProperty("path").GetString()!,
            manifestRecord.GetProperty("sha256").GetString()!)).RootElement;
        var target = Layout.Read(BankInput(config, "targetCommon"));
        var preview = Layout.Read(BankInput(config, "soldierCommon"));
        var player = Layout.Read(BankInput(config, "playerCommon"));
        Require(target.Signature() == preview.Signature() && target.Signature() == player.Signature(), "Exact ordered 56-slot name/type mapping");
        Require(target.Header.FrameScaleByte == player.Header.FrameScaleByte &&
            target.Header.FrameScaleByte == preview.Header.FrameScaleByte, "Shared frame-scale byte");
        for (int i = 0; i < target.Units.Count; i++)
        {
            Require((target.Units[i].UnitFlags & 2) == (player.Units[i].UnitFlags & 2), "Effective Hermite flag " + i);
        }
        Require(!AnimSkinner.DiagConjugate && !AnimSkinner.DiagNoWorldSpace && AnimSkinner.DiagIkRootMode == 1 &&
            AnimSkinner.DiagBoneOverride == null && AnimSkinner.UseGameIk, "Pinned normal solver settings");
        var model = Skeleton(JsonDocument.Parse(BankInput(config, "ddRig")).RootElement, 96);
        var frig = FrigFile.Parse(BankInput(config, "frig"));
        var helpers = FrdvFile.TryParse(BankInput(config, "ddHelpers"));
        Require(helpers != null && helpers.Operators.Count == 27, "DDS3 helper mapping");
        var ids = model.Bones.Select(b => b.NameIndex).ToArray();
        var drives = frig.ResolveBoneDrives(model.Names, ids, 18, out int mapped);
        var ik = frig.ResolveIkJobs(model.Names, ids, 18);
        Require(mapped == 53 && ik.Count == 4, "Complete human direct drive and IK mapping");
        var sourceBytes = new Dictionary<string, byte[]>();
        var sourceClips = new Dictionary<string, GaniAnimation>();
        var remapProof = new List<object>();
        var rows = manifest.GetProperty("actions").EnumerateArray().ToArray();
        Require(rows.Length == 20, "Twenty explicit physical actor/action bindings");
        foreach (var row in rows)
        {
            string path = row.GetProperty("sourceBody").GetString()!;
            if (sourceBytes.ContainsKey(path)) continue;
            var bytes = BankRead(path, row.GetProperty("sourceSha256").GetString()!);
            sourceBytes.Add(path, bytes);
            var decoded = preview.Decode(bytes);
            sourceClips.Add(path, decoded);
            var targetDecoded = target.Decode(bytes);
            remapProof.Add(new { source = BankInfo(path, bytes), sourcePreviewToActualTarget = Channels(decoded, targetDecoded, target),
                nativePlayerToActualTarget = path.EndsWith("gun_player.gani.body", StringComparison.OrdinalIgnoreCase)
                    ? Channels(player.Decode(bytes), targetDecoded, target) : null });
        }
        var reports = new List<object>();
        var endpoints = new Dictionary<string, (GunPose First, GunPose Last)>();
        var maxima = new BankMaximum();
        foreach (var row in rows)
        {
            string actor = row.GetProperty("actor").GetString()!;
            int action = row.GetProperty("actionIndex").GetInt32();
            int intervals = row.GetProperty("intervals").GetInt32();
            string path = row.GetProperty("sourceBody").GetString()!;
            var source = sourceBytes[path];
            var clip = sourceClips[path];
            Require(clip.FrameCount == intervals && clip.Tracks.SelectMany(t => t.Channels).Count() == 56, "Source complete body/timeline");
            double degrees = row.GetProperty("sourceToFixedActorYawDegrees").GetDouble();
            Require(degrees == 0 || degrees == 180, "Only exact retained fixed yaw transforms");
            bool turn = degrees == 180;
            Quaternion yaw = turn ? new Quaternion(0, 1, 0, 0) : Quaternion.Identity;
            var o = row.GetProperty("sourceToFixedActorOffsetXYZ");
            var offset = new Vector3(o[0].GetSingle(), o[1].GetSingle(), o[2].GetSingle());
            var encoded = BankEncode(source, clip, target, turn, offset, out object preservation);
            string folder = Path.Combine(output, "bodies", actor);
            Directory.CreateDirectory(folder);
            string file = Path.Combine(folder, "phase-" + action.ToString("D2") + ".gani.body");
            using (var stream = new FileStream(file, FileMode.CreateNew, FileAccess.Write)) stream.Write(encoded);
            var record = BankInfo(file, encoded);
            var reopened = BankRead(file, record.sha256);
            var actual = target.Decode(reopened);
            Require(actual.FrameCount == intervals, "Physical output frame count");
            for (int slot = 0; slot < 56; slot++)
            {
                var a = clip.ChannelBySeg(slot)!; var b = actual.ChannelBySeg(slot)!;
                Require(b != null && a.IsRot == b.IsRot && a.IsStatic == b.IsStatic && a.IsHermite == b.IsHermite &&
                    a.SegType == b.SegType && a.FrameScale == b.FrameScale && a.Durations.SequenceEqual(b.Durations) &&
                    a.InvDur.SequenceEqual(b.InvDur), "Output control and original key schedule " + slot);
                if (!bankVectors.Contains(slot) && !(slot == 0 && turn))
                    Require(a.QuatKeys.SequenceEqual(b.QuatKeys) && a.VecKeys.SequenceEqual(b.VecKeys) &&
                        a.TanKeys.SequenceEqual(b.TanKeys), "Every untouched decoded control exact " + slot);
            }
            var errors = new BankMaximum();
            GunPose? first = null, last = null;
            for (int quarter = 0; quarter <= intervals * 4; quarter++)
            {
                float t = quarter * .25f;
                var before = GunPoseAt(model, clip, t, frig, drives, ik, helpers!.Operators);
                var after = GunPoseAt(model, actual, t, frig, drives, ik, helpers.Operators);
                if (quarter == 0) first = after;
                if (quarter == intervals * 4) last = after;
                for (int bone = 0; bone < 96; bone++)
                {
                    var expected = BankWorld(before, bone); var found = BankWorld(after, bone);
                    var p = Vector3.Transform(expected.P, yaw) + offset;
                    var q = Quaternion.Normalize(yaw * expected.Q);
                    double distance = Vector3.Distance(p, found.P) * 1000.0;
                    double angle = Angle(q, found.Q);
                    errors.Add(distance, angle, t, bone); maxima.Add(distance, angle, t, bone);
                }
            }
            endpoints.Add(actor + ":" + action, (first!, last!));
            reports.Add(new { actor, actionIndex = action, sourceRound = row.GetProperty("sourceRound").GetInt32(),
                role = row.GetProperty("role").GetString(), phase = row.GetProperty("phase").GetString(), intervals,
                source = BankInfo(path, source), output = record,
                sourceToFixedActorYawDegrees = degrees, sourceToFixedActorOffsetXYZ = o.Clone(),
                root0RotationAndRoot1Translation = new { first = BankRoot(actual, 0), last = BankRoot(actual, intervals) },
                packedPreservation = preservation, all96BoneQuarterFrameComparison = errors,
                inclusiveIntegerFrames = intervals + 1, inclusiveQuarterFrameTimes = 4 * intervals + 1 });
        }
        var seams = new List<object>();
        foreach (string actor in new[] { "A", "B" })
        for (int action = 1; action <= 10; action++)
        {
            int next = action == 10 ? 1 : action + 1;
            var a = endpoints[actor + ":" + action].Last; var b = endpoints[actor + ":" + next].First;
            var mismatch = new BankMaximum();
            for (int bone = 0; bone < 96; bone++)
            {
                var x = BankWorld(a, bone); var y = BankWorld(b, bone);
                mismatch.Add(Vector3.Distance(x.P, y.P) * 1000.0, Angle(x.Q, y.Q), action, bone);
            }
            seams.Add(new { actor, fromAction = action, toAction = next,
                sourceRoundBoundary = action == 5 || action == 10, all96Bones = mismatch,
                rootPositionMm = Vector3.Distance(a.RootP, b.RootP) * 1000.0, rootRotationDegrees = Angle(a.RootQ, b.RootQ) });
        }
        GunJson(Path.Combine(output, "GUN-ACTOR-LOCAL-BODIES.PRIVATE.json"), new {
            schema = "fixed-frame-actor-local-gun-bodies-v1", status = "TWENTY_PHYSICAL_BODIES_REOPENED_AND_MEASURED",
            clips = reports, seams, maximumAll96BoneQuarterFrameComparison = maxima,
            targetCommon = config.GetProperty("inputs").GetProperty("targetCommon").Clone(),
            fixedFrameManifest = manifestRecord.Clone(), sourceLayoutControlMapping = remapProof,
            solver = new { bones = 96, mappedPrincipalBones = mapped, ikJobs = ik.Count, helperOperators = 27,
                rootMode = 1, targetCommonBytes = 712, sampleStepSourceFrames = .25 },
            transform = "For every phase: x'=Yaw(row)*x+rowOffset, q'=Yaw(row)*q; one fixed per-soldier opening reference. No independent phase or round recentering.",
            changedChannels = "Root0 quaternion only for180-degree rows; absolute vectors1,9,13,16,19 for all rows. All other packed blocks exact.",
            originalBodyHashRecheckOwner = "Run-Gun-Bank-Bodies.py", logicalInputBytes = bankLogicalReads,
            nativeGameProof = false, containerAppended = false, eventAttachmentOrWeaponTransferProof = false,
            remapScope = "All56 source controls decoded identically on the actual Soldier2 layout;53 DDS3 drives,4 IK jobs,27 DDS3 helper operators. Player2-specific153-bone/helper identity is not claimed.",
            qualification = "Quarter-frame96-bone FK compares physical GANI reopen against the exact retained affine transform, using actual712-byte Soldier2 layout. Quantization and source seam residuals are measurements, not native or prop acceptance." });
        Console.WriteLine("Twenty bodies physically reopened against actual Soldier2 layout; all integer/quarter-frame96-bone comparisons and20phase joins recorded.");
    }
}
