"""Read the same weighted material points on each shoe from existing encoded DD role clips."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
from xml.etree import ElementTree as ET


def digest(data):
    return hashlib.sha256(data).hexdigest()


def put(path, data):
    with path.open("xb") as out:
        out.write(data)


def inspect(fixture, case):
    source_dir = Path(__file__).resolve().parent
    proof = json.loads((fixture/"fixture.json").read_bytes())
    raw = (fixture/"result/RECOVERY-BOUNDARY-READBACK.PRIVATE.json").read_bytes()
    assert digest(raw) == proof["readbackSha256"]
    trial = json.loads(raw)
    config = json.loads((fixture/"input.json").read_bytes())
    for record in trial["records"]:
        ref = record["body"]
        assert digest(Path(ref["path"]).read_bytes()) == ref["sha256"]
        config["roles"][record["role"]]["encodedCandidate"] = ref
    case.mkdir()
    temp = case/"tmp"; temp.mkdir()
    project = ET.parse(fixture/"Boundary.csproj")
    items = project.getroot().find("ItemGroup")
    for entry in items:
        src = Path(entry.get("Include"))
        assert digest(src.read_bytes()) == proof["sources"][str(src)]
        if src.name != "GunRecoveryBoundaryTrial.cs":
            continue
        code = src.read_text("utf-8-sig")
        start = code.index("            var candidate = RecoverySamples(")
        stop = code.index("        }\n        GunJson(Path.Combine(output",start)
        code = code[:start] + '''            var revised = layout.Decode(Load(pins.GetProperty("encodedCandidate")));
            object Trace(GaniAnimation clip) {
                var cached = new Dictionary<float,RiseJoint[]>();
                RiseJoint[] At(float t) {
                    if (!cached.TryGetValue(t,out var body)) {
                        body = t < 0 ? Pose(opening,first+t) : Pose(clip,t);
                        cached[t] = body;
                    }
                    return body;
                }
                return TraceLowerSoles(At,shoes,duration);
            }
            results.Add(new {role=roleEntry.Name,previous=Trace(previous),candidate=Trace(revised)});
''' + code[stop:]
        code = code.replace('"RECOVERY-BOUNDARY-READBACK.PRIVATE.json"','"SHOE-CONTACT-READBACK.PRIVATE.json"')
        code = code.replace("Two 24-interval intermediate clips, unpacked from their actual encoded bodies. Model-space feet and speed. Native floor, props and gameplay unverified.","Material vertices from encoded DD clips. Initial lower 3 mm of each model sole tracked by identity. Floor contact in game is unknown.")
        copied = case/"FootingTrial.cs"
        put(copied,code.encode())
        entry.set("Include",str(copied))
    ET.SubElement(items,"Compile",Include=str(source_dir/"TraceLowerSoles.cs"))
    put(case/"Footing.csproj",ET.tostring(project.getroot(),encoding="utf-8"))
    put(case/"NuGet.Config",(fixture/"NuGet.Config").read_bytes())
    content = (json.dumps(config,indent=2)+"\n").encode()
    put(case/"input.json",content)
    env = dict(os.environ,DOTNET_PROCESSOR_COUNT="1",OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",
               DOTNET_CLI_TELEMETRY_OPTOUT="1",DOTNET_NOLOGO="1",DOTNET_CLI_HOME=str(temp),TEMP=str(temp),TMP=str(temp))
    for name,cmd,timeout in [
        ("build",["dotnet","build","Footing.csproj","-c","Release","--configfile","NuGet.Config","--disable-build-servers","--nologo","-v","quiet","-p:UseSharedCompilation=false","-m:1"],90),
        ("sample",["dotnet",str(case/"bin/Release/net10.0/Footing.dll"),str(case/"input.json"),digest(content),str(case)],45),
    ]:
        run = subprocess.run(cmd,cwd=case,env=env,capture_output=True,timeout=timeout)
        put(case/(name+".stdout"),run.stdout); put(case/(name+".stderr"),run.stderr)
        if run.returncode:
            print((run.stdout+run.stderr).decode(errors="replace")[-2500:])
            raise RuntimeError(f"{name} exited with {run.returncode}")
    result = json.loads((case/"SHOE-CONTACT-READBACK.PRIVATE.json").read_bytes())
    for role in result["records"]:
        for side in role["candidate"]:
            samples = side["samples"]
            peak = max(samples,key=lambda x:x["initialLowerBandTravelMm"])
            print(role["role"],side["side"],"max low band mm",round(peak["initialLowerBandTravelMm"],3),
                  "at frame",peak["frame"],"sole rise mm",round(peak["minSoleHeightFromStartMm"],3),
                  "fixed lower vertex mm",round(side["maxPivotTravelMm"],3),"final band offset mm",round(samples[-1]["initialLowerBandTravelMm"],3))


if __name__ == "__main__":
    inspect(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
