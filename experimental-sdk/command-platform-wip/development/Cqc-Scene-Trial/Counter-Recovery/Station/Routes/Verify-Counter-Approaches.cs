using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Web.Script.Serialization;
using FL = FoxLib.Tpp.RouteSet;

class VerifyCounterApproaches
{
    static JavaScriptSerializer json = new JavaScriptSerializer { MaxJsonLength = 2 * 1024 * 1024 };
    static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidDataException(message);
    }

    static FL.Route[] ReadRoutes(string path)
    {
        Require(new FileInfo(path).Length < 1048576, "Route file size");
        using (var reader = new BinaryReader(File.OpenRead(path)))
        {
            return FL.Read(new FL.ReadFunctions(reader.ReadSingle, reader.ReadUInt16,
                reader.ReadUInt32, reader.ReadInt32, reader.ReadBytes,
                n => reader.BaseStream.Seek(n, SeekOrigin.Current))).Routes.ToArray();
        }
    }

    static object EventFields(FL.RouteEvent ev)
    {
        return new { type = ev.EventType, p1 = ev.Param1, p2 = ev.Param2, p3 = ev.Param3,
            p4 = ev.Param4, p5 = ev.Param5, p6 = ev.Param6, p7 = ev.Param7, p8 = ev.Param8,
            p9 = ev.Param9, p10 = ev.Param10, snippet = ev.Snippet };
    }

    static void CompareEvents(FL.RouteEvent previous, FL.RouteEvent current)
    {
        Require(json.Serialize(EventFields(previous)) == json.Serialize(EventFields(current)), "Route event fields");
        var a = previous.Params.Take(65).ToArray();
        var b = current.Params.Take(65).ToArray();
        Require(a.Length < 65 && a.Length == b.Length, "Derived event parameters");
        for (int i = 0; i < a.Length; i++)
        {
            Require((a[i] == null) == (b[i] == null), "Null parameter");
            if (a[i] != null)
                Require(a[i].GetType() == b[i].GetType() && Object.Equals(a[i], b[i]), "Typed parameter");
        }
    }

    static uint Bits(float f) { return BitConverter.ToUInt32(BitConverter.GetBytes(f), 0); }

    static void VerifyExistingRoute(FL.Route before, FL.Route after)
    {
        Require(before.Name == after.Name, "Route identity at the existing ordinal");
        var a = before.Nodes.ToArray();
        var b = after.Nodes.ToArray();
        Require(a.Length == b.Length, "Route length");
        for (int i = 0; i < a.Length; i++)
        {
            var p = a[i].Position;
            var q = b[i].Position;
            Require(Bits(p.X) == Bits(q.X) && Bits(p.Y) == Bits(q.Y) && Bits(p.Z) == Bits(q.Z),
                "Existing node coordinates");
            CompareEvents(a[i].EdgeEvent, b[i].EdgeEvent);
            var events = a[i].Events.ToArray();
            var next = b[i].Events.ToArray();
            Require(events.Length == next.Length, "Existing node event count");
            for (int j = 0; j < events.Length; j++) CompareEvents(events[j], next[j]);
        }
    }

    static int Main(string[] args)
    {
        try
        {
            Require(args.Length == 3, "Usage: source.frt candidate.frt output.json");
            var before = ReadRoutes(args[0]);
            var after = ReadRoutes(args[1]);
            Require(before.Length == 728 && after.Length == 732, "Four new counter marks");
            int previousNodes = before.Sum(r => r.Nodes.Count());
            int allNodes = after.Sum(r => r.Nodes.Count());
            Require(previousNodes == 1471 && allNodes == 1479, "Eight approach and stand nodes");
            for (int i = 0; i < before.Length; i++) VerifyExistingRoute(before[i], after[i]);
            var additions = after.Skip(before.Length).Select(r => new { hash = r.Name,
                nodes = r.Nodes.Select(n => new { xyzBits = new [] { Bits(n.Position.X), Bits(n.Position.Y), Bits(n.Position.Z) },
                    edge = EventFields(n.EdgeEvent), events = n.Events.Select(EventFields).ToArray() }).ToArray() }).ToArray();
            var report = new { previousRoutes = before.Length, previousNodes, allNodes, additions };
            byte[] bytes = Encoding.UTF8.GetBytes(json.Serialize(report));
            using (var output = new FileStream(args[2], FileMode.CreateNew)) output.Write(bytes, 0, bytes.Length);
            return 0;
        }
        catch (Exception e)
        {
            Console.Error.WriteLine(e.Message);
            return 1;
        }
    }
}
