"""Draw both ordinary DD meshes in the same fixed coordinate system using decoded game motion."""
import argparse
import ast
import hashlib
import importlib.util
import json
import math
import runpy
import struct
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

BODY = "dds3_main0_def.fmdl"
HEADS = ("cm_m0_head0_v009_cov.fmdl", "cm_m0_head0_v011_cov.fmdl")
PINS = {BODY:"284f02d73a6f8ed4aa51ed28655edbe5e8b1c49f7992dd8bc8d17b3ba2bebcb0",
        HEADS[0]:"8a87026eff030a5860bd378784d6401b7cf2741c7e7f694c09cbfdf7a64b2169",
        HEADS[1]:"3537063ec79ff1735f4414464da74f6441f26234f0b6df118ef08c6d6c3f00bb",
        "render_dds3_pair_r2.py":"acb130a1c22acf109b974dc2e9084a6301894e92706422180a3979cf355c21ea"}
SIZE=(720,404)
INK=(237,239,232)
UNIFORMS=((97,164,196),(207,135,82))
SKIN=(190,153,126)
FONT=ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf",15)
TITLE=ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf",19)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def read_meshes(pair,reader):
    for name,pin in PINS.items():
        if digest(pair/name)!=pin:
            raise ValueError(f"Unexpected retained DD mesh source {name}")
    if digest(reader)!="932ac6543f010171496120b2ea4f045481da4cb77d967d444d7bec1d1cc9bc1b":
        raise ValueError("Unknown FMDL reader")
    modspec=importlib.util.spec_from_file_location("imb_private_fmdl",reader)
    mod=importlib.util.module_from_spec(modspec)
    modspec.loader.exec_module(mod)
    binding=json.loads((pair/"DDS3-RIG-JOIN.PRIVATE.json").read_bytes())["fmdlBoneHierarchy"]
    environment=dict(D=pair,fr=mod,np=np,struct=struct,math=math,
        body_hash={b["nameHash32"]:b["boneIndex"] for b in binding},
        stock=np.asarray([b["modelPosition4f"][:3] for b in binding], dtype=np.float32))
    # The retained Blender script owns the same skin groups, joint hashes and bind pivots.
    # Its two numeric readers can run on the CPU without starting an editor or rendering to the game.
    source=pair/"render_dds3_pair_r2.py"
    functions=[n for n in ast.parse(source.read_text(encoding="utf-8-sig")).body
               if isinstance(n,ast.FunctionDef) and n.name in ("load_skinned","skinned")]
    if len(functions)!=2:
        raise ValueError("Both retained skinning functions are required")
    exec(compile(ast.Module(body=functions,type_ignores=[]),str(source),"exec"),environment)
    load=environment["load_skinned"]
    body=load(BODY)["meshes"]
    actors=[]
    triangles=[]
    groups=[]
    index=0
    for actor,head in enumerate(HEADS):
        parts=[*body,*load(head)["meshes"]]
        actors.append(parts)
        for ix,m in enumerate(parts):
            faces=np.asarray(m["faces"],dtype=np.int32)
            if faces.ndim!=2 or faces.shape[1]!=3:
                raise ValueError("Triangle indices are required")
            triangles.append(index+faces)
            groups.extend([actor if ix<len(body) else 2]*len(faces))
            index+=len(m["points"])
    return actors,np.concatenate(triangles),np.asarray(groups),environment["skinned"]


def rotations(q):
    x,y,z,w=q.T
    return np.stack((1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w),
                     2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w),
                     2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)),axis=1).reshape(-1,3,3)


def unit(a):
    a=np.asarray(a,dtype=float)
    return a/np.linalg.norm(a)


def scene_camera():
    view=unit([1,.23,.30])
    right=unit(np.cross([0,1,0],view))
    up=unit(np.cross(view,right))
    return np.asarray([right,up,view]).T


def project(xyz,camera):
    view=(xyz-np.array([.029,.81,-.017]))@camera
    xy=view[:,:2]*[152,-152]+[360,209]
    return np.rint(xy).astype(int),view[:,2]


def backdrop(cam):
    im=Image.new("RGB",SIZE,(33,42,49))
    pen=ImageDraw.Draw(im)
    for t in np.arange(-3.5,3.6,.5):
        for ends in ([[t,0,-3.5],[t,0,3.5]],[[-3.5,0,t],[3.5,0,t]]):
            ii,_=project(np.asarray(ends),cam)
            pen.line(ii.reshape(-1).tolist(), fill=(62,76,82),width=1)
    return im


def make_frame(poses,actors,faces,groups,skinned,cam,background,number, *, labels=True):
    vertices=[]
    for k,parts in enumerate(actors):
        p=poses[k]
        transform=rotations(p[:,3:])
        vertices.extend(skinned(m,transform,p[:,:3]) for m in parts)
    world=np.concatenate(vertices)
    xy,depth=project(world,cam)
    if xy[:,0].min()<3 or xy[:,0].max()>SIZE[0]-3 or xy[:,1].min()<35 or xy[:,1].max()>SIZE[1]-30:
        raise ValueError(f"An actor leaves the fixed camera at sample {number}: {xy.min(0)} {xy.max(0)}")
    tri=world[faces]
    normal=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    length=np.linalg.norm(normal,axis=1)
    normal/=np.maximum(length[:,None],1e-10)
    # Two-sided rendering keeps the original clothing surfaces, including thin details.
    away=normal@cam[:,2]<0
    normal[away]*=-1
    light=.38+.62*np.maximum(0.,normal@unit([.78,1,-.25]))
    shade=np.clip((light*63).astype(int),0,63)
    palette=[tuple(round(c*(bucket/63)) for c in pigment)
             for pigment in (*UNIFORMS,SKIN) for bucket in range(64)]
    order=np.argsort(depth[faces].mean(axis=1),kind="stable")
    polys=xy[faces[order]].reshape(-1,6).tolist()
    indices=(64*groups[order]+shade[order]).tolist()
    im=background.copy()
    pen=ImageDraw.Draw(im)
    for poly,color in zip(polys,indices):
        pen.polygon(poly,fill=palette[color])
    if not labels:
        return im
    pen.rectangle((0,0,SIZE[0],36),fill=(25,32,38))
    pen.text((12,4),"Diamond Dogs   /   Counter and recovery",font=TITLE,fill=INK)
    phase=number%714
    caption=("Exchange" if phase<167 else "Partner recovers" if phase<618 else "Walking role change")
    if number and phase==0:caption="Next opening pose"
    pen.rectangle((0,373,SIZE[0],403),fill=(25,32,38))
    pen.text((12,377),f"{number/30:05.1f} s    {caption}",font=FONT,fill=INK)
    pen.text((407,377),"Private motion preview  ·  authored timing",font=FONT,fill=(191,202,202))
    return im


def main(args):
    work=args.work
    check=runpy.run_path(str(work/"Check-Counter-Cycle.py"))
    clips,_=check["load_actions"](args.contact,args.watch)
    steps=json.loads(args.steps.read_bytes())
    poses,_,_=check["assemble"](clips,np.array(steps["mirroredStationTranslation"]),rounds=2)
    geometry=read_meshes(args.pair,args.reader)
    cam=scene_camera()
    bg=backdrop(cam)
    selected=(0,20,48,87,130,167,265,401,550,618,658,714,754,1000,1332,1428)
    def draw(i):return make_frame(poses[:,i],*geometry,cam,bg,i)
    if args.movie:
        import av
        dest=work/"Diamond-Dogs-counter-role-cycle.mp4"
        if dest.exists():raise FileExistsError(dest)
        with av.open(str(dest),"w",options={"movflags":"+faststart"}) as movie:
            st=movie.add_stream("libx264",rate=15)
            st.width,st.height=SIZE
            st.pix_fmt="yuv420p";st.codec_context.thread_count=1;st.options={"crf":"19","preset":"fast"}
            for i in range(0,1429,2):
                im=draw(i)
                for packet in st.encode(av.VideoFrame.from_image(im)):movie.mux(packet)
            for packet in st.encode():movie.mux(packet)
        print(dest,digest(dest),flush=True)
    else:
        tile=(360,202);sheet=Image.new("RGB",(4*tile[0],4*tile[1]))
        for n,i in enumerate(selected):
            im=draw(i)
            sheet.paste(im.resize(tile,Image.Resampling.LANCZOS),((n%4)*tile[0],(n//4)*tile[1]))
        dest=work/"Diamond-Dogs-counter-role-contact-sheet.png"
        with dest.open("xb") as stream:sheet.save(stream,format="PNG")
        print(dest,digest(dest),"faces",len(geometry[1]),flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    for key in ("work","contact","watch","steps","pair","reader"):
        ap.add_argument(key,type=Path)
    ap.add_argument("--movie",action="store_true")
    main(ap.parse_args())
