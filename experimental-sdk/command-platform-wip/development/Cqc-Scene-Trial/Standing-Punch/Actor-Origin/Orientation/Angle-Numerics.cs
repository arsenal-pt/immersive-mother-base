using System.Numerics;
using System.Security.Cryptography;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;

internal static class AngleNumericsCli
{
    public static int Main(string[] args)
    {
        try { CounterTransfer.ExportAngleNumerics(args); return 0; }
        catch (Exception error) { Console.Error.WriteLine(error); return 1; }
    }
}

internal static partial class CounterTransfer
{
    static float[] ANRow(Quaternion q) => new[] { q.X, q.Y, q.Z, q.W };
    static float[] ANRow(Vector3 p) => new[] { p.X, p.Y, p.Z };
    static float[] ANBasis(Matrix4x4 m) => new[] { m.M11, m.M12, m.M13, m.M21, m.M22, m.M23, m.M31, m.M32, m.M33 };
    static object ANFile(string path) => new { path, bytes = new FileInfo(path).Length,
        sha256 = Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(path))).ToLowerInvariant() };
    static void ANJson(string path, object value)
    {
        using var stream = new FileStream(path, FileMode.CreateNew);
        JsonSerializer.Serialize(stream, value, new JsonSerializerOptions { WriteIndented = true, IncludeFields = true });
    }

    public static void ExportAngleNumerics(string[] args)
    {
        Require(args.Length == 2, "Pinned private config and SHA");
        var config = Record(args[0], args[1]);
        byte[] Input(string name)
        {
            var row = config.GetProperty(name);
            return ReadPinned(row.GetProperty("path").GetString()!, row.GetProperty("sha256").GetString()!);
        }
        Require(!AnimSkinner.DiagConjugate && !AnimSkinner.DiagNoWorldSpace && AnimSkinner.DiagIkRootMode == 1 &&
            AnimSkinner.DiagBoneOverride == null && AnimSkinner.UseGameIk, "Unchanged reviewed solver defaults");
        var layout = Layout.Read(Input("soldierCommon"));
        var original = layout.Decode(Input("oldBody")); var candidate = layout.Decode(Input("newBody"));
        Require(original.FrameCount == 304 && candidate.FrameCount == 304, "Same frozen 304-interval bodies");
        var model = Skeleton(Record(config.GetProperty("ddRig").GetProperty("path").GetString()!,
            config.GetProperty("ddRig").GetProperty("sha256").GetString()!), 96);
        var rig = FrigFile.Parse(Input("frig")); var helpers = FrdvFile.TryParse(Input("ddHelpers"))!.Operators;
        var ids = model.Bones.Select(b => b.NameIndex).ToArray();
        var drives = rig.ResolveBoneDrives(model.Names, ids, 18, out int mapped);
        var ik = rig.ResolveIkJobs(model.Names, ids, 18);
        Require(mapped == 53 && ik.Count == 4 && helpers.Count == 27, "Same exact DDS3 operators");
        var weightJson = JsonDocument.Parse(Input("weights")).RootElement;
        var shoes = new[] { "left", "right" }.Select(side => weightJson.GetProperty("feet").GetProperty(side).EnumerateArray()
            .Select(vertex => vertex.EnumerateArray().Select(i => new SkinWeight(i.GetProperty("bone").GetInt32(),
                i.GetProperty("weight").GetSingle(), StepVec(i.GetProperty("local")))).ToArray()).ToArray()).ToArray();
        Require(shoes.All(shoe => shoe.Length == 142), "Same frozen dressed sole material");
        var placement = config.GetProperty("placement");
        var center = StepVec(placement.GetProperty("position")); float yawRadians = placement.GetProperty("yawRadians").GetSingle();
        var yaw = Quaternion.CreateFromAxisAngle(Vector3.UnitY, yawRadians);
        var first = original.ChannelBySeg(1)!.SampleVec(0); var offset = new Vector3(first.X, 0, first.Z);
        var newCenter = center + Vector3.Transform(offset, yaw);
        string output = config.GetProperty("output").GetString()!;
        string quaternionFile = Path.Combine(output, "WORLD-QUATERNION-PAIRS.f32");
        string matrixFile = Path.Combine(output, "MODEL-BASIS-PAIRS.f32");
        string angleFile = Path.Combine(output, "ORIGINAL-MEASURE.f64");
        var frameRows = new List<object>(); var max = -1.0; var worstFrame = -1; var worstBone = -1;
        object? worst = null; ReceiverPose? worstOld = null, worstNew = null;
        using (var qstream = new BinaryWriter(new FileStream(quaternionFile, FileMode.CreateNew)))
        using (var mstream = new BinaryWriter(new FileStream(matrixFile, FileMode.CreateNew)))
        using (var astream = new BinaryWriter(new FileStream(angleFile, FileMode.CreateNew)))
        {
            for (int frame = 0; frame <= 304; frame++)
            {
                var oldPose = ReceiverPoseAt(model, original, frame, rig, drives, ik, helpers);
                var oldMatrices = AnimSkinner.LastAnimWorld!.ToArray();
                var newPose = ReceiverPoseAt(model, candidate, frame, rig, drives, ik, helpers);
                var newMatrices = AnimSkinner.LastAnimWorld!.ToArray();
                double frameMax = -1; int frameBone = -1;
                for (int bone = 0; bone < 96; bone++)
                {
                    var a = Quaternion.Normalize(yaw * oldPose.Motion[bone].Q);
                    var b = Quaternion.Normalize(yaw * newPose.Motion[bone].Q);
                    foreach (float value in ANRow(a).Concat(ANRow(b))) qstream.Write(value);
                    foreach (float value in ANBasis(oldMatrices[bone]).Concat(ANBasis(newMatrices[bone]))) mstream.Write(value);
                    double valueAngle = Angle(a, b); astream.Write(valueAngle);
                    if (valueAngle > frameMax) { frameMax = valueAngle; frameBone = bone; }
                    if (valueAngle <= max) continue;
                    max = valueAngle; worstFrame = frame; worstBone = bone; worstOld = oldPose; worstNew = newPose;
                    var pa = Vector3.Transform(oldPose.Motion[bone].P, yaw) + center;
                    var pb = Vector3.Transform(newPose.Motion[bone].P, yaw) + newCenter;
                    worst = new { frame, bone, parent = model.Bones[bone].ParentIndex,
                        hash64 = "0x" + model.Names[model.Bones[bone].NameIndex].ToString("x12"),
                        hash32 = "0x" + ((uint)model.Names[model.Bones[bone].NameIndex]).ToString("x8"),
                        isDriven = drives.ContainsKey(bone), drive = drives.GetValueOrDefault(bone),
                        originalMeasureDegrees = valueAngle, sourceWorldQuaternion = ANRow(a), candidateWorldQuaternion = ANRow(b),
                        sourceModelQuaternion = ANRow(oldPose.Model[bone].Q), candidateModelQuaternion = ANRow(newPose.Model[bone].Q),
                        sourceMotionQuaternion = ANRow(oldPose.Motion[bone].Q), candidateMotionQuaternion = ANRow(newPose.Motion[bone].Q),
                        sourceRootQuaternion = ANRow(oldPose.RootQ), candidateRootQuaternion = ANRow(newPose.RootQ),
                        sourceModelBasis = ANBasis(oldMatrices[bone]), candidateModelBasis = ANBasis(newMatrices[bone]),
                        recomposedBonePositionDeltaMm = 1000.0 * Vector3.Distance(pa, pb) };
                }
                frameRows.Add(new { frame, worstBone = frameBone, originalMeasureDegrees = frameMax });
            }
        }
        Require(worstOld != null && worstNew != null, "Actual worst pose captured");
        RiseJoint[] Place(ReceiverPose pose, Vector3 at) => pose.Motion.Select(j => new RiseJoint(
            Vector3.Transform(j.P, yaw) + at, Quaternion.Normalize(yaw * j.Q))).ToArray();
        var oldWorld = Place(worstOld!, center); var newWorld = Place(worstNew!, newCenter);
        double soleMm = 0, soleHeightMm = 0;
        foreach (var shoe in shoes)
        {
            var a = SkinSole(shoe, oldWorld); var b = SkinSole(shoe, newWorld);
            for (int i = 0; i < a.Length; i++)
            {
                soleMm = Math.Max(soleMm, 1000.0 * Vector3.Distance(a[i], b[i]));
                soleHeightMm = Math.Max(soleHeightMm, 1000.0 * Math.Abs(a[i].Y - b[i].Y));
            }
        }
        var controls = new List<object>();
        void Control(string label, Quaternion a, Quaternion b, double expected)
        {
            controls.Add(new { label, expectedAngleDegrees = expected, sourceQuaternion = ANRow(a), candidateQuaternion = ANRow(b),
                originalMeasureDegrees = Angle(a, b) });
        }
        Control("identity", Quaternion.Identity, Quaternion.Identity, 0);
        Control("opposite_quaternion_same_rotation", Quaternion.Identity, new Quaternion(0, 0, 0, -1), 0);
        Control("known_0.001_degree_yaw", Quaternion.Identity,
            Quaternion.CreateFromAxisAngle(Vector3.UnitY, (float)(0.001 * Math.PI / 180)), 0.001);
        Control("scaled_identity_same_rotation", new Quaternion(0, 0, 0, BitConverter.Int32BitsToSingle(0x3f800001)),
            new Quaternion(0, 0, 0, BitConverter.Int32BitsToSingle(0x3f7fffff)), 0);
        ANJson(Path.Combine(output, "ORIGINAL-ESTIMATOR-READBACK.PRIVATE.json"), new
        {
            status = "ONE_RELEVANT_PLACEMENT_305_POSES_READ_ONLY", placement, frameCount = 304, inclusiveSamples = 305,
            bones = 96, sourceBody = config.GetProperty("oldBody"), candidateBody = config.GetProperty("newBody"),
            worst, worstFrame, worstBone, maximumOriginalMeasureDegrees = max,
            originalSavedMaximumDegrees = config.GetProperty("expectedOriginalMaximum").GetDouble(),
            worstPointSoleMm = soleMm, worstPointSoleHeightMm = soleHeightMm, controls, frameRows,
            files = new[] { ANFile(quaternionFile), ANFile(matrixFile), ANFile(angleFile) },
            directDrives = mapped, ikJobs = ik, helperOperators = helpers.Count,
            absoluteOffsetUnchanged = ANRow(offset), sourceRoot = ANRow(center), candidateRoot = ANRow(newCenter),
            externalYawRadians = yawRadians, externalQuaternion = ANRow(yaw),
            basisConvention = "System.Numerics row-vector model matrices before viewShift. Common action-root and external yaw are applied once to normalized model quaternions; original Angle then float-normalizes both again.",
            buffers = "frame-major then dense bone0..95; quaternion pairs = old XYZW + new XYZW float32; model basis pairs = old/new row-major3x3 float32; old estimator = one float64 degrees per pair.",
            nativeGame = false, candidateWritten = false, thresholdChanged = false, provisionalCriterionDegrees = 0.001
        });
        Console.WriteLine($"Old estimator reproduced {max:R} degrees at frame{worstFrame}/bone{worstBone}; one placement,305 frames,96 bones.");
    }
}
