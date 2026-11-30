"""Prepare the existing reversible native trial driver for the staged shift controller."""
import argparse
import hashlib
import json
from pathlib import Path

PRIOR_DRIVER = "f46613d5c597402836e6814e91d9a66a01aa59ce2b83e9978fd8ab910ade96ea"
PRIOR_REPORT = "8ce5b7036b4436fcbc4e033b0cefd36ef4f02e44f027c90b92fd777685b5e959"
PRIOR_MANIFEST = "6bf6b9ce347e314be734d22e4c92b2c46fcff8cbfbc9fd8705ec2e76d51423ac"

def sha(data):
    return hashlib.sha256(data).hexdigest()

def prepare(parent_file, package, output):
    original = parent_file.read_bytes()
    assert sha(original) == PRIOR_DRIVER
    report_bytes = (package/"SCENE-TRIAL-VERIFIED.json").read_bytes()
    report = json.loads(report_bytes)
    manifest_sha = sha((package/"installer/package-manifest.json").read_bytes())
    assert report["status"] == "PRIVATE_FOUR_DRILL_SHIFT_STAGED"
    assert report["version"] == "1.0.0-scene.18" and report["parentManifest"] == PRIOR_MANIFEST
    assert report["manifestSha256"] == manifest_sha and report["archiveReusedFromParent"] is True
    assert sha((package/"SHIFT-TRAINING.PRIVATE.json").read_bytes()) == report["shiftTrainingReceipt"]
    source = original.decode("utf-8")
    def replace(before, after):
        nonlocal source
        if source.count(before) != 1:
            raise ValueError("Unexpected launcher source for " + before)
        source = source.replace(before,after)
    replace("private Command 1 arm-check, kick, punch and grounded-counter trial",
            "private Command 1 four-drill shift trial")
    replace("Private-Trials/sc17armplay-20261119", "Private-Trials/sc18shiftplay-20261119")
    old = (parent_file.parent.parent/"scene.17").resolve().as_posix()
    replace("PACKAGE = Path("+repr(old)+")","PACKAGE = Path("+repr(package.resolve().as_posix())+")")
    replace('PROOF_SHA = "'+PRIOR_REPORT+'"','PROOF_SHA = "'+sha(report_bytes)+'"')
    replace('MANIFEST_SHA = "'+PRIOR_MANIFEST+'"','MANIFEST_SHA = "'+manifest_sha+'"')
    replace('"PRIVATE_TRAINING_ARM_CHECK_STAGED"','"PRIVATE_FOUR_DRILL_SHIFT_STAGED"')
    replace('report["unchangedLua"] == 18 and report["changedLua"] == 3 and report["archiveReusedFromParent"] is False',
            'report["unchangedLua"] == 19 and report["changedLua"] == 2 and report["archiveReusedFromParent"] is True')
    replace('The reviewed footwork package is required.','The reviewed shift training package is required.')
    anchor = "    read(PACKAGE / 'ARM-BANKS.PRIVATE.json'"
    replace(anchor, '    read(PACKAGE / "SHIFT-TRAINING.PRIVATE.json",report["shiftTrainingReceipt"])\n' + anchor)
    replace('"1.0.0-scene.17"','"1.0.0-scene.18"')
    compile(source,str(output),"exec")
    output.parent.mkdir(parents=True,exist_ok=True)
    data = source.encode("utf-8")
    if output.exists():
        assert output.read_bytes()==data
    else:
        output.write_bytes(data)
    print(output,sha(data))

if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("parent_file","package","output"):
        parser.add_argument(name,type=Path)
    prepare(**vars(parser.parse_args()))
