using System.Numerics;
using System.Security.Cryptography;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;
internal static class AlignedChannelCli {static int Main(string[] a){try{CounterTransfer.AlignChannels(a);return 0;}catch(Exception e){Console.Error.WriteLine(e);return 1;}}}
internal static partial class CounterTransfer
{
    static ulong PackedBits(byte[] a,int p,int count){ulong v=0;for(int i=0;i<count;i++)v|=(ulong)((a[(p+i)/8]>>((p+i)%8))&1)<<i;return v;}
    static int Payload(byte[] b,int slot){int t=28+slot*4;return t+b[t+1]+(b[t+2]<<8)+(b[t+3]<<16);}
    static bool RawKey(byte[] a,int ka,byte[] b,int kb,int slot,bool rot)
    {
        int t=28+slot*4;Require(a[t]==(rot?12:32)&&b[t]==a[t],"Unchanged explicit12-bit quaternion/raw32-bit vector encoding");
        int pa=Payload(a,slot),pb=Payload(b,slot);
        if(rot){if(ka>0)Require(PackedBits(a,pa*8+ka*47-8,8)==1,"Source unit duration");if(kb>0)Require(PackedBits(b,pb*8+kb*47-8,8)==1,"Output unit duration");return PackedBits(a,pa*8+ka*47,39)==PackedBits(b,pb*8+kb*47,39);}
        if(ka>0)Require(a[pa+ka*13-1]==1,"Source vector unit duration");if(kb>0)Require(b[pb+kb*13-1]==1,"Output vector unit duration");
        return a.AsSpan(pa+13*ka,12).SequenceEqual(b.AsSpan(pb+13*kb,12));
    }
    // Preserve the source code words, including equivalent quaternion sign/index encodings.
    // The established body writer supplies only the longer legal table/payload allocation.
    static void CopyRawKey(byte[] a,int ka,byte[] b,int kb,int slot,bool rot)
    {
        RawKey(a,ka,b,kb,slot,rot); // validate both descriptor widths and raw unit durations
        int pa=Payload(a,slot),pb=Payload(b,slot);
        if(rot)
        {
            int from=pa*8+ka*47,to=pb*8+kb*47;
            for(int bit=0;bit<39;bit++)
            {
                int v=(a[(from+bit)/8]>>((from+bit)%8))&1;
                int dst=to+bit,mask=1<<(dst%8);
                b[dst/8]=(byte)((b[dst/8]&~mask)|(v<<(dst%8)));
            }
        }
        else a.AsSpan(pa+13*ka,12).CopyTo(b.AsSpan(pb+13*kb,12));
        Require(RawKey(a,ka,b,kb,slot,rot),"Copied packed source key exactly");
    }
    public static void AlignChannels(string[] a)
    {
        var (contact,watch,pair,bankFile)=(a[0],a[1],a[2],a[3]);
        Record(Path.Combine(watch,"CLOSED-WATCH-HANDOFF.PRIVATE.json"),"06ad6d9d4a6fc6fdf676ac73e3461bbfa874759537724459c5c914b7fc114f73");
        var table=Record(Path.Combine(pair,"soldier2-binding/SOLDIER2-BINDING-COMPARISON.PRIVATE.json"),"667c057c64f12633ab47ceeb9d2952ee626a77c05cff7530c5c3510232f46ffc");
        var bank=ReadPinned(bankFile,"aa2204f1e453fcde568460a676c8cb44129a66177393d2cc8ef9f81834ef77cf");
        var layout=Layout.Read(bank,table.GetProperty("commonInfoNodes")[0].GetProperty("offset").GetInt32());
        var counterBytes=ReadPinned(Path.Combine(contact,"dd-contact-counter.gani.body"),"09256ef6db9e229193e1b9352b7c7866632cf32fb1edcf47f38dd1f117aaa64f");
        var watchBytes=ReadPinned(Path.Combine(watch,"run/dd-counter-watch_a.gani.body"),"3c811874a083f460afc02a2841585153da2c079b594b448d8bbac4b80aebc060");
        var counter=layout.Decode(counterBytes);var attention=layout.Decode(watchBytes);
        Require(counter.FrameCount==167 && attention.FrameCount==221,"Frozen source times");
        SaveStepRecord("SOURCE-CHANNEL-METADATA.PRIVATE.json",new{sharedFrameScaleByte=layout.Header.FrameScaleByte,
            sources=new[]{("counter",counter),("watch_a",attention)}.Select(x=>new{name=x.Item1,intervals=x.Item2.FrameCount,
                channels=x.Item2.Tracks.SelectMany(t=>t.Channels).Select(ch=>new{slot=ch.SegIndex,rotation=ch.IsRot,
                    ch.IsStatic,ch.IsHermite,ch.FrameScale,keys=ch.IsRot?ch.QuatKeys.Length:ch.VecKeys.Length,
                    durationCount=ch.Durations.Length,distinctDurations=ch.Durations.Distinct().ToArray(),
                    oldIncorrectUnitPredicate=ch.FrameScale==1&&ch.Durations.All(d=>d==1),
                    rawUnitDeltaSemantics=ch.FrameScale>0&&ch.FrameScale==layout.Header.FrameScaleByte&&ch.Durations.All(d=>d==ch.FrameScale)})})});
        Require(layout.Header.FrameScaleByte>0&&new[]{counter,attention}.All(x=>x.Tracks.Count==18&&x.Tracks.SelectMany(t=>t.Channels).All(ch=>!ch.IsStatic&&!ch.IsHermite&&ch.FrameScale==layout.Header.FrameScaleByte&&ch.Durations.All(d=>d==ch.FrameScale))),"Actual shared-scaled unit-frame semantics");
        (GaniAnimation clip,float time) Source(int phase,float t)=>phase==0?(t<=167?(counter,t):(attention,t-167)):(attention,t+18);
        (byte[] bytes,int key) KeySource(int phase,int f)=>phase==0?(f<=167?(counterBytes,f):(watchBytes,f-167)):(watchBytes,f+18);
        var results=new List<object>();var decoded=new List<GaniAnimation>();
        for(int phase=0;phase<2;phase++)
        {
            int n=phase==0?185:203;var anim=layout.Decode(phase==0?counterBytes:watchBytes);anim.FrameCount=n;
            foreach(var tr in anim.Tracks){tr.IsStatic=false;foreach(var ch in tr.Channels){int s=ch.SegIndex;ch.IsStatic=false;ch.IsHermite=false;ch.FrameScale=1;ch.Durations=Enumerable.Repeat(1f,n).ToArray();ch.InvDur=Enumerable.Repeat(1f,n).ToArray();
                if(ch.IsRot)ch.QuatKeys=Enumerable.Range(0,n+1).Select(f=>{var x=Source(phase,f);return x.clip.ChannelBySeg(s)!.SampleRot(x.time);}).ToArray();
                else ch.VecKeys=Enumerable.Range(0,n+1).Select(f=>{var x=Source(phase,f);return x.clip.ChannelBySeg(s)!.SampleVec(x.time);}).ToArray();}}
            var raw=RiseBody(anim,layout,Enumerable.Range(0,n+1).Select(i=>(float)i).ToArray(),Quaternion.Identity,Vector3.Zero);
            for(int slot=0;slot<56;slot++)for(int f=0;f<=n;f++)
            {
                var source=KeySource(phase,f);bool rotation=anim.ChannelBySeg(slot)!.IsRot;
                CopyRawKey(source.bytes,source.key,raw,f,slot,rotation);
            }
            var body=layout.Decode(raw);decoded.Add(body);Require(body.FrameCount==n,"Reopened native-format duration");
            string name=phase==0?"dd-aligned-counter185":"dd-aligned-watch203";using(var f=File.Open(name+".gani.body",FileMode.CreateNew))f.Write(raw);
            int rawKeys=0,rawKeyMismatches=0,values=0,exactValues=0;float maxVector=0;double maxQuaternion=0;
            var slots=new List<object>();
            for(int s=0;s<56;s++)
            {
                var ch=body.ChannelBySeg(s)!;int errors=0;
                for(int f=0;f<=n;f++){var k=KeySource(phase,f);bool same=RawKey(k.bytes,k.key,raw,f,s,ch.IsRot);rawKeys++;if(!same){errors++;rawKeyMismatches++;}}
                slots.Add(new{slot=s,rotation=ch.IsRot,width=ch.IsRot?12:32,keys=n+1,rawKeyMismatches=errors,frameScale=ch.FrameScale,
                    durationCount=ch.Durations.Length,unitDurations=ch.Durations.All(d=>d==ch.FrameScale),rawFrameDelta=1,nonHermite=!ch.IsHermite});
            }
            var windows=new Dictionary<string,(float vec,double quat,int samples)>();
            for(int sub=0;sub<=16*n;sub++)
            {
                float t=sub/16f;var src=Source(phase,t);float localVec=0;double localQuat=0;
                for(int s=0;s<56;s++)
                {
                    var old=src.clip.ChannelBySeg(s)!;var fresh=body.ChannelBySeg(s)!;bool same;
                    if(old.IsRot){var q0=old.SampleRot(src.time);var q1=fresh.SampleRot(t);localQuat=Math.Max(localQuat,Angle(q0,q1));same=q0==q1;}
                    else{var p0=old.SampleVec(src.time);var p1=fresh.SampleVec(t);localVec=Math.Max(localVec,Vector3.Distance(p0,p1));same=p0==p1;}
                    values++;if(same)exactValues++;
                }
                maxVector=Math.Max(maxVector,localVec);maxQuaternion=Math.Max(maxQuaternion,localQuat);
                string? label=phase==0&&t>=166&&t<=168?"contact-watch166..168":phase==0&&t>=184?"cut-watch17..18":phase==1&&t<=1?"cut-watch18..19":null;
                if(label!=null){var old=windows.GetValueOrDefault(label);windows[label]=(Math.Max(old.vec,localVec),Math.Max(old.quat,localQuat),old.samples+1);}
            }
            results.Add(new{name,intervals=n,poses=n+1,bytes=raw.Length,sha256=Convert.ToHexString(SHA256.HashData(raw)).ToLowerInvariant(),secondsAtSelected30=n/30.0,
                rawKeys,rawKeyMismatches,testedControlValues=values,bitExactControlValues=exactValues,maxVectorMetres=maxVector,maxQuaternionDegrees=maxQuaternion,
                samplesAtSixteenths=16*n+1,slots,denseWindows=windows.ToDictionary(k=>k.Key,k=>(object)new{maxVectorMetres=k.Value.vec,maxQuaternionDegrees=k.Value.quat,samples=k.Value.samples})});
        }
        var seams=new List<object>();
        foreach(var x in new[]{("contact-watch-in-source",counter,167,attention,0),("new185cut",decoded[0],185,decoded[1],0)})
        {
            float mv=0;double mq=0;int exact=0;
            for(int s=0;s<56;s++){var ch=x.Item2.ChannelBySeg(s)!;var other=x.Item4.ChannelBySeg(s)!;
                if(ch.IsRot){var qa=ch.SampleRot(x.Item3);var qb=other.SampleRot(x.Item5);mq=Math.Max(mq,Angle(qa,qb));if(qa==qb)exact++;}
                else{var pa=ch.SampleVec(x.Item3);var pb=other.SampleVec(x.Item5);mv=Math.Max(mv,Vector3.Distance(pa,pb));if(pa==pb)exact++;}}
            seams.Add(new{name=x.Item1,maxVectorMetres=mv,maxQuaternionDegrees=mq,bitExactControls=exact,totalControls=56});
        }
        SaveStepRecord("ALIGNED-CHANNEL-READBACK.PRIVATE.json",new{results,seams,commonClock=true,originalSharedGameplayClockProven=false,
            standingPhaseIntervals=new[]{185,203,230,96},fallenPhaseIntervals=new[]{185,203,230,96},
            phaseMap=new[]{"counter0..167 + watch0..18","watch18..221","unchanged watch_b0..230","unchanged step0..96"},
            rateChanged=false,holdIntervalsAddedOrRemoved=0,rootOrFootControlsAltered=false,deadlineChanged=false,gameplay=false,
            freshFKSolverRun=false,qualification="Actual GANI reopen and packed key/duration/interpolation comparison; prior DD world-pose proof reused only where these complete controls match."});
    }
}
