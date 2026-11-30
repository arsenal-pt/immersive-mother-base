
"""Build private layout3 planner layers from saved source-checked geometry; never game commands."""
from pathlib import Path
import json,hashlib,math,os,datetime
O=Path(__file__).parent
N=Path("G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/motherbase-native")
R=Path("E:/MGSV Modding/Projects/MotherBase-Extraction/Command1-Ground-Floor-Rooms")
sources=[]
def read(p,key,expected=None):
 b=Path(p).read_bytes();h=hashlib.sha256(b).hexdigest()
 if expected:assert h==expected,(key,h)
 sources.append({"id":key,"path":str(p),"bytes":len(b),"sha256":h})
 return json.loads(b)
def put(name,d,pretty=False):
 b=(json.dumps(d,indent=2 if pretty else None,separators=None if pretty else (",",":"),ensure_ascii=False)+"\n").encode()
 with (O/name).open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 return {"path":str(O/name),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
native=read(Path("E:/MGSV Modding/Projects/NPC-Test-Area/Debug/data/motherbase-native-map.json"),"native-map","cc4ec708a864d385a663b548f7afd3b6638a485bc20253fe235853ae533fd8ef")
inv=read(O/"PLATFORMS-TRANSFORMS.json","platform-transforms","9737c32af90755cbf99a7dac32e6e59e510681aed5d20763b378d44d0769efb1")
nav=read(O/"NAV-TEMPLATE-PLANES.json","nav-planes","a18d13631bb2273904eefebe6891c5c5eccdb6bf4b065cbccdbd7f4ee0bae4aa")
prov=read(O/"NAV-SOURCE-PROVENANCE.json","nav-provenance","36130ecf44b200b9355be8038003077a49f802a8b24951ddfd9626e711d23ec2")
height=read(O/"DIVISION-HEIGHT-PROOF.json","division-height","c4a7fdda354d463013de33240b950178221557847acd03d585dfdc1a2f89ed27")
structures=read(N.parent/"motherbase-interiors/structure-instances.json","structures","168702c716b54cf40e70fc182e9d8db6989c3533b2a8b57a61fc5d549be02cf7")
room=read(R/"Built-Room-Layout.json","command1-authored-cavity","61d8c491c8757c56f3c236e927739fc8153f9e41a2f4a92c267f055b8ded1d55")
wall=read(R/"Ground-Level-Survey.json","command1-wall-slice","cbdc7a85fe0221fa7e09c7dea07e092b071cd02f27f7ae9e8cf3a57eb9130d79")
roof=read(R/"Roof-Footprints.json","command1-roof-projection","054fe30923a84c8937379c766a653e0a8015f695dab8810687e43c6332762708")
byid={r["id"]:r for r in structures}
layout=next(v for v in inv["layouts"] if v["id"]=="3")
def apply(m,p):return [m[0]*p[0]+m[2]*p[1]+m[4],m[1]*p[0]+m[3]*p[1]+m[5]]
def local_point(platform_matrix,part_matrix,p):
 x,z=apply(part_matrix,p);a,b,c,d,tx,tz=platform_matrix;det=a*d-b*c;assert abs(det)>1e-9
 dx,dz=x-tx,z-tz
 return [(d*dx-c*dz)/det,(-b*dx+a*dz)/det]
def vertical(part,platform):
 if part["kind"]=="division":
  slot=part["id"].split(":division:")[1];off=height["sharedSlotVerticalOffsets"][slot]["localY"]
  return platform["worldY"]+off,"division-height"
 row=byid.get(part["id"],byid[platform["id"]])
 assert abs(row["transform"]["rotation_quat"]["x"])<1e-5 and abs(row["transform"]["rotation_quat"]["z"])<1e-5 and row["transform"]["scale"]["y"]==1
 return row["transform"]["translation"]["y"],"structures"
surface_total=0;slope_total=0
for platform in layout["platforms"]:
 platform["provenance"].pop("nativeXmlPath",None)
 platform["provenance"]["sourceRef"]="structures"
 platform["floors"]=[];platform["connectors"]=[];groups={}
 for part in native["layouts"]["3"]["parts"]:
  if part["kind"] not in ("platform","edge","division") or not(part["id"]==platform["id"] or part["id"].startswith(platform["id"]+":")):continue
  template=nav["templates"][part["mesh"]];assert not template["airVolume"]
  base_y,yref=vertical(part,platform)
  for plane_index,plane in enumerate(template["planes"]):
   y=base_y+plane["localY"];key=repr(y)
   f=groups.setdefault(key,{"id":platform["id"]+":nav-y:"+key,"label":"Y "+format(y,".6g")+" m NAV surface","worldY":y,"localY":y-platform["worldY"],"status":"nav_surface","storyLabel":"unsurveyed","contourKind":"nav_triangle","contours":[],"sourceRefs":[],"contourRanges":[],"heightRange":[base_y+plane["heightRange"][0],base_y+plane["heightRange"][1]],"confidence":"saved_native_NAV_geometry_projected_not_runtime_reachability","notes":["Actual source Y, not a 4m band or named building story.","Disconnected triangles and holes are preserved; no hull/union or inferred room/wall boundary."]})
   start=len(f["contours"])
   for tri in plane["contours"]:f["contours"].append({"points":[local_point(platform["matrix"],part["matrix"],p) for p in tri["points"]],"kind":"nav_triangle"})
   f["contourRanges"].append({"partId":part["id"],"templateId":part["mesh"],"planeIndex":plane_index,"first":start,"count":len(plane["contours"]),"sourceRef":"nav:"+part["mesh"],"verticalSourceRef":yref})
   for ref in ("nav:"+part["mesh"],yref):
    if ref not in f["sourceRefs"]:f["sourceRefs"].append(ref)
   f["heightRange"]=[min(f["heightRange"][0],base_y+plane["heightRange"][0]),max(f["heightRange"][1],base_y+plane["heightRange"][1])]
   surface_total+=len(plane["contours"])
  if template["slopedSurfaces"]:
   triangles=[{"points":[local_point(platform["matrix"],part["matrix"],p) for p in t["points"]],"vertexWorldY":[base_y+y for y in t["vertexY"]]} for t in template["slopedSurfaces"]]
   platform["connectors"].append({"id":part["id"]+":slopes","kind":"sloped_nav_surface_unclassified","sourceRef":"nav:"+part["mesh"],"verticalSourceRef":yref,"triangles":triangles,"notes":["May include ramps/stairs; semantic type and safe traversal are not proved."]});slope_total+=len(triangles)
 platform["floors"]=sorted(groups.values(),key=lambda f:f["worldY"])
 platform["coverage"].update(floorStoryEnumeration="unsurveyed",navHeightSurfaceLayers=len(groups),architecturalFloorplans="not_complete",wallAndCeilingContours="not_available_except_Command1_reference",navigationSafety="not_established")
 platform["gaps"]=["Named floor/story semantics unsurveyed.","NAV triangles do not enumerate all physical floors, interior rooms, walls, ceilings or collision.","Division types14 and15 lack saved ground templates wherever referenced."]
 if platform["id"]=="ly003:0":
  platform["floors"].append({"id":"ly003:0:authored-ground-cavity-reference","label":"Command1 cavity authoring reference (not current floor proof)","worldY":room["floorNativeY"],"localY":room["floorNativeY"],"status":"authored_geometry","storyLabel":"ground-reference-only","contours":[{"points":s["footprint"],"kind":"authoring_cavity_footprint","id":s["id"],"label":s["name"]} for s in room["spaces"]],"sourceRefs":["command1-authored-cavity"],"confidence":"approximate_authoring_survey","notes":["Six copied-room authoring footprints from stock wall-cavity raster survey, resolution1/18m; not current installation/native structural proof.","Do not copy these contours to any other platform.","Preserve outdoor gaps; WN/EN exterior access remains unproved."]})
  platform["referenceLayers"]=[{"id":"command1-stock-wall-slice","label":"Stock wall slice reference","worldY":wall["sliceY"],"kind":"wall_cross_section_not_floor","contours":[{"points":s["points"],"kind":"wall_segment"} for s in wall["segments"]],"sourceRefs":["command1-wall-slice"],"confidence":"saved_source_geometry_slice_not_complete_walls"},{"id":"command1-roof-footprint-projection","label":"Roof footprint projection; height unrecorded","worldY":None,"kind":"roof_projection_height_unknown","contours":[{"points":loop["points"],"kind":"roof_boundary","closed":loop["closed"]} for item in roof for loop in item["boundaryLoops"]],"sourceRefs":["command1-roof-projection"],"confidence":"saved_2d_projection_no_height_or_runtime_claim"}]
bridges=[]
for part in native["layouts"]["3"]["parts"]:
 if part["kind"]!="bridge":continue
 template=nav["templates"][part["mesh"]];r=byid[part["id"]];y=r["transform"]["translation"]["y"]
 bridges.append({**part,"worldY":y,"status":"nav_surface_not_traversal_proof","sourceRefs":["nav:"+part["mesh"],"structures"],"planes":[{"worldY":y+q["localY"],"localY":q["localY"],"contours":[{"points":t["points"],"kind":"nav_triangle"} for t in q["contours"]]} for q in template["planes"]],"slopedSurfaces":[{"points":t["points"],"vertexWorldY":[y+v for v in t["vertexY"]]} for t in template["slopedSurfaces"]]})
layout["bridges"]=bridges;layout["nativeLinks"]=native["layouts"]["3"]["links"]
source_refs={x["id"]:{"sha256":x["sha256"],"bytes":x["bytes"]} for x in sources}
for row in prov["files"]:source_refs["nav:"+Path(row["gamePath"]).stem]={"sha256":row["sha256"],"sourceNavSha256":row["sourceNavSha256"],"bytes":row["bytes"]}
geometry={"schema":1,"defaultLayoutId":"3","units":"metres","coordinates":inv["coordinates"],"status":"PRIVATE_NAV_HEIGHT_SURFACES_WITH_UNSURVEYED_STORIES","layouts":[layout],"sourceRefs":source_refs,"classification":nav["classification"],"coverage":{"platforms":28,"departments":7,"layoutCode":3,"completedGrades":[4]*7,"projectedLayouts":["3"],"alternateAuthoredLayoutTransformsAvailable":["0","1","2"],"groundTemplates":44,"navSurfaceLayers":sum(sum(f["status"]=="nav_surface" for f in p["floors"]) for p in layout["platforms"]),"navHorizontalTriangles":surface_total,"slopedPlatformTriangles":slope_total,"bridgePieces":len(bridges),"nativeLinks":len(layout["nativeLinks"]),"architecturalNamedStoriesVerified":0,"command1AuthoringCavityFootprints":6,"missingDivisionTypes":[14,15]},"limits":["Layout3 current full-base projection only; other three layout transform inventories are separately retained, not silently reused geometry.","NAV-derived surfaces are not complete architectural floorplans, certified collision, traversability or current game observation.","User labels/annotations are separate persisted data and cannot promote source confidence.","No absolute local source/control/account paths are included in this geometry view.","No game/native/model extraction or runtime/source mutations were performed."]}
payload=json.dumps(geometry,separators=(",",":"),ensure_ascii=False).encode();assert len(payload)<16*1024**2,len(payload)
# Ensure source references and all default selection identities remain exact and JSON-safe.
assert len(layout["platforms"])==28 and {p["id"] for p in layout["platforms"]}=={"ly003:"+str(i) for i in range(28)}
assert all(p["floors"] and any(f["status"]=="nav_surface" for f in p["floors"]) for p in layout["platforms"])
def scan(v):
 if isinstance(v,str):assert not (":/" in v or ":\\" in v),v
 elif isinstance(v,dict):
  for x in v.values():scan(x)
 elif isinstance(v,list):
  for x in v:scan(x)
scan(geometry)
g=put("planner-geometry.json",geometry)
manifest=put("SOURCE-MANIFEST.PRIVATE.json",{"status":"PRIVATE_EXACT_SOURCES_AND_PROJECTION_OUTPUT","sources":sources,"navObjSources":prov["files"],"xmlSources":height["sources"],"directRawObjBytes":nav["totalSourceBytesRead"],"rawObjReadLimitBytes":8*1024**2,"xmlReadLimitBytes":4*1024**2,"geometry":g,"extractorSha256":hashlib.sha256((O/"Extract-Saved-Nav-Planes.py").read_bytes()).hexdigest(),"projectorSha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),"metadataBudgetBytes":64*1024**2,"notes":["Only named retained metadata,45 named OBJ exports and2 named decoded XML were used; no filesystem/game/cache census.","Exact source paths stay in private manifests; HTTP view has stable sourceRef/hash only."]},True)
summary={"schema":1,"geometry":g,"manifest":manifest,"coverage":geometry["coverage"],"platforms":[{"id":p["id"],"label":p["label"],"surfaceLayers":sum(f["status"]=="nav_surface" for f in p["floors"]),"yValues":[f["worldY"] for f in p["floors"] if f["status"]=="nav_surface"],"gaps":p["gaps"]} for p in layout["platforms"]],"unavailable":["Complete architectural wall/floor/ceiling plans for27 platforms and full-story plans forCommand1.","Named story/floor enumeration, room semantics, actor clearance/current reachability.","Ground NAV templates for division types14/15.","Roof projection height in saved Command1 roof metadata."],"nextScope":"Use these explicit source-height layers for planning annotations now. Any architectural wall/ceiling expansion requires a separate bounded read-only projection of exact existing extracted model/collision geometry; no runtime mutation implied."}
q=put("COVERAGE-SUMMARY.json",summary,True)
handoff=put("HANDOFF.json",{"status":"FROZEN_PRIVATE_GEOMETRY_READY_FOR_UI_INTEGRATION","geometry":g,"sourceManifest":manifest,"coverageSummary":q,"counts":geometry["coverage"],"contract":{"platformMatrix":"worldX=a*x+c*z+tx;worldZ=b*x+d*z+tz","contours":"platform-localx/z; floor.worldY actual NAV layer; floor.status distinguishes nav_surface/authored_geometry","bridges":"bridge-local contours with their own native matrix/worldY","unknown":"Stories/roof height/missing division templates remain explicit unknown","privacy":"Serve geometry only; never serve PRIVATE manifests or raw filesystem paths."},"verification":"45OBJ/2XML stable stat+SHA; exact28 identities, all with source-height NAV surfaces;16MiB limit; no absolute paths; source refs retained; no native/gameplay claim.","history":"PLATFORMS-TRANSFORMS.json retained immutable; source projections appended without modifying original metadata or sources."},True)
print(json.dumps({"handoff":handoff,"summary":q,"geometry":g,"coverage":geometry["coverage"],"platformFloorCounts":[[p["id"],len(p["floors"])] for p in layout["platforms"]]}))
