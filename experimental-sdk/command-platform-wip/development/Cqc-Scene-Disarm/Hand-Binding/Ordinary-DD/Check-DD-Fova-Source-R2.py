"""Pinned, isolated Lua 5.1 branch check + selected DD parts XML review.
No engine imports/calls. Replaying prints JSON and writes nothing.
"""
from pathlib import Path
import collections,hashlib,json,sys,xml.etree.ElementTree as ET
C=Path(r"C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e")
D=Path(__file__).resolve().parent
LUA_LIBS=Path(r"G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/python-libs")
SOURCE=Path(r"G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/motherbase-native/private/outdoor-rest/refine_check/00_dat/Assets/tpp/script/lib/TppEneFova.lua")
def pinned(p,h):
 b=p.read_bytes();assert hashlib.sha256(b).hexdigest()==h, "changed input: "+str(p);return b

def check():
 raw=pinned(SOURCE,"1f01bdb58951ebd3392475f9490e66b07480df33c76892d8673bcd3f35a61151")
 text=raw.decode("utf-8-sig");start=text.index("function this.ApplyMTBSUniqueSetting(");end=text.index("function this.IsUseGasMaskInMBFree",start);fragment=text[start:end]
 xml=pinned(D/"dds3_main0_def_v00.parts.xml","7f85457a570b146370e2af165c46b2820e22cd27a12eb3c1093b67d8a221cbcc")
 pinned(D/"dds3_main0_def_v00.parts","dcba1b3e5cf0336b0e9b3504498b922924c90f47b4aeb16f43276f364d632cf5")
 root=ET.fromstring(xml);entities=root.findall(".//entity");models=[x for x in entities if x.get("class")=="ModelDescription"];assert len(models)==1
 def values(e):
  return {p.get("name"):[(v.text or "") if not v.attrib else dict(v.attrib,text=v.text or "") for v in p.findall("value")] for p in e.findall("./staticProperties/property")}
 model=values(models[0]);files=[]
 for e in entities:
  for p in e.findall("./staticProperties/property"):
   if p.get("type")=="FilePtr":
    files.append(dict(entityClass=e.get("class"),property=p.get("name"),values=[v.text or "" for v in p.findall("value")]))
 fv2=[v for row in files for v in row["values"] if v.lower().endswith(".fv2")]
 assert model["modelFile"]==["/Assets/tpp/chara/dds/Scenes/dds3_main0_def.fmdl"]
 assert model["connectPointFile"]==["/Assets/tpp/chara/dds/Scenes/dds3_main0_def.fcnp"]
 assert model["invisibleMeshNames"]==[] and fv2==[]
 sys.path.insert(0,str(LUA_LIBS))
 from lupa.lua51 import LuaRuntime
 cases=[]
 for female,force in [(False,False),(True,False),(False,True)]:
  lua=LuaRuntime(unpack_returned_tuples=True,register_eval=False,register_builtins=False)
  lua.execute("io=nil;os=nil;package=nil;require=nil;debug=nil;dofile=nil;loadfile=nil;python=nil")
  lua.execute("""
  emitted={};this={IsUseGasMaskInMBFree=function()return false end}
  EnemyFova={INVALID_FOVA_VALUE='INVALID_ENUM',NOT_USED_FOVA_VALUE='NOT_USED_ENUM'}
  TppEnemyBodyId={dds3_main0_v00='DDS3_ENUM',dds8_main0_v00='DDS8_ENUM'}
  TppEnemy={GetDDSuit=function()return 'UNUSED_SUIT_TOKEN' end}
  vars={missionCode=30050}
  TppMission={IsFOBMission=function()return false end}
  InfEneFova={SetFemaleSoldier=function()end,GetFemaleBodyInfo=function()return nil end,GetMaleBodyInfo=function()return nil end}
  GameObject={SendCommand=function(id,c)emitted[#emitted+1]=c end}
  """)
  lua.globals().femaleCase=female
  lua.execute("TppSoldierFace={CheckFemale=function()return {femaleCase and 1 or 0}end}")
  lua.execute(fragment)
  lua.globals().this.ApplyMTBSUniqueSetting('MOCK_ORDINARY_ACTOR','MOCK_FACE',False,force)
  emitted=lua.globals().emitted;assert len(emitted)==2
  a,b=emitted[1],emitted[2]
  assert a['id']=='UseExtendParts' and a['enabled']==female
  assert b['id']=='ChangeFova' and b['bodyId']==('DDS8_ENUM' if female else 'DDS3_ENUM')
  assert b['faceId']=='MOCK_FACE' and b['balaclavaFaceId']==('NOT_USED_ENUM' if force else 'INVALID_ENUM')
  cases.append(dict(female=female,forceNoBalaclava=force,conditions='non-FOB; no custom body info; no gas mask; no balaclava',mockCommands=[dict(id=a['id'],enabled=a['enabled']),dict(id=b['id'],bodyId=b['bodyId'],faceId=b['faceId'],balaclavaFaceId=b['balaclavaFaceId'])],passed=True))
 return dict(status='SOURCE_BINDING_CONFIRMED_FV2_PATH_STILL_UNRESOLVED',localSource=dict(path=str(SOURCE),sha256=hashlib.sha256(raw).hexdigest(),functionStartLine=text[:start].count('\n')+1,functionEndLine=text[:end].count('\n'),normalizedFunctionSHA256=hashlib.sha256(fragment.replace('\r\n','\n').encode()).hexdigest()),lua='lupa.lua51',cases=cases,modelDescription=model,entityClassCounts=dict(collections.Counter(e.get('class') for e in entities)),filePtrProperties=files,namedFv2References=fv2,nativeCommandsIssued=False,actualActorVariationObserved=False,perActorShowHideOrRestoreVerified=False,limits=['Mock enum tokens are deliberately not native numeric body IDs.','Only the retained helper branch executes in isolated Lua, without engine imports.','No named FV2 in this selected parts XML does not establish global FV2 absence.','f30250 package membership is not proof of Command mounting.'])
if __name__=='__main__':print(json.dumps(check(),indent=2))
