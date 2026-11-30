using System;
using System.IO;
using System.Linq;
using System.Text;
using System.Web.Script.Serialization;
using RouteSet = FoxLib.Tpp.RouteSet;

internal static class VerifySpectatorRoutes
{
    private static readonly JavaScriptSerializer Json = new JavaScriptSerializer { MaxJsonLength = 8 * 1024 * 1024 };

    private static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidDataException(message);
    }

    private static uint Bits(float value)
    {
        return BitConverter.ToUInt32(BitConverter.GetBytes(value), 0);
    }

    private static RouteSet.RouteSet Read(string path)
    {
        Require(new FileInfo(path).Length < 1024 * 1024, "Small route input required");
        using (var reader = new BinaryReader(File.OpenRead(path)))
            return RouteSet.Read(new RouteSet.ReadFunctions(reader.ReadSingle, reader.ReadUInt16, reader.ReadUInt32,
                reader.ReadInt32, reader.ReadBytes, length => reader.BaseStream.Seek(length, SeekOrigin.Current)));
    }

    private static object Event(RouteSet.RouteEvent value)
    {
        return new
        {
            type = value.EventType, p1 = value.Param1, p2 = value.Param2, p3 = value.Param3,
            p4 = value.Param4, p5 = value.Param5, p6 = value.Param6, p7 = value.Param7,
            p8 = value.Param8, p9 = value.Param9, p10 = value.Param10, snippet = value.Snippet
        };
    }

    private static void SameEvent(RouteSet.RouteEvent before, RouteSet.RouteEvent after)
    {
        Require(Json.Serialize(Event(before)) == Json.Serialize(Event(after)), "Complete event fields changed");
        var oldParameters = before.Params.Take(65).ToArray();
        var newParameters = after.Params.Take(65).ToArray();
        Require(oldParameters.Length < 65 && oldParameters.Length == newParameters.Length, "Derived parameter count changed");
        for (int index = 0; index < oldParameters.Length; index++)
        {
            var oldValue = oldParameters[index];
            var newValue = newParameters[index];
            Require((oldValue == null) == (newValue == null), "Derived parameter nullness changed");
            if (oldValue != null)
                Require(oldValue.GetType() == newValue.GetType() && Equals(oldValue, newValue), "Typed parameter changed");
        }
    }

    private static object Dump(RouteSet.Route route)
    {
        return new
        {
            hash = route.Name,
            nodes = route.Nodes.Select((node, index) => new
            {
                index, xb = Bits(node.Position.X), yb = Bits(node.Position.Y), zb = Bits(node.Position.Z),
                edge = Event(node.EdgeEvent), events = node.Events.Select(Event).ToArray()
            }).ToArray()
        };
    }

    private static void Main(string[] args)
    {
        Require(args.Length == 3, "Expected source, candidate and fresh readback JSON");
        var before = Read(args[0]).Routes.ToArray();
        var after = Read(args[1]).Routes.ToArray();
        Require(before.Length == 732 && after.Length == 740, "Expected eight additions to scene.13");
        Require(before.Sum(route => route.Nodes.Count()) == 1479 && after.Sum(route => route.Nodes.Count()) == 1495,
                "Expected sixteen added nodes");
        for (int index = 0; index < before.Length; index++)
        {
            Require(before[index].Name == after[index].Name, "Existing route hash or ordinal changed");
            var oldNodes = before[index].Nodes.ToArray();
            var newNodes = after[index].Nodes.ToArray();
            Require(oldNodes.Length == newNodes.Length, "Existing node count changed");
            for (int nodeIndex = 0; nodeIndex < oldNodes.Length; nodeIndex++)
            {
                var oldNode = oldNodes[nodeIndex];
                var newNode = newNodes[nodeIndex];
                Require(Bits(oldNode.Position.X) == Bits(newNode.Position.X) &&
                        Bits(oldNode.Position.Y) == Bits(newNode.Position.Y) &&
                        Bits(oldNode.Position.Z) == Bits(newNode.Position.Z), "Existing float32 position changed");
                SameEvent(oldNode.EdgeEvent, newNode.EdgeEvent);
                var oldEvents = oldNode.Events.ToArray();
                var newEvents = newNode.Events.ToArray();
                Require(oldEvents.Length == newEvents.Length, "Existing event count changed");
                for (int eventIndex = 0; eventIndex < oldEvents.Length; eventIndex++)
                    SameEvent(oldEvents[eventIndex], newEvents[eventIndex]);
            }
        }
        var result = new
        {
            readerOnly = true, oldOrdinalsExact = true, completeDerivedTypedParametersEqual = true,
            sourceRouteCount = before.Length, candidateRouteCount = after.Length,
            source = before.Select(Dump).ToArray(), added = after.Skip(before.Length).Select(Dump).ToArray()
        };
        using (var output = new FileStream(args[2], FileMode.CreateNew, FileAccess.Write))
        {
            var body = Encoding.UTF8.GetBytes(Json.Serialize(result));
            output.Write(body, 0, body.Length);
        }
        Console.WriteLine("FOX_LIB_READER_ONLY_740_1495_OLD732_TYPED_EXACT");
    }
}

