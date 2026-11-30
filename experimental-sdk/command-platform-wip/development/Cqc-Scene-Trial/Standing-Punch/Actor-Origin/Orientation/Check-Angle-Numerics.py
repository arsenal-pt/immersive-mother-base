"""One exact placement/305-frame reader plus independent double-precision angle diagnostics."""
from pathlib import Path
import csv,datetime,hashlib,json,math,os,shutil,struct,subprocess,sys
sys.stdout.reconfigure(encoding="utf-8")
H=Path(__file__).resolve().parent
N=H.parent
OLD=N/"imb-punch-receiver-origin-20261120"
R2=OLD/"diagnostic-r2"
READS=[]
def sha(data):return hashlib.sha256(data).hexdigest()
def info(p):return {"path":str(p),"bytes":p.stat().st_size,"sha256":sha(p.read_bytes())}
def read(p,expected=None):
    assert p.suffix.lower() not in (".dat",".mtar"),"No archive or bank file opens"
    data=p.read_bytes();actual=sha(data)
    if expected:assert actual==expected,(str(p),actual,expected)
    READS.append({"path":str(p),"bytes":len(data),"sha256":actual})
    return data
def new(p,data):
    with p.open("xb") as f:f.write(data)
def save(p,v):new(p,(json.dumps(v,indent=2,ensure_ascii=False)+"\n").encode("utf-8"))
def pin_copy(row,key):
    p=Path(row["path"]);q=INPUT/(key+p.suffix)
    new(q,read(p,row["sha256"]));return info(q)
INPUT=H/"inputs";WORK=H/"solver";OUT=H/"readback";TEMP=H/"tmp"
for p in (INPUT,WORK,OUT,TEMP):p.mkdir(exist_ok=False)
closure=json.loads(read(OLD/"CLOSED-RECEIVER-ORIGIN.PRIVATE.json","ff8c239ec4fa120935e93cf5179c8bc666bba337df3d005891a145aef152b122"))
previous=json.loads(read(R2/"readback/RECEIVER-ORIGIN-READBACK.PRIVATE.json","4d3a119d5fa71b195282fa1aff23fe86f6e9ca3bf8c0c60620e5f90b4e5b17de"))
csv_path=R2/"readback/ALL-305-POSES.PRIVATE.csv"
raw_csv=read(csv_path,"18025635e8a44a5252305e58633e0d813cb8cbc4b85ab5ad7bd4726ab8979774")
rows=[row for row in csv.DictReader(raw_csv.decode("utf-8-sig").splitlines()) if row["candidate"]=="absolute-positions"]
indexed=max(rows,key=lambda row:float(row["orientation_deg"]))
assert int(indexed["placement"])==0 and int(indexed["frame"])==99
expected=float(indexed["orientation_deg"]);assert expected==0.001328309418167097
old_config=json.loads(read(OLD/"INPUTS.PRIVATE.json"))
config={"output":str(OUT),"placement":previous["placements"][int(indexed["placement"])],
    "expectedOriginalMaximum":expected,"originalIndex":indexed}
for key in ("soldierCommon","ddRig","frig","ddHelpers","weights"):
    config[key]=pin_copy(old_config[key],key)
config["oldBody"]=pin_copy(old_config["drill_partner"],"oldBody")
config["newBody"]=pin_copy(closure["candidate"],"frozenBody")
assert config["oldBody"]["sha256"]=="18125907a791fa3022fb90cd5f51e930334be7b73819da5ac257b4e416f61ed4"
assert config["newBody"]["sha256"]=="7b7b03d12823b734fc9031ccac7326284551368af1e00935c59bb4ee2d880837"
critical={"CounterTransfer.cs":"aa7e3ea4babe6b020c971ba5b6f7b491bc3aea9746b6c03ee525fdac02461736",
    "AnimSkinner.cs":"fe6f519723c024fa1819e033e8ab376a4551477b7bcaa5534a7771db67aa307b",
    "GaniFile.cs":"2fab5b608545b3bac491180abff72e40019b8af3507868e5824c8f2e78931a55",
    "FrigFile.cs":"323528e2e2c51c19af41e1a5b628949060124ef9a8278090b660d17dd76b0f7f"}
source_pins=[]
for p in (R2/"solver").glob("*.cs"):
    data=read(p,critical.get(p.name));new(WORK/p.name,data);source_pins.append(info(WORK/p.name))
assert set(critical)<={Path(row["path"]).name for row in source_pins}
new(WORK/"Angle-Numerics.cs",read(H/"Angle-Numerics.cs"))
project=read(R2/"solver/ReceiverOrigin.csproj").decode("utf-8-sig")
assert project.count("ReceiverOriginCli")==1 and "PackageReference" not in project
new(WORK/"Angle.csproj",project.replace("ReceiverOriginCli","AngleNumericsCli").encode("utf-8"))
nuget=read(R2/"solver/NuGet.Config");assert b"http" not in nuget and b"<clear" in nuget
new(WORK/"NuGet.Config",nuget)
save(H/"INPUTS.PRIVATE.json",config)
source_text=(WORK/"CounterTransfer.cs").read_text(encoding="utf-8-sig").splitlines()
angle_line=next(i for i,s in enumerate(source_text) if "static double Angle(" in s)
save(H/"ORIGINAL-FORMULA.PRIVATE.json",{"source":info(WORK/"CounterTransfer.cs"),
    "lines":[{"line":i+1,"text":source_text[i]} for i in range(angle_line,angle_line+7)],
    "normalization":"Original helper float32-normalizes twice-previously-normalized world quaternions, then uses float32 Vector4 chord length."})
env=dict(os.environ,TEMP=str(TEMP),TMP=str(TEMP),DOTNET_CLI_HOME=str(H/"dotnet-home"),
    DOTNET_CLI_TELEMETRY_OPTOUT="1",DOTNET_NOLOGO="1",DOTNET_SKIP_FIRST_TIME_EXPERIENCE="1",
    DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1",MSBUILDDISABLENODEREUSE="1",DOTNET_PROCESSOR_COUNT="1",OMP_NUM_THREADS="1")
commands=[
    (["dotnet","build","Angle.csproj","-c","Release","--configfile","NuGet.Config","--disable-build-servers","--nologo","-v","quiet","-p:UseSharedCompilation=false","-m:1"],WORK,"BUILD.log"),
    (["dotnet",str(WORK/"bin/Release/net10.0/Angle.dll"),str(H/"INPUTS.PRIVATE.json"),info(H/"INPUTS.PRIVATE.json")["sha256"]],H,"READBACK.log")]
for i,(argv,cwd,log) in enumerate(commands,1):
    with (H/log).open("xb") as f:
        result=subprocess.run(argv,cwd=cwd,env=env,stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,
            timeout=60,creationflags=subprocess.CREATE_NO_WINDOW)
    save(H/f"COMMAND-{i}.PRIVATE.json",{"argv":argv,"cwd":str(cwd),"exitCode":result.returncode,"log":info(H/log)})
    assert result.returncode==0,(H/log).read_text(encoding="utf-8-sig",errors="replace")[-7000:]
original_report=json.loads(read(OUT/"ORIGINAL-ESTIMATOR-READBACK.PRIVATE.json"))
pairs=read(OUT/"WORLD-QUATERNION-PAIRS.f32")
matrices=read(OUT/"MODEL-BASIS-PAIRS.f32")
angles=read(OUT/"ORIGINAL-MEASURE.f64")
assert len(pairs)==305*96*8*4 and len(matrices)==305*96*18*4 and len(angles)==305*96*8

def unit(q):
    n=math.hypot(*q)
    assert n>0 and math.isfinite(n)
    return tuple(v/n for v in q)
def mul(a,b):
    x,y,z,w=a;u,v,s,t=b
    return (w*u+x*t+y*s-z*v,w*v-x*s+y*t+z*u,w*s+x*v-y*u+z*t,w*t-x*u-y*v-z*s)
def relative_angle(a,b):
    a=unit(a);b=unit(b)
    if sum(x*y for x,y in zip(a,b))<0:b=tuple(-x for x in b)
    relative=unit(mul(b,(-a[0],-a[1],-a[2],a[3])))
    return math.degrees(2*math.atan2(math.hypot(*relative[:3]),abs(relative[3])))
def chord_angle(a,b):
    a=unit(a);b=unit(b)
    chord=min(math.dist(a,b),math.dist(a,tuple(-v for v in b)))
    return math.degrees(4*math.asin(min(1,chord/2)))
def transpose(a):return [list(row) for row in zip(*a)]
def mmul(a,b):return [[sum(a[i][k]*b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
def det(a):
    x,y,z=a[0];u,v,w=a[1];p,q,r=a[2]
    return x*(v*r-w*q)-y*(u*r-w*p)+z*(u*q-v*p)
def inverse(a):
    x,y,z=a[0];u,v,w=a[1];p,q,r=a[2];d=det(a)
    assert abs(d)>1e-12
    return [[(v*r-w*q)/d,(z*q-y*r)/d,(y*w-z*v)/d],
            [(w*p-u*r)/d,(x*r-z*p)/d,(z*u-x*w)/d],
            [(u*q-v*p)/d,(y*p-x*q)/d,(x*v-y*u)/d]]
def polar(a):
    result=[list(row) for row in a]
    assert det(result)>0
    for _ in range(12):
        it=transpose(inverse(result))
        nxt=[[(result[i][j]+it[i][j])*.5 for j in range(3)] for i in range(3)]
        delta=max(abs(nxt[i][j]-result[i][j]) for i in range(3) for j in range(3))
        result=nxt
        if delta<1e-15:break
    assert abs(det(result)-1)<1e-12
    return result
def matrix_angle(a,b):
    r=mmul(b,transpose(a))
    sine=.5*math.hypot(r[2][1]-r[1][2],r[0][2]-r[2][0],r[1][0]-r[0][1])
    cosine=max(-1,min(1,(sum(r[i][i] for i in range(3))-1)*.5))
    return math.degrees(math.atan2(sine,cosine))
def axes(a,b):
    out=[]
    for aa,bb in zip(a,b):
        aa=unit(aa);bb=unit(bb)
        cross=(aa[1]*bb[2]-aa[2]*bb[1],aa[2]*bb[0]-aa[0]*bb[2],aa[0]*bb[1]-aa[1]*bb[0])
        out.append(math.degrees(math.atan2(math.hypot(*cross),sum(x*y for x,y in zip(aa,bb)))))
    return out
def quat_matrix(q):
    x,y,z,w=unit(q)
    return [[1-2*y*y-2*z*z,2*x*y+2*z*w,2*x*z-2*y*w],
            [2*x*y-2*z*w,1-2*x*x-2*z*z,2*y*z+2*x*w],
            [2*x*z+2*y*w,2*y*z-2*x*w,1-2*x*x-2*y*y]]
def f32(v):return struct.unpack("<f",struct.pack("<f",v))[0]
old_values=[row[0] for row in struct.iter_unpack("<d",angles)]
old_index=max(range(len(old_values)),key=lambda i:old_values[i])
independent=[];max_norm=0;max_estimators=0;max_old_difference=0
for i,values in enumerate(struct.iter_unpack("<8f",pairs)):
    a=values[:4];b=values[4:]
    value=relative_angle(a,b);other=chord_angle(a,b)
    independent.append(value)
    max_estimators=max(max_estimators,abs(value-other))
    max_old_difference=max(max_old_difference,abs(old_values[i]-value))
    max_norm=max(max_norm,abs(math.hypot(*a)-1),abs(math.hypot(*b)-1))
ind_index=max(range(len(independent)),key=lambda i:independent[i])
def detail(index):
    values=struct.unpack_from("<8f",pairs,index*32);a=values[:4];b=values[4:]
    values_m=struct.unpack_from("<18f",matrices,index*72)
    ma=[list(values_m[i:i+3]) for i in range(0,9,3)]
    mb=[list(values_m[i:i+3]) for i in range(9,18,3)]
    qa=unit(a);qb=unit(b)
    polar_a=polar(ma);polar_b=polar(mb)
    return {"frame":index//96,"bone":index%96,"sourceQuaternionF32Exact":a,"candidateQuaternionF32Exact":b,
        "sourceNormDouble":math.hypot(*a),"candidateNormDouble":math.hypot(*b),
        "sourceUnitQuaternionDouble":qa,"candidateUnitQuaternionDouble":qb,
        "originalFloatEstimatorDegrees":old_values[index],"normalizedDoubleRelativeAtan2Degrees":relative_angle(a,b),
        "normalizedDoubleChordDegrees":chord_angle(a,b),
        "quaternionRotationMatrixRelativeDegrees":matrix_angle(quat_matrix(a),quat_matrix(b)),
        "rawModelAxisAnglesDegrees":axes(ma,mb),"polarModelRelativeDegrees":matrix_angle(polar_a,polar_b),
        "sourceModelDeterminant":det(ma),"candidateModelDeterminant":det(mb),
        "sourceModelOrthogonalityError":max(abs(sum(ma[i][k]*ma[j][k] for k in range(3))-(1 if i==j else 0)) for i in range(3) for j in range(3)),
        "candidateModelOrthogonalityError":max(abs(sum(mb[i][k]*mb[j][k] for k in range(3))-(1 if i==j else 0)) for i in range(3) for j in range(3)),
        "sourceModelBasisF32Exact":ma,"candidateModelBasisF32Exact":mb,
        "sourcePolarModelBasisDouble":polar_a,"candidatePolarModelBasisDouble":polar_b}
at_old=detail(old_index);at_new=detail(ind_index)
control_results=[]
for row in original_report["controls"]:
    a=tuple(map(f32,row["sourceQuaternion"]));b=tuple(map(f32,row["candidateQuaternion"]))
    independent_control=relative_angle(a,b)
    matrix_control=matrix_angle(quat_matrix(a),quat_matrix(b))
    assert abs(independent_control-row["expectedAngleDegrees"])<1e-7
    assert abs(independent_control-matrix_control)<1e-8
    control_results.append(dict(row,normalizedDoubleDegrees=independent_control,independentMatrixDegrees=matrix_control))
identity=[[1,0,0],[0,1,0],[0,0,1]]
assert matrix_angle(polar(identity),polar(identity))==0
criterion=.001
if at_old["normalizedDoubleRelativeAtan2Degrees"]>criterion and at_old["polarModelRelativeDegrees"]>criterion:
    classification="SMALL_DECODED_FLOAT_SOLVER_ROTATION_DIFFERENCE_PERSISTS_UNDER_INDEPENDENT_ESTIMATORS"
elif at_old["normalizedDoubleRelativeAtan2Degrees"]<=criterion and at_old["polarModelRelativeDegrees"]<=criterion:
    classification="ORIGINAL_THRESHOLD_EXCEEDANCE_RESOLVED_AS_ESTIMATOR_NUMERICS"
else:
    classification="QUATERNION_AND_MODEL_MATRIX_ESTIMATORS_DIFFER_AT_THE_PROVISIONAL_BOUNDARY"
summary={"status":classification,"criterionDegreesUnchanged":criterion,"originalMaximumDegrees":max(old_values),
    "originalSavedMaximumDegrees":expected,"originalMaximumReproducedDifferenceDegrees":abs(max(old_values)-expected),
    "oldWorst":at_old,"independentWorstInThisPlacement":at_new,
    "maximumNormalizedDoubleRelativeDegrees":max(independent),
    "maximumIndependentAtan2VsChordDifferenceDegrees":max_estimators,
    "maximumOldVsDoubleEstimatorDifferenceDegrees":max_old_difference,"maximumRawQuaternionNormError":max_norm,
    "checkedQuaternionPairs":len(independent),"placement":config["placement"],"originalWorstBoneMetadata":original_report["worst"],
    "worstPointWeightedSoleMm":original_report["worstPointSoleMm"],
    "worstPointSoleHeightMm":original_report["worstPointSoleHeightMm"],"controls":control_results,
    "method":"Original float32 normalize/chord estimator retained. Independent Python float64 normalizes, hemisphere-aligns, forms relative quaternion and uses2*atan2(|xyz|,|w|); separately uses normalized chord, unit-axis differences, and double-precision polar orthonormalization of retained model3x3 bases.",
    "matrixQualification":"Model matrices are before viewShift. The source/candidate action-root rotations and shared external yaw are unchanged, so exact relative rotation angle is invariant to that common transform. Polar decomposition is diagnostic re-orthonormalization only; no artifact is changed.",
    "initialFailedAssertionRetained":info(OLD/"COMMAND-2.PRIVATE.json"),"originalQualifiedPacketRetained":info(OLD/"CLOSED-RECEIVER-ORIGIN.PRIVATE.json"),
    "noVisibleIssueDemonstrated":True,"nativeOrVisualAcceptance":False,"thresholdChanged":False,"candidateChanged":False,
    "limits":["One relevant actual retained placement; no assertion about unmeasured double-precision maxima at every other placement.",
        "No visual/native work occurred. A numerical residual is not a visible-issue demonstration.",
        "The initial provisional-angle failure remains preserved, regardless of the independent diagnostic result."]}
save(H/"INDEPENDENT-ANGLE-NUMERICS.PRIVATE.json",summary)
for frame in range(305):
    start=frame*96;end=start+96
    oi=max(range(start,end),key=lambda i:old_values[i]);ii=max(range(start,end),key=lambda i:independent[i])
    if frame==0:
        frame_rows=["frame,old_worst_bone,old_degrees,double_worst_bone,double_degrees"]
    frame_rows.append(f"{frame},{oi%96},{old_values[oi]:.17g},{ii%96},{independent[ii]:.17g}")
new(H/"PER-FRAME-ANGLES.PRIVATE.csv",("\n".join(frame_rows)+"\n").encode())
for key in ("oldBody","newBody","soldierCommon","ddRig","frig","ddHelpers","weights"):
    assert info(Path(config[key]["path"]))==config[key]
assert info(Path(old_config["drill_partner"]["path"]))["sha256"]==config["oldBody"]["sha256"]
assert info(Path(closure["candidate"]["path"]))["sha256"]==config["newBody"]["sha256"]
save(H/"READ-LEDGER.PRIVATE.json",{"reads":READS,"archiveReads":0,"workerExecutions":1,"placements":1,
    "posesPerBody":305,"bodies":2,"logicalProcessors":1,"candidateOrPackageWritten":False})
save(H/"CLOSED-ANGLE-NUMERICS.PRIVATE.json",{"status":"CLOSED_TARGETED_NUMERICAL_DIAGNOSTIC",
    "utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"classification":classification,
    "summary":info(H/"INDEPENDENT-ANGLE-NUMERICS.PRIVATE.json"),"originalReadback":info(OUT/"ORIGINAL-ESTIMATOR-READBACK.PRIVATE.json"),
    "originalFormula":info(H/"ORIGINAL-FORMULA.PRIVATE.json"),"inputs":info(H/"INPUTS.PRIVATE.json"),
    "sources":[info(Path(__file__)),info(H/"Angle-Numerics.cs")],"sourcePins":source_pins,
    "buffers":[info(OUT/name) for name in ("WORLD-QUATERNION-PAIRS.f32","MODEL-BASIS-PAIRS.f32","ORIGINAL-MEASURE.f64")],
    "readLedger":info(H/"READ-LEDGER.PRIVATE.json"),"candidateUnchanged":True,"nativeGame":False,"stageRerun":False,
    "thresholdChanged":False,"originalFailedAssertionRetained":True,"workerExited":True})
save(H/"WRITER-ACK.PRIVATE.json",{"scope":"This angle-numerics diagnostic only","writerClosed":True,"noFurtherWrites":True,
    "closure":info(H/"CLOSED-ANGLE-NUMERICS.PRIVATE.json"),"nativeGame":False,"doesNotCloseAnyOtherWorker":True})
print((H/"READBACK.log").read_text(encoding="utf-8-sig"))
print(json.dumps({"closure":info(H/"CLOSED-ANGLE-NUMERICS.PRIVATE.json"),"ack":info(H/"WRITER-ACK.PRIVATE.json"),
    "classification":classification,"oldWorst":at_old,
    "maximumNormalizedDoubleRelativeDegrees":max(independent),
    "maximumOldVsDoubleEstimatorDifferenceDegrees":max_old_difference,
    "maximumIndependentAtan2VsChordDifferenceDegrees":max_estimators,
    "controls":control_results},indent=2))
