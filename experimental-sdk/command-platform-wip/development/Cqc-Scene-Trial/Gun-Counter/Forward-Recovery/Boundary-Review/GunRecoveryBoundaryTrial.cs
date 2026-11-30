using System.Numerics;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;

internal static class RecoveryBoundaryCli
{
    public static int Main(string[] args)
    {
        try { CounterTransfer.TestRecoveryBoundary(args); return 0; }
        catch (Exception error) { Console.Error.WriteLine(error); return 1; }
    }
}

internal static partial class CounterTransfer
{
    static Vector3 BoundaryAngular(RiseJoint a, RiseJoint b, float spacing)
    {
        var q = Quaternion.Normalize(b.Q * Quaternion.Inverse(a.Q));
        if (q.W < 0) q = Quaternion.Negate(q);
        var axis = new Vector3(q.X, q.Y, q.Z);
        float sine = axis.Length();
        if (sine < 1e-8f) return axis * (2f * 180f / MathF.PI / spacing);
        return axis * (2f * MathF.Atan2(sine, q.W) * 180f / MathF.PI / spacing / sine);
    }

    static object BoundarySpeed(RiseJoint[] left, RiseJoint[] center, RiseJoint[] right, float spacing)
    {
        var byBone = Enumerable.Range(0, center.Length).Select(i => {
            var incoming = (center[i].P - left[i].P) * (1000f / spacing);
            var outgoing = (right[i].P - center[i].P) * (1000f / spacing);
            float angleChange = (BoundaryAngular(center[i], right[i], spacing) -
                BoundaryAngular(left[i], center[i], spacing)).Length();
            return new { dense = i, inMmPerFrame = incoming.Length(), outMmPerFrame = outgoing.Length(),
                changeMmPerFrame = (outgoing - incoming).Length(), changeDegreesPerFrame = angleChange };
        }).ToArray();
        return new { spacing, maxTranslation = byBone.MaxBy(x => x.changeMmPerFrame),
            maxRotation = byBone.MaxBy(x => x.changeDegreesPerFrame),
            wristsAndAnkles = byBone.Where(x => x.dense is 8 or 12 or 15 or 19) };
    }

    public static void TestRecoveryBoundary(string[] args)
    {
        Require(args.Length == 3, "Expected pinned trial config and output directory");
        var config = Record(args[0], args[1]);
        string output = args[2];
        byte[] Load(JsonElement entry) => ReadPinned(entry.GetProperty("path").GetString()!, entry.GetProperty("sha256").GetString()!);
        JsonElement Shared(string key) => config.GetProperty("shared").GetProperty(key);
        var layout = Layout.Read(Load(Shared("soldierCommon")));
        var rig = Shared("ddRig");
        var model = Skeleton(Record(rig.GetProperty("path").GetString()!, rig.GetProperty("sha256").GetString()!), 96);
        var frig = FrigFile.Parse(Load(Shared("frig")));
        var helpers = FrdvFile.TryParse(Load(Shared("ddHelpers")))!.Operators;
        var ids = model.Bones.Select(b => b.NameIndex).ToArray();
        var drives = frig.ResolveBoneDrives(model.Names, ids, 18, out int mapped);
        var jobs = frig.ResolveIkJobs(model.Names, ids, 18);
        Require(!AnimSkinner.DiagConjugate && !AnimSkinner.DiagNoWorldSpace && 
            AnimSkinner.DiagIkRootMode == 1 && AnimSkinner.DiagBoneOverride == null && AnimSkinner.UseGameIk,
            "Review uses the original DDS3 solver configuration");
        Require(mapped == 53 && jobs.Count == 4 && helpers.Count == 27, "DDS3 rig mismatch");
        var weightsRef = Shared("weights");
        var weights = Record(weightsRef.GetProperty("path").GetString()!, weightsRef.GetProperty("sha256").GetString()!);
        var shoes = new[] {"left", "right"}.Select(side => weights.GetProperty("feet").GetProperty(side)
            .EnumerateArray().Select(vertex => vertex.EnumerateArray().Select(v => new SkinWeight(
                v.GetProperty("bone").GetInt32(), v.GetProperty("weight").GetSingle(), StepVec(v.GetProperty("local")))).ToArray()).ToArray()).ToArray();
        RiseJoint[] Pose(GaniAnimation clip, float frame)
        {
            var solved = GunPoseAt(model, clip, frame, frig, drives, jobs, helpers);
            return solved.Model.Select(m => new RiseJoint(Vector3.Transform(m.Translation, solved.RootQ) + solved.RootP,
                Quaternion.Normalize(solved.RootQ * Quaternion.CreateFromRotationMatrix(m)))).ToArray();
        }
        var results = new List<object>();
        foreach (var roleEntry in config.GetProperty("roles").EnumerateObject())
        {
            var pins = roleEntry.Value;
            var opening = layout.Decode(Load(pins.GetProperty("source")));
            byte[] seed = Load(pins.GetProperty("previousBridge"));
            var previous = layout.Decode(seed);
            var recovery = layout.Decode(Load(pins.GetProperty("registeredRecovery")));
            int first = opening.FrameCount, duration = previous.FrameCount;
            Require(first == 135 && duration == 24 && recovery.FrameCount > 1, "Unexpected clip boundaries");
            var candidate = RecoverySamples(layout, seed, duration,
                (s,f) => {
                    var a = opening.ChannelBySeg(s)!; var b = recovery.ChannelBySeg(s)!;
                    return RecoveryBoundary.Rotation(a.SampleRot(first-.25f), a.SampleRot(first), b.SampleRot(0), b.SampleRot(.25f), f, duration);
                }, (s,f) => {
                    var a = opening.ChannelBySeg(s)!; var b = recovery.ChannelBySeg(s)!;
                    return RecoveryBoundary.Position(a.SampleVec(first-.25f), a.SampleVec(first), b.SampleVec(0), b.SampleVec(.25f), f, duration);
                });
            var body = RiseBody(candidate, layout, Enumerable.Range(0,duration+1).Select(f => (float)f).ToArray(),
                Quaternion.Identity, Vector3.Zero);
            string path = Path.Combine(output, roleEntry.Name + ".forward-bridge.gani.body");
            using (var stream = new FileStream(path, FileMode.CreateNew)) stream.Write(body);
            var opened = layout.Decode(body);
            Require(opened.FrameCount == duration, "Packed duration changed");
            object Summarize(GaniAnimation clip)
            {
                var start = Pose(clip,0); var end = Pose(clip,duration);
                var seam = new RiseError();
                seam.Compare(start,Pose(opening,first),Enumerable.Range(0,96),0);
                seam.Compare(end,Pose(recovery,0),Enumerable.Range(0,96),duration*4);
                var firstSoles = shoes.Select(shoe => SkinSole(shoe, start)).ToArray();
                var travel = new float[shoes.Length];
                var minY = Enumerable.Repeat(float.PositiveInfinity,shoes.Length).ToArray();
                for (int k = 0; k <= 4*duration; k++) {
                    var pose = Pose(clip,k*.25f);
                    for (int side=0; side < shoes.Length; side++) {
                        var points = SkinSole(shoes[side],pose);
                        for (int i=0; i<points.Length; i++) {
                            var change = points[i] - firstSoles[side][i];
                            travel[side] = Math.Max(travel[side],1000f*new Vector2(change.X,change.Z).Length());
                            minY[side] = Math.Min(minY[side],1000f*points[i].Y);
                        }
                    }
                }
                var speeds = new[] {.25f,1f}.Select(s => new { spacing = s,
                    atSource = BoundarySpeed(Pose(opening,first-s),start,Pose(clip,s),s),
                    atRecovery = BoundarySpeed(Pose(clip,duration-s),end,Pose(recovery,s),s) }).ToArray();
                return new { seam, maxWeightedSoleTravelMm=travel, minimumModelSoleHeightMm=minY, speeds };
            }
            results.Add(new { role=roleEntry.Name, source=pins, body=GunFile(path), sourceIntervals=first,
                bridgeIntervals=duration, oldBridge=Summarize(previous), candidate=Summarize(opened) });
        }
        GunJson(Path.Combine(output,"RECOVERY-BOUNDARY-READBACK.PRIVATE.json"),new {
            records=results, scope="Two 24-interval intermediate clips, unpacked from their actual encoded bodies. Model-space feet and speed. Native floor, props and gameplay unverified." });
    }
}
