using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;

static partial class PairCheck
{
    static int ExportPhases(string[] args, int[] principalBones, Func<byte[],GaniAnimation> decode,
        Func<GaniAnimation,int,Matrix4x4[]> solve)
    {
        var roles = JsonDocument.Parse(File.ReadAllBytes(args[1])).RootElement;
        var poses = new Dictionary<string,object>();
        foreach (var role in roles.EnumerateArray())
        {
            string name = role.GetProperty("name").GetString()!;
            string pin = role.GetProperty("sha256").GetString()!;
            var bytes = VerifiedBytes(role.GetProperty("path").GetString()!,pin);
            var motion = decode(bytes);
            int frames = role.GetProperty("frames").GetInt32();
            Expect(motion.FrameCount == frames && motion.Tracks.Count == 18, name + " timeline");
            var world = new List<float[][]>();
            var roots = new List<float[]>();
            for (int f = 0; f <= frames; f++)
            {
                var joints = InWorld(motion, f, solve);
                Expect(joints.Length == 96, name + " rig");
                world.Add(joints.Select(Raw).ToArray());
                roots.Add(Raw(new Joint(motion.ChannelBySeg(1)!.SampleVec(f),
                    Quaternion.Normalize(motion.ChannelBySeg(0)!.SampleRot(f)))));
            }
            poses.Add(name, new { sha256 = pin, frames, roots, world });
        }
        Expect(poses.Count == 8 && principalBones.Length == 53, "complete two-person routine");
        using var output = File.Open(args[2],FileMode.CreateNew);
        JsonSerializer.Serialize(output,poses);
        Console.WriteLine("Decoded all eight role motions on the stock 96-bone Soldier2 rig.");
        return 0;
    }
}
