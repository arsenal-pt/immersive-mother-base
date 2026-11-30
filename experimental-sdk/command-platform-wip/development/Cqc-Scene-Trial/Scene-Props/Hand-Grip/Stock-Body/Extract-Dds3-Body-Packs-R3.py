"""Read only the two physically indexed DDS3 body packs, using accepted GzsTool APIs."""
from pathlib import Path
import datetime, hashlib, json, shutil, subprocess

CASE = Path("C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e/imb-dds3-registry-20261120")
PREVIOUS = CASE.parent / "command-target-q42010-physical"
ARCHIVE = Path("E:/SteamLibrary/steamapps/common/MGS_TPP/master/chunk1.dat")
CSC = Path("C:/Windows/Microsoft.NET/Framework64/v4.0.30319/csc.exe")
RECIPE_SHA = None
def digest(data): return hashlib.sha256(data).hexdigest()
def record(path):
    data = path.read_bytes()
    return {"path": str(path), "bytes": len(data), "sha256": digest(data)}
def write_new(path, data):
    with path.open("xb") as output: output.write(data)
def jsave(path, data):
    write_new(path, (json.dumps(data, indent=2, ensure_ascii=False)+"\n").encode("utf-8"))

lookup = CASE/"EXACT-DDS3-PACK-LOOKUP.PRIVATE.json"
assert record(lookup)["sha256"] == "e8f7baf6e55d98a95b328456c640f951f9396a66e67f4d414d71c0ca5cf42b4a"
lookup_doc = json.loads(lookup.read_text("utf-8"))
metadata = CASE/"DDS3-ENTRY-METADATA.PRIVATE.json"
assert record(metadata)["sha256"] == "b24ec0346c0aa5c74882b51d7c56b60f0af88f47890cb0063df20654d5388555"
root = CASE/"physical-r3"
root.mkdir(exist_ok=False)
binary = root/"bin"; binary.mkdir()
source = CASE/"Read-Dds3-Body-Packs-R3.cs"
assert CSC.is_file(), "Verified local .NET4 compiler unavailable"
tools = []
for name in ("GzsTool.Core.dll","CityHash.dll","Zlib.Portable.dll"):
    original = PREVIOUS/name
    info = record(original)
    dest = binary/name
    write_new(dest, original.read_bytes())
    assert record(dest)["sha256"] == info["sha256"]
    tools.append(info)
original_source = PREVIOUS/"ReadCommandTargetPacksR2.cs"
write_new(root/"PREVIOUS-READER.cs.txt", original_source.read_bytes())
command = [str(CSC), "/nologo", "/target:exe", "/optimize+", "/out:"+str(binary/"Read-Dds3-Body-Packs-R3.exe"),
           "/r:System.Core.dll", "/r:"+str(binary/"GzsTool.Core.dll"), str(source)]
compile_run = subprocess.run(command, cwd=str(binary), capture_output=True, timeout=30)
write_new(root/"COMPILE.stdout.log", compile_run.stdout)
write_new(root/"COMPILE.stderr.log", compile_run.stderr)
assert compile_run.returncode == 0, "Compiler failed; preserve its bounded outputs"
run = subprocess.run([str(binary/"Read-Dds3-Body-Packs-R3.exe"), str(ARCHIVE), str(root)],
                     cwd=str(binary), capture_output=True, timeout=30)
write_new(root/"PACK-READ.tsv", run.stdout)
write_new(root/"PACK-READ.stderr.log", run.stderr)
assert run.returncode == 0, "Selected reader failed; preserve partial outputs"
rows = []
for line in run.stdout.decode("utf-8-sig").splitlines():
    cells=line.split("\t")
    if cells[0] == "archive":
        archive={"path":str(ARCHIVE),"bytes":int(cells[1]),"entries":int(cells[2])}
    elif cells[0] == "pack":
        rows.append({"kind":"pack","extension":cells[1],"ordinal":int(cells[2]),"qarHash":cells[3],
                     "qarHeaderOffset":int(cells[4]),"storedBytes":int(cells[5]),"decodedBytes":int(cells[6]),
                     "sha256":cells[7]})
    elif cells[0] == "member":
        path=root/cells[7]
        info=record(path)
        assert info["bytes"]==int(cells[5]) and info["sha256"]==cells[6]
        rows.append({"kind":"member","packExtension":cells[1],"ordinal":int(cells[2]),"gamePath":cells[3],
                     "offset":int(cells[4]),**info})
    elif cells[0] == "reference":
        rows.append({"kind":"reference","packExtension":cells[1],"gamePath":cells[2]})
    else: raise AssertionError("Unexpected reader protocol")
receipt={"schema":"dds3-selected-physical-packs-v1","createdUtc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
         "archive":archive,"lookup":record(lookup),"source":record(source),"metadataDiagnostic":record(metadata),"upstreamRegistry":record(CASE/"STOCK-REGISTRY-SOURCE.PRIVATE.json"),
         "previousReaderSource":record(original_source),"assemblies":tools,
         "compiler":record(CSC),"reader":record(binary/"Read-Dds3-Body-Packs-R3.exe"),
         "output":record(root/"PACK-READ.tsv"),"rows":rows,
         "bounds":{"onlyTwoSelectedQarMembersDecoded":True,"noTextureRead":True,"noFullArchiveHash":True,
                   "noGameWrites":True,"notNativeSelectionOrPropLifecycleProof":True},
         "sizeQualification":"Fresh two-hash diagnostic qualified exact DataOffset and raw size fields. DataOffset equals retained index offset in this case; q42010 +32 was an inapplicable inherited convention, not a current archive drift or general normalization claim.",
         "publisherReader":"Atvaark/GzsTool384cb81155ada82716c21b95035b5306b1c0d9cf GzsTool.Core/Qar/QarEntry.cs104-195"}
jsave(CASE/"DDS3-PHYSICAL-PACKS-R3.PRIVATE.json",receipt)
print(json.dumps({"receipt":record(CASE/"DDS3-PHYSICAL-PACKS-R3.PRIVATE.json"),"rows":rows},indent=2))

