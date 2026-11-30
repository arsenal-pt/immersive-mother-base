"""Pack a reviewed paired-station placement into a private MGSV training archive on J."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import runpy
import shutil
import subprocess
import time

TRIALS=Path("J:/MGSV-Animation-Library/_workflow/motherbase-native-repair-20261109")
BASE=TRIALS/"scarm17-20261119"
BASE_ARCHIVE="151b3fb86debe5a4e49ea7aa9e1033ed83078fe787928be08c9f893a5d7bf67f"
BASE_ROUTE="ba6be74e5aa70609441b708860910ab4ce8b0a94374c22adf708dc61fd28300f"
BASE_LUA="43e50a66034b5646aaa7a2fe2f27d937ca0d5a6af829428e50f572ac8626019e"
ROUTE="3f5b15890f88e.fpk"
ACTOR_BASE=TRIALS/"scorigin22-20261120"
ACTOR_ARCHIVE="ac2fab8ed7ebd762af6b2ca3835b0e9056deecb51941962a1e7b6f5c9dde7f87"
ACTOR_RECEIPT="d940347b5bf709a189de3eff3e19dd3b7503933d674e08c7ffc7842932b3224f"
ACTOR_BANK="Assets/tpp/pack/soldier/common/Soldier2Common.fpk"
ACTOR_BANK_SHA="7eed4ebf66b0eafe42d9256c0a4f07cab8ab396b4f4a5dddd5e51ccef6677a8f"
GIB=1024**3
TOOLS={
    "GzsTool.exe":"7c36a2b8bae42cea573dd38aa922c9215f1e19f90f08fa943afb6d49af87d809",
    "GzsTool.Core.dll":"bd641918bbcd6d7efcee7f1dcbb8de2879355220ff04d10c5e05e2e31d8449b7",
    "CityHash.dll":"def6c4506d461b65e4059b2936b2cbd5f852ba5d1d8a1a527f1c0e6dc7008c8f",
    "Zlib.Portable.dll":"fe84781ba35ca9cc5ff5f73fd08d2a66c59e5257b4573f5fe59743f30bf78e42",
    "qar_dictionary.txt":"b93a71d53560f76d17426d7f205d9f5ba393e00381bd07810c27acc9fa01c104", "fpk_dictionary.txt":"b6e920d3cccd3a2e2b63c4f5c7262a902d9d8ca113e4ae99bc403678a9c9b00a",
}

def need(value,message):
    if not value:
        raise ValueError(message)

def verified_components(placement, sha):
    """Check the physical route and matching controller before packing a placed station."""
    candidate=json.loads((placement/"candidate.json").read_bytes())
    verify=json.loads((placement/"placement.json").read_bytes())
    route=placement/"pack/nlab_training.fpk"; controller=placement/"NativeCqcTraining.lua"
    # Older saved placements predate the version field and were built for scene.20.
    version = candidate.get("trainingVersion", "1.0.0-scene.20")
    base_sha = {
        "1.0.0-scene.20": BASE_LUA,
        "1.0.0-scene.21": "8f89ef4c51da88393f582da231dc029efa7c1a52cea725ee86500d410c11070e",
        "1.0.0-scene.23": "fca6a99cc96867f5640b47b3e5bfa9b08b7f99378270c5449518f3564e0ab353",
    }.get(version)
    need(base_sha is not None, "Unknown CQC training package in placement")
    need(candidate["baselineRouteFPKSHA256"]==verify["baselineFPK"]==BASE_ROUTE and
         candidate["baselineControllerSHA256"]==base_sha and candidate["rollbackFPKByteExact"] and
         sha(route)==candidate["routeFPKSHA256"]==verify["routeFPK"] and sha(controller)==candidate["controllerSHA256"] and
         sha(placement/"inverse/nlab_training.fpk")==BASE_ROUTE and sha(placement/"baseline/NativeCqcTraining.lua")==base_sha,
         "Paired route, controller and reversible source must match the component review")
    return candidate,route,controller,base_sha


def build(project,placement,case):
    case=case.resolve()
    need(case.parent == TRIALS.resolve() and case.name.startswith("scplanner-") and not case.exists(),
         "Choose a new private scplanner- directory under the trial root")
    started=time.monotonic()
    total=0
    def sha(file):
        nonlocal total
        h=hashlib.sha256()
        with file.open("rb") as stream:
            for data in iter(lambda:stream.read(2*1024**2),b""):
                total+=len(data)
                need(total<12*GIB and time.monotonic()-started<900,"Archive input or time limit")
                h.update(data)
        return h.hexdigest()

    resource_source=project/"Cqc-Scene-Trial/Build-Private-Scene-Archive.py"
    manifest_source=project/"Cqc-Scene-Trial/Standing-Punch/Footwork/Build-Punch-Archive.py"
    need(sha(resource_source)=="703d497e796b72c176cf134717b2e1202c9a80ed8154226574725c650ce6c0cd" and
         sha(manifest_source)=="41b4c0d0ce4def7dfb19ac9a50b1fb73b3ffc595230bf868b912917cb9dc0764","Archive tools changed")
    reserve=runpy.run_path(str(resource_source))["check_runtime"]
    manifest=runpy.run_path(str(manifest_source))["physical_manifest"]
    candidate,route,controller,base_sha=verified_components(placement,sha)
    actor_local = candidate.get("trainingVersion") == "1.0.0-scene.23"
    origin = ACTOR_BASE if actor_local else BASE
    archive_sha = ACTOR_ARCHIVE if actor_local else BASE_ARCHIVE
    receipt_sha = ACTOR_RECEIPT if actor_local else "bd63900d3bd46850279529df2a2cf6022f648e22b1d98887cf1a9fface764842"
    accepted = origin/"ARCHIVE-BUILD.PRIVATE.json"
    need(sha(accepted) == receipt_sha, "Private motion archive record differs")
    old = json.loads(accepted.read_bytes())
    parent = origin/"pack/00.dat"
    need(old["candidateSHA256"] == archive_sha and old["membersReopened"] == 1989
         and old["manifestFlagsPreserved"] and old["allMemberOrdinalsExact"], "Motion archive is unqualified")
    if actor_local:
        need(old["unchangedRouteBank"] == BASE_ROUTE and old["changedMember"] == ACTOR_BANK and
             old["inputFpkSha256"] == ACTOR_BANK_SHA, "Actor-local motion bank or route provenance differs")
    else:
        need(old["routeMember"] == ROUTE and old["routeSHA256"] == BASE_ROUTE, "Route provenance differs")
    admission = reserve(case,True)
    need(sha(parent) == archive_sha, "Original physical archive differs")
    case.mkdir()
    pack,verify_dir,tools,temp=[case/name for name in ("pack","verify","tools","temp")]
    for d in (pack,verify_dir,tools,temp):d.mkdir()
    for filename,h in TOOLS.items():
        source=BASE/"tools"/filename
        need(sha(source)==h,"Private TPP tool changed: "+filename)
        shutil.copyfile(source,tools/filename)
        need(sha(tools/filename)==h,"Private tool copy differs")
    def convert(input_path,label):
        reserve(case)
        begin=time.monotonic()
        env=dict(os.environ,TEMP=str(temp),TMP=str(temp),DOTNET_PROCESSOR_COUNT="2")
        with (case/(label+".log")).open("xb") as log:
            with subprocess.Popen([str(tools/"GzsTool.exe"),str(input_path)],cwd=input_path.parent,env=env,
                                  stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,
                                  creationflags=subprocess.CREATE_NO_WINDOW) as proc:
                try:
                    while proc.poll() is None:
                        need(time.monotonic()-begin<300 and time.monotonic()-started<900,"Archive conversion deadline")
                        reserve(case)
                        try:proc.wait(timeout=2)
                        except subprocess.TimeoutExpired:pass
                finally:
                    if proc.poll() is None:proc.terminate();proc.wait(timeout=10)
                need(proc.returncode==0,"GzsTool failed during "+label)
    def inventory(folder):
        files=[p for p in folder.rglob("*") if p.is_file()]
        need(len(files)==1989 and sum(p.stat().st_size for p in files)<2*GIB,"Unpacked private archive extent")
        return {p.relative_to(folder).as_posix():(p.stat().st_size,sha(p)) for p in files}
    archive=pack/"00.dat"
    shutil.copyfile(parent,archive)
    need(sha(archive)==archive_sha,"Base copy differs")
    convert(archive,"open-original")
    folder=pack/"00_dat"
    before=inventory(folder)
    before_meta=manifest(archive,before)
    if actor_local:
        need(before[ACTOR_BANK][1] == ACTOR_BANK_SHA, "The opened archive does not contain the matched actor-local motions")
    need(before[ROUTE][1]==BASE_ROUTE and before_meta[2][1610][0]==ROUTE,"Expected the known private route member")
    shutil.copyfile(route,folder/ROUTE)
    convert(pack/"00.dat.xml","pack-relocation")
    need(archive.stat().st_size<parent.stat().st_size+1024**2,"Unexpected archive growth from fixed-size routes")
    other=verify_dir/"00.dat"
    shutil.copyfile(archive,other)
    physical=sha(archive)
    need(sha(other)==physical,"Reopen copy differs")
    convert(other,"reopen-relocation")
    after=inventory(verify_dir/"00_dat")
    wanted=dict(before);wanted[ROUTE]=(route.stat().st_size,candidate["routeFPKSHA256"])
    need(after==wanted and manifest(other,after)==before_meta,"Game archive bytes, order or flags differ outside the proposed route")
    need(sha(parent)==archive_sha and sha(controller)==candidate["controllerSHA256"] and
         sha(route)==candidate["routeFPKSHA256"],"Original or component changed over build")
    shutil.copyfile(controller,case/"NativeCqcTraining.lua")
    report=dict(archive=str(archive),sha256=physical,bytes=archive.stat().st_size,controller=str(case/"NativeCqcTraining.lua"),
                controllerSHA256=sha(case/"NativeCqcTraining.lua"),routeMember=ROUTE,routeSHA256=after[ROUTE][1],
                draftSHA256=candidate["draftSHA256"],unchangedMembers=len(after)-1,memberCount=len(after),
                memberOrderAndFlagsVerified=True,originalArchive=str(parent),originalArchiveSHA256=archive_sha,
                matchedActorLocalMotionBank=ACTOR_BANK_SHA if actor_local else None,
                baseControllerSHA256=base_sha,trainingVersion=candidate.get("trainingVersion","1.0.0-scene.20"),initialResources=admission,readBytes=total,installed=False,nativePlayed=False)
    (case/"PLACEMENT-ARCHIVE.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(physical,"1988 other members and all archive-order and flag fields verified")
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("project","placement","case"):p.add_argument("--"+key,type=Path,required=True)
    build(**vars(p.parse_args()))
