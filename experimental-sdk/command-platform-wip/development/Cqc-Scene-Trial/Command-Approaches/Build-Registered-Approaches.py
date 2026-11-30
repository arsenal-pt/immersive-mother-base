"""Build the Command 1 punch, kick and grounded walk-ins from the registered standing routes."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys

FRT = "5bf10fb25eb40c7d4d08e115432731f1f07bbf99746cb478620571e76dbb9906"
FPK = "7c522e7aff653651301994d802fa4af46cd2f188d8df57db202dd3c516a748b3"
MEMBER = Path("Assets/tpp/level/mission2/nlab/nlab_routes.frt")

def sha(data):
    return hashlib.sha256(data).hexdigest()

def checked(path, expected):
    data = path.read_bytes()
    if sha(data) != expected:
        raise ValueError("Source differs at " + str(path))
    return data

def read_routes(raw):
    if len(raw) != 147116 or raw[:4] != b"ROUT" or struct.unpack_from("<HH",raw,4) != (3,748):
        raise ValueError("Expected the scene.25 Command route set")
    ids,defs,positions,tables,events = struct.unpack_from("<5I",raw,8)
    assert 28 <= ids < defs < positions < tables < events < len(raw)
    hashes = struct.unpack_from("<748I",raw,ids)
    assert tuple(sorted(set(hashes))) == hashes
    rows = {}
    for ordinal,key in enumerate(hashes):
        at = defs + 16*ordinal
        p,t,e,node_count,event_count = struct.unpack_from("<IIIHH",raw,at)
        p,t,e = at+p,at+t,at+e
        assert positions<=p and p+12*node_count<=tables and tables<=t and t+4*node_count<=events
        assert events<=e and e+48*event_count<=len(raw)
        rows[key] = (p,t,e,node_count,event_count,ordinal)
    assert sum(row[3] for row in rows.values()) == 1511
    return rows

def convert(binary, path, temp):
    env = dict(os.environ, TEMP=str(temp), TMP=str(temp), DOTNET_PROCESSOR_COUNT="2")
    completed = subprocess.run([str(binary),str(path)],cwd=path.parent,env=env,timeout=60,
                               capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
    if completed.returncode:
        raise RuntimeError("FPK converter failed: "+completed.stderr.decode(errors="replace")[-400:])

def verify_floor(project,native,work,records):
    source = native/"motherbase-floorplanner-20261110/source"
    survey = native/"motherbase-floorplanner-20261103/geometry/planner-geometry.json"
    checked(survey,"fc2c688b5c5d9d73c44402699113864a0b6d90a9188b1774d9cf310095756b79")
    checker = project/"source-review/floor-planner-20261110-workspace/Station-Placement/Check-Station-Footprint.cjs"
    checked(checker,"cdcda3da3f12c3420e7becc7884ea385ce89e297011f40a46a7fc9e4aa109d3e")
    draft_file = native/"motherbase-floorplanner-20261103/user-plan/floor-planner-draft.json"
    draft_raw=draft_file.read_bytes()
    draft=json.loads(draft_raw)
    assert draft["draft"]["geometryRevision"] == sha(survey.read_bytes())
    reports={}
    for drill in ("punch","kick","grounded"):
        reports[drill]={}
        for side in ("lead","partner","both"):
            groups=[]
            for station in (1,2):
                items=[r for r in records if r["drill"]==drill and r["station"]==station
                       and (side=="both" or r["side"]==side)]
                points=[dict(zip("xyz",pos)) for r in items for pos in (r["entry"],r["standing"])]
                group={"slot":station,"points":points}
                if side!="both":
                    group["kind"]="standing-pair"
                groups.append(group)
            options={"source":str(source),"geometry":str(survey),"annotations":draft["draft"]["annotations"],
                     "platformId":"ly003:0","floorId":"ly003:0:nav-y:-0.05065632","stations":groups}
            call=subprocess.run(["node",str(checker)],input=json.dumps(options),text=True,capture_output=True,
                                cwd=work,timeout=45)
            if call.returncode:
                raise RuntimeError(drill+" "+side+" floor check: "+call.stderr[-800:])
            reports[drill][side]=json.loads(call.stdout)
    assert draft_file.read_bytes()==draft_raw
    return {"draftSHA256":sha(draft_raw),"revision":draft["revision"],"results":reports}

def build(native,project,controller,work):
    work.mkdir(parents=True,exist_ok=False)
    temp=work/"temp"
    temp.mkdir()
    routes=native/"imbgr24b"
    parent=checked(routes/"candidate/nlab_routes.frt",FRT)
    package=checked(routes/"reopen/nlab_training.fpk",FPK)
    plan=json.loads(checked(native/"mbkickroutes/APPROACH-PLAN.PRIVATE.json",
        "29ebc37dcc8accdfc4c063a492987e0a882209a8ff49f9293d7d9baf795fb4a2"))
    assert len(plan)==8
    sys.path.insert(0,str(project.parent/"python-libs"))
    from lupa.lua51 import LuaRuntime
    lua=checked(controller,"abfadefb22339dadee15a80cd372bf45eb9a85f6b0aeca6baab71b4b707bfa45").decode()
    block=lua.split("local counterProfile=(function()",1)[1].split("end)()",1)[0]
    profile=LuaRuntime().execute(block)
    for i in (1,2):
        for j in (1,2):
            p=profile.stations[i].marks[j]
            plan.append(dict(drill="grounded",site=i,side=str(p.role),hash=int(p.hash),name=str(p.name),
                             x=p.xyz[1],y=p.xyz[2],z=p.xyz[3],yaw=p.routeYawDegrees))
    assert len({u["hash"] for u in plan})==12
    typed=json.loads((routes/"FOX-ROUTES.PRIVATE.json").read_bytes())
    reference={r["hash"]:r["nodes"] for r in typed["source"]+typed["added"]}
    rows=read_routes(parent)
    mutated=bytearray(parent)
    allowed=set()
    records=[]
    for u in plan:
        key=u["hash"]; p,t,e,count,n_events,ordinal=rows[key]
        assert count==2 and n_events==3 and struct.unpack_from("<4H",parent,t)==(1,0,2,1)
        walk=struct.pack("<12I",591731182,*([0]*11))
        assert parent[e:e+96]==walk+walk and struct.unpack_from("<IIH",parent,e+96)==(561913624,1,65535)
        assert parent[e+108:e+144]==bytes(36)
        end=struct.unpack_from("<3f",parent,p+12)
        assert struct.unpack_from("<3f",parent,p)==end and math.dist(end,[u[k] for k in "xyz"])<.00001
        before=reference[key]
        assert all(tuple(node[k+"b"] for k in "xyz")==struct.unpack_from("<3I",parent,p+12*j) for j,node in enumerate(before))
        yaw=struct.unpack_from("<H",parent,e+106)[0]*2*math.pi/65535
        assert abs((math.degrees(yaw)-u["yaw"]+180)%360-180)<.004
        start=(end[0]-.6*math.sin(yaw),end[1],end[2]-.6*math.cos(yaw))
        struct.pack_into("<f",mutated,p,start[0]);struct.pack_into("<f",mutated,p+8,start[2])
        allowed.update(range(p,p+4));allowed.update(range(p+8,p+12))
        entry=struct.unpack_from("<3f",mutated,p)
        records.append(dict(drill=u["drill"],station=u["site"],side=u["side"],name=u["name"],hash32=key,
                            ordinal=ordinal,entry=entry,standing=end,facingRadians=yaw,offset=p))
    changes={i for i,(a,b) in enumerate(zip(parent,mutated)) if a!=b}
    assert changes<=allowed and len(allowed)==96 and read_routes(mutated)==rows
    inverse=bytearray(mutated)
    for i in allowed: inverse[i]=parent[i]
    assert bytes(inverse)==parent
    floor=verify_floor(project,native,work,records)
    gs=routes/"tools/GzsTool.exe"
    checked(gs,"7c36a2b8bae42cea573dd38aa922c9215f1e19f90f08fa943afb6d49af87d809")
    manifests=(routes/"reopen/nlab_training.fpk.xml").read_bytes()
    for kind,payload in (("control",parent),("candidate",mutated)):
        folder=work/kind
        member=folder/"nlab_training_fpk"/MEMBER
        member.parent.mkdir(parents=True)
        member.write_bytes(payload)
        xml=folder/"nlab_training.fpk.xml"
        xml.write_bytes(manifests);convert(gs,xml,temp)
    assert (work/"control/nlab_training.fpk").read_bytes()==package
    verify=work/"verify";verify.mkdir()
    out=verify/"nlab_training.fpk"
    shutil.copyfile(work/"candidate/nlab_training.fpk",out)
    convert(gs,out,temp)
    tree=verify/"nlab_training_fpk"
    assert [x.relative_to(tree) for x in tree.rglob("*") if x.is_file()]==[MEMBER]
    assert (tree/MEMBER).read_bytes()==mutated and out.with_suffix(".fpk.xml").read_bytes()==manifests
    receipt={"parentFRTHash":FRT,"parentFPKHash":FPK,"routes":records,"editedBytes":len(changes),
             "candidateFRT":sha(mutated),"package":str(out),"packageBytes":out.stat().st_size,
             "packageSHA256":sha(out.read_bytes()),"inverseExact":True,"untouchedRoutes":736,"floor":floor}
    (work/"REGISTERED-WALK-INS.PRIVATE.json").write_text(json.dumps(receipt,indent=2),encoding="utf-8")
    print(len(records),"registered walk-ins; package",receipt["packageSHA256"],"verified on floor revision",floor["revision"])

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    for arg in ("native","project","controller","output"):cli.add_argument("--"+arg,required=True,type=Path)
    a=cli.parse_args()
    build(a.native.resolve(),a.project.resolve(),a.controller.resolve(),a.output.resolve())
