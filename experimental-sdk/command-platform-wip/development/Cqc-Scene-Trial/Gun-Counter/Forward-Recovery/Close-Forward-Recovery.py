"""Seal this R1 prototype and its actual limits. Do not modify this directory afterward."""
from pathlib import Path
import datetime
import hashlib
import json

CASE=Path(__file__).resolve().parent
N=CASE.parent.parent

def info(path):
    data=path.read_bytes()
    return {"path":str(path),"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}

def save(path,value):
    with path.open("x",encoding="utf-8") as stream:
        json.dump(value,stream,indent=2)
        stream.write("\n")

def main():
    assert not (CASE/"WRITER-ACK.PRIVATE.json").exists()
    readback=CASE/"bridge-r1/RECOVERY-BRIDGE-READBACK.PRIVATE.json"
    cfg=json.loads((CASE/"BRIDGE-INPUTS.PRIVATE.json").read_bytes())
    data=json.loads(readback.read_bytes())
    source_rows=list(cfg["inputs"].values())+cfg["clips"]
    after=[]
    for row in source_rows:
        actual=info(Path(row["path"]))
        assert actual["sha256"]==row["sha256"]
        after.append(actual)
    proposal_path=CASE/"NEXT-FORWARD-APPROACH.PRIVATE.json"
    proposal=json.loads(proposal_path.read_bytes())
    proposal["proposedFiniteBudget"]["roundIntervals"]=135+24+203+230+96
    proposal["proposedFiniteBudget"]["twoAlternatingRoundIntervals"]=2*(135+24+203+230+96)
    proposal["proposedFiniteBudget"]["fourRoundPreviewSeconds"]=4*(135+24+203+230+96)/30
    proposal["proposedFiniteBudget"]["nominalMarginBelowHistorical96SecondClassSeconds"]=96-4*(135+24+203+230+96)/30
    proposal["correction"]="Prior1424 total mixed a120-frame option into the96-frame proposal. Correct count1376 for two rounds; all endpoint measurements unchanged."
    proposal["scope"]["lastSwing"]="Soldier2 entry left shoe is already raised and moving. End the last approach swing at its exact midair pose with measured incoming velocity; right support pivot remains. Do not use the old both-feet-settled ending unchanged."
    proposal["scope"]["velocity"]="Use actual quarter-frame source tangents for foot/hand goals. A position-only interpolation does not qualify."
    save(CASE/"NEXT-FORWARD-APPROACH-R2.PRIVATE.json",proposal)
    original=(CASE/"Plan-Forward-Gun-Approach.py").read_text(encoding="utf-8")
    fixed=original.replace('"twoAlternatingRoundIntervals":1424','"roundIntervals":688,"twoAlternatingRoundIntervals":1376')
    assert fixed!=original
    with (CASE/"Plan-Forward-Gun-Approach-r2.py").open("x",encoding="utf-8") as stream:
        stream.write(fixed)
    sources=[
        {"name":"MGSV Modding Wiki GANI","revision":"2326cdf753a6fcfefb1867dd66ed97a078d4d114","url":"https://github.com/mgsvmoddingwiki/mgsvmoddingwiki.github.io/blob/2326cdf753a6fcfefb1867dd66ed97a078d4d114/wiki/GANI.md","scope":"Container/animation identity; not a pose or gameplay oracle"},
        {"name":"MGSV Modding Wiki MTAR","revision":"2326cdf753a6fcfefb1867dd66ed97a078d4d114","url":"https://github.com/mgsvmoddingwiki/mgsvmoddingwiki.github.io/blob/2326cdf753a6fcfefb1867dd66ed97a078d4d114/wiki/MTAR.md","scope":"Type2 body/layout/sidecar distinction"},
        {"name":"FoxRE verification","revision":"f14a8a1575671e483d66a613b9a8d2c2c42d3d72","url":"https://github.com/WannabeCoderLuc/foxre-wiki/blob/f14a8a1575671e483d66a613b9a8d2c2c42d3d72/docs/explain/verification.md","scope":"Distinguish roundtrip/data/inference/native evidence; not local GANI rig validation"},
        {"name":"mctrollin Fox Engine MTAR Tools","revision":"7fa90e589349ad4ba87102f0061a8d8d343a8bf4","url":"https://github.com/mctrollin/fox_engine_mtar_tools_blender/blob/7fa90e589349ad4ba87102f0061a8d8d343a8bf4/README.md","scope":"Rig mapping and lossy re-export limits; addon not executed"},
        {"name":"captainzero93 Fox_Parser","revision":"e889474b7aa80a2dacc08e2cca6a997baad2f013","url":"https://github.com/captainzero93/Fox_Parser/blob/e889474b7aa80a2dacc08e2cca6a997baad2f013/MgsvModBldr.Tools.Anim/AnimBitReader.cs","scope":"Retained decoder baseline; local reviewed source hashes are in COPIED-SOLVER-SOURCES"},
        {"name":"Retained scene mapping","pin":"TppMbFreeDemo.lua b0bfab4c (existing project source identity)","path":str(N.parent),"scope":"010040/010060 source context, not used as evidence of this gun action's original controller or prop ownership"}]
    sources[-1]["path"]="G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/motherbase-native/Scene-Training-Sources.md"
    save(CASE/"SOURCE-CITATIONS.PRIVATE.json",sources)
    bodies=[phase["body"] for role in data["records"] for phase in role["phases"] if phase["body"]]
    authored_names=["GunForwardRecovery.cs","Build-Gun-Forward-Recovery.py","Measure-Forward-Recovery-r2.py",
        "Render-Forward-Recovery.py","Plan-Forward-Gun-Approach-r2.py","Close-Forward-Recovery.py"]
    authored=[info(CASE/name) for name in authored_names]
    preview=CASE/"preview-r1/PREVIEW.PRIVATE.json"
    receipt={
        "schema":"closed-forward-gun-recovery-prototype-v1",
        "status":"R1_RECOVERY_PROTOTYPE_CLOSED_CYCLIC_ENTRY_AND_SOURCE_FOOTING_OPEN",
        "closedUtc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "readback":info(readback),"measurements":info(CASE/"FORWARD-RECOVERY-MEASUREMENTS.PRIVATE.json"),
        "preview":info(preview),"nextApproachProposal":info(CASE/"NEXT-FORWARD-APPROACH-R2.PRIVATE.json"),
        "authored":authored,"newPrivateBodies":bodies,"originalInputsAfter":after,
        "sourceCitations":info(CASE/"SOURCE-CITATIONS.PRIVATE.json"),
        "geometry":{"all96BoneJoinErrorMetres":0,"all96BoneJoinErrorDegrees":0,
            "independentWeightedSkinAgreementMm":[0.000209126385932666,0.00042655199561810733],
            "bridgeMaximumSoleXZTravelMm":{"standing":[2.546720877554519,.4777912699626829],"fallen":[.21772937115208948,.25341823053430557]},
            "bridgePelvisXZTravelMm":{"standing":.009291447567844497,"fallen":0},
            "bridgePelvisYawRangeDegrees":{"standing":.06386489576665116,"fallen":0}},
        "clocks":{"originalSourceIntervals":135,"newAuthoredBridgeIntervals":24,"retainedRecoveryIntervals":433,
            "inclusivePoses":593,"chosenPreviewFPS":30,"sourceActionBytesUnchanged":True,
            "allNewBodiesPositiveOneFrameKeyDeltas":True,"nativePlaybackRateProved":False},
        "qualification":{"poseContinuousRecoveryPrototype":True,"velocityContinuous":False,
            "wholeSourceFloorQualified":False,"repeatedRoleCycleQualified":False,"weaponTransferProved":False,
            "nativeGameplay":False,"bankRegistered":False,"runtimeChanged":False},
        "limits":["Source action shoe clearances remain−20.97/−18.30mm standing and−21.83/−47.81mm fallen against source y0. Neutral/watch uses about−1.5mm.",
            "Post-action rise reaches supported-looking standing poses; shoe geometry alone does not establish forces, hand/knee support or full triangle collision freedom.",
            "R1 bridge secant wrist-velocity changes reach118mm/s at assumed30FPS. No C1 smoothness claim.",
            "Next Soldier2 entry still needs an authored guard/step transition; left foot is already moving at its frame0. Direct cyclic splice fails.",
            "Native floor height, nav-anchor handling, original paired action clock and prop ownership remain unknown.",
            "Reviewed ten saved two-view mesh frames; full593-frame MP4 redecoded. No claim of live or full subjective continuous-motion acceptance."],
        "history":["November20 attempted pack left no code/worker receipts; resumed inventory found no output to qualify.",
            "Resumed embedded-source command exceeded Windows command-line length206 before process creation.",
            "MeasurementR1 NumPy axis-index failure retained; r2 only fixes coordinate-axis selection, no solver rerun.",
            "ProposalR1 total1424 corrected to1376 for96-frame returns; endpoint data unchanged.",
            "An optional rg lookup after proposal generation failed shell quoting; no new TppMbFreeDemo source was read.",
            ".NET build stdout reports HTTPS development-certificate installation during first run; preserved, no host inspection or cleanup taken."],
        "worker":{"compileExit":0,"readbackExit":0,"renderExit":0,"heavyWorkFinished":True,
            "noFurtherHeavyWorkBeforeRootReleasesSlot":True}}
    save(CASE/"CLOSED-FORWARD-RECOVERY.PRIVATE.json",receipt)
    text=("R1 supplies six reopened private bridge/recovery bodies and a two-view ordinary-DD preview. "
        "It preserves the original135-interval action, adds a24-interval authored bridge, then433 retained forward rise/watch intervals. "
        "All96 solved bones join exactly at the three cuts. The whole-clip rigid registration was independently checked before encoding; it is not an engine translation command.\n\n"
        "Bridge shoes travel at most2.547mm in XZ and pelvis position remains effectively fixed. "
        "The original action's source-plane shoe intersections remain unchanged. R1 is pose-continuous, not velocity-continuous or cyclically qualified. "
        "The next opening still requires a support-step/guard transition, especially its already-moving left foot; see NEXT-FORWARD-APPROACH-R2.PRIVATE.json. "
        "The historical96-second class would have only4.267s nominal update margin after four688-interval rounds at the chosen30FPS; no native deadline is changed or acceptance claimed.\n\n"
        "Preview: preview-r1/Gun-counter-forward-recovery-titled.mp4 and Gun-counter-forward-recovery.gif. "
        "Full physical body paths/hashes and minimal authored source list are in CLOSED-FORWARD-RECOVERY.PRIVATE.json. "
        "Game-derived clips, rig buffers and media stay private. Root owns integration, native proof and canonical saves.\n\n"
        "Sources: SOURCE-CITATIONS.PRIVATE.json links pinned wiki2326cdf7, FoxREf14a8a15, Blender-tool docs7fa90e58 and decoder baselinee889474b. "
        "Each has a stated reference scope; local FK/packing measurements remain separate. Originals are hash-verified unchanged.\n")
    with (CASE/"HANDOFF.md").open("x",encoding="utf-8") as stream:
        stream.write(text)
    manifest_files=[path for path in CASE.iterdir() if path.is_file() and path.name not in ("SOURCE-MANIFEST.PRIVATE.json","WRITER-ACK.PRIVATE.json")]
    save(CASE/"SOURCE-MANIFEST.PRIVATE.json",{"files":[info(path) for path in sorted(manifest_files)],"privateBodies":bodies})
    save(CASE/"WRITER-ACK.PRIVATE.json",{
        "writerClosed":True,"noFurtherWrites":True,"directory":str(CASE),
        "closure":info(CASE/"CLOSED-FORWARD-RECOVERY.PRIVATE.json"),
        "manifest":info(CASE/"SOURCE-MANIFEST.PRIVATE.json"),"handoff":info(CASE/"HANDOFF.md"),
        "heavyWorkFinished":True,"nativeGame":False})
    print(json.dumps({"closure":info(CASE/"CLOSED-FORWARD-RECOVERY.PRIVATE.json"),
        "ack":info(CASE/"WRITER-ACK.PRIVATE.json"),"bodies":bodies},indent=2))
if __name__=="__main__":
    main()
