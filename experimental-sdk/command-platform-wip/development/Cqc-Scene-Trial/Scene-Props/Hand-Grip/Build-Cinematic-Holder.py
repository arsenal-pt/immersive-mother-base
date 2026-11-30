"""Make a private DDS3 grip socket from the stock low-morale scene's measured right hand."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct
import subprocess
import uuid
import xml.etree.ElementTree as ET

from itertools import chain


SOURCE_SHA = "3fc546709b823816fed8a6daf3182edd2e06682097eb928f821c0486166768c9"
FIXTURE_SHA = "2a11072920c36d1bf22f70b6831a1a2f7e6505211fcaa1fe9fb623aba94318aa"
BLADE_SHA = "bde8266b3037cc05ae83b7d58101a6e773a456629eaab6b0db8bafe1095a4845"
GRIP = "CNP_IMB_TRAINING_BLADE_R"
BONE = "SKL_023_RHAND"
RESOURCE_SOCKET_CODE = "de7b76d2"
TRS = struct.Struct("<12f")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def u32(data, at):
    return struct.unpack_from("<I", data, at)[0]


def put(data, at, value):
    struct.pack_into("<I", data, at, value)


def string_at(raw, at):
    require(0 <= at < len(raw), "FCNP string pointer escapes its file")
    return raw[at:raw.index(0, at)].decode("ascii")


def geo_hash(name):
    value = len(name)
    for letter in reversed(name):
        value ^= (ord(letter) + value * 32 + (value >> 2)) & 0xffffffff
    return value


def records(raw):
    require(len(raw) >= 32 and u32(raw, 8) == len(raw), "Incorrect FCNP size")
    at = u32(raw, 4)
    rows = {}
    by_address = set()
    while True:
        require(at not in by_address and 32 <= at <= len(raw)-96, "Invalid linked node")
        by_address.add(at)
        name = string_at(raw, at + u32(raw, at+4))
        require(name not in rows and geo_hash(name) == u32(raw, at), "Duplicate or inconsistent socket")
        require(u32(raw, at+12) == 48 and u32(raw, at+16) == 48, "Unexpected DDS3 transform payload")
        param = at + u32(raw, at+36)
        require(u32(raw, param) == 1, "Expected one Parent parameter")
        label = param + 4 + u32(raw, param+8)
        parent = param + 12 + u32(raw, param+16)
        bone = string_at(raw, parent)
        require(string_at(raw, label) == "Parent" and geo_hash(bone) == u32(raw, param+12),
                "Incorrect CNP parent")
        rows[name] = (at, param, label, parent, bone, raw[at+48:at+96])
        step = u32(raw, at+32)
        if not step:
            return rows
        require(step == 96, "Expected the ordinary DDS3 contiguous node layout")
        at += step


def add_grip(raw, fixture):
    require(digest(raw) == SOURCE_SHA, "Unexpected ordinary DDS3 connection file")
    require(fixture["actor"] == "HM_dds3_main0_demo10" and fixture["bone"] == BONE
            and fixture["prop"] == "HM_bl00_main0_def1" and fixture["sourceFrames"] == [2712, 2839],
            "Wrong cinematic calibration")
    before = records(raw)
    require(GRIP not in before, "Grip already exists")
    reference, right_param, label, bone_name, bone, stock_trs = before["CNP_RIGHT_HAND"]
    require(bone == BONE, "Ordinary right hand has a different parent")
    node_end = next(reversed(before.values()))[0] + 96
    parameters = sorted(row[1] for row in before.values())
    require(parameters == list(range(node_end, node_end + len(before)*20, 20)), "Unexpected DDS3 parameter layout")
    param_end = parameters[-1]+20
    require(min(min(row[2], row[3]) for row in before.values()) >= param_end, "Parent name storage overlaps parameters")
    require(all((row[0] + u32(raw, row[0]+4)) >= param_end for row in before.values()), "Socket name storage overlaps parameters")
    require(12 + u32(raw,16) >= param_end, "Unexpected FCNP root name storage")
    socket_local = TRS.unpack(stock_trs)
    require(socket_local[4:8] == (0,0,0,1) and socket_local[8:] == (1,1,1,1), "Ordinary hand axes differ")
    target = fixture["boneToPropRoot"]
    from_socket = fixture["socketToPropRoot"]
    require(math.dist([a+b for a,b in zip(socket_local[:3], from_socket["translation"])], target["translation"]) < 1e-7
            and target["rotationXYZW"] == from_socket["rotationXYZW"]
            and abs(math.hypot(*target["rotationXYZW"]) - 1) < 1e-6, "Two source grip representations disagree")
    transform = TRS.pack(*target["translation"],1,*target["rotationXYZW"],1,1,1,1)
    name_bytes = GRIP.encode("ascii") + b"\0"
    data = bytearray(raw[:node_end] + raw[reference:reference+96] + raw[node_end:param_end] +
                     raw[right_param:right_param+20] + raw[param_end:] + name_bytes)
    put(data,8,len(data))
    put(data,16,u32(raw,16)+116)
    for at, param, _, _, _, _ in before.values():
        put(data,at+4,u32(raw,at+4)+116)
        put(data,at+36,u32(raw,at+36)+96)
        for field in (8,16):
            put(data,param+96+field,u32(raw,param+field)+20)
    put(data,node_end-96+32,96)
    put(data,node_end,geo_hash(GRIP))
    put(data,node_end+4,len(data)-len(name_bytes)-node_end)
    struct.pack_into("<i",data,node_end+28,-96)
    put(data,node_end+32,0)
    new_param = param_end+96
    put(data,node_end+36,new_param-node_end)
    put(data,new_param+8,label+116-(new_param+4))
    put(data,new_param+16,bone_name+116-(new_param+12))
    data[node_end+48:node_end+96] = transform
    after = records(data)
    require(list(after) == [*before, GRIP] and all(before[k][4:] == after[k][4:] for k in before),
            "Stock node order, parent or transform changed")
    require(after[GRIP][4:] == (BONE, transform), "New grip did not decode")
    # Remove only the introduced node, parameter, name and predictable pointer displacements.
    inverse = bytearray(data[:node_end] + data[node_end+96:new_param] + data[new_param+20:-len(name_bytes)])
    put(inverse,8,len(inverse))
    put(inverse,16,u32(inverse,16)-116)
    put(inverse,node_end-96+32,0)
    for at,param,*_ in before.values():
        put(inverse,at+4,u32(inverse,at+4)-116)
        put(inverse,at+36,u32(inverse,at+36)-96)
        for field in (8,16):
            put(inverse,param+field,u32(inverse,param+field)-20)
    require(bytes(inverse) == raw, "Original DDS3 bytes did not round-trip")
    return bytes(data), transform, before


def run(socket_file, fixture_file, blade, converter, output):
    raw = socket_file.read_bytes()
    fixture_raw = fixture_file.read_bytes()
    require(digest(fixture_raw) == FIXTURE_SHA and digest(blade.read_bytes()) == BLADE_SHA, "Incorrect calibration inputs")
    fixture = json.loads(fixture_raw)
    candidate, expected, before = add_grip(raw, fixture)
    require(not output.exists() and output.parent.is_dir(), "Choose a new private output directory")
    stage = output.with_name(output.name+".staging-"+uuid.uuid4().hex)
    stage.mkdir()
    original = stage/"duty-original.fcnp"
    form = stage/"dds3_training_grip.fcnp"
    original.write_bytes(raw)
    form.write_bytes(candidate)
    exe = converter.resolve(strict=True)
    # FcnpTool opens the private candidate via its ordinary CLI, emitting its standard XML.
    converted = subprocess.run([str(exe),str(form.resolve())], cwd=stage, capture_output=True, timeout=30)
    require(converted.returncode == 0 and not converted.stderr.strip(), "FcnpTool did not decode the new grip")
    xml = form.with_suffix(".fcnp.xml")
    root = ET.parse(xml).getroot()
    decoded = {}
    for b in root.findall("./Bones/Bone"):
        for pt in b.findall("./ConnectPoints/ConnectPoint"):
            name = pt.attrib["Name"]
            require(name not in decoded, "Publisher returned duplicate sockets")
            values = chain.from_iterable(tuple(float(pt.find(kind).attrib[axis]) for axis in "xyzw")
                                         for kind in ("Translation","Rotation","Scale"))
            decoded[name] = (b.attrib["Name"], TRS.pack(*values))
    require(set(decoded) == set(before) | {GRIP} and decoded[GRIP] == (BONE,expected),
            "Publisher did not recover the calibrated transform")
    require(all(decoded[k] == row[4:] for k,row in before.items()), "Publisher changed a stock hand or duty socket")
    require(digest(original.read_bytes()) == SOURCE_SHA and form.read_bytes() == candidate, "Private file changed during verification")
    report = dict(holderSocket=GRIP, parent=BONE, legacySocketCode=RESOURCE_SOCKET_CODE,
                  sourceActor=fixture["actor"], sourceProp=fixture["prop"], sourceFrames=fixture["sourceFrames"],
                  actualSourceSamples=fixture["integerSamples"], model=blade.name, modelSHA256=BLADE_SHA,
                  socketSourceSHA256=SOURCE_SHA, fixtureSHA256=FIXTURE_SHA, converterSHA256=digest(exe.read_bytes()),
                  calibratedBoneToPropRoot=fixture["boneToPropRoot"], originalSockets=len(before),
                  originalTransformsByteExact=True, binaryRollbackByteExact=True, publisherDecodedSockets=len(decoded),
                  sourceMaximumErrorMm=1000*fixture["maximumPredictionErrorM"],
                  sourceMaximumAngularErrorDegrees=fixture["maximumPredictionRotationErrorDegrees"],
                  connectionFile=form.name, connectionSHA256=digest(candidate), nativeGameplay=False,
                  ordinarySoldierOwnerBinding=False, receivingGrip=None, weaponTransfer=False)
    (stage/"CALIBRATED-HOLDER.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    stage.rename(output)
    return report


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("sockets","fixture","blade","fcnptool","output"):
        parser.add_argument("--"+arg,required=True,type=Path)
    args=parser.parse_args()
    result=run(args.sockets,args.fixture,args.blade,args.fcnptool,args.output)
    print(f'Publisher decoded {result["publisherDecodedSockets"]} sockets including the source-calibrated holder.')
