using System.Numerics;
using System.Security.Cryptography;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;

internal static class PhaseSoleCli
{
    public static int Main(string[] args)
    {
        try { CounterTransfer.ExportPhaseSoles(args); return 0; }
        catch (Exception error) { Console.Error.WriteLine(error); return 1; }
    }
}

internal static partial class CounterTransfer
{
    public static void ExportPhaseSoles(string[] args)
    {
        Require(args.Length is 6 or 7, "Supply the phase folder, DD model, FRIG, bank, shoe weights, new output directory and optional standing-footwork plan");
        string folder = args[0], pair = args[1], output = args[5];
        var verification = Record(Path.Combine(folder, "fk", "REOPENED-PHASE-SKELETONS.PRIVATE.json"),
            "b3f19a3b3ae5c22afd62a59f65748663ed6b8db375830354faa1e5816df1893e");
        var accepted = verification.GetProperty("results").EnumerateArray()
            .ToDictionary(row => row.GetProperty("name").GetString()!);
        var coordinates = JsonDocument.Parse(File.ReadAllBytes(Path.Combine(folder, "PACKED-LOCAL-COORDINATES.PRIVATE.json"))).RootElement;
        Require(coordinates.GetProperty("frameKind").GetString() == "section", "Expected actor-local phase bodies");

        var bank = ReadPinned(args[3], "aa2204f1e453fcde568460a676c8cb44129a66177393d2cc8ef9f81834ef77cf");
        var info = Record(Path.Combine(pair, "soldier2-binding", "SOLDIER2-BINDING-COMPARISON.PRIVATE.json"),
            "667c057c64f12633ab47ceeb9d2952ee626a77c05cff7530c5c3510232f46ffc");
        var layout = Layout.Read(bank, info.GetProperty("commonInfoNodes")[0].GetProperty("offset").GetInt32());
        var model = Skeleton(Record(Path.Combine(pair, "DDS3-RIG-JOIN.PRIVATE.json"),
            "d4f92e666997e888fa4605fa786c456adc8c884e8b89d9189ec5048725b369b6"), 96);
        var rig = FrigFile.Parse(ReadPinned(args[2], "634c585c6b04c8d3b6118e72c4f4112c3385e927132977c96295095c5ff9d183"));
        var ids = model.Bones.Select(b => b.NameIndex).ToArray();
        var drives = rig.ResolveBoneDrives(model.Names, ids, 18, out int mapped);
        var ik = rig.ResolveIkJobs(model.Names, ids, 18);
        var helpers = SoldierHelpers(pair).Operators;
        Require(mapped == 53 && ik.Count == 4 && helpers.Count == 27, "Expected ordinary DD rig operators");

        var weights = JsonDocument.Parse(File.ReadAllBytes(args[4])).RootElement;
        Require(weights.GetProperty("bodySha").GetString() == "284f02d73a6f8ed4aa51ed28655edbe5e8b1c49f7992dd8bc8d17b3ba2bebcb0",
            "Weights must belong to the regular DD model");
        var sides = new[] { "left", "right" };
        var shoes = sides.Select(side => weights.GetProperty("feet").GetProperty(side).EnumerateArray()
            .Select(vertex => vertex.EnumerateArray().Select(influence =>
                new SkinWeight(influence.GetProperty("bone").GetInt32(), influence.GetProperty("weight").GetSingle(),
                    StepVec(influence.GetProperty("local")))).ToArray()).ToArray()).ToArray();
        Require(shoes.All(foot => foot.Length == 142), "Expected all shoe vertices");
        var records = new List<object>();
        foreach (var coordinatesRow in coordinates.GetProperty("results").EnumerateArray())
        {
            string name = coordinatesRow.GetProperty("name").GetString()!;
            string file = coordinatesRow.GetProperty("file").GetString()!;
            var original = accepted[name];
            string hash = original.GetProperty("sha256").GetString()!;
            Require(file == name + ".gani.body" && hash == coordinatesRow.GetProperty("sha256").GetString(), "Body identity");
            var raw = ReadPinned(Path.Combine(folder, file), hash);
            var clip = layout.Decode(raw);
            int frames = original.GetProperty("intervals").GetInt32();
            Require(frames == clip.FrameCount, "Physical action duration");
            var origin = StepVec(coordinatesRow.GetProperty("actor"));
            var yaw = Quaternion.CreateFromAxisAngle(Vector3.UnitY, coordinatesRow.GetProperty("actorYawRadians").GetSingle());
            RiseJoint[] InStation(GaniAnimation action, float t)
            {
                AnimSkinner.BuildPalette(model,action,t,drives,ikJobs:ik,frig:rig,helpBones:helpers);
                var aim=Quaternion.Normalize(yaw*action.ChannelBySeg(0)!.SampleRot(t));
                var location=Vector3.Transform(action.ChannelBySeg(1)!.SampleVec(t),yaw)+origin;
                return AnimSkinner.LastAnimWorld!.Select(m=>new RiseJoint(Vector3.Transform(m.Translation,aim)+location,
                    Quaternion.Normalize(aim*Quaternion.CreateFromRotationMatrix(m)))).ToArray();
            }
            string outputHash = hash;
            if (args.Length == 7)
            {
                var recipe = JsonDocument.Parse(File.ReadAllBytes(args[6])).RootElement;
                JsonElement action;
                bool chosen = recipe.TryGetProperty("actions",out var actions) ? actions.TryGetProperty(name,out action)
                    : (action=recipe).ValueKind==JsonValueKind.Object && name=="ddwalk_counter";
                if (chosen)
                {
                    string motionDirectory = name=="ddwalk_counter" ? output : Path.Combine(output,name);
                    Directory.CreateDirectory(motionDirectory);
                    var rebuilt = FitPlantedFeet(name,raw,data=>layout.Decode(data),InStation,shoes,action,motionDirectory,Enumerable.Range(0,13).ToArray());
                    clip = layout.Decode(rebuilt);
                    outputHash = Convert.ToHexString(SHA256.HashData(rebuilt)).ToLowerInvariant();
                }
            }
            string destination = Path.Combine(output, name + ".soles.f32");
            using (var writer = new BinaryWriter(new FileStream(destination, FileMode.CreateNew, FileAccess.Write)))
            {
                for (int i = 0; i <= 4 * frames; i++)
                {
                    float t = i * 0.25f;
                    var world = InStation(clip,t);
                    foreach (var foot in shoes)
                        foreach (var vertex in SkinSole(foot, world))
                        {
                            writer.Write(vertex.X); writer.Write(vertex.Y); writer.Write(vertex.Z);
                        }
                }
            }
            using var data = File.OpenRead(destination);
            Require(data.Length == (4L * frames + 1) * 2 * 142 * 3 * sizeof(float), "Complete sample file");
            records.Add(new { name, frames, sourceSha256 = outputHash, originalSha256 = hash, samples = 4 * frames + 1,
                sampleSha256 = Convert.ToHexString(SHA256.HashData(data)).ToLowerInvariant() });
        }
        Require(records.Count == 10, "Both complete roles and ready holds");
        var result = new { sampleRate = 120, positionsPerSole = 142, order = sides, records,
            coordinatesSha256 = Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(Path.Combine(folder, "PACKED-LOCAL-COORDINATES.PRIVATE.json")))).ToLowerInvariant(),
            weightsSha256 = Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(args[4]))).ToLowerInvariant() };
        using var receipt = new FileStream(Path.Combine(output, "PACKED-SHOE-SAMPLES.PRIVATE.json"), FileMode.CreateNew, FileAccess.Write);
        JsonSerializer.Serialize(receipt, result, new JsonSerializerOptions { WriteIndented = true });
    }
}
