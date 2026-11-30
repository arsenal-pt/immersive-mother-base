from pathlib import Path
import hashlib,json,sys

out=Path(r"C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e/motherbase-scene-asset-identification-20261118/weapon-handoff-check/player2-rig-index-check")
archive=Path(r"E:/SteamLibrary/steamapps/common/MGS_TPP/master/chunk0.dat")
catalogue_index=Path(r"C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e/whole-game-catalogue-20261016/runtime/indexes/ac4f16f97dfebaff-bcfd9926.jsonl")
pin="39a8c0d4d1e9ec09d2e544220f5b2ed9b99ec09b8e06531ff1f9903a6b9457fe"
want={"bytes":1520878592,"mtime_ns":1791236517844521200,"device":621747392682911458,
      "file_id":281474977693066,"header_sha256":"d19f2a6cdb0a26e288e5e8e5063fceb4f1888af4bc8d0af9c2463191a9c0e1cc"}
def sha(data):
    return hashlib.sha256(data).hexdigest()
with archive.open("rb") as f:
    header=f.read(32)
s=archive.stat()
current={"bytes":s.st_size,"mtime_ns":s.st_mtime_ns,"device":s.st_dev,
         "file_id":s.st_ino,"header_sha256":sha(header)}
assert current==want,(want,current)
if len(sys.argv)>1:
    print("POST_VERIFY","same source archive identity and 32-byte header",sha(header))
    sys.exit(0)
rawidx=catalogue_index.read_bytes()
assert sha(rawidx)==pin
selected=[j for raw in rawidx.splitlines() if (j:=json.loads(raw)).get("ordinal") in (1797,1798)]
assert len(selected)==2 and [(j["ordinal"],j["offset"],j["hash"]) for j in selected]==[
    (1797,1030630432,"5229fe7cc36ee2b2"),(1798,1030803488,"ed51fe7cc36ee2b2")]
out.mkdir()
p=Path(r"C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e/command-target-q42010-physical/ReadCommandTargetPacksR2.cs")
src=p.read_bytes()
assert sha(src)=="2721130e7e032cc2779ac3ea2cb442227189e8f1f43c16f3d77e050ddedc0031"
text=src.decode("utf-8").replace("\r\n","\n")
def change(old,new,count=1):
    global text
    assert text.count(old)==count,(old,text.count(old))
    text=text.replace(old,new)

change("ReadCommandTargetPacks","ReadNormalSnakePacks")
change('/Assets/tpp/level/mission2/quest/mtbs/Command/','/Assets/tpp/parts/chara/sna/')
change('/Assets/tpp/pack/mission2/quest/mtbs/Command/quest_q42010.','/Assets/tpp/pack/player/parts/plparts_normal.')
change('size <= 40000','size <= 524288')
change('"quest_q42010." + extension','"plparts_normal." + extension')
change('packaged.Entries.Count <= 40','packaged.Entries.Count <= 128')
change('''                // Retain selected quest source payloads. Record all other members by name and digest.
                string leaf = Path.GetFileName(name);
                bool copy = name.StartsWith(Scope, StringComparison.Ordinal) &&
                            (leaf == "quest_q42010.fox2" || leaf == "quest_q42010.lua" ||
                             leaf == "mtbs_bord001_vrtn003_ev_q42010.lba");
                if (copy) WriteNew(Path.Combine(packOut, leaf), bytes);
                Console.WriteLine("member\\t{0}\\t{1}\\t{2}\\t{3}\\t{4}", extension, name, bytes.Length,
                    Digest(bytes), copy ? extension + "/" + leaf : "");''',
'''                // Keep the stock parts descriptor first. Other small pack members are only inventoried.
                string leaf = Path.GetFileName(name);
                bool copy = name == Scope + "sna0_main0_def_v00.parts";
                if (copy) WriteNew(Path.Combine(packOut, leaf), bytes);
                Console.WriteLine("member\\t{0}\\t{1}\\t{2}\\t{3}\\t{4}\\t{5}", extension, name, member.DataOffset,
                    bytes.Length, Digest(bytes), copy ? extension + "/" + leaf : "");''')
change('archive.Length == 2001730560','archive.Length == 1520878592')
change('directory.Entries.Count == 1948, "Unexpected chunk3 directory count."','directory.Entries.Count == 2885, "Unexpected chunk0 directory count."')
change('0x52292d5f2faf62d6UL, 1585350656L, 6809, 20512','0x5229fe7cc36ee2b2UL, 1030630432L, 172855, 335696')
change('0xed512d5f2faf62d6UL, 1585357824L, 6054, 20832','0xed51fe7cc36ee2b2UL, 1030803488L, 33328, 289360')
change('''        Require(entry.Hash == hash && entry.DataOffset == offset + 32 &&''',
'''        int ordinal = extension == "fpk" ? 1797 : 1798;
        Require(directory.Entries[ordinal] == entry && entry.Hash == hash && entry.DataOffset == offset + 32 &&''')
with (out/"ReadNormalSnakePacks.cs").open("x",encoding="utf-8",newline="\n") as f:
    f.write(text)
with (out/"ORIGINAL-SNAPSHOT.PRIVATE.json").open("x",encoding="utf-8",newline="\n") as f:
    json.dump({"archive":str(archive),"exactCatalogueSnapshot":current,
        "indexSource":{"path":str(catalogue_index),"sha256":pin,"memberRows":selected},
        "wholeDatHashed":False,"ownedFpkSelectionsOnly":True},f,indent=2)
    f.write("\n")
print("PRE_VERIFY","same source archive identity and 32-byte header",sha(header))
