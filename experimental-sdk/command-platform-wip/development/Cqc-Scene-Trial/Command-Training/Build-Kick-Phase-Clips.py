"""Bake one constant mark per soldier into the four forward actions and verify the decoded results."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

PHASE_RECEIPT = "21c0afee8f774e4530dde061c7fb259358cdeabcb81cef7b5e902dd1571cdd49"
PHASE_NAMES = ("strike", "watch", "rise", "return")
POSITION_SLOTS = (1, 9, 13, 16, 19)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main(base, phase, dest):
    receipt = phase / "ACTION-PHASES-CLOSED.PRIVATE.json"
    assert sha(receipt) == PHASE_RECEIPT
    proof = json.loads(receipt.read_bytes())
    assert proof["originalSourceContactEverySampleExact"] and proof["internalEndpointsExact"]
    sources = {Path(v["path"]).name: v for v in proof["files"]}
    controls_record = sources["PHASE-CONTROLS.PRIVATE.json"]
    control_source = Path(controls_record["path"])
    assert sha(control_source) == controls_record["sha256"]
    source = json.loads(control_source.read_bytes())
    cuts = proof["timing"]["cuts"]
    assert cuts == [0,318,574,719,966]
    motions = {}
    anchors = {}
    for role in ("kick", "fall"):
        rows = source["actors"][role]["frames"]
        offset = proof["sectionRootVectors"][role]["horizontalOffset"]
        assert len(rows) == cuts[-1]+1 and offset[1] == 0
        anchors[role] = offset
        local = []
        for frame, row in enumerate(rows):
            assert row["frame"] == frame and len(row["controls"]) == 56
            values = [[v[0]-offset[0],v[1],v[2]-offset[2]] if i in POSITION_SLOTS else v
                      for i,v in enumerate(row["controls"])]
            local.append(values)
        for label, start, end in zip(PHASE_NAMES, cuts[:-1], cuts[1:]):
            motions[role+"_"+label] = [dict(frame=i-start,controls=local[i]) for i in range(start,end+1)]
        motions[role+"_hold"] = [dict(frame=i,controls=local[0]) for i in range(7)]
    dest.mkdir()
    control = dest / "STATION-PHASE-CONTROLS.PRIVATE.json"
    control.write_text(json.dumps(dict(anchors=anchors, motions=motions, controlSlotTypes=source["controlSlotTypes"],
        geometryBoneIndices=source["geometryBoneIndices"]),separators=(",",":"),allow_nan=False),encoding="utf8")
    upstream = json.loads((base/"UPSTREAM-SOURCES.json").read_bytes())
    assert upstream["ref"] == "e889474b7aa80a2dacc08e2cca6a997baad2f013" and len(upstream["files"]) == 12
    for row in upstream["files"]:
        raw = (base/row["name"]).read_bytes()
        assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest() == row["sha"]
        (dest/row["name"]).write_bytes(raw)
    for name in ("StationReturnChecks.cs","PairCheck.csproj","NuGet.Config"):
        shutil.copyfile(base/name,dest/name)
    writer = base/"PairCheck.cs"
    assert sha(writer) == "da3bab45963b5033ac01869a9bd7c31fb17896edae3e9614e139dc43c7720f2a"
    code = writer.read_text()
    replacements = {"frames.Length==305":"new[]{7,319,257,146,248}.Contains(frames.Length)",
                    "7b65ac6708890ccb14188de94f895d0ccd89847bce824943c534df5157101e1d":sha(control),
                    "return CheckContinuous(":"return CheckLocalPhases("}
    for before, after in replacements.items():
        assert code.count(before) == 1
        code = code.replace(before,after)
    (dest/"PairCheck.cs").write_text(code,encoding="utf8")
    shutil.copyfile(Path(__file__).with_name("KickPhaseChecks.cs"),dest/"KickPhaseChecks.cs")
    temp = dest/"temp"; temp.mkdir()
    env = dict(os.environ,TEMP=str(temp),TMP=str(temp),DOTNET_CLI_HOME=str(dest/"dotnet-home"),
               DOTNET_NOLOGO="1",DOTNET_CLI_TELEMETRY_OPTOUT="1",DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1",
               DOTNET_SKIP_FIRST_TIME_EXPERIENCE="1",MSBUILDDISABLENODEREUSE="1",DOTNET_PROCESSOR_COUNT="2")
    for step, command in (("build",["dotnet","build","PairCheck.csproj","-c","Release","--configfile","NuGet.Config",
                           "--disable-build-servers","--nologo","-v","quiet","-p:UseSharedCompilation=false","-m:1"]),
                          ("verify",["dotnet","bin/Release/net10.0/PairCheck.dll",str(control),str(phase)])):
        run = subprocess.run(command,cwd=dest,env=env,capture_output=True,timeout=180)
        (dest/(step+".log")).write_bytes(run.stdout+run.stderr)
        if run.returncode:
            raise RuntimeError((run.stdout+run.stderr).decode(errors="replace")[-2400:])
    print((dest/"LOCAL-PHASE-CLIPS.PRIVATE.json").read_text())


if __name__ == "__main__":
    main(*(Path(v).resolve() for v in sys.argv[1:]))
