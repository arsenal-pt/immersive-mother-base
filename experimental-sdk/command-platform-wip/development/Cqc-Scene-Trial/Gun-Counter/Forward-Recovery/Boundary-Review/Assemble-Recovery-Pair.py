"""Assemble the private forward recovery pair from the exact body files used in both readbacks."""
from pathlib import Path
import hashlib
import json
import struct
import sys


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned(ref):
    data = Path(ref["path"]).read_bytes()
    if sha(data) != ref["sha256"] or ("bytes" in ref and len(data) != ref["bytes"]):
        raise ValueError(f"Changed body or receipt: {ref['path']}")
    return data


def read_fixture(case):
    proof=json.loads((case/"fixture.json").read_bytes())
    receipt=case/"result/RECOVERY-BOUNDARY-READBACK.PRIVATE.json"
    result=json.loads(pinned({"path":str(receipt),"sha256":proof["readbackSha256"]}))
    return {row["role"]:row for row in result["records"]},proof["readbackSha256"]


def assemble(old, work, destination):
    original = json.loads(pinned({"path":str(old),"sha256":"218a1ad4fa6ae06bba78974e984957d8e2764d783b50b819feea2e762ec10c09"}))
    prior = {Path(x["path"]).name:x for x in original["newPrivateBodies"]}
    fixed, fixed_sha = read_fixture(work/"fixture-1")
    landed, landed_sha = read_fixture(work/"marked-1")
    review_path=work/"GUN-RECOVERY-LANDING-REVIEW.json"
    review_data=review_path.read_bytes()
    review=json.loads(review_data)
    assert review["riseIntervals"] == [203,230]
    assert all(e["MaxMetres"] == 0 and e["MaxDegrees"] == 0 for e in review["all96Seams"])
    result = {}
    files = {}
    for role in ("gun_player","gun_soldier"):
        first = fixed[role]
        selected = landed[role] if role in landed else first
        phases = [("bridge",24,selected["body"])]
        for part, duration in (("a",203),("b",230)):
            ref = (selected["movedRecovery"+part.upper()]["registeredBody"] if role in landed
                   else prior[role+".recovery_"+part+".gani.body"])
            phases.append(("recovery_"+part,duration,ref))
        actor = []
        action = first["source"]["source"]
        data = pinned(action)
        assert struct.unpack_from("<I",data)[0] == 135
        actor.append({"phase":"original_action","intervals":135,"existingPrivateBody":action["path"],"sha256":sha(data)})
        for name, length, ref in phases:
            data = pinned(ref)
            assert struct.unpack_from("<I",data)[0] == length
            output = role+"."+name+".gani.body"
            files[output]=data
            actor.append({"phase":name,"intervals":length,"file":output,"bytes":len(data),"sha256":sha(data)})
        assert sum(x["intervals"] for x in actor)==592
        result[role]=actor
    manifest={
        "schema":"paired-forward-gun-counter-recovery-v2","roles":result,
        "sourceActionIntervals":135,"forwardRecoveryIntervals":457,"samplesPerRole":593,
        "roleEnding":"Both standing after the forward rise. An independently verified forward approach into the opposite opening is required.",
        "sourceMotionUnchanged":True,"commandStationMarksChanged":False,"externalMotion":False,
        "nativePlaybackRateVerified":False,"nativeLoopVerified":False,"weaponTransferVerified":False,
        "acceptance":{"fixedBodyReviewSha256":fixed_sha,"movedBodyReviewSha256":landed_sha,
                      "landingReviewSha256":sha(review_data),"landingReview":str(review_path)}}
    raw=(json.dumps(manifest,indent=2)+"\n").encode()
    files["PAIR-MANIFEST.PRIVATE.json"]=raw
    if destination.exists():
        assert {p.name for p in destination.iterdir()} == set(files)
    else:
        partial=destination.with_name(destination.name+".assembling")
        partial.mkdir()
        for name,data in files.items():
            with (partial/name).open("xb") as out:out.write(data)
        assert all((partial/k).read_bytes()==v for k,v in files.items())
        partial.rename(destination)
    assert all((destination/k).read_bytes()==v for k,v in files.items())
    print(sha(raw),"two original actions bound and six verified recovery bodies",sum(len(x) for k,x in files.items() if k!="PAIR-MANIFEST.PRIVATE.json"),"private bytes")


if __name__=="__main__":
    assemble(*(Path(v).resolve() for v in sys.argv[1:]))
