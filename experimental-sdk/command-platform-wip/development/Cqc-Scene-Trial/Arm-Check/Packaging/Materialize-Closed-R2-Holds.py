"""Bind four setup holds to the exact closed R2 body first keys. No bank build."""
from pathlib import Path
import hashlib
import importlib.util
import json
import struct

HERE = Path(__file__).resolve().parent
PRIVATE = HERE.parent
R2 = PRIVATE / "imb-010060-arm-reset-r2-20261119"
EXPECTED = {
    "a_round1":"768cc8b432c21ed3b2fe90cb2635421c30bab831e7e714056ef70fdd5d4e3f42",
    "b_round1":"11483c3a6110df2f1dc571ba4431e2627e71ee1cea3826736f17642a1991c300",
    "a_round2":"8e5545b97eabe05c99c6ceca20d9b1303f49a4fb5ef5fc9937a7d9683d677a3b",
    "b_round2":"0bc69a7d5b4904390f69b03fd1177434bb8474bdbec1bb8b3cedb1f8da8d06c6",
}
def require(value, detail):
    if not value:
        raise ValueError(detail)
def sha(body):
    return hashlib.sha256(body).hexdigest()
def read(path, cap=1024*1024):
    path=Path(path)
    require(path.is_file() and path.stat().st_size<=cap, "Named input cap: "+str(path))
    return path.read_bytes()
def info(path):
    body=read(path)
    return dict(path=str(path),bytes=len(body),sha256=sha(body))

closed_path=R2/"R2-CLOSED.PRIVATE.json"
ack_path=R2/"R2-WRITER-ACK.PRIVATE.json"
keys_path=R2/"R2-OPENED-FIRST-KEYS.PRIVATE.json"
require(sha(read(closed_path))=="17eb172c92c52ad6241aa1163629a0feb1c9343bdba23371c503c42d9b4517d8","Closed R2 identity")
require(sha(read(ack_path))=="7dfe964f69f956250261b304e792fecd4216d6e04fdfa760cbcc23d360351465","R2 writer ACK")
require(sha(read(keys_path))=="2199165c9f65916300ca49b4a41740e3f2003a2315f311873cd82dcaf8be10c5","Opened raw keys")
closed=json.loads(read(closed_path))
opened=json.loads(read(keys_path))
require(closed["status"].startswith("CLOSED") and closed["roundIntervals"]==290,"Final full-round contract")
require(len(closed["bodyFiles"])==4 and len(opened["records"])==4 and len(opened["controlSlotTypes"])==56,"Four actual bodies/56 controls")
contract_path=HERE/"ARM-BANK-REGISTRATION-CONTRACT.PRIVATE.json"
require(sha(read(contract_path))=="da82094693344cb4a75549049f9196ce5b7a21d617f8cedcecc4e2df0d8abf88","Checked reservations")
contract=json.loads(read(contract_path))
generator_path=HERE/"Build-Packed-First-Key-Holds.py"
spec=importlib.util.spec_from_file_location("packed_arm_setup_hold",generator_path)
generator=importlib.util.module_from_spec(spec)
spec.loader.exec_module(generator)
control=HERE/"packed-key-control/PACKED-FIRST-KEY-CONTROL.PRIVATE.json"
require(sha(read(control))=="475fbb3bb01603e14aec32e5875a1a18985c1881fde638192d3d56f92ffa0eb6","Byte-exact grammar controls")
opened_by_name={row["name"]:row for row in opened["records"]}
bodies={}
for item in closed["bodyFiles"]:
    name=item["name"]
    require(name in EXPECTED and item["sha256"]==EXPECTED[name],"Actual final body specification")
    body=read(item["path"])
    require(len(body)==item["bytes"]==108448 and sha(body)==EXPECTED[name],"Final body physical identity")
    require(int.from_bytes(body[:4],"little")==290,"Full-round header frame count")
    first=opened_by_name[name]
    require(first["sha256"]==EXPECTED[name] and first["frameCount"]==290 and first["sampleTime"]==0 and len(first["controls"])==56,
            "Opened first-key record differs")
    for native,packed in zip(first["controls"],generator.first_keys(body)):
        require(len(native)==(3 if packed["width"]==32 else 4),"Native curve shape differs")
        if packed["width"]==32:
            values=struct.unpack("<3f",packed["value"])
            require(max(abs(a-b) for a,b in zip(native,values))<0.000002,"Native opened vector differs from packed first key")
    bodies[name]=(item,body)
out=HERE/"holds-r1"
require(not out.exists(),"Fresh hold output required")
out.mkdir()
rows=[]
for name in ("a_round1","b_round1","a_round2","b_round2"):
    item,body=bodies[name]
    frame=name[0]
    number=int(name[-1])
    full=next(row for row in contract["reserved"] if row["kind"]=="fullRound" and row["round"]==number and row["physicalFrame"]==frame)
    reserved=next(row for row in contract["reserved"] if row["kind"]=="setupHold" and row["round"]==number and row["physicalFrame"]==frame)
    require(closed["reservedOnlyAliasesReportedByFox"][name]==full["path"],"Full alias contract differs")
    hold=generator.build_hold(body)
    timeline=generator.audit_hold(body,hold)
    require(len(hold)==2896,"Supported six-interval hold size differs")
    path=out/(name+".gani.body")
    with path.open("xb") as stream:
        stream.write(hold)
    rows.append(dict(name=name,round=number,physicalFrame=frame,sourceFull=info(Path(item["path"])),
                     fullAlias=full["path"],fullKey=full["key"],holdAlias=reserved["path"],holdKey=reserved["key"],
                     hold=info(path),sourceIntervals=290,holdIntervals=6,holdSamples=7,
                     packedFirstKeyEverySlotExact=True,allForwardFrameDeltasOne=True,timeline=timeline))
report=dict(status="FOUR_SETUP_HOLDS_RAW_SOURCE_KEYS_EXACT_INDEPENDENT_POSE_DECODE_PENDING",
            closedSource=info(closed_path),writerACK=info(ack_path),openedSourceKeys=info(keys_path),
            generator=info(generator_path),positiveControl=info(control),
            setupOnly="First arrival or real walked recovery; never insert between undisturbed R2 paired ends.",
            rows=rows,nativeGameplay=False,bankRegistration=False,combinedBankBuilt=False,
            independentlyDecodedAll96=False,originalFullBodiesUnchanged=True)
path=out/"ARM-SETUP-HOLDS-RAW.PRIVATE.json"
with path.open("x",encoding="utf-8",newline="\n") as stream:
    stream.write(json.dumps(report,indent=2)+"\n")
print(json.dumps(dict(report=info(path),rows=[{k:r[k] for k in ("name","hold","fullAlias","holdAlias","holdKey")} for r in rows]),indent=2))
