using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using GzsTool.Core.Fpk;
using GzsTool.Core.Qar;
using GzsTool.Core.Utility;

internal static class ReadNormalSnakePacks
{
    private const string Scope = "/Assets/tpp/parts/chara/sna/";
    private const string PackScope = "/Assets/tpp/pack/player/parts/plparts_normal.";

    private static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidDataException(message);
    }

    private static string Digest(byte[] data)
    {
        using (var sha = SHA256.Create())
            return BitConverter.ToString(sha.ComputeHash(data)).Replace("-", "").ToLowerInvariant();
    }

    private static byte[] ReadExact(Stream data, int size)
    {
        Require(size > 0 && size <= 524288, "Invalid payload bound.");
        using (var reader = new BinaryReader(data, Encoding.UTF8, true))
        {
            byte[] bytes = reader.ReadBytes(size);
            Require(bytes.Length == size && data.ReadByte() == -1, "Payload length differs.");
            return bytes;
        }
    }

    private static void WriteNew(string path, byte[] bytes)
    {
        using (var output = new FileStream(path, FileMode.CreateNew, FileAccess.Write))
        {
            output.Write(bytes, 0, bytes.Length);
        }
    }

    private static void ReadPack(FileStream archive, QarFile directory, string extension, ulong hash,
                                 long offset, int storage, int decoded, string output)
    {
        Require(Hashing.HashFileNameWithExtension(PackScope + extension) == hash,
                "Expected named path does not match the observed QAR hash.");
        var matches = directory.Entries.Where(candidate => candidate.Hash == hash).ToArray();
        Require(matches.Length == 1, "Expected one matching entry in the live directory.");
        var entry = matches[0];
        Console.WriteLine("actual {0} ordinal={1} hash={2:x16} data={3} uncompressedField={4} compressedField={5} expectedBase={6} expectedStorage={7} expectedDecoded={8}", extension,
            directory.Entries.IndexOf(entry), entry.Hash, entry.DataOffset, entry.UncompressedSize, entry.CompressedSize, offset, storage, decoded);
        Console.WriteLine("saved-ordinal-row {0:x16} {1}", directory.Entries[extension=="fpk" ? 1797 : 1798].Hash, directory.Entries[extension=="fpk" ? 1797 : 1798].DataOffset);
    }
    private static int Main(string[] args)
    {
        Require(args.Length == 2 && Directory.Exists(args[1]), "Expected installed archive and new private output.");
        using (var archive = new FileStream(args[0], FileMode.Open, FileAccess.Read, FileShare.Read))
        {
            Require(archive.Length == 1520878592 && QarFile.IsQarFile(archive), "Unexpected installed archive.");
            var directory = new QarFile();
            directory.Read(archive);
            Require(directory.Entries.Count == 2885, "Unexpected chunk0 directory count.");
            ReadPack(archive, directory, "fpk", 0x5229fe7cc36ee2b2UL, 1030630432L, 172855, 335696, args[1]);
            ReadPack(archive, directory, "fpkd", 0xed51fe7cc36ee2b2UL, 1030803488L, 33328, 289360, args[1]);
        }
        return 0;
    }
}
