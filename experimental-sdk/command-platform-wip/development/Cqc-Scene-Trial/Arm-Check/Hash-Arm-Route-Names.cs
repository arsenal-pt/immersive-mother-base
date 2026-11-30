using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Web.Script.Serialization;
using RouteSet = FoxLib.Tpp.RouteSet;

internal static class HashArmRouteNames
{
    private static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidDataException(message);
    }

    // Same ASCII StrCode32 case and seed rule as the accepted route-name helper.
    private static uint NameHash(string text)
    {
        Require(text.Length > 0 && !text.Contains(".") && text.All(c => c < 128),
                "Only the qualified ASCII route-name case is supported");
        return (uint)CityHash.CityHash.CityHash64WithSeeds(text + "\0",
            0x9ae16a3b2f90404fUL, ((uint)text[0] << 16) + (uint)text.Length);
    }

    private static void Main(string[] args)
    {
        Require(args.Length == 2 && !File.Exists(args[1]), "Expected parent FRT and fresh name JSON");
        byte[] bytes = File.ReadAllBytes(args[0]);
        using (var sha = SHA256.Create())
            Require(BitConverter.ToString(sha.ComputeHash(bytes)).Replace("-", "").ToLowerInvariant()
                    == "0f7c81c56c6bc9b30d6f44c7e4518eac3869513c3a6393b83ed4b9ad8ecec1ee",
                    "Accepted 740-route parent differs");
        RouteSet.Route[] routes;
        using (var reader = new BinaryReader(new MemoryStream(bytes, false)))
            routes = RouteSet.Read(new RouteSet.ReadFunctions(reader.ReadSingle, reader.ReadUInt16,
                reader.ReadUInt32, reader.ReadInt32, reader.ReadBytes,
                length => reader.BaseStream.Seek(length, SeekOrigin.Current))).Routes.ToArray();
        Require(routes.Length == 740 && routes.Sum(r => r.Nodes.Count()) == 1495, "Parent route/node count");
        Require(routes.Select(r => r.Name).SequenceEqual(routes.Select(r => r.Name).OrderBy(h => h)),
                "Parent hashes are not sorted");
        Require(NameHash("nlab_chat_00_2_1") == 4016872311U
                && NameHash("nlab_chat_01_2_1") == 161221859U
                && NameHash("nlab_cqc_watch_rl_s1_713518") == 4294966904U,
                "Independent name controls differ");
        uint floor = routes.Last().Name;
        Require(floor == 4294966904U, "Parent maximum hash differs");
        var hashes = new HashSet<uint>(routes.Select(r => r.Name));
        var names = new List<object>();
        var clock = Stopwatch.StartNew();
        int inspected = 0;
        // Four requested route slots, with at most 20M candidates each in one range.
        for (int suffix = 0; suffix < 80000000 && names.Count < 4
                && clock.ElapsedMilliseconds < 45000; suffix++)
        {
            inspected++;
            string name = "nlab_arm_check_" + suffix.ToString("D8");
            uint hash = NameHash(name);
            if (hash <= floor || !hashes.Add(hash)) continue;
            names.Add(new { name, hash, suffix, routePoint = 0, terminalPoint = 1 });
        }
        Require(names.Count == 4, "Finite 80M/45s name search ended before four unique appended hashes");
        var result = new
        {
            sourceRouteCount = 740, sourceNodeCount = 1495, maximumParentHash = floor,
            inspectedCandidates = inspected, candidateCap = 80000000,
            elapsedMilliseconds = clock.ElapsedMilliseconds, timeCapMilliseconds = 45000,
            nameControlsPassed = true, names
        };
        string json = new JavaScriptSerializer().Serialize(result);
        using (var stream = new FileStream(args[1], FileMode.CreateNew, FileAccess.Write))
        {
            byte[] body = Encoding.UTF8.GetBytes(json);
            stream.Write(body, 0, body.Length);
        }
        Console.WriteLine(json);
    }
}

