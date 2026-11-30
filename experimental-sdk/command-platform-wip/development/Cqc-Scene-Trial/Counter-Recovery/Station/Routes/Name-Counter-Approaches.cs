using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;

internal static class NameCounterApproaches
{
    private static uint RouteHash(string name)
    {
        return (uint)CityHash.CityHash.CityHash64WithSeeds(name + "\0", 0x9ae16a3b2f90404fUL,
            ((uint)name[0] << 16) + (uint)name.Length);
    }

    private static int Main(string[] args)
    {
        try
        {
            if (args.Length != 2)
                throw new ArgumentException("Expected the retained largest route hash and a fresh output path.");
            if (RouteHash("nlab_chat_00_2_1") != 4016872311U ||
                RouteHash("nlab_c1_kick_s1_lead_00274") != 4294866810U)
                throw new InvalidDataException("The stock and private route-name controls differ.");
            uint previousMaximum = UInt32.Parse(args[0], CultureInfo.InvariantCulture);
            var names = new List<string>();
            var ids = new HashSet<uint>();
            foreach (int station in new int[] { 1, 2 })
            {
                foreach (string role in new string[] { "lead", "partner" })
                {
                    string prefix = "nlab_c1_counter_s" + station + "_" + role + "_";
                    bool found = false;
                    for (int suffix = 0; suffix < 100000; ++suffix)
                    {
                        string name = prefix + suffix.ToString("D5", CultureInfo.InvariantCulture);
                        uint id = RouteHash(name);
                        if (id <= previousMaximum || !ids.Add(id)) continue;
                        names.Add(station + "\t" + role + "\t" + name + "\t" + id);
                        found = true;
                        break;
                    }
                    if (!found)
                        throw new InvalidDataException("No append-only route name in the retained suffix range for " + prefix);
                }
            }
            using (var output = new StreamWriter(new FileStream(args[1], FileMode.CreateNew)))
                foreach (string row in names) output.WriteLine(row);
            return 0;
        }
        catch (Exception e)
        {
            Console.Error.WriteLine(e.Message);
            return 1;
        }
    }
}
