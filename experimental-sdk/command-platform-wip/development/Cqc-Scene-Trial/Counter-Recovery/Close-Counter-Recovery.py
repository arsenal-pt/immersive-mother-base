"""Close the body and recovery evidence. Ordinary gameplay is a separate release check."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def pin(path):
    return dict(path=path.as_posix(),bytes=path.stat().st_size,sha256=sha(path))


def read(path):
    return json.loads(path.read_bytes())


def boot_screen(path):
    rows={}
    with np.load(path,allow_pickle=False) as f:
        for side,xyz in f.items():
            if xyz.shape[1:]!=(142,3) or not np.isfinite(xyz).all():
                raise ValueError("Unexpected weighted boot geometry")
            y=xyz[:,:,1].min(axis=1)
            rows[side]=dict(poses=len(xyz),minimumMm=float(y.min()*1000),deepestSample=int(y.argmin()),
                            firstLastMm=[float(y[0]*1000),float(y[-1]*1000)],samplesBelow3mm=int((y<-.003).sum()))
    return rows


def main(work,static_folder,bank_folder):
    corrected=work/"actor-helpers"; rise=work/"authored-rise"; vis=work/"forward-recovery-preview"
    tr=read(corrected/"BODY-TRANSFER.PRIVATE.json")
    quality=read(work/"RECOVERY-SCREEN.PRIVATE.json")
    stock=read(work/"mounted-rises/MOUNTED-RECOVERY-SCREEN.PRIVATE.json")
    actions=read(rise/"COUNTER-RISE-ACTIONS.PRIVATE.json")
    timing=read(work/"COUNTER-RISE-INPUT.PRIVATE.json")
    visual=read(vis/"MEDIA.PRIVATE.json")
    if tr["formerPlayerChannels"]["samples"]!=37464 or tr["partnerChannels"]["samples"]!=40824:
        raise ValueError("Both channel comparisons")
    if not all(tr[k]["maxRotation"]==tr[k]["maxPosition"]==0 for k in ["formerPlayerChannels","partnerChannels"]):
        raise ValueError("Bank changed original body keys")
    if [r["helpers"] for r in tr["clips"]]!=[43,27,27] or [r["frames"] for r in tr["clips"]]!=[168,168,183]:
        raise ValueError("Actor-specific helpers or time domains")
    if stock["stockRows"]!=1353 or stock["hits"][0]["Ordinal"]!=42 or stock["hits"][0]["First"]!=0:
        raise ValueError("Matched source")
    if actions["samples"]!=433 or not actions["strictlyForward"] or min(np.diff(timing["sourceTimes"]))<=0:
        raise ValueError("Forward timeline")
    if len(actions["outputs"])!=2 or sum(o["last"]-o["first"] for o in actions["outputs"])!=432:
        raise ValueError("Coverage of recovery")
    for o in actions["outputs"]:
        f=rise/o["file"]
        if sha(f)!=o["sha256"] or f.stat().st_size!=o["bytes"]:raise ValueError("Encoded recovery identity")
    if visual["checkedPoses"]!=616 or visual["ordinaryGameplay"]:raise ValueError("Footage qualification")
    for media_folder,manifest in [(vis,visual["files"]),(work/"counter-preview-final",read(work/"counter-preview-final/MEDIA.PRIVATE.json")["outputs"])]:
        for name,h in manifest.items():
            if sha(media_folder/name)!=h:raise ValueError("Output media identity")
    case=static_folder/"CLOSED-COUNTER-PAIRING.PRIVATE.json"
    helper=static_folder/"DDS3-FRDV-INDEX-ADDENDUM.PRIVATE.json"
    if sha(case)!="49366655cb0723e4d30c69ca8d36d6ae2d12530e17bf4e73c6738768d4230375" or sha(helper)!="18efd348f6c80f6d3e9a77fa1c336be38d74190ecc5d6d13a89034c63094a072":
        raise ValueError("Independent stock attachment and actor model records")
    bank_manifest=bank_folder/"COUNTER-BANK.PRIVATE.json"
    bank=read(bank_manifest)
    if bank["status"]!="VERIFIED_PRIVATE_COUNTER_BODY_BANK" or bank["finalEntries"]!=1382 or bank["priorEntries"]!=1378:
        raise ValueError("Cumulative counter body bank")
    if bank["nativeInstalled"] or bank["actionDispatched"] or not bank["previousMembersAndSidecarsExact"] or len(bank["newMotions"])!=4:
        raise ValueError("Archive staging scope")
    if sha(Path(bank["fpkPath"]))!=bank["fpkSha256"] or bank["unrelatedFpkMembers"]!=9:
        raise ValueError("Physical bank and retained members")
    rel=lambda x:pin(work/x)
    files=[rel(s) for s in ["actor-helpers/BODY-TRANSFER.PRIVATE.json","RECOVERY-SCREEN.PRIVATE.json",
           "mounted-rises/MOUNTED-RECOVERY-SCREEN.PRIVATE.json","COUNTER-RISE-INPUT.PRIVATE.json",
           "authored-rise/COUNTER-RISE-ACTIONS.PRIVATE.json","forward-recovery-preview/VISUAL-POSES.PRIVATE.json",
           "forward-recovery-preview/MEDIA.PRIVATE.json","counter-preview-final/MEDIA.PRIVATE.json"]]
    files.extend(pin(rise/o["file"]) for o in actions["outputs"])
    boots={name:boot_screen(work/"counter-with-dd-helpers"/name/"BOOTS.PRIVATE.npz") for name in ["new-dd-counter","stock-dd-counterpart"]}
    boots["fallThroughForwardGetUp"]=boot_screen(vis/"fall-and-getup/BOOTS.PRIVATE.npz")
    rec=dict(scope="Transfer of stock counter to DDS3 and forward recovery from stock fall; private offline animation evidence.",
             testedBody=quality["ddBody"],matchingPrimary=quality["drivenBoneTransfer"],stockCounterparts=tr["clips"],
             recoverySource=stock["hits"][0],stockTestCounts=dict(entries=stock["stockRows"],lowToUprightCandidates=len(stock["hits"]),
             failed=len(stock["errors"]),excluded=stock["excluded"]),sourceRecoverySamples=433,phaseCut=actions["cut"],
             floorToRecovery=actions["floorJoin"],floorToRecoveryLandmarks=actions["floorCore"],
             phaseJoin=actions["sectionJoin"],targetBodyReadback=actions["fitAll"],quarterFrameReadback=actions["fractionalAll"],
             privateMotionBank=pin(bank_manifest),privateFpkSHA256=bank["fpkSha256"],weightedBootReview=boots,knownSocketEvidence=pin(case),ownedSoldierDeformation=pin(helper),inputsAndOutputs=files,
             ordinaryGameplay=False,sharedAttackTimelineVerified=False,visibleWeaponHandoffVerified=False,
             repeatedBothPairsNative=False,requiresFloorAndReciprocalWalkReview=True,externalGameAssetsUsed=False)
    with (work/"COUNTER-BODY-AND-RISE.PRIVATE.json").open("x",encoding="utf8") as stream:
        json.dump(rec,stream,indent=2,allow_nan=False)
    print("Private counter recovery receipt",sha(work/"COUNTER-BODY-AND-RISE.PRIVATE.json"))


if __name__=="__main__":
    main(*(Path(x).resolve() for x in sys.argv[1:]))
