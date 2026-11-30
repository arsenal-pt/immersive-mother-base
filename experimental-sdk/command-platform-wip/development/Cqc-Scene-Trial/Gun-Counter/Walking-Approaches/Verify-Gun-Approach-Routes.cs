using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Web.Script.Serialization;
using RouteSet = FoxLib.Tpp.RouteSet;

internal static class VerifyGunApproachRoutes
{
    private static readonly JavaScriptSerializer Json =
        new JavaScriptSerializer { MaxJsonLength = 8 * 1024 * 1024 };
    private static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidDataException(message);
    }
    private static uint Bits(float value)
    {
        return BitConverter.ToUInt32(BitConverter.GetBytes(value), 0);
    }
    private static RouteSet.Route[] Read(string path)
    {
        Require(new FileInfo(path).Length < 1024 * 1024, "Small named FRT required");
        using (var reader = new BinaryReader(File.OpenRead(path)))
            return RouteSet.Read(new RouteSet.ReadFunctions(reader.ReadSingle, reader.ReadUInt16,
                reader.ReadUInt32, reader.ReadInt32, reader.ReadBytes,
                length => reader.BaseStream.Seek(length, SeekOrigin.Current))).Routes.ToArray();
    }
    private static double Signed(double degrees)
    {
        return ((degrees + 180.0) % 360.0 + 360.0) % 360.0 - 180.0;
    }
    private static object Event(RouteSet.RouteEvent value)
    {
        bool facing = value.EventType == 561913624U && value.Param1 == 1U;
        double degrees = (value.Param2 >> 16) * 360.0 / 65535.0;
        return new
        {
            type = value.EventType, p1 = value.Param1, p2 = value.Param2,
            p3 = value.Param3, p4 = value.Param4, p5 = value.Param5, p6 = value.Param6,
            p7 = value.Param7, p8 = value.Param8, p9 = value.Param9, p10 = value.Param10,
            snippet = value.Snippet,
            rawWaitLowWord = facing ? (object)(value.Param2 & 65535U) : null,
            decodedYawDegreesSigned = facing ? (object)Signed(degrees) : null
        };
    }
    private static void SameEvent(RouteSet.RouteEvent before, RouteSet.RouteEvent after)
    {
        Require(Json.Serialize(Event(before)) == Json.Serialize(Event(after)), "Existing event fields changed");
        var oldParameters = before.Params.Take(65).ToArray();
        var newParameters = after.Params.Take(65).ToArray();
        Require(oldParameters.Length < 65 && oldParameters.Length == newParameters.Length,
                "Existing derived parameter count changed");
        for (int i = 0; i < oldParameters.Length; i++)
        {
            object a = oldParameters[i], b = newParameters[i];
            Require((a == null) == (b == null), "Existing derived parameter nullness changed");
            if (a != null) Require(a.GetType() == b.GetType() && Equals(a, b),
                                   "Existing typed parameter changed");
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
                x = node.Position.X, y = node.Position.Y, z = node.Position.Z,
                edge = Event(node.EdgeEvent), events = node.Events.Select(Event).ToArray()
            }).ToArray()
        };
    }
    private static void Main(string[] args)
    {
        Require(args.Length == 4 && !File.Exists(args[3]), "Expected parent, candidate, plan and fresh readback");
        var before = Read(args[0]);
        var after = Read(args[1]);
        Require(before.Length == 744 && after.Length == 748, "Expected four added routes");
        Require(before.Sum(r => r.Nodes.Count()) == 1503 && after.Sum(r => r.Nodes.Count()) == 1511,
                "Expected eight added nodes");
        Require(after.Select(r => r.Name).Distinct().Count() == 748
                && after.Select(r => r.Name).SequenceEqual(after.Select(r => r.Name).OrderBy(h => h)),
                "Candidate names are not sorted and unique");
        for (int i = 0; i < before.Length; i++)
        {
            Require(before[i].Name == after[i].Name, "Existing route hash/ordinal changed");
            var oldNodes = before[i].Nodes.ToArray();
            var newNodes = after[i].Nodes.ToArray();
            Require(oldNodes.Length == newNodes.Length, "Existing node count changed");
            for (int j = 0; j < oldNodes.Length; j++)
            {
                var a = oldNodes[j]; var b = newNodes[j];
                Require(Bits(a.Position.X) == Bits(b.Position.X) && Bits(a.Position.Y) == Bits(b.Position.Y)
                        && Bits(a.Position.Z) == Bits(b.Position.Z), "Existing coordinate bits changed");
                SameEvent(a.EdgeEvent, b.EdgeEvent);
                var ae = a.Events.ToArray(); var be = b.Events.ToArray();
                Require(ae.Length == be.Length, "Existing event count changed");
                for (int k = 0; k < ae.Length; k++) SameEvent(ae[k], be[k]);
            }
        }
        var plan = (object[])Json.DeserializeObject(File.ReadAllText(args[2]));
        Require(plan.Length == 4, "Four exact plan marks required");
        var observations = new List<object>();
        foreach (object item in plan)
        {
            var p = (Dictionary<string, object>)item;
            uint hash = Convert.ToUInt32(p["hash"]);
            var route = after.Single(r => r.Name == hash);
            var nodes = route.Nodes.ToArray();
            Require(nodes.Length == 2 && !nodes[0].Events.Any() && nodes[1].Events.Count() == 1,
                    "Two-node walking-to-standing grammar changed");
            Require(nodes.All(n => n.EdgeEvent.EventType == 591731182U), "Walking edge differs");
            string[] axes = { "x", "y", "z" };
            float[] actualStart = { nodes[0].Position.X, nodes[0].Position.Y, nodes[0].Position.Z };
            float[] actualEnd = { nodes[1].Position.X, nodes[1].Position.Y, nodes[1].Position.Z };
            for (int axis = 0; axis < 3; axis++)
            {
                string field = axes[axis];
                Require(Bits(actualStart[axis]) == Bits(Convert.ToSingle(p["start" + field.ToUpperInvariant()])),
                        "Approach point differs from exact float32 plan");
                Require(Bits(actualEnd[axis]) == Bits(Convert.ToSingle(p[field])),
                        "Standing point differs from exact float32 plan");
            }
            var wait = nodes[1].Events.Single();
            Require(wait.EventType == 561913624U && wait.Param1 == 1U
                    && (wait.Param2 & 65535U) == 65535U, "Standing event/raw timing differs");
            double actualYaw = Signed((wait.Param2 >> 16) * 360.0 / 65535.0);
            double expectedYaw = Convert.ToDouble(p["yawDegreesSigned"]);
            double bearing = Signed(Math.Atan2(actualEnd[0] - actualStart[0],
                                               actualEnd[2] - actualStart[2]) * 180.0 / Math.PI);
            Require(Math.Abs(Signed(actualYaw - expectedYaw)) <= 180.0 / 65535.0 + 0.0000001,
                    "Standing yaw differs beyond native quantization");
            Require(Math.Abs(Signed(bearing - expectedYaw)) < 0.0005,
                    "Walking edge does not follow the soldier's own heading");
            observations.Add(new
            {
                hash, ordinal = Array.IndexOf(after, route), station = p["station"], frame = p["frame"],
                x = actualEnd[0], y = actualEnd[1], z = actualEnd[2],
                startX = actualStart[0], startY = actualStart[1], startZ = actualStart[2],
                decodedYawDegreesSigned = actualYaw, approachBearingDegreesSigned = bearing,
                rawWaitLowWord = wait.Param2 & 65535U,
                derivedFacingParameterTypes = wait.Params.Take(65).Select(v => v == null ? null : v.GetType().FullName).ToArray()
            });
        }
        var result = new
        {
            readerOnly = true, sourceRouteCount = 744, candidateRouteCount = 748,
            sourceNodeCount = 1503, candidateNodeCount = 1511,
            allExistingOrdinalsAndCoordinateBitsExact = true, completeDerivedTypedParametersEqual = true,
            allFourNewPositionsAndSignedAnglesVerified = true,
            source = before.Select(Dump).ToArray(), added = after.Skip(744).Select(Dump).ToArray(), observations
        };
        using (var output = new FileStream(args[3], FileMode.CreateNew, FileAccess.Write))
        {
            byte[] bytes = Encoding.UTF8.GetBytes(Json.Serialize(result));
            output.Write(bytes, 0, bytes.Length);
        }
        Console.WriteLine("FOX_LIB_GUN_ROUTES_748_1511_ALL744_TYPED_EXACT");
    }
}
