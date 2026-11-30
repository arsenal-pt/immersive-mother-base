"""Check both Command deck stations and render the corrected soldier motions from the same poses."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import runpy

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def checked(path, digest):
    if sha(path) != digest:
        raise ValueError(f"Unreviewed input {path.name}")


def read(path):
    return json.loads(path.read_bytes())


def write(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False)


def get_scene(private, work, pair, reader):
    qual = private / "QUALIFY-PAIRED2.PRIVATE.json"
    checked(qual, "c13d6bf735e11dab898796f6796f82abe34b533d6552769298158387ea64f8b1")
    base = private.parent
    contact = base/"imb-cqc-soldier-counter-20261118/counter-ground/forward-contact"
    watch = base/"imb-counter-watch-20261118"
    steps = base/"imb-cqc-soldier-counter-20261118/role-steps/STEP-CONTROLS.PRIVATE.json"
    checked(steps, "d5ebf1701e9a2b191a2f832d4f7f5dadafa2c1363fa96df21e7ec91a27b86e7b")
    solve = runpy.run_path(str(work/"Check-Counter-Cycle.py"))
    clips, _ = solve["load_actions"](contact, watch)
    clips["watch_a"] = clips["watch_a"][18:]
    fitted = private/"paired2/positions"
    for name, filename, pin in (
        ("counter", "corrected-lead.world.f32", "3cb2aca03eafbe1660f0beef31e52f800f7791318a492cff5e277913d4f967be"),
        ("fall", "ddwalk_fall/ddwalk_fall.world.f32", "505c0686ceadb1f4fb571d47cc0b597f919f734b9ed281ebf4a26a037b5bf1e2"),
        ("recover_b", "ddwalk_recover_b/ddwalk_recover_b.world.f32", "9e1e4cb3474f47ce6ae5ccffd4ec50867653a9a0c82b5515115981a754ae8933"),
    ):
        checked(fitted/filename, pin)
        clips[name] = np.fromfile(fitted/filename, "<f4").reshape(-1, 96, 7)
    poses, joins, order = solve["assemble"](clips, np.array(read(steps)["mirroredStationTranslation"]), rounds=4)
    if poses.shape != (2, 2857, 96, 7) or max(r["largestJointMm"] for r in joins) > 2:
        raise ValueError("The actors or the full four-round timeline differs")
    render = runpy.run_path(str(Path(__file__).with_name("Render-Counter-Cycle.py")))
    geometry = render["read_meshes"](pair, reader)
    return poses, order, render, geometry


def check_stations(poses, geometry, work, out):
    routes = work/"approaches/COUNTER-APPROACHES.PRIVATE.json"
    checked(routes, "cf7fb71cacc733db20183f623cb2d8b53971b180f30037f1ef85b69d48b0cc5d")
    stations = read(routes)["stations"]
    axis = np.subtract(stations[1]["center"], stations[0]["center"])
    axis[1] = 0
    axis /= np.linalg.norm(axis)
    bounds, rows = [], []
    for station in stations:
        yaw = station["openingYawRadians"]
        c, s = math.cos(yaw), math.sin(yaw)
        rotation = np.array([[c,0,s],[0,1,0],[-s,0,c]])
        origin = np.asarray(station["openingWorldOrigin"])
        xyz = poses[..., :3] @ rotation.T + origin
        marks = {m["role"]: np.asarray(m["xyz"])[[0,2]] for m in station["marks"]}
        errors, return_walks, changes = [], [], []
        for role_round in range(5):
            for actor in range(2):
                # Performers retain their side while the choreography rotates and the roles exchange.
                role = ("lead", "partner")[actor]
                root = xyz[actor, role_round*714, 0, [0,2]]
                errors.append(float(np.linalg.norm(root - marks[role])*1000))
                if role_round:
                    start = xyz[actor,role_round*714-96,0,[0,2]]
                    return_walks.append(float(np.linalg.norm(start-root)))
                    changes.append(float(np.linalg.norm(np.diff(xyz[actor,role_round*714-96:role_round*714+1,0,:][:,[0,2]],axis=0),axis=1).max()))
        if max(errors) > 2:
            raise ValueError(f"Station {station['station']} differs at a role change: {max(errors):.3f} mm")
        extents=[]
        for actor, meshes in enumerate(geometry[0]):
            # Linear blend skinning combines nonnegative unit-sum vertex contributions.
            # A sphere around each contributing bone bounds its rotated bind offset.
            radii=np.zeros(96); used=np.zeros(96, dtype=bool)
            for mesh in meshes:
                weights=mesh["w"]
                if not np.allclose(weights.sum(axis=1), 1, rtol=0, atol=1e-6) or np.any(weights<0):
                    raise ValueError("Mesh no longer admits the bone-sphere surface bound")
                mask=weights>0
                joints=mesh["target"][mask]
                np.maximum.at(radii, joints, np.linalg.norm(mesh["local"][mask], axis=-1))
                used[joints]=True
            qs = poses[actor, :, :, 3:].astype(float)
            norm2 = (qs*qs).sum(axis=-1)
            scale = np.abs(1.0-norm2)+norm2
            radii_by_frame = radii * scale
            projected = xyz[actor] @ axis
            extents.append((float((projected-radii_by_frame)[:,used].min()),
                            float((projected+radii_by_frame)[:,used].max())))
        bounds.append((min(lo for lo,_ in extents), max(hi for _,hi in extents)))
        rows.append(dict(station=station["station"], marks=[m["name"] for m in station["marks"]],
                         worstRootMarkErrorMm=max(errors), testedMarkReturns=len(errors),
                         returnDisplacementMetres=[min(return_walks),max(return_walks)],
                         largestReturnRootStepMetres=max(changes), oppositeMarkDistanceMetres=float(np.linalg.norm(marks["lead"]-marks["partner"]))))
    gap = bounds[1][0] - bounds[0][1]
    if gap <= 0:
        raise ValueError("Station envelopes overlap in projection; exact mesh comparison is required")
    write(out,dict(status="PRIVATE_SEPARATE_COUNTER_STATIONS", stations=rows, sampledPosesPerSoldier=2857,
                   independentClocks=True, normalisedStationAxis=axis.tolist(), projectionBoundsMetres=bounds,
                   lowerBoundOnSurfaceSeparationMetres=gap, deckRouteSha256=sha(routes),
                   scope="Four sampled soldier bodies during the four rounds, with any relative clock offset. Lead-in navigation, bystanders and native contacts require the game.",
                   nativeGameplay=False))
    print("Surface separation bound",round(gap,4),"m; role mark error",round(max(r["worstRootMarkErrorMm"] for r in rows),4),"mm")


def preview_records(poses, order, render, geo, private, out):
    out.mkdir()
    clean=out/"clean"; clean.mkdir()
    selected={}
    for name, actor, action, english in (("ddwalk_counter",0,"counter","Standing counter"),
                                        ("ddwalk_fall",1,"fall","Partner falls"),
                                        ("ddwalk_recover_b",1,"recover_b","Partner gets up and sets feet")):
        entry=next(item for item in order[actor] if item["round"]==1 and item["action"]==action)
        start, end=entry["start"], entry["end"]
        times=sorted({*range(start,end,3),end})
        selected[name]=(times,end+1,english,"nlab_"+name+".gani")
    # The last pose equals the opening pose at the cycle boundary. Encode it only once in the loop.
    selected["grounded-counter-cycle"]=(list(range(0,1428,4)),1428,"Counter drill and walked role exchange","cqc_grounded_counter")
    all_times=sorted({time for values in selected.values() for time in values[0]})
    camera=render["scene_camera"](); background=render["backdrop"](camera)
    for index in all_times:
        frame=render["make_frame"](poses[:,index],*geo,camera,background,index,labels=False)
        frame.save(clean/f"{index:04d}.png",compress_level=3)
    fonts=Path("C:/Windows/Fonts")
    heading=ImageFont.truetype(str(fonts/"segoeuib.ttf"),18)
    caption=ImageFont.truetype(str(fonts/"segoeui.ttf"),14)
    result={}
    max_output=16*1024*1024
    for name,(times,end,label,identifier) in selected.items():
        frames=[]; durations=[]
        for idx,tick in enumerate(times):
            src=Image.open(clean/f"{tick:04d}.png").convert("RGB")
            frame=Image.new("RGB",(576,372),(25,32,38))
            frame.paste(src.resize((576,322),Image.Resampling.LANCZOS),(0,28))
            pen=ImageDraw.Draw(frame)
            pen.text((10,2),label,font=heading,fill=(236,240,241))
            pen.text((10,350),identifier,font=caption,fill=(205,218,222))
            role="Full role cycle" if name=="grounded-counter-cycle" else "Clip excerpt"
            pen.text((568,350),role+"  ·  authored timing",font=caption,fill=(205,218,222),anchor="ra")
            if idx==len(times)//3:frame.save(out/(name+".thumbnail.png"))
            frames.append(frame.quantize(128,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE))
            stop=times[idx+1] if idx+1<len(times) else end
            durations.append(10*(round((stop-times[0])*100/30)-round((tick-times[0])*100/30)))
        dest=out/(name+".titled.gif")
        frames[0].save(dest,save_all=True,append_images=frames[1:],duration=durations,loop=0,optimize=False,disposal=1)
        del frames
        with Image.open(dest) as gif:
            if gif.info.get("loop")!=0:raise ValueError("Missing repetition")
            total=0
            for index in range(gif.n_frames):
                gif.seek(index);total+=gif.info["duration"]
            count=gif.n_frames
        if total!=sum(durations) or dest.stat().st_size>max_output:
            raise ValueError("Incomplete reference timing or oversized media")
        thumb=out/(name+".thumbnail.png")
        result[name]=dict(label=label,id=identifier,cleanFrames=[f"clean/{t:04d}.png" for t in times],
                          authoredFrameRange=[times[0],end if name=="grounded-counter-cycle" else end-1],
                          encodedFrames=count,displayMs=total,gif=dest.name,gifSHA256=sha(dest),
                          still=thumb.name,stillSHA256=sha(thumb),bytes=dest.stat().st_size)
    expanded=private/"scene.10/SCENE-TRIAL-VERIFIED.json"
    write(out/"PRIVATE-FOOTWORK-VISUALS.json",dict(version=read(expanded)["version"],archiveSHA256=read(expanded)["archiveSHA256"],
          source="Owned game scene and staged ordinary Soldier2 motions",rig="Matched 96-bone DD bodies",
          authoredRate=30,gamePlaybackRate="Unknown",nativeFootage=False,clips=result))
    print("Reviewed motion media",[(k,v["encodedFrames"],v["displayMs"]) for k,v in result.items()])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=["stations","previews"])
    for key in ("private","work","pair","reader","out"):
        parser.add_argument(key,type=Path)
    args=parser.parse_args()
    poses,order,drawing,meshes=get_scene(args.private,args.work,args.pair,args.reader)
    if args.mode=="stations":
        check_stations(poses,meshes,args.work,args.out)
    else:
        preview_records(poses,order,drawing,meshes,args.private,args.out)
