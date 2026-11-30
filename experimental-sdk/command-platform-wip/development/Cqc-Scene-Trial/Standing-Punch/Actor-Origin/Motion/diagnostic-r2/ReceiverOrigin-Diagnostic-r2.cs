using System.Numerics;
using System.Security.Cryptography;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;

internal static class ReceiverOriginCli
{
    public static int Main(string[] args)
    {
        try { CounterTransfer.CheckReceiverOrigin(args); return 0; }
        catch (Exception error) { Console.Error.WriteLine(error); return 1; }
    }
}

internal static partial class CounterTransfer
{
    sealed record ReceiverPose(RiseJoint[] Model, RiseJoint[] Motion, Vector3 RootP, Quaternion RootQ);
    static float[] ReceiverRow(Vector3 p) => new[] { p.X, p.Y, p.Z };
    static float[] ReceiverRow(Quaternion q) => new[] { q.X, q.Y, q.Z, q.W };
    static string ReceiverSha(byte[] bytes) => Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant();
    static void ReceiverSave(string path, object report)
    {
        using var stream = new FileStream(path, FileMode.CreateNew, FileAccess.Write);
        JsonSerializer.Serialize(stream, report, new JsonSerializerOptions { WriteIndented = true, IncludeFields = true });
    }

    static byte[] ReceiverShift(byte[] source, GaniAnimation clip, Vector3 origin, int[] changedSlots)
    {
        var result = (byte[])source.Clone();
        foreach (int slot in changedSlots)
        {
            var channel = clip.ChannelBySeg(slot)!;
            Require(!channel.IsRot && !channel.IsStatic && !channel.IsHermite && channel.VecKeys.Length == 305,
                "Only actual raw absolute vector controls, all 305 keys");
            Require(source[28 + slot * 4] == 32, "Exact raw vector codec descriptor 32");
            Require(channel.Durations.Length == 304 && channel.Durations.All(d => d == channel.FrameScale),
                "Original integer-key schedule");
            int at = Payload(source, slot);
            for (int key = 0; key < 305; key++)
            {
                var value = channel.VecKeys[key] - origin;
                int address = at + key * 13;
                BitConverter.TryWriteBytes(result.AsSpan(address, 4), value.X);
                BitConverter.TryWriteBytes(result.AsSpan(address + 8, 4), value.Z);
                Require(source.AsSpan(address + 4, 4).SequenceEqual(result.AsSpan(address + 4, 4)) &&
                    source[address + 12] == result[address + 12], "Y and duration bytes unchanged");
            }
        }
        Require(source.Length == result.Length && source.AsSpan(0, 252).SequenceEqual(result.AsSpan(0, 252)),
            "Original header, frame count, descriptors, offsets and allocation");
        foreach (int slot in Enumerable.Range(0, 56).Except(changedSlots))
        {
            int from = Payload(source, slot), end = slot == 55 ? source.Length : Payload(source, slot + 1);
            Require(source.AsSpan(from, end - from).SequenceEqual(result.AsSpan(from, end - from)),
                "Every other packed control exact, including all rotation and local translations");
        }
        return result;
    }

    static ReceiverPose ReceiverPoseAt(AnimSkeleton model, GaniAnimation clip, int frame, FrigFile rig,
        IReadOnlyDictionary<int, FrigFile.BoneDrive> drives, IReadOnlyList<FrigFile.IkJob> ik,
        IReadOnlyList<FrdvFile.Op> helpers)
    {
        AnimSkinner.BuildPalette(model, clip, frame, drives, ikJobs: ik, frig: rig, helpBones: helpers);
        var q = Quaternion.Normalize(clip.ChannelBySeg(0)!.SampleRot(frame));
        var p = clip.ChannelBySeg(1)!.SampleVec(frame);
        var solved = AnimSkinner.LastAnimWorld!.Select(m => new RiseJoint(m.Translation,
            Quaternion.Normalize(Quaternion.CreateFromRotationMatrix(m)))).ToArray();
        Require(solved.Length == 96, "Full actual DD skeleton");
        var motion = solved.Select(j => new RiseJoint(Vector3.Transform(j.P, q) + p,
            Quaternion.Normalize(q * j.Q))).ToArray();
        return new(solved, motion, p, q);
    }

    static object ReceiverEndpoints(GaniAnimation clip) => new
    {
        intervals = clip.FrameCount,
        firstRootXYZ = ReceiverRow(clip.ChannelBySeg(1)!.SampleVec(0)),
        lastRootXYZ = ReceiverRow(clip.ChannelBySeg(1)!.SampleVec(clip.FrameCount)),
        firstRootQuaternionXYZW = ReceiverRow(clip.ChannelBySeg(0)!.SampleRot(0)),
        lastRootQuaternionXYZW = ReceiverRow(clip.ChannelBySeg(0)!.SampleRot(clip.FrameCount))
    };

    public static void CheckReceiverOrigin(string[] args)
    {
        Require(args.Length == 2, "Pinned private config and SHA256");
        var config = Record(args[0], args[1]);
        string output = config.GetProperty("output").GetString()!;
        byte[] Input(string key)
        {
            var row = config.GetProperty(key);
            return ReadPinned(row.GetProperty("path").GetString()!, row.GetProperty("sha256").GetString()!);
        }
        Require(!AnimSkinner.DiagConjugate && !AnimSkinner.DiagNoWorldSpace && AnimSkinner.DiagIkRootMode == 1 &&
            AnimSkinner.DiagBoneOverride == null && AnimSkinner.UseGameIk, "Reviewed solver defaults");
        var layout = Layout.Read(Input("soldierCommon"));
        var raw = Input("drill_partner"); var original = layout.Decode(raw);
        Require(raw.Length == 113648 && original.FrameCount == 304, "Accepted continuous receiver");
        var first = original.ChannelBySeg(1)!.SampleVec(0);
        var origin = new Vector3(first.X, 0, first.Z);
        Require(first.X == 0.4806535840034485f && first.Y == 0.0004494786262512207f && first.Z == 0.8024905920028687f,
            "Actual decoded opening root, preserving Y");
        var model = Skeleton(Record(config.GetProperty("ddRig").GetProperty("path").GetString()!,
            config.GetProperty("ddRig").GetProperty("sha256").GetString()!), 96);
        var rig = FrigFile.Parse(Input("frig")); var helper = FrdvFile.TryParse(Input("ddHelpers"));
        var ids = model.Bones.Select(b => b.NameIndex).ToArray();
        var drives = rig.ResolveBoneDrives(model.Names, ids, 18, out int mapped);
        var ik = rig.ResolveIkJobs(model.Names, ids, 18);
        Require(mapped == 53 && ik.Count == 4 && helper != null && helper.Operators.Count == 27,
            "Exact 53 drives, four IK, 27 helpers");
        var weights = JsonDocument.Parse(Input("weights")).RootElement;
        Require(weights.GetProperty("bodySha").GetString() == "284f02d73a6f8ed4aa51ed28655edbe5e8b1c49f7992dd8bc8d17b3ba2bebcb0", "Actual dressed DD weights");
        var shoes = new[] { "left", "right" }.Select(side => weights.GetProperty("feet").GetProperty(side)
            .EnumerateArray().Select(vertex => vertex.EnumerateArray().Select(i => new SkinWeight(
                i.GetProperty("bone").GetInt32(), i.GetProperty("weight").GetSingle(), StepVec(i.GetProperty("local")))).ToArray()).ToArray()).ToArray();
        Require(shoes.All(s => s.Length == 142), "Both 142-vertex sole material sets");
        var baseline = Enumerable.Range(0, 305).Select(frame => ReceiverPoseAt(model, original, frame, rig, drives, ik, helper!.Operators)).ToArray();
        var placements = config.GetProperty("placements").EnumerateArray().ToArray();
        Require(placements.Length >= 2 && placements.Select(p => p.GetProperty("station").GetInt32()).Distinct().Count() == 2,
            "Actual retained commands for both stations");
        var results = new List<object>(); var csv = new List<string> { "candidate,station,placement,frame,bone_mm,orientation_deg,sole_mm,sole_height_mm,root_mm" };
        double fixedMaximum = double.PositiveInfinity, fixedSole = double.PositiveInfinity, rootOnlyMaximum = 0;
        foreach (var candidate in new[] { (name: "root-only-diagnostic", slots: new[] { 1 }),
                     (name: "absolute-positions", slots: new[] { 1, 9, 13, 16, 19 }) })
        {
            if (candidate.name == "absolute-positions") Require(rootOnlyMaximum > 1, "Root-only diagnostic must expose the world-goal dependency");
            var bytes = ReceiverShift(raw, original, origin, candidate.slots);
            string file = Path.Combine(output, candidate.name, "nlab_p51_010040_dd_drill_partner.gani.body");
            Directory.CreateDirectory(Path.GetDirectoryName(file)!);
            using (var stream = new FileStream(file, FileMode.CreateNew)) stream.Write(bytes);
            string sha = ReceiverSha(bytes);
            var actual = layout.Decode(ReadPinned(file, sha));
            Require(actual.FrameCount == 304 && actual.ChannelBySeg(1)!.SampleVec(0).X == 0 &&
                actual.ChannelBySeg(1)!.SampleVec(0).Z == 0, "Physically reopened actor-local receiver");
            var poses = Enumerable.Range(0, 305).Select(frame => ReceiverPoseAt(model, actual, frame, rig, drives, ik, helper!.Operators)).ToArray();
            double maximum = 0, orientation = 0, soleMaximum = 0, heightMaximum = 0, modelMaximum = 0;
            double targetMaximum = 0, relativeGoalMaximum = 0, rootTravelMaximum = 0;
            foreach (int slot in candidate.slots)
            for (int frame = 0; frame <= 304; frame++)
            {
                var old = original.ChannelBySeg(slot)!.SampleVec(frame); var value = actual.ChannelBySeg(slot)!.SampleVec(frame);
                targetMaximum = Math.Max(targetMaximum, 1000.0 * Vector3.Distance(old, value + origin));
                if (slot != 1) relativeGoalMaximum = Math.Max(relativeGoalMaximum, 1000.0 * Vector3.Distance(
                    old - baseline[frame].RootP, value - poses[frame].RootP));
            }
            for (int frame = 0; frame <= 304; frame++)
            {
                for (int bone = 0; bone < 96; bone++) modelMaximum = Math.Max(modelMaximum,
                    1000.0 * Vector3.Distance(baseline[frame].Model[bone].P, poses[frame].Model[bone].P));
                if (frame > 0) rootTravelMaximum = Math.Max(rootTravelMaximum, 1000.0 * Vector3.Distance(
                    baseline[frame].RootP - baseline[frame - 1].RootP, poses[frame].RootP - poses[frame - 1].RootP));
            }
            var perPlacement = new List<object>();
            for (int placementIndex = 0; placementIndex < placements.Length; placementIndex++)
            {
                var place = placements[placementIndex]; int station = place.GetProperty("station").GetInt32();
                var center = StepVec(place.GetProperty("position"));
                float yawRadians = place.GetProperty("yawRadians").GetSingle();
                var yaw = Quaternion.CreateFromAxisAngle(Vector3.UnitY, yawRadians);
                var newCenter = center + Vector3.Transform(origin, yaw);
                double localMax = 0, localAngle = 0, localSole = 0, localHeight = 0;
                var endpoints = new List<object>();
                for (int frame = 0; frame <= 304; frame++)
                {
                    RiseJoint[] Place(ReceiverPose pose, Vector3 at) => pose.Motion.Select(j => new RiseJoint(
                        Vector3.Transform(j.P, yaw) + at, Quaternion.Normalize(yaw * j.Q))).ToArray();
                    var oldWorld = Place(baseline[frame], center); var newWorld = Place(poses[frame], newCenter);
                    double mm = 0, degrees = 0, soleMm = 0, heightMm = 0;
                    for (int bone = 0; bone < 96; bone++)
                    {
                        mm = Math.Max(mm, 1000.0 * Vector3.Distance(oldWorld[bone].P, newWorld[bone].P));
                        degrees = Math.Max(degrees, Angle(oldWorld[bone].Q, newWorld[bone].Q));
                    }
                    foreach (var shoe in shoes)
                    {
                        var a = SkinSole(shoe, oldWorld); var b = SkinSole(shoe, newWorld);
                        for (int vertex = 0; vertex < a.Length; vertex++)
                        {
                            soleMm = Math.Max(soleMm, 1000.0 * Vector3.Distance(a[vertex], b[vertex]));
                            heightMm = Math.Max(heightMm, 1000.0 * Math.Abs(a[vertex].Y - b[vertex].Y));
                        }
                    }
                    double rootMm = 1000.0 * Vector3.Distance(Vector3.Transform(baseline[frame].RootP, yaw) + center,
                        Vector3.Transform(poses[frame].RootP, yaw) + newCenter);
                    csv.Add(FormattableString.Invariant($"{candidate.name},{station},{placementIndex},{frame},{mm:R},{degrees:R},{soleMm:R},{heightMm:R},{rootMm:R}"));
                    if (frame == 0 || frame == 304) endpoints.Add(new { frame, boneMm = mm, rotationDegrees = degrees, soleMm, heightMm, rootMm });
                    localMax = Math.Max(localMax, mm); localAngle = Math.Max(localAngle, degrees);
                    localSole = Math.Max(localSole, soleMm); localHeight = Math.Max(localHeight, heightMm);
                }
                maximum = Math.Max(maximum, localMax); orientation = Math.Max(orientation, localAngle);
                soleMaximum = Math.Max(soleMaximum, localSole); heightMaximum = Math.Max(heightMaximum, localHeight);
                perPlacement.Add(new { station, yawRadians, oldCommandOrigin = ReceiverRow(center),
                    newCommandOrigin = ReceiverRow(newCenter), samples = 305, maximumBoneMm = localMax,
                    maximumRotationDegrees = localAngle, maximumWeightedSoleMm = localSole, maximumSoleHeightMm = localHeight, endpoints });
            }
            if (candidate.name == "root-only-diagnostic") rootOnlyMaximum = maximum;
            else
            {
                fixedMaximum = maximum; fixedSole = soleMaximum;
                Console.WriteLine($"ALL_FIVE_METRICS boneMm={maximum:R} angleDeg={orientation:R} soleMm={soleMaximum:R} heightMm={heightMaximum:R} relativeGoalMm={relativeGoalMaximum:R} rootTravelMm={rootTravelMaximum:R} modelBoneMm={modelMaximum:R}");
            }
            results.Add(new { candidate = candidate.name, file, bytes = bytes.Length, sha256 = sha,
                changedAbsoluteVectorSlots = candidate.slots, horizontalOffsetXYZ = ReceiverRow(origin),
                root = ReceiverEndpoints(actual), unchangedHeaderAndSchedule = true,
                unchangedOtherPackedControls = 56 - candidate.slots.Length, unchangedYBytes = true,
                changedByteCount = raw.Zip(bytes).Count(pair => pair.First != pair.Second),
                maximumRestoredTargetMm = targetMaximum, maximumRelativeGoalMm = relativeGoalMaximum,
                maximumModelBoneMm = modelMaximum, maximumPerFrameRootTravelDifferenceMm = rootTravelMaximum,
                maximumBoneMm = maximum, maximumRotationDegrees = orientation,
                maximumWeightedSoleMm = soleMaximum, maximumSoleHeightMm = heightMaximum, perPlacement });
        }
        var sourceBodies = new Dictionary<string, object>();
        foreach (string role in new[] { "drill_lead", "drill_partner", "hold_punch", "hold_recoil" })
        {
            var body = Input(role); var clip = layout.Decode(body);
            sourceBodies.Add(role, new { file = config.GetProperty(role), root = ReceiverEndpoints(clip) });
        }
        File.WriteAllLines(Path.Combine(output, "ALL-305-POSES.PRIVATE.csv"), csv);
        ReceiverSave(Path.Combine(output, "RECEIVER-ORIGIN-READBACK.PRIVATE.json"), new
        {
            status = "DIAGNOSTIC_ONLY_NOT_YET_ACCEPTED", sourceBodies,
            absoluteVectorSlots = new[] { 1, 9, 13, 16, 19 }, offsetXYZ = ReceiverRow(origin),
            offsetHorizontalMetres = origin.Length(), yPreserved = first.Y, results,
            bones = 96, drives = mapped, ikJobs = ik, helpers = 27, soleVerticesPerFoot = 142,
            posesPerBody = 305, oneOfflineWorker = true, maximumBoneMm = fixedMaximum,
            maximumWeightedSoleMm = fixedSole, rootOnlyDiagnosticBoneMm = rootOnlyMaximum,
            originalSeamReceipt = config.GetProperty("seamReceipt"), placements,
            coordinateRule = "For each old command (C,Y), new receiver command is (C+Y*offset,Y). All source root Y, root rotations, relative rig controls, time and travel are preserved. Apply decoded action root once, then command yaw/origin once.",
            holdBoundary = "Original holds are NOT edited. Their accepted command frames remain old-frame. Root must bind the localized receiver to its correspondingly shifted actor origin and independently check real command seams after packaging.",
            limits = new[] { "Offline decoded equivalence, not native placement/navigation/visual acceptance", "No walking or duty skeleton inferred", "No physical archive, installed files, holds or controller modified" }
        });
        Console.WriteLine($"Root-only diagnostic {rootOnlyMaximum:R} mm; all-five absolute-position basis change {fixedMaximum:R} mm bones/{fixedSole:R} mm soles over305 poses.");
    }
}
