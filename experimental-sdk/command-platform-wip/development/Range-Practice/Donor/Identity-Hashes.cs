using System;
using System.Collections.Generic;
using System.IO;
using System.Text.Json;

internal static class IdentityHashes
{
    const ulong Seed = 0x9ae16a3b2f90404fUL;
    static uint StringCode(string value)
    {
        ulong labelSeed = value.Length == 0 ? 0UL : ((ulong)value[0] << 16) + (uint)value.Length;
        return unchecked((uint)CityHash.CityHash.CityHash64WithSeeds(value + "\0", Seed, labelSeed));
    }
    static uint DataSetCode(string value)
    {
        int dot = value.IndexOf('.');
        string key = dot < 0 ? value : value.Substring(0, dot);
        if (key.StartsWith("/Assets/", StringComparison.Ordinal)) key = key.Substring(8);
        key = key.TrimStart('/');
        ulong tail = 0;
        for (int offset = 0; offset < 8 && offset < key.Length; offset++)
            tail |= (ulong)checked((byte)key[key.Length - offset - 1]) << (offset * 8);
        return unchecked((uint)CityHash.CityHash.CityHash64WithSeeds(key, Seed, tail));
    }
    public static int Main(string[] args)
    {
        try
        {
            var result = new List<object>();
            foreach (string line in File.ReadAllLines(args[0]))
            {
                string[] fields = line.Split('\t');
                if (fields.Length != 3) throw new InvalidDataException("label/type/literal");
                uint hash = fields[1] == "StrCode32" ? StringCode(fields[2]) :
                    fields[1] == "PathCode32" ? DataSetCode(fields[2]) : throw new InvalidDataException("Hash kind");
                result.Add(new { label = fields[0], kind = fields[1], text = fields[2], hash32 = hash.ToString("x8") });
            }
            Console.WriteLine(JsonSerializer.Serialize(result));
            return 0;
        }
        catch (Exception error) { Console.Error.WriteLine(error); return 1; }
    }
}
