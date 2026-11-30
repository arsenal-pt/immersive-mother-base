"""Place complete scene root paths at the two existing station centres with one shared rigid transform."""
from pathlib import Path
import hashlib,json,math,re,sys
import numpy as np

def midpoint(a,b):return [(x+y)/2 for x,y in zip(a,b)]
def axis(v,w):return math.atan2(w[0]-v[0],w[2]-v[2])
def span(a,b):return math.hypot(b[0]-a[0],b[2]-a[2])
def turn(xs,theta):
    c,s=math.cos(theta),math.sin(theta)
    return np.array([c*xs[...,0]+s*xs[...,2],xs[...,1],-s*xs[...,0]+c*xs[...,2]]).T
def sha(x):return hashlib.sha256(x).hexdigest()
def path_curve(role):
    return np.array([r["controls"][1] for r in role["frames"]],dtype=np.float64)
def motion(config,head):
    neutral=path_curve(config["actors"][head])
    v=neutral[0]
    assert np.max(np.abs(v)) < 1e-5
    return {name:path_curve(role) for name,role in config["actors"].items()}
def surface_points(role,indices):
    sets=[]
    for f in role["frames"]:
        q=np.array(f["controls"][0]); xyz=np.array(f["controls"][1]); qv=q[:3]
        bones=np.array(f["bonePositionsRootCentred"])[indices]
        u=2*np.cross(qv,bones)
        sets.append(bones+q[3]*u+np.cross(qv,u)+xyz)
    return np.concatenate(sets)
def main(layout_path,controller_path,low_path,high_path,rise_path,output,lua_libs):
    sys.path.insert(0,str(lua_libs))
    from lupa.lua51 import LuaRuntime
    runtime=LuaRuntime(unpack_returned_tuples=True)
    layout=runtime.execute(layout_path.read_text(encoding="utf8"))
    controller=controller_path.read_text(encoding="utf8")
    delta=re.search(r"local receiverNeutralDelta=\{x=([^,]+),y=([^,]+),z=([^}]+)\}",controller)
    if delta is None:raise ValueError("verified original receiver stance offset missing")
    dx,dy,dz=map(float,delta.groups()); assert dy==0
    low,high,rise=[json.loads(p.read_bytes()) for p in [low_path,high_path,rise_path]]
    assert low["frameCount"]==73 and high["frameCount"]==117 and rise["frameCount"]==662
    assert low["actors"]["fall"]["frames"][-1]==rise["actors"]["recovery"]["frames"][0]
    stations=[]; clips={}
    for label,doc,h,t in [("kick",low,"kick","fall"),("arm-check",high,"check","feed")]:
        curves=motion(doc,h)
        hulls={n:surface_points(row,doc["geometryBoneIndices"]) for n,row in doc["actors"].items()}
        if label=="kick":
            curves["recovery"]=path_curve(rise["actors"]["recovery"])
            hulls["recovery"]=surface_points(rise["actors"]["recovery"],rise["geometryBoneIndices"])
        clips[label]=(curves,hulls,h,t)
    for station in (1,2):
        point=layout.gather.sites[station].formations["2"][1]
        a=[point["x"],point["y"],point["z"]];b=[a[0]+dx,a[1],a[2]+dz]
        mid=np.array(midpoint(a,b))
        for swap in (False,True):
            mark_a,mark_b=(b,a) if swap else (a,b)
            for name,(curves,hulls,h,t) in clips.items():
                src_a,src_b=curves[h][0],curves[t][0]
                src_mid=np.array(midpoint(src_a,src_b));src_mid[1]=0.0
                yaw=math.remainder(axis(mark_a,mark_b)-axis(src_a,src_b),2*math.pi)
                origin=mid-turn(src_mid,yaw)
                transform=lambda xyz:turn(xyz,yaw)+origin
                pa,pb=transform(src_a),transform(src_b)
                assert span(pa,pb)>0 and abs(span(pa,pb)-span(src_a,src_b))<1e-8
                assert max(abs(x-y) for x,y in zip(midpoint(pa,pb)[::2],mid[::2]))<1e-8
                assert abs(math.remainder(axis(pa,pb)-axis(mark_a,mark_b),2*math.pi))<1e-8
                joined=np.concatenate([transform(v) for v in hulls.values()])
                if "recovery" in curves:
                    assert np.max(np.abs(transform(curves["recovery"][0])-transform(curves["fall"][-1])))<1e-6
                stations.append(dict(station=station,currentRolesSwapped=swap,technique=name,legacyStanceSeparation=span(mark_a,mark_b),
                    sceneStartSeparation=span(src_a,src_b),perActorAdjustmentFromLegacyInPlan=span(pa,mark_a),
                    commonPlaybackOrigin=origin.tolist(),commonYawRadians=yaw,
                    approachMarkA=pa.tolist(),approachMarkB=pb.tolist(),partnerHeadingsRadians=[axis(pa,pb),axis(pb,pa)],
                    roleEndpoints={n:transform(row[-1]).tolist() for n,row in curves.items()},
                    sampledPrincipalBoneBounds={"min":np.min(joined,axis=0).tolist(),"max":np.max(joined,axis=0).tolist()}))
    result=dict(scope="Private offline candidate from the actual Command 1 layout in facing.1. Scene root separations and 53 principal-bone bounds preserve the source geometry. Loaded floor, collision, exact standing entry, native command anchors, callbacks and gameplay remain unverified.",
          actualLayoutSha256=sha(layout_path.read_bytes()),actualControllerSha256=sha(controller_path.read_bytes()),
          motionInputs={p.name:sha(p.read_bytes()) for p in (low_path,high_path,rise_path)},candidatePlacements=stations)
    with output.open("x",encoding="utf8") as f:json.dump(result,f,indent=2);f.write("\n")
    print([(x["station"],x["technique"],round(x["legacyStanceSeparation"],4),round(x["sceneStartSeparation"],4),round(x["perActorAdjustmentFromLegacyInPlan"],4)) for x in stations if not x["currentRolesSwapped"]])
if __name__=="__main__":
    main(*(Path(x) for x in sys.argv[1:]))
