using System.Reflection;
using System.Security.Cryptography;
using System.Text.Json;

// Invoke only the retained metadata/curve reader. No old Main, body, model or FK.
internal static class ReadPoints
{
    static int Main(string[] args)
    {
        try
        {
            if(args.Length != 2 || File.Exists(args[1])) throw new InvalidDataException("Fresh output required");
            using var doc=JsonDocument.Parse(File.ReadAllBytes(args[0]));
            var root=doc.RootElement;
            var assembly=Assembly.LoadFrom(root.GetProperty("readerDll").GetString()!);
            var method=assembly.GetType("CounterReadback",throwOnError:true)!.GetMethod("ReadMtp",BindingFlags.Static|BindingFlags.NonPublic)!;
            var result=new List<object>();
            foreach(var row in root.GetProperty("selected").EnumerateArray())
            {
                byte[] raw=File.ReadAllBytes(row.GetProperty("file").GetString()!);
                string hash=Convert.ToHexString(SHA256.HashData(raw)).ToLowerInvariant();
                if(hash!=row.GetProperty("sha256").GetString()) throw new InvalidDataException("Sidecar changed");
                object decoded=method.Invoke(null,new object[]{raw,row})!;
                result.Add(new {role=row.GetProperty("role").GetString(),decoded});
            }
            File.WriteAllText(args[1],JsonSerializer.Serialize(result,new JsonSerializerOptions{WriteIndented=true})+"\n");
            return 0;
        }
        catch(Exception error)
        {
            Console.Error.WriteLine((error is TargetInvocationException ? error.InnerException : error)?.ToString());
            return 1;
        }
    }
}
