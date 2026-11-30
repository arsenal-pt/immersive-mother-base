using System;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using GzsTool.Core.Fpk;
using GzsTool.Core.Qar;
using GzsTool.Core.Utility;

internal static class ReadDds3BodyPacks
{
    const string Stem = "/Assets/tpp/pack/fova/chara/dds/dds3_main0_v00.";
    static void Require(bool ok, string message) { if (!ok) throw new InvalidDataException(message); }
    static string Digest(byte[] data) {
        using (var sha = SHA256.Create())
            return BitConverter.ToString(sha.ComputeHash(data)).Replace("-", "").ToLowerInvariant();
    }
    static byte[] ReadExact(Stream source, int size) {
        Require(size > 0 && size <= 4096, "Selected payload size exceeds bound.");
        using (var reader = new BinaryReader(source, Encoding.UTF8, true)) {
            byte[] data = reader.ReadBytes(size);
            Require(data.Length == size && source.ReadByte() == -1, "Decoded length differs.");
            return data;
        }
    }
    static void WriteNew(string path, byte[] data) {
        using (var output = new FileStream(path, FileMode.CreateNew, FileAccess.Write))
            output.Write(data, 0, data.Length);
    }
    static void ReadPack(FileStream archive, QarFile directory, int ordinal, string extension,
                         ulong hash, long offset, int stored, int decoded, string destination) {
        Require(Hashing.HashFileNameWithExtension(Stem + extension) == hash, "Named QAR hash differs.");
        var matches = directory.Entries.Where(candidate => candidate.Hash == hash).ToArray();
        Require(matches.Length == 1 && directory.Entries[ordinal].Hash == hash,
                "Expected one physical QAR member at original ordinal.");
        var entry = matches[0];
        // Compare the exact raw properties from the closed two-hash metadata diagnostic.
        // Its DataOffset is already the retained index offset; no q42010 +32 adjustment.
        Require(entry.DataOffset == offset &&
                entry.UncompressedSize == stored && entry.CompressedSize == decoded,
                "Selected installed QAR entry drifted from the retained index.");
        byte[] body;
        using (Stream source = entry.Export(archive).DataStream()) body = ReadExact(source, decoded);
        Require(Encoding.ASCII.GetString(body, 0, 6) == "foxfpk", "Decoded pack magic differs.");
        WriteNew(Path.Combine(destination, "dds3_main0_v00." + extension), body);
        Console.WriteLine("pack\t{0}\t{1}\t{2}\t{3}\t{4}\t{5}\t{6}",
            extension, ordinal, hash.ToString("x16"), offset, stored, decoded, Digest(body));
        using (var stream = new MemoryStream(body, false)) {
            var pack = new FpkFile();
            pack.Read(stream);
            Require(pack.Entries.Count <= 16 && pack.References.Count <= 16 &&
                    pack.Entries.Count + pack.References.Count > 0, "Unexpected pack member/reference count.");
            string outDir = Path.Combine(destination, extension);
            Directory.CreateDirectory(outDir);
            int memberOrdinal = 0;
            foreach (FpkEntry member in pack.Entries) {
                string name = member.FilePath ?? "";
                Require(name.Length > 1 && name.Length < 260 && name.IndexOfAny(new char[]{'\t','\n','\r'}) < 0,
                        "Invalid inner member name.");
                Require(member.DataOffset <= body.Length && member.DataSize > 0 &&
                        (long)member.DataOffset + member.DataSize <= body.Length, "Inner member range differs.");
                byte[] data;
                using (Stream source = member.Export(stream).DataStream()) data = ReadExact(source, member.DataSize);
                string leaf = Path.GetFileName(name);
                Require(!String.IsNullOrEmpty(leaf) && leaf != "." && leaf != ".." &&
                        leaf.IndexOfAny(Path.GetInvalidFileNameChars()) < 0, "Unsafe leaf.");
                string relative = extension + "/" + memberOrdinal.ToString("D2") + "-" + leaf;
                WriteNew(Path.Combine(destination, relative.Replace('/', Path.DirectorySeparatorChar)), data);
                Console.WriteLine("member\t{0}\t{1}\t{2}\t{3}\t{4}\t{5}\t{6}",
                    extension, memberOrdinal, name, member.DataOffset, data.Length, Digest(data), relative);
                memberOrdinal++;
            }
            foreach (var reference in pack.References) {
                string name = reference.FilePath ?? "";
                Require(name.Length > 1 && name.Length < 260 && name.IndexOfAny(new char[]{'\t','\n','\r'}) < 0,
                        "Invalid pack reference.");
                Console.WriteLine("reference\t{0}\t{1}", extension, name);
            }
        }
    }
    static int Main(string[] args) {
        Require(args.Length == 2 && Directory.Exists(args[1]), "Expected installed archive and fresh private destination.");
        using (var archive = new FileStream(args[0], FileMode.Open, FileAccess.Read, FileShare.Read)) {
            Require(archive.Length == 1680226304L && QarFile.IsQarFile(archive), "Installed QAR header/length differs.");
            var directory = new QarFile(); directory.Read(archive);
            Require(directory.Entries.Count == 4375, "Selected archive directory count differs.");
            Console.WriteLine("archive\t{0}\t{1}", archive.Length, directory.Entries.Count);
            ReadPack(archive, directory, 3063, "fpk", 0x522b599357d8a61eUL, 378492960L, 423, 672, args[1]);
            ReadPack(archive, directory, 3064, "fpkd", 0xed53599357d8a61eUL, 378493984L, 373, 1088, args[1]);
        }
        return 0;
    }
}

