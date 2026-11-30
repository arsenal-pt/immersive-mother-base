"""Offline rejection checks against the actual previous package; no native action."""
from pathlib import Path
import hashlib
import json
import runpy

HERE=Path(__file__).resolve().parent
PRIVATE=HERE.parent
for name in ("Prepare-Arm-Check-Trial.py","Review-Arm-Cycle-Session.py"):
    path=HERE/name
    compile(path.read_text(encoding="utf-8"),str(path),"exec")
prepare=runpy.run_path(str(HERE/"Prepare-Arm-Check-Trial.py"))["prepare"]
prior=PRIVATE/"imb-ordinary-return-20261119/native-handoff"
package=prior.parent/"scene.16"
proof=package/"SCENE-TRIAL-VERIFIED.json"
proof_sha=hashlib.sha256(proof.read_bytes()).hexdigest()
reviewer=HERE/"Review-Arm-Cycle-Session.py"
reviewer_sha=hashlib.sha256(reviewer.read_bytes()).hexdigest()
tests=[]
for name,directory,expected in (
    ("actual_previous_stage",HERE/"rejected-old-stage","Exact reviewed scene.17 stage"),
    ("existing_work_directory",HERE,"Fresh private working output"),
    ("output_outside_private_root",PRIVATE.parent/"rejected-arm-output","Fresh private working output"),
):
    existed=directory.exists()
    try:
        prepare(prior,package,directory,proof_sha,reviewer,reviewer_sha)
    except ValueError as error:
        assert expected in str(error),str(error)
        assert directory.exists()==existed
        tests.append(dict(name=name,passed=True,error=str(error),outputCreated=False))
    else:
        raise AssertionError("Invalid preparation admission accepted: "+name)
result=dict(status="PASS_OFFLINE_PREPARATION_ADMISSION",checks=tests,
            syntaxChecked=["Prepare-Arm-Check-Trial.py","Review-Arm-Cycle-Session.py"],
            actualPreviousStageSHA256=proof_sha,gameOrProcessAccess=False,
            nativeActionCalled=False,installed=False,completeArmTerminalValidator=False)
path=HERE/"PREPARATION-ADMISSION-QA.PRIVATE.json"
with path.open("x",encoding="utf-8",newline="\n") as stream:
    stream.write(json.dumps(result,indent=2)+"\n")
data=path.read_bytes()
print(json.dumps(dict(path=str(path),bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),
                      checks=len(tests),status=result["status"]),indent=2))

