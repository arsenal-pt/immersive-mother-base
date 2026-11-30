using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Web.Script.Serialization;
using GzsTool.Core.Fpk;
using GzsTool.Core.Qar;
using GzsTool.Core.Utility;
using RouteSet = FoxLib.Tpp.RouteSet;

internal static class InspectSpectatorSource
{
    private static readonly JavaScriptSerializer Json = new JavaScriptSerializer { MaxJsonLength = 8 * 1024 * 1024 };

    private static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidDataException(message);
    }

    private static string Digest(byte[] bytes)
    {
        using (var sha = SHA256.Create())
            return BitConverter.ToString(sha.ComputeHash(bytes)).Replace("-", "").ToLowerInvariant();
    }

    private static byte[] ReadBounded(Stream stream)
    {
        using (var memory = new MemoryStream())
        {
            var buffer = new byte[16384];
            int count;
            while ((count = stream.Read(buffer, 0, buffer.Length)) != 0)
            {
                Require(memory.Length + count <= 1024 * 1024, "Selected member exceeds 1 MiB");
                memory.Write(buffer, 0, count);
            }
            return memory.ToArray();
        }
    }

    private static void Save(string path, byte[] bytes)
    {
        if (File.Exists(path))
        {
            Require(File.ReadAllBytes(path).SequenceEqual(bytes), "Existing private source output differs");
            return;
        }
        using (var output = new FileStream(path, FileMode.CreateNew, FileAccess.Write))
            output.Write(bytes, 0, bytes.Length);
    }

    private static uint NameHash(string text)
    {
        Require(text.Length > 0 && !text.Contains(".") && text.All(character => character < 128),
                "Only the independently qualified ASCII route-name case is supported");
        return (uint)CityHash.CityHash.CityHash64WithSeeds(text + "\0", 0x9ae16a3b2f90404fUL,
            ((uint)text[0] << 16) + (uint)text.Length);
    }

    private static RouteSet.RouteSet ReadRoutes(byte[] bytes)
    {
        using (var reader = new BinaryReader(new MemoryStream(bytes, false)))
            return RouteSet.Read(new RouteSet.ReadFunctions(reader.ReadSingle, reader.ReadUInt16, reader.ReadUInt32,
                reader.ReadInt32, reader.ReadBytes, length => reader.BaseStream.Seek(length, SeekOrigin.Current)));
    }

    private static void Main(string[] args)
    {
        Require(args.Length == 2 && Directory.Exists(args[1]), "Expected scene.13 archive and fresh source output");
        string archivePath = Path.GetFullPath(args[0]);
        string output = args[1];
        var originalInfo = new FileInfo(archivePath);
        Require(originalInfo.Length == 770438144, "Unexpected .13 archive length");
        var archiveStamp = originalInfo.LastWriteTimeUtc.ToString("O");
        byte[] packageBytes;
        object identity;
        using (var archive = new FileStream(archivePath, FileMode.Open, FileAccess.Read, FileShare.Read))
        {
            var directory = new QarFile();
            directory.Read(archive);
            Require(directory.Entries.Count == 1989, "Unexpected .13 QAR member count");
            const string packagePath = "/Assets/tpp/pack/mission2/nlab/nlab_training.fpk";
            const ulong hash = 5921096277152561294UL;
            Require(Hashing.HashFileNameWithExtension(packagePath) == hash, "Named QAR hash differs");
            var indexed = directory.Entries.Select((entry, index) => new { entry, index }).Single(row => row.entry.Hash == hash);
            Require(indexed.index == 1610, "Source QAR member ordinal differs");
            var selected = indexed.entry;
            using (var decoded = selected.Export(archive).DataStream()) packageBytes = ReadBounded(decoded);
            Require(Digest(packageBytes) == "b4214a4e8361b5f43b992ac2fe752d853f32fb72d12bc5f69df050ca7b1414cf",
                    "Actual source QAR route-bank body differs from accepted scene.13");
            identity = new
            {
                archivePath, archiveBytes = archive.Length, archiveReportedSha256 = "03221f9a62b4cff31437c75db6e8fc7d9028c36d6bcbb02433f7e583fcc9050a",
                archiveHashRecomputed = false, archiveLastWriteUtc = archiveStamp,
                ordinal = indexed.index, hash = selected.Hash.ToString(), namedPath = packagePath,
                dataOffset = selected.DataOffset, uncompressedSizeField = selected.UncompressedSize,
                compressedSizeField = selected.CompressedSize,
                decodedBytes = packageBytes.Length, decodedSha256 = Digest(packageBytes),
                directoryEntries = directory.Entries.Count
            };
        }

        Save(Path.Combine(output, "nlab_training.fpk"), packageBytes);
        byte[] routeBytes;
        using (var package = new MemoryStream(packageBytes, false))
        {
            var directory = new FpkFile();
            directory.Read(package);
            Require(directory.Entries.Count == 1 && directory.References.Count == 0, "Unexpected route FPK shape");
            var selected = directory.Entries.Single();
            Require(selected.FilePath == "/Assets/tpp/level/mission2/nlab/nlab_routes.frt", "Unexpected route FPK member name");
            Require(selected.DataOffset >= 0 && (long)selected.DataOffset + selected.DataSize <= packageBytes.Length,
                    "Route FPK member range exceeds package");
            routeBytes = new byte[selected.DataSize];
            Buffer.BlockCopy(packageBytes, checked((int)selected.DataOffset), routeBytes, 0, routeBytes.Length);
        }
        Save(Path.Combine(output, "nlab_routes.frt"), routeBytes);
        var routes = ReadRoutes(routeBytes).Routes.ToArray();
        Require(routes.Length == 732, "Scene.13 must retain 732 earlier routes");
        Require(routes.Select(route => route.Name).SequenceEqual(routes.Select(route => route.Name).OrderBy(name => name)),
                "Existing source route order is not sorted");
        Require(routes.Select(route => route.Name).Distinct().Count() == routes.Length, "Duplicate existing route hash");
        Require(NameHash("nlab_chat_00_2_1") == 4016872311U && NameHash("nlab_chat_01_2_1") == 161221859U,
                "Known route hash controls differ");
        uint maximumHash = routes.Last().Name;
        Save(Path.Combine(output, "SOURCE-QAR-IDENTITY.json"), Encoding.UTF8.GetBytes(Json.Serialize(identity)));
        Console.WriteLine("SOURCE_QAR_AND_FPK_AUTHENTICATED maximumHash=" + maximumHash);
        var hashes = new HashSet<uint>(routes.Select(route => route.Name));
        var names = new List<object>();
        foreach (string seat in new[] { "rl", "rr", "lf", "rf" })
        {
            for (int station = 1; station <= 2; station++)
            {
                bool assigned = false;
                string prefix = "nlab_cqc_watch_" + seat + "_s" + station + "_";
                for (int suffix = 0; suffix < 20000000; suffix++)
                {
                    string name = prefix + suffix.ToString("D5");
                    uint hash = NameHash(name);
                    if (hash <= maximumHash || !hashes.Add(hash)) continue;
                    names.Add(new { seat, station, name, hash, suffix, routePoint = 0, terminalPoint = 1 });
                    Console.WriteLine(Json.Serialize(new { seat, station, name, hash, suffix }));
                    assigned = true;
                    break;
                }
                Require(assigned, "Finite route hash suffix search exhausted for " + prefix);
            }
        }
        var sourceLookups = new List<object>();
        foreach (string name in new[] { "nlab_chat_03_3_1", "nlab_chat_04_4_1", "nlab_chat_06_4_2", "nlab_chat_02_4_1",
                "nlab_c1_counter_s1_lead_01602", "nlab_c1_counter_s1_partner_20508",
                "nlab_c1_counter_s2_lead_25136", "nlab_c1_counter_s2_partner_51387" })
        {
            uint hash = NameHash(name);
            var route = routes.Single(value => value.Name == hash);
            sourceLookups.Add(new { name, hash, ordinal = Array.IndexOf(routes, route),
                nodes = route.Nodes.Select(node => new { x = node.Position.X, y = node.Position.Y, z = node.Position.Z }).ToArray() });
        }
        Require(new FileInfo(archivePath).LastWriteTimeUtc.ToString("O") == archiveStamp, "Source archive changed during extraction");
        Save(Path.Combine(output, "SOURCE-QAR-IDENTITY.json"), Encoding.UTF8.GetBytes(Json.Serialize(identity)));
        Save(Path.Combine(output, "SOURCE-MARKS.json"), Encoding.UTF8.GetBytes(Json.Serialize(sourceLookups)));
        Save(Path.Combine(output, "ROUTE-NAMES.json"), Encoding.UTF8.GetBytes(Json.Serialize(names)));
        Console.WriteLine(Json.Serialize(new { source = identity, routeBytes = routeBytes.Length, routeSha256 = Digest(routeBytes),
            sourceRoutes = routes.Length, maximumHash, names, sourceLookups }));
    }
}

