using System.Numerics;

internal static partial class CounterTransfer
{
    static object TraceLowerSoles(GaniAnimationAccess access, SkinWeight[][][] shoes, int duration)
    {
        var traces = new List<object>();
        for (int side = 0; side < shoes.Length; side++)
        {
            var material = shoes[side];
            Vector3[] At(float t) => SkinSole(material, access(t));
            var before = At(-.25f);
            var first = At(0);
            float low = first.Min(v => v.Y);
            var band = Enumerable.Range(0,first.Length).Where(i => first[i].Y <= low+.003f).ToArray();
            Vector2 Plane(Vector3 v) => new Vector2(v.X, v.Z);
            int pivot = band.MinBy(i => Vector2.Distance(Plane(before[i]), Plane(first[i])));
            var origin = Plane(first[pivot]);
            var firstCenter = band.Select(i => Plane(first[i])).Aggregate(Vector2.Zero, (a,b) => a+b) / band.Length;
            float pivotMax = 0, bandMax = 0, prevSpeed = (Plane(first[pivot])-Plane(before[pivot])).Length()*4000;
            var samples = new List<object>();
            for (int k=0; k<=duration*4; k++) {
                var points = At(k*.25f);
                var centroid = band.Select(i => Plane(points[i])).Aggregate(Vector2.Zero,(a,b)=>a+b)/band.Length;
                float cornerTravel = 1000f*Vector2.Distance(origin,Plane(points[pivot]));
                float centerTravel = 1000f*Vector2.Distance(firstCenter,centroid);
                pivotMax = MathF.Max(pivotMax,cornerTravel);
                bandMax = MathF.Max(bandMax,centerTravel);
                samples.Add(new {frame=k*.25f, initialLowerBandTravelMm=centerTravel, pivotTravelMm=cornerTravel,
                    pivotHeightFromStartMm=1000f*(points[pivot].Y-first[pivot].Y),
                    pivotAboveCurrentSoleMm=1000f*(points[pivot].Y-points.Min(v=>v.Y)),
                    minSoleHeightFromStartMm=1000f*(points.Min(v=>v.Y)-low)});
            }
            traces.Add(new {side,initialBandVertices=band.Length,initialBandBelowMm=3,
                pivotVertex=pivot,incomingPivotMmPerFrame=prevSpeed,maxPivotTravelMm=pivotMax,
                maxInitialLowerBandCentroidTravelMm=bandMax,samples});
        }
        return traces;
    }
    private delegate RiseJoint[] GaniAnimationAccess(float frame);
}
