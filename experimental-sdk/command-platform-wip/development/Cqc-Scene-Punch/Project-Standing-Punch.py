"""Project the low-morale punch and its matched reaction into the shared Soldier2 control frame."""
from pathlib import Path
import ast,hashlib,importlib.util,json,math,sys
from mathutils import Matrix,Quaternion,Vector
import argparse
cli=argparse.ArgumentParser(description=__doc__)
cli.add_argument("pair",type=Path);cli.add_argument("work",type=Path)
cli.add_argument("--followthrough-output",type=Path)
args=cli.parse_args(sys.argv[sys.argv.index("--")+1:])
pair,work=args.pair,args.work
out=args.followthrough_output or work
follow=args.followthrough_output is not None
if follow: out.mkdir(exist_ok=False)
inverse=pair/"soldier2-binding/inverse-controls"
def checked(path,expected):
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError(path)
    return raw
reader=pair/"render_dds3_pair_r2.py"
checked(reader,"acb130a1c22acf109b974dc2e9084a6301894e92706422180a3979cf355c21ea")
spec=importlib.util.spec_from_file_location("dd_stock_pose",reader)
pose=importlib.util.module_from_spec(spec);spec.loader.exec_module(pose)
pose.p=json.loads(checked(work/"PAIR-2026-2304.PRIVATE.json","3b15ff1d38f572d74cff22a978b2808f73198f4da0572abc585fb8717350872d"))
base=json.loads(checked(inverse/"GANI2-FULL-CONTROLS.PRIVATE.json","390441b7f814365a22d475fbe34fb7993e832bef116e9038161cc0920d2e89e0"))
rig=json.loads(checked(pair/"DDS3-RIG-JOIN.PRIVATE.json","d4f92e666997e888fa4605fa786c456adc8c884e8b89d9189ec5048725b369b6"))
code=checked(inverse/"project_full_gani2_controls.py","1d2ab7efb0e4e57dadc651a2ce71965be05325477014529acf69b4e728264cff")
defs=[n for n in ast.parse(code).body if isinstance(n,ast.FunctionDef) and n.name in ("as_q","bone_pose","relative","controls")]
assert len(defs)==4
shared=dict(Matrix=Matrix,Vector=Vector,Quaternion=Quaternion,contract=base["unitContract"],
            segments=base["controlSlotTypes"],parent=[b["parentIndex"] for b in rig["fmdlBoneHierarchy"]])
exec(compile(ast.Module(body=defs,type_ignores=[]),"<pinned Soldier2 rig mapping>","exec"),shared)
start,end=(2157,2304) if follow else (2096,2157)
_,_,origin,rootq=pose.pose(23,25,2096,"offsets")
front=rootq.normalized() @ Vector((0,0,1))
assert front.x**2+front.z**2>.01
yaw=math.atan2(front.x,front.z);launch=Quaternion((0,1,0),-yaw)
actors={}
roles=[("stagger",23,25),("counter",26,28)] if follow else [("punch",23,25),("recoil",26,28)]
for role,skel,move in roles:
    actor=dict(skel=skel,move=move)
    rows=[]
    for frame in range(start,end+1):
        raw,points,root,rot=pose.pose(skel,move,frame,"offsets")
        quats,pos=shared["bone_pose"](raw,points,actor)
        rot.normalize()
        controls=shared["controls"](quats,pos,root,rot,origin,launch)
        assert len(controls)==56
        rows.append(dict(source=frame,controls=controls,
            bonePositionsRootCentred=[list(rot.conjugated()@(v-root)) for v in pos],
            boneQuatsRootCentred=[shared["as_q"](shared["relative"](rot,q))for q in quats]))
    actors[role]=dict(**actor,frames=rows)
result=dict(scene=base["scene"],frameCount=end-start,terminalSourceFrame=end,sourceSampleRangeInclusive=[start,end],
            controlSlotTypes=base["controlSlotTypes"],unitContract=base["unitContract"],geometryBoneIndices=base["geometryBoneIndices"],
            basis="Shared FOX Y-up playback anchor from DD1 MOVE25 at frame 2096; the reaction preserves its recorded transform.",
            referenceFrame=dict(actor="HM_dds3_main0_demo1",sourceFrame=2096,rebasedSourceXYZ=list(origin),sourceYaw=yaw),
            actors=actors,sidecars=dict(events=None,motionPoints=None),ordinaryGameplayVerified=False)
if follow:
    previous=json.loads(checked(work/"PUNCH-PAIR-CONTROLS.PRIVATE.json","2f08e4ec666522073013752c793446bc7d71055d8388261cb7ab6a7bf47a9cf5"))
    predecessors={"stagger":"punch","counter":"recoil"}
    assert result["referenceFrame"]==previous["referenceFrame"] and previous["terminalSourceFrame"]==start
    for role,prior in predecessors.items():
        assert actors[role]["frames"][0]==previous["actors"][prior]["frames"][-1],role
    result.update(predecessors=predecessors,firstPoseEqualsPreviousTerminal=True,
                  terminalPosture="DD1 continues to stagger and DD10 is moving.")
dest=out/("REPLY-PAIR-CONTROLS.PRIVATE.json" if follow else "PUNCH-PAIR-CONTROLS.PRIVATE.json")
with dest.open("x",encoding="utf-8",newline="\n") as stream:
    json.dump(result,stream,separators=(",",":"));stream.write("\n")
print("PUNCH_CONTROLS",len(rows),len(actors),hashlib.sha256(dest.read_bytes()).hexdigest(),flush=True)
