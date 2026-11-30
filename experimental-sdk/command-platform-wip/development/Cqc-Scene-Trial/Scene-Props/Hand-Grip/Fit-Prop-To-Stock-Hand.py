"""Fit a private copy of the rigid stock cinematic prop to the unmodified ordinary DD right hand."""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import struct
import uuid

SOURCE_SHA = "bde8266b3037cc05ae83b7d58101a6e773a456629eaab6b0db8bafe1095a4845"
FIXTURE_SHA = "2a11072920c36d1bf22f70b6831a1a2f7e6505211fcaa1fe9fb623aba94318aa"
READER_SHA = "932ac6543f010171496120b2ea4f045481da4cb77d967d444d7bec1d1cc9bc1b"
LOGICAL_MODEL = "/Assets/tpp/weapon/bld/Scenes/imb_training_blade_dd10.fmdl"
AXES = range(3)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def rotation(q):
    x, y, z, w = q
    return ((1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)),
            (2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)),
            (2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)))


def rotated(matrix, point):
    return tuple(sum(a*b for a,b in zip(row,point)) for row in matrix)


def cross(a,b):
    return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])


def quat_vector(q, value):
    # A separate vector/quaternion formulation checks the encoded result against the source grip.
    first = cross(q[:3],value)
    second = cross(q[:3],first)
    return tuple(value[i]+2*(q[3]*first[i]+second[i]) for i in AXES)


def layouts(raw):
    def unpack(fmt, at):
        return struct.unpack_from("<"+fmt, raw, at)
    table, = unpack("Q",8)
    n0,n1,s0,_,s1,_ = unpack("6I",32)
    blocks = {}
    for i in range(n0):
        typ,count,offset = unpack("HHI",table+8*i)
        blocks[typ] = (count,s0+offset)
    buffers = {}
    for i in range(n1):
        typ,offset,size = unpack("III",table+8*n0+12*i)
        buffers[typ] = (s1+offset,size)
    require(all(blocks[t][0] == 1 for t in (0,3,5,9,13)), "Expected the verified rigid one-mesh model")
    info = unpack("BBBBHH",blocks[9][1])
    def vertex_stream(index):
        buffer,_,stride,_,offset = unpack("BBBBI",blocks[10][1]+8*index)
        relative, = unpack("I",blocks[14][1]+16*buffer+8)
        return buffers[2][0]+relative+offset, stride
    pos,pos_stride = vertex_stream(info[4])
    attrs,attr_stride = vertex_stream(info[4]+1)
    offsets = {}
    for i in range(info[1]):
        typ,fmt,offset = unpack("BBH",blocks[11][1]+4*(info[5]+i))
        offsets[typ] = offset
    require(pos_stride == 12 and set(offsets) == {0,1,2,7,8,14}, "Unexpected stock prop vertex layout")
    return pos,attrs,attr_stride,offsets,blocks[13][1]


def run(source, fixture_path, reader_path, output):
    raw, fixture_bytes = source.read_bytes(),fixture_path.read_bytes()
    require(sha(raw)==SOURCE_SHA and sha(fixture_bytes)==FIXTURE_SHA, "Incorrect stock prop or grip fixture")
    require(sha(reader_path.read_bytes())==READER_SHA, "Use the verified TPP FMDL decoder")
    require(not output.exists() and output.parent.is_dir(), "Choose a new private output directory")
    spec = importlib.util.spec_from_file_location("imb_prop_fmdl_reader",reader_path)
    decoder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(decoder)
    model = decoder.read_fmdl(source)
    mesh, = model["meshes"]
    require(not mesh["unsupportedAttributes"] and len(mesh["vertices"]) == 281, "Different stock mesh")
    for weights,indices in zip(mesh["attributes"]["1"],mesh["attributes"]["7"]):
        require(sum(weights)==255 and all(index==0 for index,weight in zip(indices,weights) if weight),
                "A vertex is driven by another bone")
    fixture = json.loads(fixture_bytes)
    require(fixture["socket"] == "CNP_RIGHT_HAND" and fixture["bone"] == "SKL_023_RHAND", "Wrong stock holder")
    relative = fixture["socketToPropRoot"]
    absolute = fixture["boneToPropRoot"]
    q, shift = relative["rotationXYZW"], relative["translation"]
    require(abs(math.hypot(*q)-1)<1e-6 and q==absolute["rotationXYZW"], "Inconsistent source orientations")
    matrix = rotation(q)
    pos,attrs,stride,offsets,box = layouts(raw)
    data = bytearray(raw)
    edited = bytearray(len(raw))
    def encode(fmt, at, values):
        size=struct.calcsize("<"+fmt)
        require(not any(edited[at:at+size]), "Overlapping model fields")
        struct.pack_into("<"+fmt, data, at, *values)
        edited[at:at+size]=bytes([1])*size
    positions=[]
    for i, vertex in enumerate(mesh["vertices"]):
        target=rotated(matrix,vertex)
        encode("3f",pos+12*i,[target[j]+shift[j] for j in AXES])
        positions.append(struct.unpack_from("<3f", data, pos+12*i))
        for typ in (2,14):
            old=mesh["attributes"][str(typ)][i]
            encode("3e",attrs+stride*i+offsets[typ],rotated(matrix,old[:3]))
    # This stock prop's single bounding box exactly encloses its input vertices, max followed by min.
    old_box=struct.unpack_from("<8f",raw,box)
    require(list(old_box[:3])==model["bounds"][1] and list(old_box[4:7])==model["bounds"][0], "Different bounds convention")
    encode("3f",box,[max(p[j] for p in positions) for j in AXES])
    encode("3f",box+16,[min(p[j] for p in positions) for j in AXES])
    require(all(flag or old==new for flag,old,new in zip(edited,raw,data)), "Unrelated file bytes changed")
    stage=output.with_name(output.name+".staging-"+uuid.uuid4().hex)
    stage.mkdir()
    copy=stage/Path(LOGICAL_MODEL).name
    copy.write_bytes(data)
    fresh=decoder.read_fmdl(copy)
    out,=fresh["meshes"]
    require(out["faces"]==mesh["faces"] and out["material"]==mesh["material"] and out["boneGroup"]==mesh["boneGroup"],
            "Stock topology, body binding or material changed")
    require(all(out["attributes"][key]==mesh["attributes"][key] for key in ("1","7","8")), "UV or skin data changed")
    require(all(fresh[k]==model[k] for k in ("groups","materials") if k in model), "Stock appearance changed")
    socket_offset=[absolute["translation"][j]-shift[j] for j in AXES]
    errors=[]
    for old,new in zip(mesh["vertices"],out["vertices"]):
        expected=quat_vector(absolute["rotationXYZW"],old)
        errors.append(math.dist([socket_offset[j]+new[j] for j in AXES],
                                [absolute["translation"][j]+expected[j] for j in AXES]))
    direction_errors=[]
    for typ in ("2","14"):
        for old,new in zip(mesh["attributes"][typ],out["attributes"][typ]):
            require(old[3]==new[3], "A normal or tangent sign changed")
            direction_errors.append(math.dist(quat_vector(q,old[:3]),new[:3]))
    require(max(errors)<1e-7 and max(direction_errors)<0.001, "Reopened rendering data missed the source grip")
    require(fresh["bounds"]==[[min(p[j] for p in positions) for j in AXES],[max(p[j] for p in positions) for j in AXES]],
            "FMDL decoder did not recover the new bounds")
    require(sha(source.read_bytes())==SOURCE_SHA, "Source model changed")
    report=dict(source=source.resolve().as_posix(),sourceSHA256=SOURCE_SHA,logicalModel=LOGICAL_MODEL,
                file=copy.name,modelSHA256=sha(copy.read_bytes()),fixtureSHA256=FIXTURE_SHA,
                existingSocket="CNP_RIGHT_HAND",customCharacterRigRequired=False,stockVertices=len(positions),
                maxBoneSpaceErrorMm=max(errors)*1000,maxNormalTangentVectorError=max(direction_errors),
                restoredBySelectingOriginal=True,sourceHoldMaxResidualMm=1000*fixture["maximumPredictionErrorM"],
                sourceHoldMaxRotationDegrees=fixture["maximumPredictionRotationErrorDegrees"],
                originalRigTouched=False,nativeGameplay=False,provenReceiver=False)
    (stage/"STOCK-HAND-MODEL.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    stage.rename(output)
    print(f"Reopened {len(positions)} fitted vertices on the stock right-hand socket.")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("source","fixture","reader","output"):
        parser.add_argument("--"+arg,type=Path,required=True)
    args=parser.parse_args()
    run(args.source,args.fixture,args.reader,args.output)
