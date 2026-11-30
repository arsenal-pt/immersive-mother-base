"""Review actual skinned lower-leg triangles around the falling receiver's deck strike."""
from pathlib import Path
import ast,hashlib,importlib.util,json,math,struct,sys
import numpy as np

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load_body(pair,reader):
 raw=pair/"render_dds3_pair_r2.py"
 assert sha(raw)=="acb130a1c22acf109b974dc2e9084a6301894e92706422180a3979cf355c21ea"
 assert sha(pair/"dds3_main0_def.fmdl")=="284f02d73a6f8ed4aa51ed28655edbe5e8b1c49f7992dd8bc8d17b3ba2bebcb0"
 spec=importlib.util.spec_from_file_location("mesh_read",reader);fr=importlib.util.module_from_spec(spec);spec.loader.exec_module(fr)
 rig=json.loads((pair/"DDS3-RIG-JOIN.PRIVATE.json").read_bytes())
 scope={"math":math,"np":np,"struct":struct,"D":pair,"fr":fr,
  "body_hash":{b["nameHash32"]:b["boneIndex"] for b in rig["fmdlBoneHierarchy"]},
  "stock":np.array([b["modelPosition4f"][:3] for b in rig["fmdlBoneHierarchy"]],dtype=np.float32)}
 fn=next(n for n in ast.parse(raw.read_text()).body if isinstance(n,ast.FunctionDef) and n.name=="load_skinned")
 exec(compile(ast.Module(body=[fn],type_ignores=[]),str(raw),"exec"),scope)
 return scope["load_skinned"]("dds3_main0_def.fmdl")["meshes"]

def triangle_set(meshes,pose,bones,threshold):
 q=pose[:,3:].astype(float);q/=np.linalg.norm(q,axis=1,keepdims=True)
 triangles=[];labels=[]
 for m,mesh in enumerate(meshes):
  ix=mesh["target"];local=mesh["local"];quat=q[ix];v=quat[...,:3];t=2*np.cross(v,local)
  points=((local+quat[...,3:4]*t+np.cross(v,t)+pose[ix,:3])*mesh["w"][...,None]).sum(axis=1)
  faces=np.asarray(mesh["faces"],dtype=np.int32)
  weight=(np.isin(ix,bones)*mesh["w"]).sum(axis=1)
  # Include boundary faces whenever at least one vertex carries significant lower-leg weight.
  select=(weight[faces]>=threshold).any(axis=1)
  triangles.extend(points[faces[select]])
  labels.extend((m,int(i)) for i in np.flatnonzero(select))
 return np.asarray(triangles),labels

def segment_triangle(a,b,tri):
 edge1=tri[1]-tri[0];edge2=tri[2]-tri[0];direction=b-a
 p=np.cross(direction,edge2);det=float(np.dot(edge1,p))
 if abs(det)<1e-12:return False
 inv=1/det;s=a-tri[0];u=float(np.dot(s,p)*inv)
 if u<-1e-9 or u>1+1e-9:return False
 v=float(np.dot(direction,np.cross(s,edge1))*inv)
 if v<-1e-9 or u+v>1+1e-9:return False
 t=float(np.dot(edge2,np.cross(s,edge1))*inv)
 return -1e-9<=t<=1+1e-9

def point_triangle(p,t):
 # Closest point on a closed triangle, including its edges and vertices.
 a,b,c=t;ab=b-a;ac=c-a;ap=p-a
 d1=float(ab@ap);d2=float(ac@ap)
 if d1<=0 and d2<=0:return float(np.linalg.norm(ap))
 bp=p-b;d3=float(ab@bp);d4=float(ac@bp)
 if d3>=0 and d4<=d3:return float(np.linalg.norm(bp))
 vc=d1*d4-d3*d2
 if vc<=0 and d1>=0 and d3<=0:
  return float(np.linalg.norm(p-(a+ab*(d1/(d1-d3)))))
 cp=p-c;d5=float(ab@cp);d6=float(ac@cp)
 if d6>=0 and d5<=d6:return float(np.linalg.norm(cp))
 vb=d5*d2-d1*d6
 if vb<=0 and d2>=0 and d6<=0:
  return float(np.linalg.norm(p-(a+ac*(d2/(d2-d6)))))
 va=d3*d6-d5*d4
 if va<=0 and d4-d3>=0 and d5-d6>=0:
  v=(d4-d3)/((d4-d3)+(d5-d6))
  return float(np.linalg.norm(p-(b+v*(c-b))))
 normal=np.cross(ab,ac);length=np.linalg.norm(normal)
 return abs(float(ap@normal))/length if length>1e-12 else min(np.linalg.norm(ap),np.linalg.norm(bp),np.linalg.norm(cp))

def segment_distance(p1,q1,p2,q2):
 d1=q1-p1;d2=q2-p2;r=p1-p2;a=float(d1@d1);e=float(d2@d2);f=float(d2@r)
 if a<=1e-18 and e<=1e-18:return float(np.linalg.norm(r))
 if a<=1e-18:s=0.;t=float(np.clip(f/e,0,1))
 else:
  cc=float(d1@r)
  if e<=1e-18:t=0.;s=float(np.clip(-cc/a,0,1))
  else:
   b=float(d1@d2);den=a*e-b*b
   s=float(np.clip((b*f-cc*e)/den,0,1)) if den>1e-18 else 0.
   t=(b*s+f)/e
   if t<0:t=0.;s=float(np.clip(-cc/a,0,1))
   elif t>1:t=1.;s=float(np.clip((b-cc)/a,0,1))
 return float(np.linalg.norm(p1+s*d1-(p2+t*d2)))

def tri_distance(a,b):
 crossings=any(segment_triangle(a[i],a[(i+1)%3],b) or segment_triangle(b[i],b[(i+1)%3],a) for i in range(3))
 if crossings:return 0.,True
 value=min([point_triangle(p,b) for p in a]+[point_triangle(p,a) for p in b]+
  [segment_distance(a[i],a[(i+1)%3],b[j],b[(j+1)%3]) for i in range(3) for j in range(3)])
 return value,value<1e-9

def compare(a,b,idsa,idsb):
 # Exact AABB distance prunes pairs. If every pair exceeds 0.25 m, report that lower bound.
 amin,amax=a.min(axis=1),a.max(axis=1);bmin,bmax=b.min(axis=1),b.max(axis=1)
 best=.25;crossings=[];examined=0;best_pair=None
 for i,tri in enumerate(a):
  bounds=np.linalg.norm(np.maximum(np.maximum(amin[i]-bmax,bmin-amax[i]),0),axis=1)
  for j in np.flatnonzero(bounds<=best+1e-10):
   distance,cross=tri_distance(tri,b[j]);examined+=1
   if cross:crossings.append([idsa[i],idsb[int(j)]])
   if distance<best:best=distance;best_pair=[idsa[i],idsb[int(j)]]
 return {"minimumDistance":best if best_pair else None,"allDistancesAtLeast":best,
         "crossings":crossings,"closestTrianglePair":best_pair,"examinedPairs":examined,
         "triangles":[len(a),len(b)]}

def fixtures():
 a=np.array([[0.,0,0],[1,0,0],[0,1,0]])
 assert tri_distance(a,a+np.array([0,0,.1]))[0]>.099999
 b=np.array([[.2,.2,-1],[.2,.2,1],[.3,.2,0.]])
 assert tri_distance(a,b)[1]
 assert not tri_distance(a,b+np.array([2,0,0]))[1]
 assert abs(segment_distance(np.array([0.,0,0]),np.array([1.,0,0]),np.array([.5,-1,1.]),np.array([.5,1,1.]))-1)<1e-9

def main(pair,reader,original,candidate,out):
 fixtures();meshes=load_body(pair,reader)
 shape=(2,1933,96,7)
 old=np.fromfile(original,dtype="<f4").reshape(shape);new=np.fromfile(candidate,dtype="<f4").reshape(shape)
 results=[]
 for source in range(2412,2480):
  f=96+source-2347
  active,aid=triangle_set(meshes,old[0,f],(17,18,19,20),.15)
  before,bid=triangle_set(meshes,old[1,f],(18,19,20),.15)
  after,cid=triangle_set(meshes,new[1,f],(18,19,20),.15)
  assert bid==cid
  a=compare(before,active,bid,aid);b=compare(after,active,cid,aid)
  old_hits={str(x) for x in a["crossings"]};new_hits={str(x) for x in b["crossings"]}
  row={"sourceFrame":source,"outputFrame":f,"original":a,"candidate":b,
       "newTriangleCrossings":sorted(new_hits-old_hits),"removedTriangleCrossings":sorted(old_hits-new_hits)}
  results.append(row)
  print(source,"minimum",a["minimumDistance"],b["minimumDistance"],"crossings",len(old_hits),len(new_hits),"new",len(new_hits-old_hits),flush=True)
 status="NO_NEW_CROSSINGS" if all(not r["newTriangleCrossings"] for r in results) else "NEW_CROSSINGS"
 result={"status":status,"frames":results,"fixtureChecks":4,"oldPosesSha256":sha(original),"candidatePosesSha256":sha(candidate),
         "partScope":"Every stock body triangle with at least one vertex having15 percent lower-leg weight, boundary faces included.",
         "intersectionMethod":"Two-way segment-triangle tests plus vertex-face and edge-edge distances. Coplanar touch within1nm is contact.",
         "nativeGameplay":False}
 with out.open("x",encoding="utf8") as f:json.dump(result,f,indent=2)
if __name__=="__main__":main(*(Path(v) for v in sys.argv[1:]))