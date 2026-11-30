using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;

static partial class PairCheck
{
    static int CheckDeckFit(string[] args, JsonElement ctl, GaniSegmentType[] types,
        Func<byte[], GaniAnimation> decode, Func<GaniAnimation, int, Matrix4x4[]> solve)
    {
        var poses = new Dictionary<string, object>();
        var tests = new Dictionary<string, object>();
        var bodies = new Dictionary<string, byte[]>();
        foreach (var (role, oldHash) in new[] {
            ("drill_lead","0b27c2323d7f3f50ad485bed92bca05581197e973b594e488d4ede7d240b3c88"),
            ("drill_partner","560b9c27bc0d1dd2d8e06bac06bc8392e7d6b319abc641337815ee4c09a3b730") })
        {
            var keys = ctl.GetProperty("actors").GetProperty(role).GetProperty("frames").EnumerateArray().ToArray();
            var name = "010040-" + role + ".gani.body";
            var original = decode(VerifiedBytes(Path.Combine(args[1], name), oldHash));
            byte[] bytes = WriteBody(keys, types);
            var motion = decode(bytes);
            Expect(keys.Length == 305 && motion.FrameCount == original.FrameCount && motion.FrameCount == 304 &&
                motion.Tracks.Count == 18, "one continuous round on the original clock");
            var world = new List<float[][]>();
            var roots = new List<float[]>();
            double maxInputVec = 0, maxInputDegrees = 0, maxProtected = 0, maxProtectedDegrees = 0;
            for (int f = 0; f <= 304; f++) {
                for (int slot = 0; slot < 56; slot++) {
                    var c = motion.ChannelBySeg(slot)!;
                    var old = original.ChannelBySeg(slot)!;
                    var src = keys[f].GetProperty("controls")[slot];
                    if (c.IsRot) {
                        var q = c.SampleRot(f);
                        maxInputDegrees = Math.Max(maxInputDegrees, RotationError(q,Q(src)));
                        Expect(q == old.SampleRot(f), "every stored rotation");
                    } else {
                        var v = c.SampleVec(f);
                        var before = old.SampleVec(f);
                        maxInputVec = Math.Max(maxInputVec, Vector3.Distance(v,V(src)));
                        Expect(v.X == before.X && v.Z == before.Z, "all control XZ");
                        bool allowed = (slot == 16 || slot == 19) && f > 0 && f < 208;
                        Expect(allowed ? v.Y >= before.Y && v.Y - before.Y < .020f : v.Y == before.Y,
                            "only upward per-foot change during fight");
                    }
                }
                var pose = InWorld(motion,f,solve);
                var oldPose = InWorld(original,f,solve);
                Expect(pose.Length == 96, "all geometry bones");
                // Independently verify all 96 solved joints at both joins and throughout the walking return.
                if (f == 0 || f >= 208) {
                    for (int b = 0; b < pose.Length; b++) {
                        maxProtected = Math.Max(maxProtected,Vector3.Distance(pose[b].Position,oldPose[b].Position));
                        maxProtectedDegrees = Math.Max(maxProtectedDegrees,RotationError(pose[b].Rotation,oldPose[b].Rotation));
                    }
                }
                world.Add(pose.Select(Raw).ToArray());
                roots.Add(Raw(new Joint(motion.ChannelBySeg(1)!.SampleVec(f),Quaternion.Normalize(motion.ChannelBySeg(0)!.SampleRot(f)))));
            }
            Expect(maxInputVec < .000002 && maxInputDegrees < .35 && maxProtected < .000001 && maxProtectedDegrees < .001,
                "authored controls and retained joins");
            string hash = Sha(bytes);
            poses[role] = new {frames=304,sha256=hash,roots,world};
            tests[role] = new {frames=304,samples=305,bones=96,bytes=bytes.Length,sha256=hash,maxInputVec,maxInputDegrees,
                maxProtectedJoinMm=maxProtected*1000,maxProtectedDegrees,all56ControlXZAndAllRotationsExact=true};
            bodies[name] = bytes;
        }
        foreach (var item in bodies) {
            using var file = File.Open(item.Key,FileMode.CreateNew);
            file.Write(item.Value);
        }
        using (var file = File.Open("CONTINUOUS-POSES.PRIVATE.json",FileMode.CreateNew)) JsonSerializer.Serialize(file,poses);
        using (var file = File.Open("FITTED-BODIES.PRIVATE.json",FileMode.CreateNew))
            JsonSerializer.Serialize(file,new{roles=tests,nativeGameplay=false},Pretty);
        Console.WriteLine(JsonSerializer.Serialize(tests));
        return 0;
    }
}
