using System.Numerics;
using System.Security.Cryptography;
using MgsvModBldr.Tools.Anim;
internal static class OpeningHoldCli {static int Main(string[] a){try{CounterTransfer.BuildOpeningHolds(a);return 0;}catch(Exception e){Console.Error.WriteLine(e);return 1;}}}
internal static partial class CounterTransfer
{
    public static void BuildOpeningHolds(string[] a)
    {
        string contact=a[0],pair=a[1],bankPath=a[2];
        var bank=ReadPinned(bankPath,"aa2204f1e453fcde568460a676c8cb44129a66177393d2cc8ef9f81834ef77cf");
        var binding=Record(Path.Combine(pair,"soldier2-binding/SOLDIER2-BINDING-COMPARISON.PRIVATE.json"),"667c057c64f12633ab47ceeb9d2952ee626a77c05cff7530c5c3510232f46ffc");
        var layout=Layout.Read(bank,binding.GetProperty("commonInfoNodes")[0].GetProperty("offset").GetInt32());
        Require(layout.Header.FrameScaleByte==5,"Retained real shared frame scale");
        var outputs=new List<object>();
        foreach(var (role,sourceSha) in new[]{("counter","09256ef6db9e229193e1b9352b7c7866632cf32fb1edcf47f38dd1f117aaa64f"),
                                             ("fall","89140da92c6fe16c25f3e87c27407d4f9fef454efdc5a664f90f9353ce3b926e")})
        {
            var source=ReadPinned(Path.Combine(contact,"dd-contact-"+role+".gani.body"),sourceSha);
            var reference=layout.Decode(source);var anim=layout.Decode(source);anim.FrameCount=6;
            Require(reference.Tracks.Count==18&&reference.Tracks.SelectMany(t=>t.Channels).Count()==56,"Own complete opening role");
            foreach(var tr in anim.Tracks){tr.IsStatic=false;foreach(var ch in tr.Channels){var first=reference.ChannelBySeg(ch.SegIndex)!;
                Require(!first.IsHermite&&!first.IsStatic&&first.FrameScale==5&&first.Durations.All(d=>d==5),"Proven unit-frame source semantics");
                ch.IsStatic=false;ch.IsHermite=false;ch.FrameScale=1;ch.Durations=Enumerable.Repeat(1f,6).ToArray();ch.InvDur=Enumerable.Repeat(1f,6).ToArray();
                if(ch.IsRot)ch.QuatKeys=Enumerable.Repeat(first.SampleRot(0),7).ToArray();else ch.VecKeys=Enumerable.Repeat(first.SampleVec(0),7).ToArray();}}
            var raw=RiseBody(anim,layout,Enumerable.Range(0,7).Select(i=>(float)i).ToArray(),Quaternion.Identity,Vector3.Zero);
            for(int s=0;s<56;s++)for(int f=0;f<7;f++)CopyRawKey(source,0,raw,f,s,reference.ChannelBySeg(s)!.IsRot);
            var hold=layout.Decode(raw);Require(hold.FrameCount==6,"Forward finite six-interval action");
            int keys=0,badKeys=0,values=0,exact=0;float maxVector=0;double maxRotation=0;var channels=new List<object>();
            for(int s=0;s<56;s++)
            {
                var prior=reference.ChannelBySeg(s)!;var actual=hold.ChannelBySeg(s)!;int mismatch=0,changedValues=0;float channelVector=0;double channelRotation=0;
                for(int f=0;f<7;f++){keys++;if(!RawKey(source,0,raw,f,s,prior.IsRot)){badKeys++;mismatch++;}}
                for(int sub=0;sub<=96;sub++)
                {
                    float t=sub/16f;bool same;
                    if(prior.IsRot){var q0=prior.SampleRot(0);var q1=actual.SampleRot(t);double error=Angle(q0,q1);maxRotation=Math.Max(maxRotation,error);channelRotation=Math.Max(channelRotation,error);same=q0==q1;}
                    else{var p0=prior.SampleVec(0);var p1=actual.SampleVec(t);float error=Vector3.Distance(p0,p1);maxVector=Math.Max(maxVector,error);channelVector=Math.Max(channelVector,error);same=p0==p1;}
                    values++;if(same)exact++;else changedValues++;
                }
                channels.Add(new{slot=s,rotation=prior.IsRot,packedKeys=7,mismatch,frameScale=actual.FrameScale,rawDelta=1,
                    unitDurations=actual.Durations.All(d=>d==actual.FrameScale),constantSourceKey=0,changedValues,maximumVectorMetres=channelVector,maximumQuaternionDegrees=channelRotation});
            }
            Require(badKeys==0,"Every packed first-key copy must be exact; float interpolation error reported separately");
            string name="dd-"+role+"-opening-hold";using(var f=File.Open(name+".gani.body",FileMode.CreateNew))f.Write(raw);
            outputs.Add(new{name,sourceSha,sourceFrame=0,intervals=6,poses=7,selectedSeconds=.2,bytes=raw.Length,
                sha256=Convert.ToHexString(SHA256.HashData(raw)).ToLowerInvariant(),keys,badKeys,values,bitExactValues=exact,maxVectorMetres=maxVector,maxRotationDegrees=maxRotation,channels});
        }
        SaveStepRecord("OPENING-HOLDS-READBACK.PRIVATE.json",new{outputs,sharedFrameScale=5,bodyUnits=18,controls=56,
            originalRoleRootsHeadingAndFootKeys=true,sourceTimeReversal=false,externalAssets=false,freshFK=false,
            loopSemantics="Finite6-interval game-format clip, seven identical original first keys, no looping requested or runtime ack demonstrated. Caller owns replay/hold policy.",
            clock="Selected30 intervals/s gives0.2s, native effective rate and callbacks untested.",gameplay=false,visualAccepted=false});
    }
}
