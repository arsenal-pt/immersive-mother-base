using System;
using System.Numerics;

internal static class RecoveryBoundary
{
    // Take the tangent from a quarter-frame on the adjoining original motion.
    private const float SourceSample = 0.25f;
    private const float SettleFrames = 3f;

    private static float Tail(float distance)
    {
        if (distance <= 1f) return distance;
        float remaining = MathF.Max(0f, 1f - (distance - 1f) / SettleFrames);
        return 1f + SettleFrames * (1f - remaining * remaining * remaining) / 3f;
    }

    private static float Blend(int frame, int duration)
    {
        float t = Math.Clamp((frame - 1f) / (duration - 2f), 0f, 1f);
        return t * t * t * (10f + t * (-15f + 6f * t));
    }

    private static Quaternion Advance(Quaternion anchor, Quaternion increment, float intervals)
    {
        increment = Quaternion.Normalize(increment);
        if (increment.W < 0) increment = Quaternion.Negate(increment);
        var axis = new Vector3(increment.X, increment.Y, increment.Z);
        float sine = axis.Length();
        if (sine < 1e-8f) return Quaternion.Normalize(anchor * new Quaternion(axis * intervals, 1f));
        float angle = MathF.Atan2(sine, increment.W) * intervals;
        var rotation = new Quaternion(axis * (MathF.Sin(angle) / sine), MathF.Cos(angle));
        return Quaternion.Normalize(anchor * rotation);
    }

    public static Vector3 Position(Vector3 before, Vector3 start, Vector3 end, Vector3 after,
        int frame, int duration)
    {
        if (frame == 0) return start;
        if (frame == duration) return end;
        var leaving = start + (start - before) * (Tail(frame) / SourceSample);
        var arriving = end - (after - end) * (Tail(duration - frame) / SourceSample);
        return Vector3.Lerp(leaving, arriving, Blend(frame, duration));
    }

    public static Quaternion Rotation(Quaternion before, Quaternion start, Quaternion end,
        Quaternion after, int frame, int duration)
    {
        if (frame == 0) return start;
        if (frame == duration) return end;
        var leavingStep = Quaternion.Inverse(before) * start;
        var arrivingStep = Quaternion.Inverse(end) * after;
        var leaving = Advance(start, leavingStep, Tail(frame) / SourceSample);
        var arriving = Advance(end, arrivingStep, -Tail(duration - frame) / SourceSample);
        return Quaternion.Normalize(Quaternion.Slerp(leaving, arriving, Blend(frame, duration)));
    }
}
