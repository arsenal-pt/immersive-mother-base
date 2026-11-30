"""Inert socket fixture and review sheets from already frozen evaluated poses."""
from pathlib import Path
import importlib.util,hashlib,json,math
H=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 from PIL import Image,ImageDraw,ImageFont
 spec=importlib.util.spec_from_file_location('rigid_math',H/'Measure-Blade-Hands.py');M=importlib.util.module_from_spec(spec);spec.loader.exec_module(M)
 world=json.loads((H/'HAND-PROP-FRAMES.PRIVATE.json').read_bytes())['frames'];actor='HM_dds3_main0_demo10';prop='HM_bl00_main0_def1';start=2712;end=2839
 source=H.parent/'stock-counter-prop-binding-20261118/DD-PROP-SOCKET-FIXTURE.PRIVATE.json';socket=json.loads(source.read_bytes());assert sha(source)=='fecde391c3c2183076d86bea7221da036fe3f75f0f4297fc50edb74536230b24'
 right=next(s for s in socket['declaredDds3Sockets']if s['name']=='CNP_RIGHT_HAND');left=next(s for s in socket['declaredDds3Sockets']if s['name']=='CNP_LEFT_HAND')
 assert right['parentBone']=='SKL_023_RHAND'and right['rotation']==[0.,0.,0.,1.]
 relp,relq=M.relative(world[str(start)]['hands'][actor+':right'],world[str(start)]['props'][prop])
 sp=M.sub(relp,right['translation'][:3]);sq=relq
 def evaluate(hand,s):
  hp,hq=hand;socketp=M.add(hp,M.rotate(hq,s['translation'][:3]));socketq=M.mul(hq,s['rotation'])
  return M.add(socketp,M.rotate(socketq,sp)),M.mul(socketq,sq)
 errors=[];left_errors=[];late_errors=[]
 for f in range(start,end+1):
  actual=world[str(f)]['props'][prop];predicted=evaluate(world[str(f)]['hands'][actor+':right'],right)
  errors.append((math.dist(predicted[0],actual[0]),M.angle(predicted[1],actual[1])))
  wrong=evaluate(world[str(f)]['hands'][actor+':left'],left);left_errors.append(math.dist(wrong[0],actual[0]))
  late=evaluate(world[str(f+12)]['hands'][actor+':right'],right);late_errors.append(math.dist(late[0],actual[0]))
 assert max(p for p,q in errors)<.00414 and max(q for p,q in errors)<1.751
 result={'status':'INERT_RECONSTRUCTED_ATTACHMENT_CANDIDATE_NOT_ENGINE_BINDING','sourceFrames':[start,end],'integerSamples':end-start+1,
 'actor':actor,'prop':prop,'sourceTracks':{'actorSkel':26,'actorMove':28,'propSkel':19,'propMove':20},
 'bone':'SKL_023_RHAND','boneStrCode32':'38b1433c','socket':'CNP_RIGHT_HAND','socketSource':{'path':str(source),'sha256':sha(source)},
 'boneToPropRoot':{'translation':relp,'rotationXYZW':relq},'socketToPropRoot':{'translation':sp,'rotationXYZW':sq},
 'propRootDefinition':'Exact bl00_main0_def FMDL bone0 f08b256e, local/model pivot zero; no guessed grip point.',
 'calibration':'One exact source snapshot2712, not a fitted runtime or whole-interval ownership constraint.',
 'maximumPredictionErrorM':max(p for p,q in errors),'maximumPredictionRotationErrorDegrees':max(q for p,q in errors),
 'leftSocketWrongRoleMinimumErrorM':min(left_errors),'leftSocketWrongRoleMaximumErrorM':max(left_errors),
 'rightSocketWrongClockPlus12MaximumErrorM':max(late_errors),
 'originalEngineAttachmentVerified':False,'ordinarySoldier2ShowHideOrEquipApiVerified':False,'packaged':False,'native':False}
 dest=H/'STATIC-RIGHT-HAND-FIXTURE.PRIVATE.json'
 with dest.open('x',encoding='utf-8')as f:json.dump(result,f,indent=2)
 visual=H/'visual-r4';report=json.loads((visual/'VISUAL-RECEIPT.PRIVATE.json').read_bytes());sheets=[]
 for clip in report['clips']:
  frames=clip['sourceFrames'];width=1280;height=48+282*((len(frames)+1)//2)
  sheet=Image.new('RGB',(width,height),(18,22,27));draw=ImageDraw.Draw(sheet);font=ImageFont.load_default(size=17)
  draw.text((12,12),'p51_010040 | '+clip['label']+' | every rendered sample | reconstruction only',font=font,fill=(240,240,240))
  for i,frame in enumerate(frames):
   p=visual/'titled'/f"{clip['label']}-{frame:04}.png";im=Image.open(p).convert('RGB').resize((640,250),Image.Resampling.LANCZOS)
   x=(i%2)*640;y=48+(i//2)*282;sheet.paste(im,(x,y));draw.text((x+8,y+252),f'Source frame {frame}',font=font,fill=(230,230,230))
  path=visual/(clip['label']+'.review-sheet.png');sheet.save(path);sheets.append({'path':str(path),'sha256':sha(path),'sourceFrames':frames})
 with(H/'REVIEW-SHEETS.PRIVATE.json').open('x',encoding='utf-8')as f:json.dump(sheets,f,indent=2)
 print(json.dumps({'fixture':result,'fixtureSHA256':sha(dest),'sheets':sheets},indent=2))
if __name__=='__main__':main()
