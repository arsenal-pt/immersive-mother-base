"""Add the reviewed shift package to the existing game-camera observer."""
from pathlib import Path
import argparse
import hashlib
import json
import runpy

OLD_OBSERVER = "9e5c9d2afc06906fb004321dfdceae60749c55b2ec92c8ba4d027e42dda77d32"
MANIFEST = "8a3005374cf8bb332e3dd5c9617b52ddc6285d2ee75a1fe5cbcfa9ab828503ca"
VERSION = "1.0.0-scene.18"

def sha(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source,"sha256").hexdigest()
def emit(path,data):
    if path.exists():
        if path.read_bytes()!=data:
            raise ValueError("Existing observer file differs at "+str(path))
    else:
        with path.open("xb") as stream:
            stream.write(data)

def prepare(parent,package,destination):
    original=parent/"Observe-Training.py"
    assert sha(original)==OLD_OBSERVER
    manifest=package/"installer/package-manifest.json"
    report_file=package/"SCENE-TRIAL-VERIFIED.json"
    report=json.loads(report_file.read_bytes())
    assert report["version"]==VERSION and sha(manifest)==report["manifestSha256"]==MANIFEST
    code=original.read_text(encoding="utf-8")
    entry = {
        "case":"E:/MGSV Modding/Private-Trials/sc18shiftplay-20261119",
        "status":report["status"],"manifest":MANIFEST,"controller":report["controllerReceipt"],
        "proof":sha(report_file),"armControllerVersion":report["nativeControllerVersion"],
        "shiftReceipt":report["shiftTrainingReceipt"],
    }
    table=[f'    "{VERSION}": {{']
    for name,value in entry.items():
        literal=repr(value) if name!="case" else "Path("+repr(value)+")"
        table.append("        "+repr(name)+": "+literal+",")
    table.append("    },")
    assert code.count("PACKAGES = {")==1
    code=code.replace("PACKAGES = {","PACKAGES = {\n"+"\n".join(table))
    a='"1.0.0-scene.16", "1.0.0-scene.17")'
    assert code.count(a)>=8
    code=code.replace(a,'"1.0.0-scene.16", "1.0.0-scene.17", "1.0.0-scene.18")')
    code=code.replace('if manifest["version"] == "1.0.0-scene.17":','if manifest["version"] in ("1.0.0-scene.17","1.0.0-scene.18"):')
    code=code.replace('and version != "1.0.0-scene.17":','and version not in ("1.0.0-scene.17","1.0.0-scene.18"):')
    code=code.replace('Arm-check cycles require the exact scene.17 package','Arm-check cycles require a reviewed arm-check package')
    needle="    controller = json.loads(proof_file.read_bytes())"
    assert code.count(needle)==1
    code=code.replace(needle,'''    if manifest["version"] == "1.0.0-scene.18":
        if sha(package/"SHIFT-TRAINING.PRIVATE.json") != profile["shiftReceipt"] or receipt["shiftTrainingReceipt"] != profile["shiftReceipt"]:
            raise ValueError("Shift training evidence differs")
'''+needle)
    marker="    token = uuid.uuid4().hex"
    assert code.count(marker)==1
    code=code.replace(marker,'''    if version == "1.0.0-scene.18":
        context += 'assert(c.shiftTraining and c.shiftTraining.mode=="off","finish the armed shift before a manual rehearsal")\\n'
'''+marker)
    target=destination/"Observe-Training.py"
    compile(code,str(target),"exec")
    destination.mkdir(parents=True,exist_ok=True)
    support=("Review-Arm-Cycle-Session.py","Review-Counter-Session.py","Review-Kick-Session.py",
             "Review-Walked-Punch-Session.py","KICK-HANDOFF-MARKS.PRIVATE.json")
    for name in support:
        emit(destination/name,(parent/name).read_bytes())
    emit(target,code.encode())
    observer=runpy.run_path(str(target))
    assert observer["check_payload"](package,package/"core/GameDir",Path(report["archiveFile"]))==report
    for scene in ("arm_check_cycle","punch_counter","kick_cycle","grounded_counter"):
        review=observer["terminal_reviewer"](scene,report["nativeControllerVersion"],destination/support[-1])
        assert callable(review)
    result={"version":VERSION,"stagedPayloadChecked":True,"liveInstallChecked":False,"nativeGameplay":False,
            "observerSHA256":sha(target),"manifestSHA256":MANIFEST,"stagedReportSHA256":sha(report_file),
            "supportSHA256":{name:sha(destination/name) for name in support}}
    emit(destination/"OBSERVER-READY.PRIVATE.json",json.dumps(result,indent=2).encode())
    print(VERSION,sha(target),"four terminal reviewers ready")

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("parent","package","destination"):
        parser.add_argument(name,type=Path)
    prepare(**vars(parser.parse_args()))
