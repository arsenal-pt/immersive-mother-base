using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using GzsTool.Core.Fpk;

internal static class ListOwnedClockSources
{
    static void Inventory(string source, string label, long bytes, string pin)
    {
        using (var stream=File.OpenRead(source))
        using (var h=SHA256.Create())
        {
            string seen=BitConverter.ToString(h.ComputeHash(stream)).Replace("-","").ToLowerInvariant();
            if(stream.Length!=bytes || seen!=pin) throw new InvalidDataException(label+": retained FPK identity mismatch.");
            stream.Position=0;
            var fpk=new FpkFile();
            fpk.Read(stream);
            if(fpk.Entries.Count>128 || fpk.References.Count>64)
                throw new InvalidDataException(label+": unexpected directory size.");
            Console.WriteLine("container\t{0}\t{1}\t{2}\t{3}\t{4}",label,bytes,pin,fpk.Entries.Count,fpk.References.Count);
            foreach(var row in fpk.Entries)
            {
                if(row.DataOffset<0 || row.DataSize<=0 || row.DataOffset+(long)row.DataSize>stream.Length)
                    throw new InvalidDataException("FPK byte bounds");
                string name=row.FilePath;
                if(string.IsNullOrEmpty(name)||name.Contains("\t")||name.Contains("\r")||name.Contains("\n"))
                    throw new InvalidDataException("Unexpected FPK path");
                Console.WriteLine("member\t{0}\t{1}\t{2}\t{3}",label,name,row.DataOffset,row.DataSize);
            }
            foreach(var row in fpk.References)
                Console.WriteLine("dependency\t{0}\t{1}",label,row.FilePath);
        }
    }

    static void Main(string[] args)
    {
        if(args.Length!=1)throw new ArgumentException("Expected exact retained private pack directory");
        Inventory(Path.Combine(args[0],"player2_resident_motion.fpk"),"player2_resident_motion",10604000,
            "22a6a75782f1b80978e5990211700a5f75e7496c2550ddf56450aed8236501a3");
        Inventory(Path.Combine(args[0],"Soldier2Common.fpk"),"Soldier2Common",18968160,
            "7b44821cda5ecb657abb44fed05e856dbe99373cf7bfd53e9c1e126523d0be36");
    }
}
