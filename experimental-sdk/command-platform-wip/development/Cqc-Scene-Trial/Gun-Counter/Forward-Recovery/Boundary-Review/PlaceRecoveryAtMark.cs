using System.Numerics;
using MgsvModBldr.Tools.Anim;

internal static partial class CounterTransfer
{
    static (GaniAnimation clip, object review) PlaceRecoveryAtMark(Layout layout, byte[] seed,
        GaniAnimation original, float degrees, Vector3 shift, string output,
        Func<GaniAnimation,float,RiseJoint[]> posed)
    {
        Require(shift.Y == 0, "Intermediate landing uses a fixed horizontal offset");
        var turn = Quaternion.CreateFromAxisAngle(Vector3.UnitY, degrees*(MathF.PI/180f));
        var moved = RecoverySamples(layout,seed,original.FrameCount,
            (slot,frame) => {
                var q = original.ChannelBySeg(slot)!.SampleRot(frame);
                return slot == 0 ? Quaternion.Normalize(turn*q) : q;
            },
            (slot,frame) => {
                var p = original.ChannelBySeg(slot)!.SampleVec(frame);
                return slot is 1 or 9 or 13 or 16 or 19 ? Vector3.Transform(p,turn)+shift : p;
            });
        var times = Enumerable.Range(0,original.FrameCount+1).Select(i=>(float)i).ToArray();
        var body = RiseBody(moved,layout,times,Quaternion.Identity,Vector3.Zero);
        using (var stream = new FileStream(output, FileMode.CreateNew)) stream.Write(body);
        var reopened = layout.Decode(body);
        Require(reopened.FrameCount == original.FrameCount,"Registration changed duration");
        var error = new RiseError();
        for (int k=0; k<=original.FrameCount*4; k++) {
            var expected = posed(original,k*.25f).Select(p=>new RiseJoint(
                Vector3.Transform(p.P,turn)+shift, Quaternion.Normalize(turn*p.Q))).ToArray();
            error.Compare(expected,posed(reopened,k*.25f),Enumerable.Range(0,96),k);
        }
        return (reopened,new { intervals=original.FrameCount, registeredBody=GunFile(output),
            quarterSamples=original.FrameCount*4+1, fullPoseRegistrationError=error });
    }
}
