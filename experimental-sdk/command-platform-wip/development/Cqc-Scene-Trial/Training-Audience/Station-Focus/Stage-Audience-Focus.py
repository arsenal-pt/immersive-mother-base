"""Stage the two audience changes over the reviewed Command 1 package and reopen it using its installer."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import shutil
from uuid import uuid4


VERSION = "1.0.0-scene.21"
PARENT = "c71e0b8e86fa7d13f4c5a812f1dad0e4b1e66ef164d60612e5e4ef0c7724059c"
PARENT_PROOF = "0547df5c0f64414c62759803dad5c3644e34de0deac0d1a53b6687929353def0"
CHANGED = {"mod/nlab/NativeCqcTraining.lua", "mod/nlab/NpcLifeCore.lua"}


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":"))+"\n", encoding="utf-8")


def stage(parent, candidate, acceptance, baseline, output):
    if output.exists():
        raise FileExistsError(output)
    original_receipt = parent/"SCENE-TRIAL-VERIFIED.json"
    assert digest(original_receipt) == PARENT_PROOF and digest(parent/"installer/package-manifest.json") == PARENT
    old=load(original_receipt)
    assert old["version"]=="1.0.0-scene.20" and old["manifestSha256"]==PARENT
    qa=load(acceptance)
    before=load(baseline)
    assert qa["passed"] and before["passed"] and qa["gameplay"] is False
    assert set(qa["cases"])==set(before["cases"])=={"already_watching_1","already_watching_2","late_1","late_2"}
    for key,case in qa["cases"].items():
        assert not case["issues"] and before["cases"][key]["issues"]
        assert case["roleCyclesPerPair"]==2 and case["returned"]==4
        assert case["onlyOneActiveSeconds"]==before["cases"][key]["onlyOneActiveSeconds"]
    driver=runpy.run_path(str(parent/"installer/install.py"))
    engine=driver["load_engine"](parent/"installer/transaction_engine.py")
    _,manifest,original=driver["load_release"](engine,parent)
    assert len(original)==21
    archive=Path(old["archiveFile"])
    dependency=manifest["localDependencies"]["master/0/00.dat"]
    assert old["archiveSHA256"]==dependency["sha256"] and archive.stat().st_size==dependency["bytes"]
    assert digest(archive)==old["archiveSHA256"]
    temp=output.with_name("stage-training-crowd-"+uuid4().hex)
    shutil.copytree(parent,temp)
    for filename,src in [("AUDIENCE-FOCUS.PRIVATE.json",acceptance),("AUDIENCE-FOCUS-BASELINE.PRIVATE.json",baseline)]:
        shutil.copyfile(src,temp/filename)
    for item in manifest["files"]:
        key=item["target"]
        if key in CHANGED:
            name=Path(key).name
            data=(candidate/name).read_bytes()
            signature=hashlib.sha256(data).hexdigest()
            assert before["scripts"][name]==item["sha256"] and signature==qa["scripts"][name]
            assert data!=original[key]
            item.update(size=len(data),sha256=signature)
            (temp/item["source"]).write_bytes(data)
    summary=dict(load(parent/"SCENE-REGRESSION.json"),version=VERSION,parentControllerReceipt=old["controllerReceipt"],
                 audienceFocusReceipt=digest(acceptance),audienceFocusBaseline=digest(baseline),
                 luaSHA256={i["target"]:i["sha256"] for i in manifest["files"]},nativeGameplay=False)
    save(temp/"SCENE-REGRESSION.json",summary)
    runtime=load(parent/"scene-runtime.json")
    runtime.update(version=VERSION,parentManifest=PARENT,files=manifest["files"],nativeAccepted=False,
                   controllerProofSha256=digest(temp/"SCENE-REGRESSION.json"),audienceFocus=digest(acceptance))
    save(temp/"scene-runtime.json",runtime)
    manifest.update(version=VERSION,sourceTreeSha256=digest(temp/"scene-runtime.json"))
    save(temp/"installer/package-manifest.json",manifest)
    (temp/"VERSION").write_text(VERSION+"\n",encoding="utf-8")
    with (temp/"README.md").open("a",encoding="utf-8") as doc:
        doc.write("\nWhen one Command 1 pair returns to duty first, arriving spectators face the remaining pair. Staff already watching turn on their viewing marks. The crowd disperses when training ends and yields to higher-priority duties.\n")
    _,verified,payload=driver["load_release"](engine,temp)
    assert verified==manifest and set(original)==set(payload)
    assert {k for k in original if original[k]!=payload[k]}==CHANGED
    assert manifest["localDependencies"]==load(parent/"installer/package-manifest.json")["localDependencies"]
    for f in ("install.py","transaction_engine.py"):
        assert digest(parent/"installer"/f)==digest(temp/"installer"/f)
    result=dict(old,version=VERSION,status="PRIVATE_COMMAND_TRAINING_CROWD_STAGED",
                parentManifest=PARENT,manifestSha256=digest(temp/"installer/package-manifest.json"),
                controllerReceipt=digest(temp/"SCENE-REGRESSION.json"),controllerSha256=qa["scripts"]["NativeCqcTraining.lua"],
                audienceFocusReceipt=digest(acceptance),audienceFocusBaseline=digest(baseline),
                changedLua=2,unchangedLua=19,archiveReusedFromParent=True,installed=False,nativeAccepted=False)
    save(temp/"SCENE-TRIAL-VERIFIED.json",result)
    temp.rename(output)
    print(VERSION,result["manifestSha256"],"21 scripts reopened, same archive")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("parent","candidate","acceptance","baseline","output"):p.add_argument(k,type=Path)
    stage(**vars(p.parse_args()))
