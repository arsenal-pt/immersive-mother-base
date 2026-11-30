"""Pack ten measured, zero-entry actions for a Command counter drill."""
from pathlib import Path
import argparse
import hashlib
import json
import runpy


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def need(condition,message):
    if not condition:
        raise ValueError(message)


def pack(parent, phase_folder, fk_pin, toolset, output):
    shared=runpy.run_path(str(Path(__file__).with_name("Pack-Counter-Station-Motions.py")))
    need(digest(parent)=="c399ecb2e1df1a61b852a72ea5699d6970c94c9db7d2d60a4cf6714f8b170eed","Parent phase bank receipt")
    previous=json.loads(parent.read_bytes())
    source=Path(previous["fpkPath"])
    need(previous["finalEntries"]==1393 and previous["status"]=="VERIFIED_PRIVATE_COUNTER_STATION_BANK" and
         digest(source)==previous["fpkSha256"]=="bac03929ca81e992e4f1f0e3ec19476c65bebe3002351e15eeca24d7d905da4f",
         "Physical cumulative Soldier2 parent")
    coordinates=phase_folder/"PACKED-LOCAL-COORDINATES.PRIVATE.json"
    need(digest(coordinates)=="71b5d1146fba5d4d82c542b94a470b520b0e3d8f6a686ff174eb1397a937f52f", "Qualified section-local files")
    result=json.loads(coordinates.read_bytes())
    fk_file=phase_folder/"fk/REOPENED-PHASE-SKELETONS.PRIVATE.json"
    need(digest(fk_file)==fk_pin,"Reviewed physical pose check")
    fk=json.loads(fk_file.read_bytes())
    need(fk["verifiedBones"]==96 and fk["weightedVerticesPerSole"]==142 and
         fk["worstRestoredBoneMm"]<1 and fk["worstWeightedSoleMm"]<1 and fk["worstRestoredOrientationDegrees"]<.15 and
         fk["worstHorizontalEntryMm"]<.001 and fk["roleSwapMaxBoneMm"]<.1 and fk["largestActionJoinMm"]<2,
         "Reopened bodies must retain the measured poses, soles and joins")
    durations=dict(counter=185,watch_a=203,watch_b=230,step_lead=96,ready_lead=6,
                   fall=185,recover_a=203,recover_b=230,step_partner=96,ready_partner=6)
    proof={a["name"]:a for a in fk["results"]}
    need(result["frameKind"]=="section" and len(result["results"])==len(proof)==len(durations),
         "Full role and phase set")
    aliases={}
    for row in result["results"]:
        name=row["name"]
        need(name.startswith("ddwalk_") and row["intervals"]==durations[name.removeprefix("ddwalk_")],
             "Expected scored action with its original duration")
        need(row["sha256"]==proof[name]["sha256"] and proof[name]["entryHorizontalMm"]<.001 and
             abs(proof[name]["entryYawDegrees"])<.01, "Matched first root and phase facing")
        file=phase_folder / (name+".gani.body")
        need(file.name==row["file"] and digest(file)==row["sha256"] and file.stat().st_size==row["bytes"],
             "Original offline tested bytes")
        key="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_"+name+".gani"
        aliases[key]=dict(path=file,sha256=row["sha256"],size=row["bytes"])
    need(len(aliases)==10,"Unique participant-local paths")
    shared["pack_reviewed"](previous,source,aliases,toolset,output,"LOCAL-PHASE-BANK.PRIVATE.json",
        "VERIFIED_PRIVATE_ZERO_ENTRY_COUNTER_BANK",
        dict(coordinates=coordinates.as_posix(),coordinateHash=digest(coordinates),reopenedFk=fk_file.as_posix(),
             fkHash=fk_pin,phaseIntervals=[185,203,230,96],entryHoldIntervals=6,zeroSectionEntries=10,
             nativeTimingProven=False,visiblePropTransferProven=False))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("parent","phase_folder","fk_pin","toolset","output"):
        parser.add_argument(key,type=str if key=="fk_pin" else Path)
    pack(**vars(parser.parse_args()))
