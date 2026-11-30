using System.Numerics;
using System.Security.Cryptography;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;

static class RoleEndpoints
{
    static string Sha(byte[] data) => Convert.ToHexString(SHA256.HashData(data)).ToLowerInvariant();

    static double[] Coordinates(Vector3 point)
    {
        if (!float.IsFinite(point.X) || !float.IsFinite(point.Y) || !float.IsFinite(point.Z))
            throw new InvalidDataException("Nonfinite Soldier2 action origin");
        return new double[] { point.X, point.Y, point.Z };
    }

    public static void Main(string[] args)
    {
        if (args.Length != 4)
            throw new ArgumentException("Expected the reopened bank report, its digest, the shared layout and a new output file");
        var report = File.ReadAllBytes(args[0]);
        if (Sha(report) != args[1]) throw new InvalidDataException("Bank readback changed");
        using var bank = JsonDocument.Parse(report);
        var root = bank.RootElement;
        if (!root.GetProperty("physicallyReopened").GetBoolean() || root.GetProperty("registeredMotions").GetInt32() != 1411)
            throw new InvalidDataException("Expected the reopened Soldier2 motion bank");

        var common = File.ReadAllBytes(args[2]);
        if (Sha(common) != "676e7360e5d26ba1dbad822042327b72aadbdfaa51f02510e903d77467a6f439")
            throw new InvalidDataException("Soldier2 shared track layout changed");
        var (header, units, names) = GaniFile.ReadCommonInfoV2(common, 0);
        if (header == null || header.SegmentCount != 56 || units.Count != 18)
            throw new InvalidDataException("Unexpected Soldier2 control layout");
        var roles = root.GetProperty("physicalRoles");
        string[] expected = { "drill_lead", "drill_partner", "hold_punch", "hold_recoil" };
        if (roles.EnumerateObject().Count() != expected.Length)
            throw new InvalidDataException("Expected two drills and their two holds");
        var output = new Dictionary<string, Dictionary<string, object>>();
        foreach (string side in new[] { "before", "after" })
        {
            var byRole = new Dictionary<string, object>();
            foreach (string role in expected)
            {
                var entry = roles.GetProperty(role);
                var data = File.ReadAllBytes(entry.GetProperty(side + "Path").GetString()!);
                var hash = Sha(data);
                if (hash != entry.GetProperty(side + "Sha").GetString())
                    throw new InvalidDataException($"Physical {side} role changed: {role}");
                var animation = GaniFile.DecodeV2Gani(data, header, units, names);
                if (animation.FrameCount != entry.GetProperty("intervals").GetInt32())
                    throw new InvalidDataException("Role duration differs: " + role);
                var action = animation.ChannelBySeg(1);
                if (action == null || action.VecKeys.Length == 0)
                    throw new InvalidDataException("No recorded action position for " + role);
                byRole.Add(role, new { virtualPath = entry.GetProperty("virtualPath").GetString(), sha256 = hash,
                    bytes = data.Length, intervals = animation.FrameCount, firstRoot = Coordinates(action.SampleVec(0)),
                    lastRoot = Coordinates(action.SampleVec(animation.FrameCount)) });
            }
            output.Add(side, byRole);
        }
        using var dest = new FileStream(args[3], FileMode.CreateNew, FileAccess.Write, FileShare.None);
        JsonSerializer.Serialize(dest, output, new JsonSerializerOptions { WriteIndented = true });
        Console.WriteLine("Read eight role endpoints from the original and reopened motion packages.");
    }
}
