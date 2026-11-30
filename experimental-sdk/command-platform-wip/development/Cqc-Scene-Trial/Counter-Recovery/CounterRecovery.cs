using System.Numerics;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;

internal static partial class CounterTransfer
{
    static void ScreenRecovery(string source, string pair, string bankFile)
    {
        var table = Record(Path.Combine(pair,"soldier2-binding","SOLDIER2-BINDING-COMPARISON.PRIVATE.json"),
                           "667c057c64f12633ab47ceeb9d2952ee626a77c05cff7530c5c3510232f46ffc");
        byte[] bank = ReadPinned(bankFile,"aa2204f1e453fcde568460a676c8cb44129a66177393d2cc8ef9f81834ef77cf");
        var layout = Layout.Read(bank,table.GetProperty("commonInfoNodes")[0].GetProperty("offset").GetInt32());
        var model = Skeleton(Record(Path.Combine(pair,"DDS3-RIG-JOIN.PRIVATE.json"),
                             "d4f92e666997e888fa4605fa786c456adc8c884e8b89d9189ec5048725b369b6"),96);
        var rig = FrigFile.Parse(ReadPinned(Path.Combine(source,"player2-rig-index-check","human_finger.frig"),
                             "634c585c6b04c8d3b6118e72c4f4112c3385e927132977c96295095c5ff9d183"));
        var stock = table.GetProperty("namedEntries").EnumerateArray().Single(x=>x.GetProperty("entryOrdinal").GetInt32()==845);
        string name = stock.GetProperty("virtualPath").GetString()!;
        Require(name.EndsWith("/enetasr_s_dwn_b_rise_f.gani",StringComparison.Ordinal),"Exact stock forward get-up");
        byte[] payload = bank.AsSpan(stock.GetProperty("bodyOffset").GetInt32(),stock.GetProperty("bodyBytes").GetInt32()).ToArray();
        string sha = stock.GetProperty("bodySha256").GetString()!;
        Require(Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(payload)).Equals(sha,StringComparison.OrdinalIgnoreCase),"Rise body");
        var rise = layout.Decode(payload);
        Require(stock.GetProperty("clipFrames").GetInt32()==rise.FrameCount && rise.FrameCount>1,"Full rise duration");
        var result = Solve("stock-forward-getup",model,rise,rig,SoldierHelpers(pair).Operators,null,false);

        // Retain each complete existing body as ordered controls for subsequent contact-constrained joins.
        string original = Path.Combine(source,"stock-counter-pose-check");
        var inputs = Record(Path.Combine(original,"COUNTER-INPUTS.PRIVATE.json"),
                            "cbdf3b73dad5a3f98de2e8a94e6e109a9cd52c82ffa7d5cacc12e62b34ce3877");
        var sources = new Dictionary<string, GaniAnimation> { ["getup"] = rise };
        foreach (var item in inputs.GetProperty("selected").EnumerateArray())
        {
            var part=item.GetProperty("body");
            sources.Add(item.GetProperty("role").GetString()!,
                        layout.Decode(ReadPinned(Path.Combine(original,part.GetProperty("file").GetString()!),
                                                part.GetProperty("sha256").GetString()!)));
        }
        var slots = layout.Units.SelectMany(u=>u.Segments.Select(s=>s.TdType)).ToArray();
        var poses = new Dictionary<string,float[][][]>();
        foreach (var (role,clip) in sources)
        {
            var rows = new float[clip.FrameCount+1][][];
            for(int t=0;t<rows.Length;t++)
            {
                rows[t] = new float[slots.Length][];
                for(int j=0;j<slots.Length;j++)
                {
                    var channel = clip.ChannelBySeg(j)!;
                    if (channel.IsRot)
                    {
                        var q = channel.SampleRot(t); rows[t][j] = new[]{q.X,q.Y,q.Z,q.W};
                    }
                    else
                    {
                        var p = channel.SampleVec(t); rows[t][j] = new[]{p.X,p.Y,p.Z};
                    }
                }
            }
            poses.Add(role,rows);
        }
        using (var stream=File.Open("STOCK-RECOVERY-CONTROLS.PRIVATE.json",FileMode.CreateNew,FileAccess.Write))
            JsonSerializer.Serialize(stream,new{slotTypes=slots.Select(s=>(int)s),poses});
        using var evidence=File.Open("STOCK-RECOVERY-INPUT.PRIVATE.json",FileMode.CreateNew,FileAccess.Write);
        JsonSerializer.Serialize(evidence,new{name,sha,result,ordinaryGameplay=false});
    }
}
