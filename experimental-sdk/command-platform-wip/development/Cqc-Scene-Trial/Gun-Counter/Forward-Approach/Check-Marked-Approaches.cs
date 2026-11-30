using System.Numerics;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;

internal static class ApproachCheckCli
{
    public static int Main(string[] args)
    {
        try { CounterTransfer.CheckMarkedApproaches(args); return 0; }
        catch (Exception error) { Console.Error.WriteLine(error); return 1; }
    }
}

internal static partial class CounterTransfer
{
    public static void CheckMarkedApproaches(string[] args)
    {
        Require(args.Length == 2, "Pinned private config");
        long inputBytes = 0;
        byte[] Open(JsonElement item)
        {
            var value = ReadPinned(item.GetProperty("path").GetString()!, item.GetProperty("sha256").GetString()!);
            inputBytes += value.Length;
            Require(inputBytes <= 16L * 1024 * 1024, "16MiB logical fixture input cap");
            return value;
        }
        var cfg = Record(args[0], args[1]);
        inputBytes += new FileInfo(args[0]).Length;
        var inputs = cfg.GetProperty("inputs");
        byte[] Bytes(string key) => Open(inputs.GetProperty(key));
        string output = cfg.GetProperty("output").GetString()!;
        var pairBytes = Open(cfg.GetProperty("pairManifest"));
        var pair = JsonDocument.Parse(pairBytes).RootElement;
        Require(pair.GetProperty("schema").GetString() == "paired-forward-gun-counter-recovery-v2", "Sealed recovery pair");
        var packet = JsonDocument.Parse(Open(cfg.GetProperty("controls"))).RootElement;
        var layout = Layout.Read(Bytes("soldierCommon"));
        var model = Skeleton(JsonDocument.Parse(Bytes("ddRig")).RootElement, 96);
        var frig = FrigFile.Parse(Bytes("frig"));
        var helpers = FrdvFile.TryParse(Bytes("ddHelpers"))!.Operators;
        var index = model.Bones.Select(b => b.NameIndex).ToArray();
        var drives = frig.ResolveBoneDrives(model.Names, index, 18, out int mapped);
        var jobs = frig.ResolveIkJobs(model.Names, index, 18);
        Require(mapped == 53 && jobs.Count == 4 && helpers.Count == 27 &&
            !AnimSkinner.DiagConjugate && !AnimSkinner.DiagNoWorldSpace && AnimSkinner.DiagIkRootMode == 1 &&
            AnimSkinner.DiagBoneOverride == null && AnimSkinner.UseGameIk, "Reviewed ordinary DD solver");
        var weightData = JsonDocument.Parse(Bytes("weights")).RootElement;
        var shoes = new[] { "left", "right" }.Select(side =>
            weightData.GetProperty("feet").GetProperty(side).EnumerateArray().Select(v =>
                v.EnumerateArray().Select(w => new SkinWeight(w.GetProperty("bone").GetInt32(),
                    w.GetProperty("weight").GetSingle(), StepVec(w.GetProperty("local")))).ToArray()).ToArray()).ToArray();
        Require(shoes.All(s => s.Length == 142), "Exact weighted shoes");
        var rawBodies = cfg.GetProperty("bodies").EnumerateObject().ToDictionary(p => p.Name, p => Open(p.Value));
        var bodies = rawBodies.ToDictionary(p => p.Key, p => layout.Decode(p.Value));
        RiseJoint[] PoseAt(GaniAnimation clip, float t)
        {
            var solved = GunPoseAt(model, clip, t, frig, drives, jobs, helpers);
            return solved.Model.Select(m => new RiseJoint(Vector3.Transform(m.Translation, solved.RootQ) + solved.RootP,
                Quaternion.Normalize(solved.RootQ * Quaternion.CreateFromRotationMatrix(m)))).ToArray();
        }
        var turn = new Quaternion(0, 1, 0, 0);
        var shift = new Vector3(-.12239178456366062f, 0, 1.760846734046936f);
        RiseJoint[] Place(RiseJoint[] a, bool moved) => moved ?
            a.Select(p => new RiseJoint(Vector3.Transform(p.P, turn) + shift, Quaternion.Normalize(turn * p.Q))).ToArray() : a;
        var results = new List<object>();
        foreach (string name in new[] { "round1_A", "round1_B", "round2_A", "round2_B" })
        {
            var item = packet.GetProperty("cases").GetProperty(name);
            string previousRole = item.GetProperty("previousRole").GetString()!;
            string nextRole = item.GetProperty("nextRole").GetString()!;
            bool first = name.StartsWith("round1");
            string baseName = first ? name : name.EndsWith("A") ? "round1_B" : "round1_A";
            var plan = packet.GetProperty("cases").GetProperty(baseName);
            int steps = plan.GetProperty("steps").GetInt32();
            int pivotVertex = plan.GetProperty("rightSourceMaterialVertex").GetInt32();
            var authored = ControlMotion(layout.Decode(rawBodies["gun_soldier_action"]), item.GetProperty("frames"));
            var payload = RiseBody(authored, layout, Enumerable.Range(0, 97).Select(i => (float)i).ToArray(),
                Quaternion.Identity, Vector3.Zero);
            string bodyPath = Path.Combine(output, name + ".gani.body");
            using (var stream = new FileStream(bodyPath, FileMode.CreateNew)) stream.Write(payload);
            var reopened = layout.Decode(payload);
            Require(reopened.FrameCount == 96, "Full forward approach");
            var previous = bodies[previousRole + "_end"];
            var stock = bodies[nextRole + "_action"];
            var start = Place(PoseAt(previous, previous.FrameCount), !first);
            var entry = Place(PoseAt(stock, 0), first);
            var entryQuarter = Place(PoseAt(stock, .25f), first);
            var entryOne = Place(PoseAt(stock, 1), first);
            var startError = new RiseError();
            var endError = new RiseError();
            var encoding = new RiseError();
            startError.Compare(start, PoseAt(reopened, 0), Enumerable.Range(0, 96), 0);
            var endPose = PoseAt(reopened, 96);
            endError.Compare(entry, endPose, Enumerable.Range(0, 96), 96);
            var samples = new List<Vector3[][]>();
            var minima = new[] { 100f, 100f };
            var maximaLow = new[] { -100f, -100f };
            var maxGoal = new float[4];
            var maxGoalAt = new float[4];
            var reachExcess = new float[2];
            var minKneeBend = new[] { 180.0, 180.0 };
            float minShinGap = 100, maxRootY = 0;
            using var world = new BinaryWriter(new FileStream(Path.Combine(output, name + ".quarter.world.f32"), FileMode.CreateNew));
            using var soleFile = new BinaryWriter(new FileStream(Path.Combine(output, name + ".quarter.soles.f32"), FileMode.CreateNew));
            for (int quarter = 0; quarter <= 384; quarter++)
            {
                float t = quarter * .25f;
                var a = PoseAt(authored, t);
                var b = PoseAt(reopened, t);
                encoding.Compare(a, b, Enumerable.Range(0, 96), quarter);
                maxRootY = Math.Max(maxRootY, Math.Abs(reopened.ChannelBySeg(1)!.SampleVec(t).Y));
                foreach (var p in b) GunPQ(world, p.P, p.Q);
                var sole = shoes.Select(s => SkinSole(s, b)).ToArray();
                samples.Add(sole);
                for (int side = 0; side < 2; side++)
                {
                    float low = sole[side].Min(v => v.Y);
                    minima[side] = Math.Min(minima[side], low);
                    maximaLow[side] = Math.Max(maximaLow[side], low);
                    foreach (var solePoint in sole[side]) { soleFile.Write(solePoint.X); soleFile.Write(solePoint.Y); soleFile.Write(solePoint.Z); }
                    int hip = side == 0 ? 13 : 17, knee = hip + 1, ankle = hip + 2;
                    var localKnee = model.Bones[knee].LocalPosition;
                    var localAnkle = model.Bones[ankle].LocalPosition;
                    float length = new Vector3(localKnee.X, localKnee.Y, localKnee.Z).Length() +
                        new Vector3(localAnkle.X, localAnkle.Y, localAnkle.Z).Length();
                    reachExcess[side] = Math.Max(reachExcess[side], Vector3.Distance(b[hip].P, b[ankle].P) - length);
                    var u = Vector3.Normalize(b[hip].P - b[knee].P);
                    var v = Vector3.Normalize(b[ankle].P - b[knee].P);
                    double bend = 180 - 180 / Math.PI * Math.Acos(Math.Clamp(Vector3.Dot(u, v), -1, 1));
                    minKneeBend[side] = Math.Min(minKneeBend[side], bend);
                }
                var goals = new[] { (9, 8), (13, 12), (16, 15), (19, 19) };
                for (int g = 0; g < goals.Length; g++)
                {
                    float error = Vector3.Distance(reopened.ChannelBySeg(goals[g].Item1)!.SampleVec(t), b[goals[g].Item2].P);
                    if (error > maxGoal[g]) { maxGoal[g] = error; maxGoalAt[g] = t; }
                }
                minShinGap = Math.Min(minShinGap, SegmentGap(b[14].P, b[15].P, b[18].P, b[19].P));
            }
            Require(maxRootY == 0, "No whole-person vertical root placement");
            world.Flush(); soleFile.Flush();
            var support = new List<object>();
            for (int step = 0; step < steps; step++)
            {
                int side = step % 2 == 0 ? 0 : 1;
                int from = step * 96 / steps * 4, to = (step + 1) * 96 / steps * 4;
                var firstSole = samples[from][side];
                float low = firstSole.Min(p => p.Y);
                int[] band = Enumerable.Range(0, 142).Where(i => firstSole[i].Y <= low + .003f).ToArray();
                float[] travel = new float[band.Length];
                for (int k = from; k <= to; k++)
                    for (int j = 0; j < band.Length; j++)
                    {
                        var delta = samples[k][side][band[j]] - firstSole[band[j]];
                        travel[j] = Math.Max(travel[j], new Vector2(delta.X, delta.Z).Length());
                    }
                support.Add(new { plannedSupportSide = side, fromFrame = from / 4f, toFrame = to / 4f,
                    materialBandMm = 3, materialCount = band.Length, leastPersistentTravelMm = travel.Min() * 1000,
                    largestBandTravelMm = travel.Max() * 1000,
                    classification = "Planned support interval; shoe geometry is not a force measurement" });
            }
            int lastSupport = (steps - 1) * 96 / steps * 4;
            var pivotEnd = samples[384][1][pivotVertex];
            float pivotDrift = 0;
            int pivotWorst = 0;
            for (int k = lastSupport; k <= 384; k++)
            {
                var d = samples[k][1][pivotVertex] - pivotEnd;
                float distance = new Vector2(d.X, d.Z).Length();
                if (distance > pivotDrift) { pivotDrift = distance; pivotWorst = k; }
            }
            var last = PoseAt(reopened, 95.75f);
            var speed = new List<object>();
            double maxSpeedChange = 0;
            for (int bone = 0; bone < 96; bone++)
            {
                var outgoing = (endPose[bone].P - last[bone].P) * 4;
                var incoming = (entryQuarter[bone].P - entry[bone].P) * 4;
                double delta = (outgoing - incoming).Length() * 1000;
                maxSpeedChange = Math.Max(maxSpeedChange, delta);
                speed.Add(new { bone, outgoingMmPerFrame = outgoing.Length() * 1000,
                    incomingMmPerFrame = incoming.Length() * 1000, velocityVectorChangeMmPerFrame = delta });
            }
            var stockFeet = new[] { entry, entryQuarter, entryOne }.Select(p =>
                shoes.Select(s => SkinSole(s, p)).Select(s => s.Min(v => v.Y) * 1000).ToArray()).ToArray();
            var baseline = new[] { shoes.Select(s => SkinSole(s, start)).ToArray(),
                shoes.Select(s => SkinSole(s, entry)).ToArray() };
            var additional = Enumerable.Range(0, 2).Select(side =>
                1000 * (Math.Min(baseline[0][side].Min(p => p.Y), baseline[1][side].Min(p => p.Y)) - minima[side])).ToArray();
            results.Add(new { name, previousRole, nextRole, body = GunFile(bodyPath),
                samples = 385, fixedPairBasisAcrossCut = true, startError, endError, encoding,
                soleMinimumMm = minima.Select(v => v * 1000).ToArray(),
                greatestLowSoleMm = maximaLow.Select(v => v * 1000).ToArray(),
                addedSoleDepthBelowEndpointEnvelopeMm = additional, plannedSupport = support,
                selectedRightPivotVertex = pivotVertex, rightPivotTravelMm = pivotDrift * 1000, rightPivotWorstFrame = pivotWorst / 4f,
                IKGoalErrorMm = maxGoal.Select(v => v * 1000).ToArray(), IKGoalErrorAtFrame = maxGoalAt,
                legReachExcessMm = reachExcess.Select(v => v * 1000).ToArray(), minimumKneeBendDegrees = minKneeBend,
                minimumShinSegmentGapMm = minShinGap * 1000, maxRootY, maximumIncomingJointVelocityChangeMmPerFrame = maxSpeedChange,
                incomingJointSpeed = speed, stockReentryFrames = new[] { 0f, .25f, 1f }, stockReentrySoleMinimumMm = stockFeet,
                sourcePlaneOnly = true, nativeFloorAndForcesUnknown = true, triangleCollisionTest = false });
            Require(Directory.EnumerateFiles(output).Sum(p => new FileInfo(p).Length) <= 32L * 1024 * 1024, "32MiB private output cap");
        }
        GunJson(Path.Combine(output, "MARKED-APPROACH-FK.PRIVATE.json"), new {
            schema = "marked-gun-approach-actual-packed-fk-v1", status = "MEASURED_NOT_AUTOMATICALLY_ACCEPTED",
            logicalInputBytes = inputBytes, results, nativeGameplay = false, nativeFloorVerified = false,
            source135IntervalsChanged = false, sourcePairPlacementChanged = false, archiveOrRuntimeChanged = false,
            weaponTransferProved = false, originalRig = "DDS3/53drives/4IK/27helpers",
            limits = new[] { "Quarter-frame native-evaluator FK, not saved-pose interpolation",
                "Material support/pivot metrics require interpretation; no forces or native collision",
                "Original source sole offsets remain and are distinct from any new approach defect" } });
    }
}
