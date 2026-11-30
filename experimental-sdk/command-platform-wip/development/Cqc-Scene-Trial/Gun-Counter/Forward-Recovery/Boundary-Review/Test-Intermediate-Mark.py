"""Try a fixed intermediate MGSV recovery mark and compare the actual encoded feet through landing."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
from xml.etree import ElementTree as ET


def sha(data):
    return hashlib.sha256(data).hexdigest()


def new(path, data):
    with path.open("xb") as stream:
        stream.write(data)


def replace_once(source, before, after):
    if source.count(before) != 1:
        raise ValueError("Fixture input changed at " + before[:75])
    return source.replace(before, after)


def trial(fixture, closed_path, fit_path, case):
    folder = Path(__file__).resolve().parent
    baseline = json.loads((fixture/"fixture.json").read_bytes())
    original_cfg = (fixture/"input.json").read_bytes()
    assert sha(original_cfg) == baseline["inputSha256"]
    cfg = json.loads(original_cfg)
    closed_bytes = closed_path.read_bytes()
    assert sha(closed_bytes) == "218a1ad4fa6ae06bba78974e984957d8e2764d783b50b819feea2e762ec10c09"
    closed = json.loads(closed_bytes)
    fitdata = fit_path.read_bytes()
    fit = json.loads(fitdata)
    assert fit["role"] == "gun_soldier" and fit["verticalShift"] == 0
    assert fit["soleBufferSha256"] == sha((closed_path.parent/"bridge-r1/gun_soldier.quarter.soles.f32").read_bytes())
    cfg["roles"] = {"gun_soldier": cfg["roles"]["gun_soldier"]}
    role = cfg["roles"]["gun_soldier"]
    role["registeredRecoveryB"] = next(x for x in closed["newPrivateBodies"] if Path(x["path"]).name == "gun_soldier.recovery_b.gani.body")
    role["intermediateMark"] = {"yawDegrees":fit["yawDegrees"],"xz":fit["deltaWorldXZ"],"fitSha256":sha(fitdata)}
    case.mkdir()
    output = case/"result"; output.mkdir()
    temp = case/"tmp"; temp.mkdir()
    project = ET.parse(fixture/"Boundary.csproj")
    items = project.getroot().find("ItemGroup")
    sources = {}
    for item in items:
        source = Path(item.get("Include"))
        data = source.read_bytes()
        assert sha(data) == baseline["sources"][str(source)]
        if source.name == "GunRecoveryBoundaryTrial.cs":
            text = data.decode("utf-8-sig").replace("\r\n","\n")
            old = '            var candidate = RecoverySamples(layout, seed, duration,'
            insertion = '''            var oldRecovery = recovery;
            var mark = pins.GetProperty("intermediateMark");
            float degrees = mark.GetProperty("yawDegrees").GetSingle();
            var xz = mark.GetProperty("xz");
            var shift = new Vector3(xz[0].GetSingle(),0,xz[1].GetSingle());
            var a = PlaceRecoveryAtMark(layout,seed,oldRecovery,degrees,shift,Path.Combine(output,"landed.a.gani.body"),Pose);
            var b = PlaceRecoveryAtMark(layout,seed,layout.Decode(Load(pins.GetProperty("registeredRecoveryB"))),
                degrees,shift,Path.Combine(output,"landed.b.gani.body"),Pose);
            var internalJoin = new RiseError();
            internalJoin.Compare(Pose(a.clip,a.clip.FrameCount),Pose(b.clip,0),Enumerable.Range(0,96),a.clip.FrameCount);
            recovery = a.clip;
'''
            text = replace_once(text,old,insertion+old)
            text = replace_once(text,"object Summarize(GaniAnimation clip)","object Summarize(GaniAnimation clip, GaniAnimation following)")
            text = replace_once(text,"seam.Compare(end,Pose(recovery,0)","seam.Compare(end,Pose(following,0)")
            text = replace_once(text,"end,Pose(recovery,s),s)","end,Pose(following,s),s)")
            text = replace_once(text,"return new { seam, maxWeightedSoleTravelMm=travel",'''var poseCache = new Dictionary<float,RiseJoint[]>();
                RiseJoint[] SupportPose(float t) {
                    if (!poseCache.TryGetValue(t,out var p)) {
                        p = t < 0 ? Pose(opening,first+t) : Pose(clip,t);
                        poseCache[t]=p;
                    }
                    return p;
                }
                var support = TraceLowerSoles(SupportPose,shoes,duration);
                return new { support, seam, maxWeightedSoleTravelMm=travel''')
            text = replace_once(text,"oldBridge=Summarize(previous), candidate=Summarize(opened)",
                "movedRecoveryA=a.review, movedRecoveryB=b.review, internalJoin, oldBridge=Summarize(previous,oldRecovery), candidate=Summarize(opened,recovery)")
            text = replace_once(text,"Two 24-interval intermediate clips, unpacked from their actual encoded bodies.","Fallen soldier, new 24-interval bridge and both registered forward recovery clips. Actual encoded bodies.")
            source = case/"IntermediateMarkTrial.cs"
            data = text.encode()
            new(source,data)
            item.set("Include",str(source))
        sources[str(source)] = sha(data)
    for name in ("TraceLowerSoles.cs","PlaceRecoveryAtMark.cs"):
        src = folder/name
        if name == "TraceLowerSoles.cs":
            detail = replace_once(src.read_text("utf-8-sig"),"initialLowerBandTravelMm=centerTravel,",
                "initialLowerBandTravelMm=centerTravel, lowerBandDeltaXmm=1000f*(centroid.X-firstCenter.X), lowerBandDeltaZmm=1000f*(centroid.Y-firstCenter.Y),")
            src = case/"TraceLandingPath.cs"
            new(src,detail.encode())
        ET.SubElement(items,"Compile",Include=str(src))
        sources[str(src)] = sha(src.read_bytes())
    new(case/"Marked.csproj",ET.tostring(project.getroot(),encoding="utf-8"))
    new(case/"NuGet.Config",(fixture/"NuGet.Config").read_bytes())
    raw=(json.dumps(cfg,indent=2)+"\n").encode()
    new(case/"input.json",raw)
    env = dict(os.environ,DOTNET_PROCESSOR_COUNT="1",OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",
               DOTNET_CLI_TELEMETRY_OPTOUT="1",DOTNET_NOLOGO="1",DOTNET_CLI_HOME=str(temp),TEMP=str(temp),TMP=str(temp))
    for name,cmd,timeout in [
        ("build",["dotnet","build","Marked.csproj","-c","Release","--configfile","NuGet.Config","--disable-build-servers","--nologo","-v","quiet","-p:UseSharedCompilation=false","-m:1"],90),
        ("measure",["dotnet",str(case/"bin/Release/net10.0/Marked.dll"),str(case/"input.json"),sha(raw),str(output)],45)]:
        r=subprocess.run(cmd,cwd=case,env=env,capture_output=True,timeout=timeout)
        new(case/(name+".stdout"),r.stdout); new(case/(name+".stderr"),r.stderr)
        if r.returncode:
            print((r.stdout+r.stderr).decode(errors="replace")[-2500:]); raise RuntimeError(f"{name} failed with exit {r.returncode}")
    full=(output/"RECOVERY-BOUNDARY-READBACK.PRIVATE.json").read_bytes()
    record=json.loads(full)["records"][0]
    print("recovery registration",[(record[s]["intervals"],record[s]["fullPoseRegistrationError"]) for s in ("movedRecoveryA","movedRecoveryB")])
    print("joins",record["internalJoin"],record["candidate"]["seam"])
    for support in record["candidate"]["support"]:
        roll=support["samples"]
        peak=max(s["initialLowerBandTravelMm"] for s in roll)
        finish=roll[-1]["initialLowerBandTravelMm"]
        print("shoe",support["side"],"peak/final radial travel mm",round(peak,3),round(finish,3))
    print("quarter speed changes mm/frame",[(side,record["candidate"]["speeds"][0][side]["maxTranslation"]["changeMmPerFrame"]) for side in ("atSource","atRecovery")])
    new(case/"fixture.json",(json.dumps({"sources":sources,"inputSha256":sha(raw),"fitSha256":sha(fitdata),"readbackSha256":sha(full)},indent=2)+"\n").encode())


if __name__ == "__main__":
    trial(*(Path(v).resolve() for v in sys.argv[1:]))
