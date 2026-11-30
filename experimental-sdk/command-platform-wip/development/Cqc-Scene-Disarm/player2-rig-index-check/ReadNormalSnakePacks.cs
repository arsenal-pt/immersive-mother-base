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
        int ordinal = extension == "fpk" ? 1797 : 1798;
        Require(directory.Entries[ordinal] == entry && entry.Hash == hash && entry.DataOffset == offset + 32 &&
                entry.UncompressedSize == storage && entry.CompressedSize == decoded,
                "Installed QAR entry drifted.");
        byte[] packBytes;
        using (Stream source = entry.Export(archive).DataStream())
            packBytes = ReadExact(source, decoded);
        Require(Encoding.ASCII.GetString(packBytes, 0, 6) == "foxfpk", "Invalid decoded FPK magic.");
        WriteNew(Path.Combine(output, "plparts_normal." + extension), packBytes);
        Console.WriteLine("pack\t{0}\t{1}\t{2}\t{3}\t{4}", PackScope + extension, hash.ToString("x16"),
            offset, decoded, Digest(packBytes));
        using (var pack = new MemoryStream(packBytes, false))
        {
            var packaged = new FpkFile();
            packaged.Read(pack);
            Require(packaged.Entries.Count > 0 && packaged.Entries.Count <= 128, "Unexpected FPK member count.");
            string packOut = Path.Combine(output, extension);
            Directory.CreateDirectory(packOut);
            foreach (FpkEntry member in packaged.Entries)
            {
                string name = member.FilePath ?? "";
                Require(name.Length > 1 && name.Length < 260 &&
                        !name.Contains("\t") && !name.Contains("\n") && !name.Contains("\r"),
                        "Unexpected packaged member path.");
                Require(member.DataOffset <= packBytes.Length && member.DataSize > 0 &&
                        (long)member.DataOffset + member.DataSize <= packBytes.Length,
                        "FPK data range exceeds source pack.");
                byte[] bytes;
                using (Stream source = member.Export(pack).DataStream())
                    bytes = ReadExact(source, member.DataSize);
                // Keep the stock parts descriptor first. Other small pack members are only inventoried.
                string leaf = Path.GetFileName(name);
                bool copy = name == Scope + "sna0_main0_def_v00.parts";
                if (copy) WriteNew(Path.Combine(packOut, leaf), bytes);
                Console.WriteLine("member\t{0}\t{1}\t{2}\t{3}\t{4}\t{5}", extension, name, member.DataOffset,
                    bytes.Length, Digest(bytes), copy ? extension + "/" + leaf : "");
            }
            foreach (var reference in packaged.References)
                Console.WriteLine("reference\t{0}\t{1}", extension, reference.FilePath);
        }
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
