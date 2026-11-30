"""Render both physical DD soldiers through the role exchange using one fixed camera and fixed deck marks."""
from pathlib import Path
import importlib.util
import json
import sys
import bpy
import numpy as np
from mathutils import Vector

def render(pair, helper, arrays, out, existing=None):
    out.mkdir()
    modspec=importlib.util.spec_from_file_location("verified_station_mesh",helper)
    skin=importlib.util.module_from_spec(modspec)
    modspec.loader.exec_module(skin)
    model=skin.loader(pair)
    with np.load(arrays,allow_pickle=False) as data:
        world=data["world"]; phase=data["phase"]; marks=data["marks"]
    assert world.shape==(620,2,96,7)
    scene=model.scene_reset()
    scene.render.resolution_x=624;scene.render.resolution_y=400
    scene.render.resolution_percentage=100;scene.display.render_aa="FXAA"
    bpy.context.scene.world.color=(.065,.075,.082)
    body=model.load_skinned(skin.BODY)
    actors=[]
    for number,(head,color) in enumerate(zip(skin.HEADS,skin.COLORS)):
        meshes=[]
        for part,meshset in enumerate((body,model.load_skinned(head))):
            for i,mesh in enumerate(meshset["meshes"]):
                obj=model.add_mesh(f"soldier-{number}-{part}-{i}",mesh,color if part==0 else (.65,.49,.38))
                meshes.append((mesh,obj))
        actors.append(meshes)
    center=Vector(model.coords(np.asarray([[*marks.mean(axis=0)]],dtype=np.float32))[0])
    center.z=.90
    model.plane(center,-.008)
    for mark,color in zip(marks,skin.COLORS):
        skin.station(mark,color)
    axis=marks[1]-marks[0]
    side=Vector((axis[2],axis[0],0)).normalized()
    scene.camera=model.camera(center,side*6+Vector((0,0,2.2)),3.45)
    starts=[i for i,p in enumerate(phase) if i==0 or phase[i-1]!=p]
    frames=sorted(set(range(0,len(phase),3)) | set(starts) | {s-1 for s in starts if s} | {len(phase)-1})
    if existing:
        rendered=json.loads((existing/"FRAMES.PRIVATE.json").read_bytes())["frames"]
        assert rendered==frames
        frames=[f for f in range(len(phase)) if f not in set(rendered)]
    for idx in frames:
        for n,parts in enumerate(actors):
            qm,pt=skin.transforms(world[idx,n])
            for mesh,obj in parts:
                xyz=model.skinned(mesh,qm,pt)
                obj.data.vertices.foreach_set("co",model.coords(xyz).ravel())
                obj.data.update()
        scene.render.filepath=str(out/f"frame-{idx:03}.png")
        bpy.ops.render.render(write_still=True)
    (out/"FRAMES.PRIVATE.json").write_text(json.dumps(dict(frames=frames,phases=[str(phase[i]) for i in frames],
        endFrame=len(phase),sourceFramesPerSecond=30,meshHashes=skin.PINS,gameplay=False),indent=2),encoding="utf8")
    print("WHOLE LOOP",len(frames),"images")

if __name__=="__main__":
    render(*(Path(x).resolve() for x in sys.argv[sys.argv.index("--")+1:]))
