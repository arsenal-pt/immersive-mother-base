"""Freeze the bounded scene and stock knife-counter source check."""
from collections import defaultdict
import hashlib
import json
from pathlib import Path

root=Path(__file__).resolve().parent
pins={
    "SCENE-WEAPON-EVENTS.PRIVATE.json":"781fb00f5804f68221f97d8901bdddf270a7c7e23275f669b9e2ed81ac8ac7c0",
    "010040-BLADE-MOVE-SAMPLES.PRIVATE.json":"426fd98b8ff6e77835009bcba167abc4958bafbfc312844ef4f5727e5c59827b",
    "STOCK-KNIFE-COUNTER-LEAD-R2.PRIVATE.json":"563d2b972cd24ef66de3948a16bd586e6f61c4a3338062e695c6edc19b675390",
    "STOCK-KNIFE-COUNTER-LEAD.PRIVATE.json":"a499bd9b1e2d3cf2a89a31c85bb059126fd43c03f56034011158468c7d85613e",
}
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
for name,pin in pins.items():
    assert sha(root/name)==pin,name
for name in ("trace_weapon_events.py","compare_blade_move_refs.py","qualify_stock_knife_counter.py",
             "qualify_stock_knife_counter_r2.py"):
    pins[name]=sha(root/name)
ev=json.loads((root/"SCENE-WEAPON-EVENTS.PRIVATE.json").read_bytes())
mv=json.loads((root/"010040-BLADE-MOVE-SAMPLES.PRIVATE.json").read_bytes())
stock=json.loads((root/"STOCK-KNIFE-COUNTER-LEAD-R2.PRIVATE.json").read_bytes())
player=stock["namedPlayerArchives"]["player2_resident"]["lookup"]["player"]
soldier=stock["ordinarySoldier"]["lookup"]["opponent"]

def collect(record):
    groups=defaultdict(list)
    for group in record["events"]["grouped"]:
        for row in group["events"]:
            groups[(group["group"],row["nameHash"])].append(row["rawTimes"])
    return groups
p,s=collect(player),collect(soldier)
overlap=[{"category":g,"eventHash":f"{h:08x}",
          "soldierRawTimesPerRecord":s[g,h],"playerRawTimesPerRecord":p[g,h]}
          for g,h in sorted(s.keys()&p.keys())]

out={
    "status":"CLOSED_BOUNDED_ASSET_SOURCE_CHECK",
    "writer":"CLOSED",
    "qualifiesWeaponHandoff":False,
    "qualifiesSynchronizedOrdinaryDDSDisarm":False,
    "summary":{
        "010040":"Three named blade-model SAND tracks and a knife-effect locator. DD10 mesh hide and the def1 model show share source frame 2487. The independent clean blade and bloody overlay show at 3265 and hide at 8924. Both are in the same sampled position near DD1's root at 3265. Named events and root positions do not identify a receiving hand or transfer of attachment. Some blade commands have opaque remaining arguments.",
        "010060":"One independent HG03 pistol model. Creation at frame 0, visibility flags 0 at frames 0-2, 1 at 695-697, 0 at 3228-3230, deletion at 3693. Ocelot changes a separately named mesh-hash visibility at 3229-3231. 43 consecutive MOVE34-bearing packets cover source samples [660,3240). No decoded pistol-to-DD or actor-to-actor attachment transfer is established.",
        "stockCounter":"The two exact archive members exist in separate player and Soldier2 archives. The Soldier2-side clip has 182 frames and the player-side clip has 167. They share one opaque Normal event hash plus five sound marker hashes, with no shared named alignment event and no verified timing relationship.",
    },
    "sourceClock":"Raw source sample frames. No video-upload offset or native rate inferred.",
    "boundedSceneReads":{
        "010040FreshEventBytes":ev["010040"]["fsmReReadBytes"],
        "010040EventPackets":ev["010040"]["activeEventPackets"],
        "010040FreshMoveBytes":mv["selectedLogicalBytesWithVerifiedRawPacketHeaders"],
        "010060ReusedPacketCount":62,
    },
    "stockMembers":[
        {"logicalPath":record["logicalPath"],"archive":archive["path"],"archiveSha256":archive["sha256"],
         "fullPathCodeHex":record["fullPathCodeHex"],"frames":record["frames"],
         "bodySha256":record["row"]["ganiSha256"],"bodyBytes":record["row"]["ganiBytes"],
         "motionPoint":record["inlineMotionPoint"],
         "events":{k:record["events"][k] for k in ("offset","bytes","sha256")}}
        for record,archive in ((soldier,stock["ordinarySoldier"]),(player,stock["namedPlayerArchives"]["player2_resident"]))
    ],
    "sharedEventHashesWithAllDuplicateRowsRetained":overlap,
    "nextAssetInputs":"Use these two exact stock members, their motion-point and event blocks, and the actual matching character and knife model. Establish actor/prop space and time mapping from synchronized poses before naming a visually confirmed counter pair.",
    "correctionsBeforeAcceptance":[
        "The motion .enchnk is a category table containing event blocks. A flat scene event read is not applicable.",
        "The original strict frame-domain check rejected raw times ending in byte 255. The revised structural read preserves these values without defining their semantics.",
    ],
    "sources":{
        "sand":"https://github.com/kapuragu/FoxEngineTemplates/blob/14e1396e109a81d99f96f6e873663c3a8e28a9ed/sand.bt#L55-L76",
        "eventRecords":"https://github.com/kapuragu/FoxEngineTemplates/blob/14e1396e109a81d99f96f6e873663c3a8e28a9ed/common/anim_common.bt#L357-L424",
        "fox2StoredNames":"https://github.com/Atvaark/FoxTool/blob/be69b04acfaa26725864de1908e2059e7b923676/FoxTool/Fox/FoxStringLookupLiteral.cs#L23-L36",
        "mtar":"https://github.com/mgsvmoddingwiki/mgsvmoddingwiki.github.io/blob/2326cdf753a6fcfefb1867dd66ed97a078d4d114/wiki/MTAR.md",
        "counterDamageLead":"https://github.com/mgsvmoddingwiki/mgsvmoddingwiki.github.io/blob/2326cdf753a6fcfefb1867dd66ed97a078d4d114/wiki/Damage_Tables.md#L116-L118",
        "foxReAssetProvenance":"https://github.com/WannabeCoderLuc/foxre-wiki/blob/f14a8a1575671e483d66a613b9a8d2c2c42d3d72/docs/explain/game-data.md",
    },
    "sha256ByRelativeArtifact":pins,
    "nativeActionOrStage":False,
}
assert len(overlap)==6 and all(x["category"] in ("sd","Normal") for x in overlap)
out_path=root/"DISARM-SOURCE-CHECK.PRIVATE.json"
with out_path.open("x",encoding="utf-8",newline="\n") as f:
    json.dump(out,f,indent=2)
    f.write("\n")
print(sha(out_path))
print(json.dumps(out["stockMembers"],ensure_ascii=True))
