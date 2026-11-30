using System.Numerics;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;

internal static class GunRecoveryCli
{
    public static int Main(string[] args)
    {
        try { CounterTransfer.BuildGunRecovery(args); return 0; }
        catch (Exception error) { Console.Error.WriteLine(error); return 1; }
    }
}

internal static partial class CounterTransfer
{
    static Quaternion RecoveryQ(JsonElement a) =>
        new(a[0].GetSingle(), a[1].GetSingle(), a[2].GetSingle(), a[3].GetSingle());

    static GaniAnimation RecoverySamples(Layout layout, byte[] seed, int intervals,
        Func<int, int, Quaternion> rot, Func<int, int, Vector3> vec)
    {
        var clip = layout.Decode(seed);
        clip.FrameCount = intervals;
        foreach (var track in clip.Tracks)
        {
            track.IsStatic = false;
            foreach (var channel in track.Channels)
            {
                int slot = channel.SegIndex;
                channel.IsStatic = false;
                channel.IsHermite = false;
                channel.FrameScale = 1;
                channel.Durations = Enumerable.Repeat(1f, intervals).ToArray();
                channel.InvDur = channel.Durations.ToArray();
                if (channel.IsRot)
                    channel.QuatKeys = Enumerable.Range(0, intervals + 1).Select(f => rot(slot, f)).ToArray();
                else
                    channel.VecKeys = Enumerable.Range(0, intervals + 1).Select(f => vec(slot, f)).ToArray();
            }
        }
        return clip;
    }

    public static void BuildGunRecovery(string[] args)
    {
        Require(args.Length == 2, "Private config and exact hash");
        var cfg = Record(args[0], args[1]);
        string output = cfg.GetProperty("output").GetString()!;
        string PathOf(string key) => cfg.GetProperty("inputs").GetProperty(key).GetProperty("path").GetString()!;
        string HashOf(string key) => cfg.GetProperty("inputs").GetProperty(key).GetProperty("sha256").GetString()!;
        byte[] Bytes(string key) => ReadPinned(PathOf(key), HashOf(key));
        Require(!AnimSkinner.DiagConjugate && !AnimSkinner.DiagNoWorldSpace &&
            AnimSkinner.DiagIkRootMode == 1 && AnimSkinner.DiagBoneOverride == null && AnimSkinner.UseGameIk,
            "Default reviewed solver");
        var layout = Layout.Read(Bytes("soldierCommon"));
        var model = Skeleton(Record(PathOf("ddRig"), HashOf("ddRig")), 96);
        var frig = FrigFile.Parse(Bytes("frig"));
        var helpers = FrdvFile.TryParse(Bytes("ddHelpers"))!.Operators;
        var ids = model.Bones.Select(b => b.NameIndex).ToArray();
        var drives = frig.ResolveBoneDrives(model.Names, ids, 18, out int mapped);
        var ik = frig.ResolveIkJobs(model.Names, ids, 18);
        Require(mapped == 53 && ik.Count == 4 && helpers.Count == 27, "Exact DD rig");
        var weights = Record(PathOf("weights"), HashOf("weights"));
        var shoes = new[] { "left", "right" }.Select(side =>
            weights.GetProperty("feet").GetProperty(side).EnumerateArray().Select(v =>
                v.EnumerateArray().Select(i => new SkinWeight(i.GetProperty("bone").GetInt32(),
                    i.GetProperty("weight").GetSingle(), StepVec(i.GetProperty("local")))).ToArray()).ToArray()).ToArray();
        var sourceBytes = cfg.GetProperty("clips").EnumerateArray().ToDictionary(
            x => x.GetProperty("id").GetString()!,
            x => ReadPinned(x.GetProperty("path").GetString()!, x.GetProperty("sha256").GetString()!));
        var clips = sourceBytes.ToDictionary(x => x.Key, x => layout.Decode(x.Value));
        var seed = sourceBytes["gun_soldier"];
        RiseJoint[] PoseOf(GaniAnimation clip, float t)
        {
            var solved = GunPoseAt(model, clip, t, frig, drives, ik, helpers);
            return solved.Model.Select(m => new RiseJoint(
                Vector3.Transform(m.Translation, solved.RootQ) + solved.RootP,
                Quaternion.Normalize(solved.RootQ * Quaternion.CreateFromRotationMatrix(m)))).ToArray();
        }
        static RiseJoint[] Rigid(RiseJoint[] poses, Quaternion q, Vector3 t) =>
            poses.Select(p => new RiseJoint(Vector3.Transform(p.P, q) + t,
                Quaternion.Normalize(q * p.Q))).ToArray();
        static Quaternion RotAt(GaniAnimation clip, int slot, float t, Quaternion q) =>
            slot == 0 ? Quaternion.Normalize(q * clip.ChannelBySeg(slot)!.SampleRot(t))
                : clip.ChannelBySeg(slot)!.SampleRot(t);
        static Vector3 VecAt(GaniAnimation clip, int slot, float t, Quaternion q, Vector3 p) =>
            slot is 1 or 9 or 13 or 16 or 19 ?
                Vector3.Transform(clip.ChannelBySeg(slot)!.SampleVec(t), q) + p :
                clip.ChannelBySeg(slot)!.SampleVec(t);
        var records = new List<object>();
        foreach (var role in new[] { "gun_player", "gun_soldier" })
        {
            var registration = cfg.GetProperty("registrations").GetProperty(role);
            var q = RecoveryQ(registration.GetProperty("quaternionXYZW"));
            var shift = StepVec(registration.GetProperty("translationXYZ"));
            Require(shift.Y == 0, "No whole-person vertical shift");
            var opening = clips[role];
            var recovery = clips[role == "gun_player" ? "watch_a" : "recover_a"];
            var rigidClip = RecoverySamples(layout, seed, 6,
                (s, f) => RotAt(recovery, s, f, q), (s, f) => VecAt(recovery, s, f, q, shift));
            var transformError = new RiseError();
            foreach (float f in new[] { 0f, .25f, 1f, 3.5f, 6f })
                transformError.Compare(Rigid(PoseOf(recovery, f), q, shift), PoseOf(rigidClip, f),
                    Enumerable.Range(0, 96), (int)(4 * f));
            GunJson(Path.Combine(output, role + ".TRANSFORM-CHECK.PRIVATE.json"),
                new { role, transformError, q, shift, controls = "root quat0; vectors1,9,13,16,19" });
            Require(transformError.MaxMetres < .0002 && transformError.MaxDegrees < .1,
                "Rigid recipe must reproduce all96 poses before stitching");
            const int bridgeIntervals = 24;
            var bridge = RecoverySamples(layout, seed, bridgeIntervals,
                (s, f) => {
                    float u = f / (float)bridgeIntervals;
                    float w = u * u * (3 - 2 * u);
                    return Quaternion.Slerp(opening.ChannelBySeg(s)!.SampleRot(135), RotAt(recovery, s, 0, q), w);
                },
                (s, f) => {
                    float u = f / (float)bridgeIntervals;
                    float w = u * u * (3 - 2 * u);
                    return Vector3.Lerp(opening.ChannelBySeg(s)!.SampleVec(135), VecAt(recovery, s, 0, q, shift), w);
                });
            Quaternion WatchRot(int s, int f) => RotAt(clips[f <= 221 ? "watch_a" : "watch_b"], s,
                f <= 221 ? f : f - 221, q);
            Vector3 WatchVec(int s, int f) => VecAt(clips[f <= 221 ? "watch_a" : "watch_b"], s,
                f <= 221 ? f : f - 221, q, shift);
            var sequence = new List<(string Name, GaniAnimation Clip, string Provenance, int First, int Last)>
            {
                ("source_action", opening, "untouched original135 stock intervals", 0, 135),
                ("authored_bridge", bridge, "new24-interval forward control ease, not original choreography", -1, -1)
            };
            foreach (var (name, first, last) in new[] { ("recovery_a", 0, 203), ("recovery_b", 203, 433) })
            {
                GaniAnimation candidate;
                if (role == "gun_player")
                    candidate = RecoverySamples(layout, seed, last - first,
                        (s, f) => WatchRot(s, first + f), (s, f) => WatchVec(s, first + f));
                else
                {
                    var source = clips[name == "recovery_a" ? "recover_a" : "recover_b"];
                    candidate = RecoverySamples(layout, seed, last - first,
                        (s, f) => RotAt(source, s, f, q), (s, f) => VecAt(source, s, f, q, shift));
                }
                sequence.Add((name, candidate, role == "gun_player" ?
                    "retained watch0..433; source time unchanged; fixed whole-clip yaw/XZ" :
                    "retained forward rise0..433; time unchanged; fixed whole-clip yaw/XZ", first, last));
            }
            using var world = new BinaryWriter(new FileStream(Path.Combine(output, role + ".cycle.world.f32"), FileMode.CreateNew));
            using var soleOut = new BinaryWriter(new FileStream(Path.Combine(output, role + ".quarter.soles.f32"), FileMode.CreateNew));
            var phases = new List<object>();
            var landmarks = new List<object>();
            RiseJoint[]? previousEnd = null;
            int absolute = 0;
            foreach (var item in sequence)
            {
                int frames = item.Clip.FrameCount;
                GaniAnimation opened;
                string? path = null;
                if (item.Name == "source_action") opened = item.Clip;
                else
                {
                    var body = RiseBody(item.Clip, layout, Enumerable.Range(0, frames + 1).Select(f => (float)f).ToArray(),
                        Quaternion.Identity, Vector3.Zero);
                    path = Path.Combine(output, role + "." + item.Name + ".gani.body");
                    using (var stream = new FileStream(path, FileMode.CreateNew)) stream.Write(body);
                    opened = layout.Decode(body);
                }
                var packError = new RiseError();
                var seamError = new RiseError();
                var beforeMin = new[] { 100f, 100f };
                var afterMin = new[] { 100f, 100f };
                float maxHorizontalVsUnpacked = 0;
                var initial = PoseOf(opened, 0);
                if (previousEnd != null)
                    seamError.Compare(previousEnd, initial, Enumerable.Range(0, 96), absolute * 4);
                var firstSoles = shoes.Select(shoe => SkinSole(shoe, initial)).ToArray();
                var bridgeTravel = new[] { 0f, 0f };
                var pelvisY = new[] { float.PositiveInfinity, float.NegativeInfinity };
                for (int k = 0; k <= frames * 4; k++)
                {
                    float t = k * .25f;
                    var original = PoseOf(item.Clip, t);
                    var pose = PoseOf(opened, t);
                    packError.Compare(original, pose, Enumerable.Range(0, 96), k);
                    pelvisY[0] = Math.Min(pelvisY[0], pose[0].P.Y);
                    pelvisY[1] = Math.Max(pelvisY[1], pose[0].P.Y);
                    for (int side = 0; side < 2; side++)
                    {
                        var was = SkinSole(shoes[side], original);
                        var actual = SkinSole(shoes[side], pose);
                        beforeMin[side] = Math.Min(beforeMin[side], was.Min(v => v.Y));
                        afterMin[side] = Math.Min(afterMin[side], actual.Min(v => v.Y));
                        for (int vertex = 0; vertex < actual.Length; vertex++)
                        {
                            maxHorizontalVsUnpacked = Math.Max(maxHorizontalVsUnpacked,
                                new Vector2(actual[vertex].X - was[vertex].X, actual[vertex].Z - was[vertex].Z).Length());
                            if (item.Name == "authored_bridge")
                                bridgeTravel[side] = Math.Max(bridgeTravel[side],
                                    new Vector2(actual[vertex].X - firstSoles[side][vertex].X,
                                        actual[vertex].Z - firstSoles[side][vertex].Z).Length());
                        }
                        if (!(absolute > 0 && k == 0))
                            foreach (var v in actual) { soleOut.Write(v.X); soleOut.Write(v.Y); soleOut.Write(v.Z); }
                    }
                    if (k % 4 == 0 && !(absolute > 0 && k == 0))
                        foreach (var p in pose) GunPQ(world, p.P, p.Q);
                    if (!(absolute > 0 && k == 0))
                        landmarks.Add(new { frame = absolute + t, phase = item.Name,
                            rootP = opened.ChannelBySeg(1)!.SampleVec(t), rootQ = opened.ChannelBySeg(0)!.SampleRot(t),
                            bones = new[] { 0, 3, 4, 5, 8, 9, 12, 13, 14, 15, 16, 17, 18, 19, 20 }
                                .Select(b => new { dense = b, p = pose[b].P, q = pose[b].Q }) });
                }
                previousEnd = PoseOf(opened, frames);
                phases.Add(new { item.Name, intervals = frames, globalFirst = absolute, globalLast = absolute + frames,
                    item.First, item.Last, item.Provenance, body = path == null ? null : GunFile(path),
                    packError, seamError, beforeMinSoleMetres = beforeMin, afterMinSoleMetres = afterMin,
                    maxSoleHorizontalPackingErrorMetres = maxHorizontalVsUnpacked,
                    bridgeMaximumSoleTravelMetres = bridgeTravel, pelvisYRange = pelvisY });
                absolute += frames;
            }
            Require(absolute == 592, "Source135 + bridge24 + recovery433");
            world.Flush(); soleOut.Flush();
            GunJson(Path.Combine(output, role + ".LANDMARKS.PRIVATE.json"), landmarks);
            records.Add(new { role, intervals = absolute, previewRateAssumption = 30,
                secondsAtAssumedRate = absolute / 30.0, phases, transformError,
                sourceActionUntouched = true, nativeRateProven = false, originalPairClockProven = false });
        }
        GunJson(Path.Combine(output, "RECOVERY-BRIDGE-READBACK.PRIVATE.json"), new {
            schema = "forward-gun-recovery-prototype-v1", records, nativeGame = false,
            propTransferred = false, repeatedRoleCycleQualified = false,
            placement = "Original action then explicit24-interval transition; fixed registration on every recovery key",
            limits = new[] { "New recovery timing, not original choreography", "No engine walk/placement proof",
                "No weapon ownership", "Requires dressed-body support and collision review" } });
    }
}
