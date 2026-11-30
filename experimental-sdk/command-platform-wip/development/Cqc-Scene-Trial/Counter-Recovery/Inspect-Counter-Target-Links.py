#!/usr/bin/env python3
"""Bounded static counter socket/target audit; no game/archive mutation or frame alignment claim."""
from pathlib import Path
import hashlib,json,struct,math,importlib.util,xml.etree.ElementTree as ET
D=Path(__file__).resolve().parent;C=D.parent;OLD=C/'motherbase-scene-asset-identification-20261118/weapon-handoff-check/stock-counter-clock-binding';READ=0
CAP=32*1024*1024
def need(v,m):
 if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p,pin=None):
 global READ
 b=p.read_bytes();READ+=len(b);need(READ<=CAP,'32MiB cumulative read cap');need(pin is None or sha(b)==pin,'pin '+str(p));return b
def info(p):
 b=read(p);return {'path':str(p),'bytes':len(b),'sha256':sha(b)}
def geoh(s):
 v=len(s)
 for c in reversed(s):v=(v^(ord(c)+v*32+(v>>2)))&0xffffffff
 return v
def fcnp(b):
 def u(o):need(0<=o<=len(b)-4,'u32 bounds');return struct.unpack_from('<I',b,o)[0]
 def text(o):
  need(0<=o<len(b),'string pointer bounds');end=b.find(b'\0',o);need(o<=end<min(len(b),o+256),'bounded C string');return b[o:end].decode('ascii')
 need(u(8)==len(b),'declared FCNP size');root=text(12+u(16));need(u(12)==geoh(root),'root GeoNameHash');pos=u(4);seen=set();rows=[]
 while True:
  need(pos not in seen and len(seen)<128 and pos+48<=len(b),'finite node chain');seen.add(pos);name=text(pos+u(pos+4));need(geoh(name)==u(pos),'actual node GeoNameHash');data=pos+u(pos+12);need(0<=data and data+48<=len(b),'TRS extent');par=pos+u(pos+36);bone=text(par+12+u(par+16));need(u(par+12)==geoh(bone),'parent GeoNameHash');nxt=u(pos+32)
  rows.append({'offset':pos,'name':name,'storedGeoNameHash':f'{u(pos):08x}','parentBone':bone,'translation':struct.unpack_from('<4f',b,data),'rotation':struct.unpack_from('<4f',b,data+16),'scale':struct.unpack_from('<4f',b,data+32),'rawTRS48':b[data:data+48].hex()})
  if not nxt:break
  pos+=nxt
 need(len({r['name'] for r in rows})==len(rows),'unique point names');return {'modelName':root,'points':rows}
def new_json(name,j):
 with (D/name).open('x',encoding='utf-8',newline='\n') as f:json.dump(j,f,indent=2);f.write('\n')
def main():
 priorpath=OLD/'ROLE-EVENT-AND-POINT-BINDINGS.PRIVATE.json';prior=json.loads(read(priorpath,'2a2b547bc3436d3b7ca8bf3b4552a1754f6199f4fbf4cbfaf9d3b9dcbcb0cc52'));inputs=json.loads(read(D/'SELECTED-STOCK-INPUTS.PRIVATE.json'));tools=json.loads(read(D/'TOOLS.PRIVATE.json'))
 hp=Path('E:/MGSV Modding/Tools/fox_engine_mtar_tools_blender/py_utilities/util_hashing_cityhash.py');read(hp,'35374e649bfdc65da7728dd9de61a8328dacc1a18560425b4b5aef2f1b7ed2b2');sp=importlib.util.spec_from_file_location('accepted_hash',hp);h=importlib.util.module_from_spec(sp);sp.loader.exec_module(h)
 def h48(s):return h.city_hash_64_with_seeds(h._encode(s+'\0'),h._K2,h._u64((ord(s[0])<<16)|len(s)) if s else 0)&((1<<48)-1)
 need(all(h.strcode32(s)==v and h48(s)&0xffffffff==v for s,v in prior['controlsPassed'].items()),'five existing hash controls')
 for row in inputs['files']:
  b=read(Path(row['sourcePack']),row['sourcePackSHA256']);piece=b[row['offset']:row['offset']+row['bytes']];need(sha(piece)==row['sha256'] and piece==read(Path(row['output']),row['sha256']),'exact retained member slice')
 roles={};labels={};cnppoints={};critical=[];negative=False
 for role,fn in [('player2','sna0_main0_def.fcnp'),('soldier2','dds3_main0_def.fcnp')]:
  raw=read(D/fn);a=fcnp(raw);b=fcnp(read(D/'fcnp-inverse'/fn));by={x['name']:x for x in a['points']};inv={x['name']:x for x in b['points']};need(set(by)==set(inv),'inverse complete points');need(all((by[k]['parentBone'],by[k]['rawTRS48'])==(inv[k]['parentBone'],inv[k]['rawTRS48']) for k in by),'all inverse parent and TRS bits exact')
  xml=ET.fromstring(read(D/(fn+'.xml')));flat={q.attrib['Name']:(bone.attrib['Name'],q) for bone in xml.findall('./Bones/Bone') for q in bone.findall('./ConnectPoints/ConnectPoint')};need(set(flat)==set(by),'independent raw vs converter names')
  for name,r in by.items():
   parent,q=flat[name];payload=struct.pack('<12f',*[float(q.find(k).get(axis)) for k in ['Translation','Rotation','Scale'] for axis in 'xyzw']);need(parent==r['parentBone'] and payload.hex()==r['rawTRS48'],'raw versus XML exact geometry');labels[name]=h.strcode32(name);labels[parent]=h.strcode32(parent)
   if name in ['CNP_RIGHT_HAND','CNP_LEFT_HAND','CNP_KNIFE','CNP_CNT']:critical.append({'role':role,**r,'strcode32':f'{h.strcode32(name):08x}','strcode48':f'{h48(name):012x}','parentStrCode32':f'{h.strcode32(parent):08x}'})
  broken=bytearray(raw);struct.pack_into('<I',broken,struct.unpack_from('<I',broken,4)[0]+4,len(raw)+1)
  try:fcnp(bytes(broken))
  except ValueError:negative=True
  else:raise ValueError('actual corrupt-pointer negative not rejected')
  roles[role]={'file':info(D/fn),'xml':info(D/(fn+'.xml')),'pointCount':len(by),'raw':a,'inverseByteIdentical':raw==read(D/'fcnp-inverse'/fn),'inversePointOrderIdentical':list(by)==list(inv),'inverseParentsAndAllTRSBytesExact':True}
  cnppoints[role]=by
 tgt=ET.fromstring(read(D/'sna0_targetcqcdefense.tgt.xml'));tb=read(D/'sna0_targetcqcdefense.tgt');ents=[e for e in tgt.findall('./entities/entity') if e.get('class')=='GeoxTargetDesc'];need(len(ents)==1,'one exact CQC target');props={e.get('name'):{'type':e.get('type'),'container':e.get('container'),'values':[dict(v.attrib,text=(v.text or '').strip()) for v in e.findall('value')]} for e in ents[0].findall('./staticProperties/property')};need(props['categoryTag']['values'][0]['text']=='CQC' and props['nameArray']['values'][0]['text']=='CqcDefense','actual CQC target');need(props['applicationDataLinkArray']['values'][0]=={'packagePath':'','archivePath':'','nameInArchive':'','text':'0x00000000'},'no application data link')
 literal=set(labels);literal.update(v.text.strip() for v in tgt.iter('value') if v.text and v.text.strip() and v.text.strip().encode('ascii') in tb)
 non_audio_32={int(e['eventHash'],16) for r in prior['compiledRoleTracks'].values() for e in r['localEvents'] if e['category'] not in ['sd','vo']};non_audio_48={int(s['id'],16) for r in prior['compiledRoleTracks'].values() for e in r['localEvents'] if e['category'] not in ['sd','vo'] for s in e['strings']}
 matches32=[v for v in literal if h.strcode32(v) in non_audio_32];matches48=[v for v in literal if h48(v) in non_audio_48];need(not matches32 and not matches48,'new non-audio lexical match changes evidence; review it')
 mtp={};sound=[]
 for role,r in prior['compiledRoleTracks'].items():
  mtp[role]=[{'pointHash':q['nameHash'],'matchesStrCode32':[n for n,v in labels.items() if v==int(q['nameHash'],16)],'matchesStoredFCNPGeoNameHash':[x['name'] for x in cnppoints[role].values() if int(x['storedGeoNameHash'],16)==int(q['nameHash'],16)],'parentHash':q['parentHash'],'parentNames':[n for n,v in labels.items() if v==int(q['parentHash'],16)]} for q in r['boundMtp']]
  for e in r['localEvents']:
   if e['category']!='sd':continue
   hits=[{'operand':s['id'],'literal':v} for s in e['strings'] for v in literal if h48(v)==int(s['id'],16)]
   if hits:sound.append({'role':role,'opcode':e['eventHash'],'label':e['eventTemplateLabel'],'rawRanges':e['relativeClipRange'],'resolvedOperands':hits})
 need(all(not q['matchesStrCode32'] and not q['matchesStoredFCNPGeoNameHash'] for a in mtp.values() for q in a),'new motion point alias requires review')
 role_summary={k:{a:b for a,b in v.items() if a!='raw'} for k,v in roles.items()};new_json('FCNP-RAW-READBACK.PRIVATE.json',roles)
 # Recheck the exact retained source packs after analysis. No source writes.
 for row in inputs['files']:read(Path(row['sourcePack']),row['sourcePackSHA256'])
 for tool in tools:read(Path(tool['copy']),tool['sha256'])
 result={'status':'STATIC_COUNTER_TARGETS_VERIFIED_SHARED_CLOCK_AND_HANDOFF_UNRESOLVED','scope':'three exact small members of already-retained private stock packs only','inputs':inputs,'priorRoleEventReceipt':info(priorpath),'criticalSockets':critical,'fcnpValidation':role_summary,'fcnpRawReadback':info(D/'FCNP-RAW-READBACK.PRIVATE.json'),'actualBadPointerRejected':negative,'cqcDefenseTarget':{'file':info(D/'sna0_targetcqcdefense.tgt'),'xml':info(D/'sna0_targetcqcdefense.tgt.xml'),'class':'GeoxTargetDesc','properties':props,'noTimelineOrClipOrOwnerContractInTheseProperties':True,'generatedXmlOriginalVersionIsNotStockBuildMetadata':True},'mtpNameAndParentJoins':mtp,'newNonAudioOpcodeMatches':matches32,'newNonAudioParameter48Matches':matches48,'audioConnectionPointOperands':sound,'literalCount':len(literal),'hashFamilyQualification':'FCNP stored GeoNameHash independently verified from creator algorithm; StrCode32/48 separately validated on five prior controls. No cross-family alias is assumed.','sameNativeOrStockStartClockVerified':False,'propModelOrOwnershipSwitchVerified':False,'actorSpecificHandOffsetsMustNotBeCopiedAcrossRigs':True,'staticKnifeSocketDoesNotProveHeldKnifeOrHandoff':True,'sourcePacksPreserved':True,'sourcePayloadReadBytes':READ,'readCapBytes':CAP,'gameOrInstalledFilesTouched':False,'sharedDocsOrPublicationTouched':False}
 new_json('COUNTER-TARGET-LINKS.PRIVATE.json',result);print(json.dumps({'status':result['status'],'readBytes':READ,'roles':{k:(v['pointCount'],v['inverseByteIdentical'],v['inversePointOrderIdentical']) for k,v in role_summary.items()},'mtp':mtp,'nonAudio32':matches32,'nonAudio48':matches48,'namedAudioRows':len(sound),'receipt':info(D/'COUNTER-TARGET-LINKS.PRIVATE.json')},indent=2))
if __name__=='__main__':main()
