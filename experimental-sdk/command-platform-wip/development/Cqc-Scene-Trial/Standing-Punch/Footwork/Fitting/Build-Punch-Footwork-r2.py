"""Fresh revision: split the measured long right stance; protect actual upper poses.

R1 is immutable. Its two changed root-parented helpers are investigated separately;
this revision may run only after their retained leg dependencies have been verified.
"""
from pathlib import Path
import hashlib,json
H=Path(__file__).resolve().parent
def main():
 proof=json.loads((H/'LEG-HELPER-DEPENDENCIES.PRIVATE.json').read_bytes())
 assert proof['verifiedLegDependentRotationBones']==[82,85]
 p=H/'Build-Punch-Footwork.py';s=p.read_text()
 assert s.count("out=H/'fit'")==1;s=s.replace("out=H/'fit'","out=H/'fit-r2'")
 old="'right':[(24,38,.080),(61,74,.070),(194,208,.080)]"
 assert s.count(old)==1;s=s.replace(old,"'right':[(24,38,.080),(61,74,.070),(159,165,.050),(198,208,.080)]")
 needle="assert len(legs)==13 and len(protected)==83 and {8,12}.issubset(protected)"
 assert s.count(needle)==1
 s=s.replace(needle,needle+"\n protected_positions=protected.copy();protected=[i for i in protected if i not in(82,85)];assert len(protected)==81")
 needle="shutil.copyfile(C/'imbfoot9/Fit-Standing-Footwork.cs',build/'Fit-Standing-Footwork.cs')"
 assert s.count(needle)==1
 replacement='''fitter=(C/'imbfoot9/Fit-Standing-Footwork.cs').read_text()
 marker='foreach(int bone in upper)'
 assert fitter.count(marker)==1
 extra='foreach(int bone in new int[]{'+','.join(map(str,protected_positions))+'}) Require(Vector3.Distance(a[bone].P,b[bone].P)<.000001f,"All83 nonleg world positions preserved");\\n            '
 fitter=fitter.replace(marker,extra+marker)
 marker='decodedResidual[side]=Math.Max(decodedResidual[side],Vector3.Distance(measured,StepVec(target.GetProperty("target"))));'
 assert fitter.count(marker)==1
 fitter=fitter.replace(marker,'var error=measured-StepVec(target.GetProperty("target")); if(error.Length()>.0005f) Console.WriteLine($"TARGET_MISS name={name} t={t} side={side} error={error}"); '+marker)
 marker='Require(bodyEndMm<.001 && bodyEndDegrees<.001 && upperMm<.05 && upperDegrees<.02,'
 assert fitter.count(marker)==1
 fitter=fitter.replace(marker,'Console.WriteLine(JsonSerializer.Serialize(new { name, bodyEndMm, bodyEndDegrees, upperMm, upperDegrees, maxAdjustment, residuals, decodedResidual }));\\n        Require(decodedResidual.All(v=>v<.0005f),"Weighted material reaches authored contact targets within0.5mm");\\n        '+marker)
 fitter=fitter.replace('upperJointIds=upper,','upperJointIds=upper, protectedNonlegPositionCount=83, legDependentRotationHelperIds=new[]{82,85},')
 (build/'Fit-Standing-Footwork.cs').write_text(fitter,encoding='utf8')'''
 s=s.replace(needle,replacement)
 compiled=H/'Build-Punch-Footwork-r2-generated.py'
 with compiled.open('x',encoding='utf8')as f:f.write(s)
 scope={'__name__':'__main__','__file__':str(compiled)};exec(compile(s,str(compiled),'exec'),scope)
if __name__=='__main__':main()
