
"""Private projection of exactly45 saved NAV OBJ exports; no extraction or runtime operations."""
from pathlib import Path
import datetime,hashlib,json,math,os,stat
O=Path(__file__).parent
N=Path("G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/motherbase-native")
def ident(s):return [s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns]
def write(name,value):
 b=(json.dumps(value,separators=(",",":"),ensure_ascii=False)+"\n").encode()
 with (O/name).open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 return {"path":str(O/name),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
raw=(O/"NAV-SOURCE-STAT-ALLOWLIST.json").read_bytes()
assert hashlib.sha256(raw).hexdigest()=="a15eb6c428441092dd821d61d0bd92d9dea7e5e232320e7eb2a27adb187cd98c"
plan=json.loads(raw);assert len(plan["files"])==45 and plan["totalBytes"]<=8*1024**2
total=0;templates={};sources=[]
for row in plan["files"]:
 p=Path(row["path"]);pre=p.lstat()
 assert ident(pre)==row["physicalStat"] and stat.S_ISREG(pre.st_mode) and not(getattr(pre,"st_file_attributes",0)&0x400) and not p.is_symlink()
 with p.open("rb") as f:
  held_pre=os.fstat(f.fileno());assert ident(held_pre)==ident(pre)
  b=f.read(row["bytes"]+1);held_post=os.fstat(f.fileno())
 post=p.stat();assert len(b)==row["bytes"] and ident(held_pre)==ident(held_post)==ident(post)==ident(pre)
 total+=len(b);assert total<=8*1024**2
 sha=hashlib.sha256(b).hexdigest();ref=Path(row["gamePath"]).stem
 sources.append({**row,"sha256":sha,"heldAndPathIdentityStable":True,"postPhysicalStat":ident(post)})
 verts=[];faces=[]
 for line in b.decode("ascii").splitlines():
  fields=line.split()
  if not fields:continue
  if fields[0]=="v":
   v=[float(x) for x in fields[1:4]];assert len(v)==3 and all(math.isfinite(x) for x in v);verts.append(v)
  elif fields[0]=="f":
   indices=[int(x.split("/")[0])-1 for x in fields[1:]];assert len(indices)>=3 and all(0<=i<len(verts) for i in indices)
   faces.append(indices)
 assert len(verts)==row["expectedVertices"] and len(faces)==row["expectedFaces"]
 planes={};slopes=[];vertical_count=0;triangle_count=0
 for face_index,indices in enumerate(faces):
  for fan in range(1,len(indices)-1):
   ids=[indices[0],indices[fan],indices[fan+1]];v=[verts[i] for i in ids];triangle_count+=1
   area2=(v[1][0]-v[0][0])*(v[2][2]-v[0][2])-(v[1][2]-v[0][2])*(v[2][0]-v[0][0])
   ys=[x[1] for x in v];span=max(ys)-min(ys)
   tri={"points":[[x[0],x[2]] for x in v],"vertexY":ys,"sourceFace":face_index,"fanTriangle":fan-1,"sourceVertexIndices":ids}
   if abs(area2)<=1e-10:vertical_count+=1;continue
   if span<=1e-4:
    y=sorted(ys)[1];key=repr(y)
    plane=planes.setdefault(key,{"localY":y,"heightRange":[min(ys),max(ys)],"contours":[]})
    plane["heightRange"]=[min(plane["heightRange"][0],min(ys)),max(plane["heightRange"][1],max(ys))]
    tri["exactlyHorizontal"]=ys[0]==ys[1]==ys[2];plane["contours"].append(tri)
   else:slopes.append(tri)
 templates[ref]={"id":ref,"sourceRef":ref,"gamePath":row["gamePath"],"sourceSha256":sha,"sourceNavSha256":row["sourceNavSha256"],"airVolume":row["airVolume"],"bounds":row["sourceBounds"],"vertexCount":len(verts),"faceCount":len(faces),"triangleCount":triangle_count,"planes":sorted(planes.values(),key=lambda x:x["localY"]),"slopedSurfaces":slopes,"verticalProjectionTriangleCount":vertical_count}
assert total==plan["totalBytes"] and len(templates)==45
result={"schema":1,"status":"PRIVATE_SAVED_NAV_HORIZONTAL_SURFACES_NOT_STORIES_OR_SAFE_NAV","classification":{"horizontalYSpanMaxMetres":1e-4,"zeroProjectedAreaThreshold":1e-10,"planeGrouping":"exact median source vertex Y; no rounded height bins or cross-height merging","triangulation":"original face triangle fan; raw disconnected triangles retained; no hull/union/plane bridging","sourceCoordinates":"exact parsed OBJ x/y/z floats; vertexY retained per triangle","airVolume":"retained provenance but excluded from floor plans"},"totalSourceBytesRead":total,"sourceLimitBytes":8*1024**2,"templates":templates}
a=write("NAV-TEMPLATE-PLANES.json",result)
b=write("NAV-SOURCE-PROVENANCE.json",{"utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"status":"45_EXACT_SAVED_OBJ_READ_ONCE_STABLE","statAllowlistSha256":hashlib.sha256(raw).hexdigest(),"readBytes":total,"files":sources})
print(json.dumps({"templates":a,"provenance":b,"groundTemplates":sum(not x["airVolume"] for x in templates.values()),"horizontalPlanes":sum(len(x["planes"]) for x in templates.values() if not x["airVolume"]),"horizontalTriangles":sum(sum(len(q["contours"]) for q in x["planes"]) for x in templates.values() if not x["airVolume"]),"slopedTriangles":sum(len(x["slopedSurfaces"]) for x in templates.values() if not x["airVolume"])}))
for name in ("Survey-Ground-Floor.py","Survey-Roof-Footprints.py","Plan-Ground-Floor-Rooms.py"):
 p=N.parent/"motherbase-interior-pilot"/name;b=p.read_bytes()
 try:s=b.decode("utf-8-sig")
 except UnicodeDecodeError:s=b.decode("cp1252")
 print("AUTHORED_SURVEY_SOURCE",name,len(b),hashlib.sha256(b).hexdigest())
 for l in s.splitlines():
  if any(x in l for x in (".json","Path(","OUT=","OUT =")):print(l[:400])
p=Path("E:/MGSV Modding/Projects/MotherBase-Extraction/Command1-Ground-Floor-Rooms/Built-Room-Layout.json")
s=p.stat();assert s.st_size<=2*1024**2;b=p.read_bytes();d=json.loads(b)
print("COMMAND1_LAYOUT",str(p),len(b),hashlib.sha256(b).hexdigest(),"KEYS",list(d))
for k,v in d.items():print("LAYOUT_FIELD",k,type(v).__name__,len(v) if hasattr(v,"__len__") else v,str(v)[:1800])
