using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using GzsTool.Core.Fpk;

internal static class ReadBoardMembers
{
    const string Board = "/Assets/tpp/parts/environ/object/mother_base/board/mtbs_bord001/";
    static readonly Dictionary<string, string> Wanted = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
    {
        {"/Assets/tpp/level/mission2/quest/mtbs/Command/quest_q42010.lua", "quest_q42010.decoded.lua"},
        {Board + "mtbs_bord001_vrtn003_ev.parts", "board.parts"},
        {Board + "mtbs_bord001_vrtn004.tgt", "board.tgt"}
    };

    static void Main(string[] args)
    {
        if (args.Length != 1) throw new ArgumentException("Supply one pinned FPKD input");
        byte[] pack = File.ReadAllBytes(args[0]);
        using (var sha = SHA256.Create())
        using (var input = new MemoryStream(pack, false))
        {
            string key = BitConverter.ToString(sha.ComputeHash(pack)).Replace("-", "").ToLowerInvariant();
            if (pack.Length != 20832 || key != "9de507c5d03a1926e54e4d4b781abbca77704306149f1b0bfbcf868266795285")
                throw new InvalidDataException("FPKD input identity mismatch");
            var fpk = new FpkFile();
            fpk.Read(input);
            if (fpk.Entries.Count != 5 || fpk.References.Count != 0)
                throw new InvalidDataException("Unexpected FPKD index");
            foreach (var request in Wanted)
            {
                var entry = fpk.Entries.Single(x => string.Equals(x.FilePath, request.Key, StringComparison.OrdinalIgnoreCase));
                using (var decoded = entry.Export(input).DataStream())
                using (var output = new FileStream(request.Value, FileMode.CreateNew, FileAccess.Write))
                {
                    decoded.CopyTo(output);
                    Console.WriteLine("{0}\t{1}\t{2}\t{3}", entry.DataOffset, entry.DataSize, output.Length, entry.FilePath);
                }
            }
        }
    }
}
