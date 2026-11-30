using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Text.Json;
using MgsvModBldr.Tools.Anim;

static partial class PairCheck
{
    static int CheckLocalPhases(string[] args, JsonElement controls, GaniSegmentType[] types,
        Func<byte[],GaniAnimation> decode, Func<GaniAnimation,int,Matrix4x4[]> solve)
    {
        var proof=JsonDocument.Parse(VerifiedBytes(Path.Combine(args[1],"ACTION-PHASES-CLOSED.PRIVATE.json"),
            "21c0afee8f774e4530dde061c7fb259358cdeabcb81cef7b5e902dd1571cdd49")).RootElement;
        var originals=proof.GetProperty("bodyManifest").EnumerateArray().ToDictionary(
            x=>x.GetProperty("name").GetString()!, x=>x.GetProperty("sha256").GetString()!);
        string[] sections={"strike","watch","rise","return","hold"};
        int[] lengths={318,256,145,247,6};
        var starts=new Dictionary<string,Joint[]>();
        var ends=new Dictionary<string,Joint[]>();
        var manifest=new Dictionary<string,object>();
        var outputs=new Dictionary<string,byte[]>();
        double maxPosition=0,maxAngle=0,maxJoin=0,maxJoinAngle=0;
        foreach(string role in new[]{"kick","fall"}) {
            var anchor=V(controls.GetProperty("anchors").GetProperty(role));
            for(int index=0; index<sections.Length; index++) {
                bool hold=index==4;
                int sourceIndex=hold ? 1 : index+1;
                string name=role+"_"+sections[index];
                string originalName="010040-"+role+"_phase"+sourceIndex+".gani.body";
                var source=decode(VerifiedBytes(Path.Combine(args[1],"solve",originalName),originals[originalName]));
                var keys=controls.GetProperty("motions").GetProperty(name).EnumerateArray().ToArray();
                byte[] raw=WriteBody(keys,types);
                var clip=decode(raw);
                Expect(clip.FrameCount==lengths[index] && clip.Tracks.Count==18 && (hold || source.FrameCount==clip.FrameCount),"same action timing");
                for(int f=0; f<=clip.FrameCount; f++) {
                    var expected=InWorld(source,hold ? 0 : f,solve);
                    var local=InWorld(clip,f,solve);
                    Expect(local.Length==96 && expected.Length==96,"complete Soldier2 rig");
                    for(int b=0;b<96;b++) {
                        maxPosition=Math.Max(maxPosition,1000*Vector3.Distance(local[b].Position+anchor,expected[b].Position));
                        maxAngle=Math.Max(maxAngle,RotationError(local[b].Rotation,expected[b].Rotation));
                    }
                    if(f==0) starts[name]=local;
                    if(f==clip.FrameCount) ends[name]=local;
                }
                outputs[name]=raw;
                manifest[name]=new{sha256=Sha(raw),bytes=raw.Length,frames=clip.FrameCount,sourceHash=originals[originalName]};
            }
        }
        void Join(Joint[] last, Joint[] first, Quaternion turn) {
            for(int b=0;b<96;b++) {
                maxJoin=Math.Max(maxJoin,1000*Vector3.Distance(last[b].Position,Vector3.Transform(first[b].Position,turn)));
                maxJoinAngle=Math.Max(maxJoinAngle,RotationError(last[b].Rotation,turn*first[b].Rotation));
            }
        }
        foreach(string role in new[]{"kick","fall"}) {
            var identity=Quaternion.Identity;
            Join(ends[role+"_hold"],starts[role+"_strike"],identity);
            for(int i=0;i<3;i++) Join(ends[role+"_"+sections[i]],starts[role+"_"+sections[i+1]],identity);
            string next=role=="kick" ? "fall" : "kick";
            Join(ends[role+"_return"],starts[next+"_hold"],new Quaternion(0,1,0,0));
        }
        Expect(maxPosition<.005 && maxAngle<.002 && maxJoin<.003 && maxJoinAngle<.002,"all joints, role-local start/end and reciprocal swap");
        foreach(var pair in outputs) {
            using var file=File.Open("010040-"+pair.Key+".gani.body",FileMode.CreateNew);
            file.Write(pair.Value);
        }
        using var manifestFile=File.Open("LOCAL-PHASE-CLIPS.PRIVATE.json",FileMode.CreateNew);
        JsonSerializer.Serialize(manifestFile,new{actions=manifest,maximumWorldErrorMm=maxPosition,maximumWorldErrorDegrees=maxAngle,
            maximumJoinMm=maxJoin,maximumJoinDegrees=maxJoinAngle,roles=2,joins=10,staysAtWalkedMark=true,ordinaryGame=false},Pretty);
        return 0;
    }
}
