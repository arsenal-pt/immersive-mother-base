// Private dictionary cross-check; no game or native-process access.
using System;
using System.IO;
using System.Text;
using System.Reflection;
using System.Security.Cryptography;
using System.Collections.Generic;

class CheckHashCorpus {
    static readonly Encoding Utf8 = new UTF8Encoding(false, true);
    static string Hex(byte[] b) { return BitConverter.ToString(b).Replace("-", "").ToLowerInvariant(); }
    static int Main(string[] args) {
        try {
            if (args.Length != 2) throw new ArgumentException("DLL and one exact dictionary file required");
            var type = Assembly.LoadFrom(args[0]).GetType("CityHash.CityHash", true);
            var method = type.GetMethod("CityHash64WithSeeds", new Type[] {
                typeof(string), typeof(ulong), typeof(ulong), typeof(Encoding) });
            if (method == null) throw new Exception("Expected UTF-8 hash overload absent");
            byte[] raw = File.ReadAllBytes(args[1]);
            var stream = new MemoryStream();
            var matches = new List<string>();
            int start = 0, count = 0, nonAscii = 0;
            for (int end = 0; end <= raw.Length; end++) {
                if (end < raw.Length && raw[end] != 10) continue;
                if (end == raw.Length && start == end) break;
                int length = end - start;
                if (end < raw.Length && length > 0 && raw[start + length - 1] == 13) length--;
                byte[] b = new byte[length];
                Buffer.BlockCopy(raw, start, b, 0, length);
                bool high = false;
                foreach (byte value in b) { if (value == 0) throw new Exception("Embedded NUL in dictionary record"); if (value >= 128) high = true; }
                if (high) nonAscii++;
                string text = Utf8.GetString(b);
                int first = length == 0 ? 0 : unchecked((sbyte)b[0]);
                ulong seed = unchecked((ulong)(((long)first << 16) + length));
                ulong h = (ulong)method.Invoke(null, new object[] { text + "\0", 0x9ae16a3b2f90404fUL, seed, Utf8 });
                h &= 0xffffffffffffUL;
                for (int j = 0; j < 6; j++) stream.WriteByte((byte)(h >> (8 * j)));
                count++;
                if (h == 0xfa472bd9d36bUL || h == 0x10d678eb6e42UL) {
                    matches.Add("{\"line\":" + count + ",\"hash\":\"" + h.ToString("x12") + "\",\"bytesBase64\":\"" + Convert.ToBase64String(b) + "\"}");
                }
                start = end + 1;
            }
            string digest = Hex(SHA256.Create().ComputeHash(stream.ToArray()));
            Console.WriteLine("{\"status\":\"PASS\",\"records\":" + count + ",\"nonAsciiRecords\":" + nonAscii + ",\"hashStreamSHA256\":\"" + digest + "\",\"matches\":[" + String.Join(",", matches.ToArray()) + "]}");
            return 0;
        } catch (Exception e) { Console.Error.WriteLine(e.ToString()); return 1; }
    }
}
