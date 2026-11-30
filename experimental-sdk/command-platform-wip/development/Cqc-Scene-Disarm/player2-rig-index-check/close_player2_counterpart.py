"""Freeze the exact stock Player2 binding and counterpart pose readback."""
from hashlib import sha256
from pathlib import Path
import json

D=Path(__file__).resolve().parent
P=Path(r"C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e/motherbase-scene-asset-identification-20261118/weapon-handoff-check/stock-counter-pose-check")
B=Path(r"C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e/motherbase-scene-asset-identification-20261118/010040-dd-pair-qualification/soldier2-binding/inverse-controls/forward-oracle")
def pinned(name, expected=None):
    p=Path(name)
    if not p.is_absolute(): p=D/p
    data=p.read_bytes()
    h=sha256(data).hexdigest()
    if expected is not None: assert h==expected,(p,h)
    return {"path":str(p),"bytes":len(data),"sha256":h}

binding=pinned("PLAYER2-STOCK-RIG-BINDING.PRIVATE.json","33458857d8e2649ee1f714b52eea2bb3e8b581559942cc36e5760657b3376dbd")
readback=pinned("PLAYER2-COUNTER-READBACK.PRIVATE.json")
x=json.loads(Path(readback["path"]).read_bytes())
assert (x["rawFrames"],x["bodyChannels"],x["posesThroughTerminal"],x["modelBones"],
        x["frigDrivenBones"],x["ikSolverJobs"],x["helpBoneOps"],x["helperObservableChangedBones"]) == (167,56,168,153,53,4,43,29)
assert x["selectedSamples"][0]["rawFrame"]==0 and x["selectedSamples"][-1]["rawFrame"]==167
assert x["bindingSha"]==binding["sha256"]
assert len(x["selectedSamples"])==15
assert all(len(row["positions"])==len(row["q"])==153 for row in x["selectedSamples"])

result={
    "status":"CLOSED_PLAYER2_STOCK_RIG_NUMERIC_READBACK_PASS",
    "writer":"CLOSED",
    "basis":{
       "outfit":"Stock normal fatigues Snake",
       "playerPartsType":"NORMAL",
       "archiveSource":pinned("ORIGINAL-SNAPSHOT.PRIVATE.json"),
       "stockParts":pinned("fpkd/sna0_main0_def_v00.parts","7ea90d58936f7a0bfa27935c9aed58e6b9fbdd62793c4f7b9a827aea0bfac878"),
       "typedDescriptor":pinned("fpkd/sna0_main0_def_v00.parts.xml"),
       "outfitFpk":pinned("plparts_normal.fpk","0fe61f1021813b8a724d93110eff2c40b1569cd1e693b53d93e717658ccd4cb6"),
       "outfitFpkd":pinned("plparts_normal.fpkd","e21acf4301c648673684b59703878cde1e4d7eb7ca625017459880171283cb98"),
       "model":pinned("sna0_main0_def.fmdl",x["modelSha"]),
       "namedRig":pinned("human_finger.frig",x["frigSha"]),
       "modelSpecificHelpers":pinned("sna0_main0_def.frdv",x["helperSha"]),
       "assetAndBoneBinding":binding,
       "physicalNotes":"Two exact members from the original chunk0.dat by matching saved absolute offsets and ordinals, with matching 32-byte source hash and stat before and after. Outfit bytes and model/helper slices are pinned. The explicit shared rig path is satisfied by the same named stock member in the separate retained d000 FPK. No whole DAT hash or global source walk."
    },
    "pose":{
        "playerResidentBody":pinned(P/"player.gani",x["bodySha"]),
        "readback":readback,
        **{k:x[k] for k in ("rawFrames","bodyChannels","posesThroughTerminal","modelBones","frigDrivenBones",
             "ikSolverJobs","helpBoneOps","helperTypes","helperObservableChangedBones",
             "maxHelperPositionDelta","maxHelperRotationDeg","maxPivotStep")},
        "rawSavedFrames":[sample["rawFrame"] for sample in x["selectedSamples"]],
        "nativeFloorOrHeadingProof":False
    },
    "sameScopePrior":pinned(P/"COUNTER-POSE-CHECK.PRIVATE.json","28f59348fa20a6cf5bd2b9f402b758cd57d40a033ba3ad104d675c1bdc1a2371"),
    "nativeOrSynchronizedDisarmProven":False,
    "propOwnerOrBindingProven":False,
    "humanModelChoiceLimit":"Normal-fatigues Snake is a source-backed Player2 evaluation choice. Other stock outfits and runtime substitutions were not compared.",
    "initialReaderCorrection":"First read refused before copying payloads when it incorrectly expected chunk3-style offset + 32. Read-only selected-row diagnostic confirmed that chunk0 exposes the exact saved absolute offsets. R2 retained all original preflight and hash/length/ordinal checks and uses those offsets directly.",
    "auditFiles":[pinned(n) for n in ("ReadNormalSnakePacks.cs","ReadNormalSnakeIndex.cs",
            "LIVE-SELECTED-INDEX-CHECK.txt","ReadNormalSnakePacksR2.cs","OWNED-PACK-MEMBERS-R2.tsv",
            "prepare_and_verify_original.py","prepare_player_basis.py","PlayerCounterReadback.cs",
            "PlayerCounterReadback.csproj","player2-readback.log")]+[pinned(B/"UPSTREAM-SOURCES.json")],
    "sources":{
       "documentedStockNormalSnake":"https://github.com/TinManTex/InfiniteHeaven/blob/b0bfab4c0cebc7b8945c4efa4481020bedaec696/tpp/gamedir-ih/GameDir/mod/modules/InfPlayerParts.lua#L49-L59",
       "foxTool":"https://github.com/Atvaark/FoxTool/blob/be69b04acfaa26725864de1908e2059e7b923676/FoxTool/Program.cs#L14-L30",
       "bodySolver":"https://github.com/captainzero93/Fox_Parser/blob/e889474b7aa80a2dacc08e2cca6a997baad2f013/MgsvModBldr.Tools.Anim/AnimSkinner.cs",
       "helpBoneSolver":"https://github.com/captainzero93/Fox_Parser/blob/e889474b7aa80a2dacc08e2cca6a997baad2f013/MgsvModBldr.Tools.Anim/FrdvFile.cs",
    },
}
f=D/"PLAYER2-COUNTERPART-CLOSED.PRIVATE.json"
with f.open("x",encoding="utf-8",newline="\n") as out:
    json.dump(result,out,indent=2,allow_nan=False)
    out.write("\n")
print(pinned(f))
print(readback)
print({name:x[name] for name in ("rawFrames","posesThroughTerminal","helpBoneOps","helperTypes","helperObservableChangedBones","maxHelperPositionDelta","maxHelperRotationDeg","maxPivotStep")})
