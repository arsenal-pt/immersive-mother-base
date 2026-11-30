"""Verify the owned Side Op 151 n0000 linkage without executing game Lua."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
SOURCE = Path(r"C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e/command-target-q42010-physical")
LIB = Path(r"G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/motherbase-native/private/outdoor-rest/refine_check/00_dat/Assets/tpp/script/lib")
QUEST_BASE = "/Assets/tpp/level/mission2/quest/mtbs/Command"
BOARD_BASE = "/Assets/tpp/parts/environ/object/mother_base/board/mtbs_bord001"
MODEL_BASE = "/Assets/tpp/environ/object/mother_base/board/mtbs_bord001/scenes"
DATASET = QUEST_BASE + "/quest_q42010.fox2"
LOCATOR = "mtbs_bord001_vrtn003_ev_gim_n0000|srt_mtbs_bord001_vrtn003_ev"
FAMILY = "mtbs_bord001_vrtn003_ev_gim_i0000|TppPermanentGimmick_mtbs_bord001_vrtn003_ev"

def digest(data):
    return hashlib.sha256(data).hexdigest()

def verify_bytes(path, pin):
    data = path.read_bytes()
    if digest(data) != pin:
        raise ValueError(f"Hash drift: {path}")
    return data

def artifact(path):
    data = path.read_bytes()
    return {"path": str(path), "bytes": len(data), "sha256": digest(data)}

def read_entity(path, class_name):
    entity, = ET.parse(path).findall(f".//entity[@class='{class_name}']")
    return entity, {p.attrib["name"]: list(p) for p in entity.findall("./staticProperties/property")}

def scalar(props, key):
    item, = props[key]
    return item.text

def lines(data, first, last):
    return "\n".join(data.decode("utf-8-sig").splitlines()[first-1:last])

fpkd = verify_bytes(SOURCE / "quest_q42010.fpkd", "9de507c5d03a1926e54e4d4b781abbca77704306149f1b0bfbcf868266795285")
assert len(fpkd) == 20832
pack_fox = verify_bytes(SOURCE / "fpkd/quest_q42010.fox2", "d6c86a00151dac604556b20d22650d98ddf4830fac8652d71806f0df7888aad1")
assert pack_fox == fpkd[2144:2144+2256]
for name, start, size, pin in [
    ("board.parts", 4400, 3280, "6e00e47ad22a4bafa93c723bffe56327aa42176f0d04f686e35f047a0989bdd4"),
    ("board.tgt", 7680, 1712, "970836b1dcbbc4af9a805d3dca35dae9995c6e6811aa0fffe4771d9889fc5076"),
]:
    data = verify_bytes(ROOT / name, pin)
    assert data == fpkd[start:start+size]
stored_lua = fpkd[9392:9392+11430]
assert stored_lua[0] == 0x1b and digest(stored_lua) == "901b6449a385b760555194203b5ef8bb9fe106d3d9706b1e38842ebc2d6b5c8b"
lua = verify_bytes(ROOT / "quest_q42010.decoded.lua", "b9899d8418e615ee1d7b89a8473a14bb445ea8802edfdf5569af86a66e4264dd")
assert len(lua) == 11428

# The lower-case basename's eight initial XOR bytes must stay consistent
# throughout the owned script. GzsTool supplied the plaintext independently.
reconstructed = bytearray()
for i, value in enumerate(lua + b"\0"):
    seed_index = i % 8
    previous = (stored_lua[1+seed_index] ^ lua[seed_index]) if i < 8 else lua[i-8]
    reconstructed.append(value ^ previous)
assert b"\x1b" + reconstructed == stored_lua

mark = re.compile(r'locatorName\s*=\s*"([^"]+)"\s*,\s*dataSetName\s*=\s*"([^"]+)"\s*,\s*setIndex\s*=\s*(\d+)')
locators = mark.findall(lua.decode("ascii"))
assert len(locators) == 35 and len({name for name, _, _ in locators}) == 35
assert {dataset for _, dataset, _ in locators} == {DATASET}
assert locators[0] == (LOCATOR, DATASET, "0")
hit = lines(lua, 374, 385)
assert 'msg = "BreakGimmick"' in hit
assert "function( gameObjectId, locatorNameHash, dataSetNameHash )" in hit
assert "CheckQuestAllTarget( this.QUEST_TABLE.questType, locatorNameHash )" in hit
assert hit.count("gameObjectId") == hit.count("dataSetNameHash") == 1
assert "ClearWithSave( isClearType )" in hit

lba_path = SOURCE / "fpk/mtbs_bord001_vrtn003_ev_q42010.lba"
lba = verify_bytes(lba_path, "c07f42f5de53f8cb756c98b8b92c55d9473c8af7c7ede541a125c513c576d982")
count, kind = struct.unpack_from("<II", lba)
assert (count, kind, len(lba)) == (35, 2, 1416)
p = struct.unpack_from("<3f", lba, 16)
q = struct.unpack_from("<4f", lba, 32)
hash_offset = 16 + 32 * count
locator_hash, dataset_hash = struct.unpack_from("<II", lba, hash_offset)
assert (locator_hash, dataset_hash) == (0xc817711b, 0xde55259e)
assert q == (0.0, 1.0, 0.0, 0.0)

fox = SOURCE / "fpkd/quest_q42010.fox2.xml"
verify_bytes(fox, "32858dfd0711150e32abf2fef7a1d2a9aa193ac8eabdad026d9cfc9063c4c802")
entity, gim = read_entity(fox, "TppPermanentGimmickData")
parameter, flags = read_entity(fox, "TppPermanentGimmickImportantBreakableParameter")
assert scalar(gim, "name") == FAMILY
assert scalar(gim, "locaterFile") == QUEST_BASE + "/lba/" + lba_path.name
assert scalar(gim, "parameters") == parameter.attrib["addr"]
assert scalar(flags, "owner") == entity.attrib["addr"]
assert scalar(gim, "partsFile") == BOARD_BASE + "/mtbs_bord001_vrtn003_ev.parts"
assert tuple(int(scalar(flags, k)) for k in ("life", "flag1", "flag2")) == (1, 79, 768)

parts_xml = ROOT / "board.parts.xml"
tgt_xml = ROOT / "board.tgt.xml"
verify_bytes(parts_xml, "f59862fbee2b011b66403853b2b61b4308554a494fe954d8b1d755e6ac0f0fc7")
verify_bytes(tgt_xml, "1217970e145a2e7030a660d2de62271058af5fe53a3e65d530cc491d65b2cc2d")
_, model = read_entity(parts_xml, "ModelDescription")
_, collision = read_entity(parts_xml, "GeomDescription")
_, target_ref = read_entity(parts_xml, "FoxTargetDescription")
_, targets = read_entity(tgt_xml, "GeoxTargetDesc")
assert scalar(model, "modelFile") == MODEL_BASE + "/mtbs_bord001_vrtn004.fmdl"
assert scalar(collision, "geomFile") == MODEL_BASE + "/mtbs_bord001_vrtn004.geom"
assert scalar(target_ref, "targetFile") == BOARD_BASE + "/mtbs_bord001_vrtn004.tgt"
target_names = [val.text for val in targets["nameArray"]]
assert target_names == ["Target", "Target1"]
assert scalar(targets, "categoryTag") == "POWER"

gimmick = verify_bytes(LIB / "TppGimmick.lua", "980ac9d52a9ada62fe54112f7fcb9073e1c26c0cb3193de579ab488a0725c1f6")
quest = verify_bytes(LIB / "TppQuest.lua", "97728302166f8b5868c4650fbb1e9ae8659dc36c9e1146d6b4b050003b2ec9f5")
assert "function this.BreakGimmick(gameId,locatorNameHash,dataSetNameHash,unkGameId)" in lines(gimmick, 580, 595)
assert "GetGimmickID(gameId,locatorNameHash,dataSetNameHash)" in lines(gimmick, 580, 595)
assert "GetTypeIndex(gameId)" in lines(gimmick, 598, 616)
assert "unkGameId==NULL_ID" in lines(gimmick, 580, 595)
assert "gameId==NULL_ID" in lines(gimmick, 736, 745)
assert "Gimmick.ResetGimmick(gimmickInfo.type,gimmickInfo.locatorName,gimmickInfo.dataSetName)" in lines(gimmick, 109, 146)
assert "Gimmick.IsBrokenGimmick(gimmickInfo.type,gimmickInfo.locatorName,gimmickInfo.dataSetName,1)" in lines(gimmick, 109, 146)
assert "gim_questMarkCount+1" in lines(gimmick, 895, 903)
assert "Gimmick.InvisibleGimmick" in lines(gimmick, 984, 991)
assert "Gimmick.ResetGimmick" not in lines(gimmick, 777, 1033)
assert "Gimmick.ResetGimmick" not in lines(quest, 3560, 3650)
assert "sfx_m_tra_tgt_get_up_alot" in lines(quest, 3580, 3591)

report = {
    "status": "OFFLINE_OWNED_BOARD_SOURCE_CHAIN_VERIFIED", "writer": "CLOSED",
    "quest": "mtbs_q42010", "sideOp": 151, "board": "n0000",
    "resource": {
        "permanentGimmick": FAMILY, "typeSymbol": "TppGameObject.GAME_OBJECT_TYPE_IMPORTANT_BREAKABLE",
        "locator": LOCATOR, "dataset": DATASET, "locatorHash": f"0x{locator_hash:08x}", "datasetHash": f"0x{dataset_hash:08x}",
        "type2LbaTransformOffset": 16, "type2LbaHashOffset": hash_offset,
        "questLocalPosition": p, "questLocalRotationXyzw": q,
        "runtimeOffsetSource": "TppGimmick.lua:844-846, mtbs_cluster.GetDemoCenter(Command, plnt0) plus Gimmick.SetOffsetPosition",
        "setIndex": 0, "stockBoardCountsBySet": dict(Counter(set_index for _, _, set_index in locators)),
        "life": int(scalar(flags, "life")), "flag1": int(scalar(flags, "flag1")), "flag2": int(scalar(flags, "flag2")),
        "parts": scalar(gim, "partsFile"), "model": scalar(model, "modelFile"), "geom": scalar(collision, "geomFile"),
        "targetDescription": scalar(target_ref, "targetFile"), "targetPrimitiveLabels": target_names,
        "targetCategoryTag": scalar(targets, "categoryTag"),
    },
    "proof": {
        "instance": "Owned raw LBA row 0 matches the decoded quest table and owned FOX2/owner-linked breakable parameter. FoxTool traces the exact parts to model, collision and two TGT primitives.",
        "hit": "Owned quest Lua lines 374-385 scores by locator hash only. The shared scorer lines 895-903 increments on a match without per-board duplicate or shooter checks in this branch.",
        "fourthMessageArgument": "Shared TppGimmick lines 579-616 and 736-745 show a fourth raw value named unkGameId. It is used only for NULL/non-NULL here. The first value is used to resolve the broken gimmick's type. The Side Op scoring callback never sees the fourth value. Owner type/meaning and NPC event emission remain unverified.",
        "hideAndRaise": "Shared TppGimmick lines 822-846, 865-875, 984-1033 hide and show the target list and control family invincibility. TppQuest starts the show and unblocks the family, plays the stock get-up sound, and enables player infinite ammo. No per-hit drop animation call occurs in the scoring branch.",
        "retry": "TppGimmick.lua:1025-1032 clears hit labels, count and running flag. TppQuest retries with an announcement and retries the start marker. The reviewed retry and start code contain no per-board Gimmick.ResetGimmick call or explicit folded-to-upright state query.",
        "separatePerBoardCandidate": "Shared TppGimmick.lua:109-146 documents Gimmick.IsBrokenGimmick(type, locator, dataset, 1) and Gimmick.ResetGimmick(type, locator, dataset) with a registered gimmick. No call or behavior on this exact board is proven.",
    },
    "limits": ["No loaded native object ID, world transform, drop, refresh, re-hit or NPC/player attribution has been observed.",
               "The stock Side Op and shared route own player UI and ranking and are not a direct standalone range controller.",
               "A future controlled first check needs all four raw BreakGimmick fields against known player and selected Soldier2 IDs, plus the same board's visual and broken states before and after a selected per-board reset."],
    "artifacts": {path.name: artifact(path) for path in (
         SOURCE / "COMMAND-Q42010-PHYSICAL.json", SOURCE / "quest_q42010.fpkd", lba_path, fox,
         ROOT / "ReadBoardMembers.cs", ROOT / "GzsTool.Core.dll", ROOT / "CityHash.dll",
         ROOT / "quest_q42010.decoded.lua", ROOT / "board.parts", ROOT / "board.tgt", parts_xml, tgt_xml,
         ROOT / "fox/FoxTool.exe", ROOT / "fox/fox_dictionary.txt", LIB / "TppGimmick.lua", LIB / "TppQuest.lua")},
    "sources": {
        "questPinnedMirror": "https://github.com/TinManTex/InfiniteHeaven/blob/b0bfab4c0cebc7b8945c4efa4481020bedaec696/tpp/fpkd-combined-lua/Assets/tpp/level/mission2/quest/mtbs/Command/quest_q42010.lua#L374-L385",
        "sharedReset": "https://github.com/TinManTex/InfiniteHeaven/blob/b0bfab4c0cebc7b8945c4efa4481020bedaec696/tpp/data1_dat-lua-ih/Assets/tpp/script/lib/TppGimmick.lua#L109-L146",
        "sharedBreakEvent": "https://github.com/TinManTex/InfiniteHeaven/blob/b0bfab4c0cebc7b8945c4efa4481020bedaec696/tpp/data1_dat-lua-ih/Assets/tpp/script/lib/TppGimmick.lua#L579-L616",
        "sharedScore": "https://github.com/TinManTex/InfiniteHeaven/blob/b0bfab4c0cebc7b8945c4efa4481020bedaec696/tpp/data1_dat-lua-ih/Assets/tpp/script/lib/TppGimmick.lua#L895-L961",
        "sharedVisibilityAndRetry": "https://github.com/TinManTex/InfiniteHeaven/blob/b0bfab4c0cebc7b8945c4efa4481020bedaec696/tpp/data1_dat-lua-ih/Assets/tpp/script/lib/TppGimmick.lua#L984-L1033",
        "sharedStartAndFinish": "https://github.com/TinManTex/InfiniteHeaven/blob/b0bfab4c0cebc7b8945c4efa4481020bedaec696/tpp/data1_dat-lua-ih/Assets/tpp/script/lib/TppQuest.lua#L3559-L3632",
        "fpKdDecoder": "https://github.com/Atvaark/GzsTool/blob/v0.5.3/GzsTool.Core/Fpk/FpkEntry.cs#L147-L166",
        "foxTool": "https://github.com/Atvaark/FoxTool/blob/be69b04acfaa26725864de1908e2059e7b923676/FoxTool/Program.cs#L14-L30",
        "foxRe": "https://github.com/WannabeCoderLuc/foxre-wiki/blob/f14a8a1575671e483d66a613b9a8d2c2c42d3d72/docs/formats/fpk.md#L33-L35",
        "moddingWiki": "https://github.com/mgsvmoddingwiki/mgsvmoddingwiki.github.io/blob/2326cdf753a6fcfefb1867dd66ed97a078d4d114/wiki/LBA.md#L46-L66",
    },
    "gameLuaExecuted": False, "nativeTrialOrPackageWrite": False,
}
report["verifier"] = artifact(Path(__file__))
out = ROOT / "ONE-BOARD-BEHAVIOR.PRIVATE.json"
with out.open("x", encoding="utf-8", newline="\n") as f:
    json.dump(report, f, indent=2)
    f.write("\n")
print(digest(out.read_bytes()))
print(json.dumps(report["resource"]))
