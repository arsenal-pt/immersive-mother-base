using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Web.Script.Serialization;
using RouteSet = FoxLib.Tpp.RouteSet;

internal static class VerifyGunRouteNames
{
    private static uint NameHash(string text)
    {
        return (uint)CityHash.CityHash.CityHash64WithSeeds(text + "\0",
            0x9ae16a3b2f90404fUL, ((uint)text[0] << 16) + (uint)text.Length);
    }

    private static void Require(bool test, string detail)
    {
        if (!test) throw new InvalidDataException(detail);
    }

    private static int Main(string[] args)
    {
        try
        {
            Require(args.Length == 2, "Expected a parent route set and a fresh name report");
            byte[] bytes = File.ReadAllBytes(args[0]);
            using (var sha = SHA256.Create())
            {
                string hash = BitConverter.ToString(sha.ComputeHash(bytes)).Replace("-", "").ToLowerInvariant();
                Require(hash == "245256c9f5314c78619bec04da4e90fc2442f0c152483724f44a112297568cac",
                        "Unexpected Command 1 parent route set");
            }
            RouteSet.Route[] routes;
            using (var reader = new BinaryReader(new MemoryStream(bytes, false)))
                routes = RouteSet.Read(new RouteSet.ReadFunctions(reader.ReadSingle, reader.ReadUInt16,
                    reader.ReadUInt32, reader.ReadInt32, reader.ReadBytes,
                    k => reader.BaseStream.Seek(k, SeekOrigin.Current))).Routes.ToArray();
            uint floor = routes.Last().Name;
            Require(routes.Length == 744 && routes.Sum(x => x.Nodes.Count()) == 1503
                    && routes.Select(x => x.Name).SequenceEqual(routes.Select(x => x.Name).OrderBy(x => x))
                    && floor == 4294967080U && NameHash("nlab_arm_check_20383939") == floor
                    && NameHash("nlab_chat_00_2_1") == 4016872311U, "Parent route controls differ");

            // Input order is physical A/B at station 1, then A/B at station 2.
            // The four case-sensitive identifiers are shared with SetSneakRoute.
            string[] identifiers = {
                "nlab_gun_cycle_19373688", "nlab_gun_cycle_23324248",
                "nlab_gun_cycle_29900334", "nlab_gun_s2_end_fSsZJqTN_arrive"
            };
            uint[] expected = { 4294967086U, 4294967286U, 4294967291U, 4294967081U };
            var ids = new HashSet<uint>(routes.Select(x => x.Name));
            var result = new List<object>();
            for (int i = 0; i < identifiers.Length; ++i)
            {
                string name = identifiers[i];
                uint hash = NameHash(name);
                Require(hash == expected[i] && hash > floor && ids.Add(hash), "Wrong or duplicate route name");
                result.Add(new { name, hash, routePoint = 0, terminalPoint = 1 });
            }
            var proof = new { sourceRouteCount = 744, sourceNodeCount = 1503, maximumParentHash = floor,
                              nameControlsPassed = true, names = result };
            byte[] json = Encoding.UTF8.GetBytes(new JavaScriptSerializer().Serialize(proof));
            using (var stream = new FileStream(args[1], FileMode.CreateNew, FileAccess.Write))
                stream.Write(json, 0, json.Length);
            return 0;
        }
        catch (Exception exception)
        {
            Console.Error.WriteLine(exception.Message);
            return 1;
        }
    }
}
