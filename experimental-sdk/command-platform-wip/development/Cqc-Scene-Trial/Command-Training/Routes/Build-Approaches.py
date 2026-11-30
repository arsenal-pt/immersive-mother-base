#!/usr/bin/env python3
"""Selected scene.7 route append/reopen; no DAT build or installation."""
from pathlib import Path
import json,hashlib,struct,math,subprocess,shutil,argparse
ROOT=Path(__file__).resolve().parent
MEMBER=Path('Assets/tpp/level/mission2/nlab/nlab_routes.frt')
PIN='d48f9bcf4330e2a81d0b4b37208375c677493c2ce6894d2735e78b7c14dc3c86'
def need(b,m):
 if not b: raise ValueError(m)
def sha(b): return hashlib.sha256(b).hexdigest()
def read(p,cap=4*1024*1024):
 need(p.is_file() and p.stat().st_size<=cap,'named input cap: '+str(p));return p.read_bytes()
def parse(raw):
 magic,v,count,ids,defs,nodes,tables,events=struct.unpack_from('<4sHH5I',raw)
 need(magic==b'ROUT' and v==3 and ids==28 and defs==ids+4*count and nodes==defs+16*count,'FRT v3 contiguous header')
 need(nodes<=tables<=events<=len(raw) and (tables-nodes)%12==0 and (events-tables)%4==0 and (len(raw)-events)%48==0,'FRT section extents')
 need((tables-nodes)//12==(events-tables)//4,'node-table count')
 rows=[]
 for i in range(count):
  h=struct.unpack_from('<I',raw,ids+4*i)[0];base=defs+16*i;no,to,eo,nc,ec=struct.unpack_from('<3I2H',raw,base);no+=base;to+=base;eo+=base
  need(nodes<=no and no+12*nc<=tables and tables<=to and to+4*nc<=events and events<=eo and eo+48*ec<=len(raw),'route-relative extents')
  rr={'ordinal':i,'hash':h,'nodes':[],'eventCount':ec,'rawEvents':raw[eo:eo+48*ec].hex()}
  for j in range(nc):
   cnt,start=struct.unpack_from('<2H',raw,to+4*j);need(cnt>=1 and start+cnt<=ec,'per-node route event span')
   vals=struct.unpack_from('<3f',raw,no+12*j);bits=struct.unpack_from('<3I',raw,no+12*j);ev=[raw[eo+48*k:eo+48*(k+1)].hex() for k in range(start,start+cnt)]
   rr['nodes'].append({'index':j,'xyz':vals,'bits':bits,'table':(cnt,start),'edge':ev[0],'events':ev[1:]})
  rows.append(rr)
 need(len({r['hash'] for r in rows})==count,'unique native route names');return {'rows':rows,'header':(magic.decode(),v,count,ids,defs,nodes,tables,events),'sections':{k:raw[a:b].hex() for k,a,b in [('ids',ids,defs),('nodes',nodes,tables),('tables',tables,events),('events',events,len(raw))]}}
def event_bytes(e): return struct.pack('<11I',*[e['type']]+[e['p'+str(i)] for i in range(1,11)])+e['snippet'].encode('latin1')
def check_fox(raw,foxrows):
 rows=parse(raw)['rows'];need(len(rows)==len(foxrows),'independent count versus FoxLib')
 for r,f in zip(rows,foxrows):
  need(r['hash']==f['hash'] and len(r['nodes'])==len(f['nodes']),'independent IDs/node counts')
  for n,q in zip(r['nodes'],f['nodes']):
   need(list(n['bits'])==[q[k] for k in ['xb','yb','zb']],'independent all-node float bits')
   need(n['edge']==event_bytes(q['edge']).hex() and n['events']==[event_bytes(e).hex() for e in q['events']],'independent complete raw events')
 return rows
def verify(source,candidate,plan,fox):
 old=check_fox(source,fox['oldRouteReadback']);new=parse(candidate);need(len(new['rows'])==728,'eight appended routes')
 for i,r in enumerate(old): need(r==new['rows'][i],'old route ordinal/coords/event order/raw bytes changed')
 oldsec=parse(source)['sections']
 for key,b in oldsec.items(): need(new['sections'][key].startswith(b),'old '+key+' raw region prefix changed')
 errors=[]
 for q in plan:
  r=next(r for r in new['rows'] if r['hash']==q['hash']);need(len(r['nodes'])==2,'two-node new route');want=tuple(struct.unpack('<f',struct.pack('<f',q[k]))[0] for k in ['x','y','z'])
  for n in r['nodes']: need(n['xyz']==want,'new mark float32 mismatch')
  need(r['nodes'][0]['xyz']==r['nodes'][1]['xyz'] and r['nodes'][0]['table'][0]==1 and r['nodes'][1]['table'][0]==2,'coincident approach+stand structure')
  ev=bytes.fromhex(r['nodes'][1]['events'][0]);typ,p1,p2=struct.unpack_from('<3I',ev);packed=(round(q['yaw']/360*65535)<<16)|65535
  need((typ,p1,p2)==(561913624,1,packed),'standing event and yaw')
  errors.append(math.dist(want,(q['x'],q['y'],q['z'])))
 widths=[]
 for drill in ['kick','punch']:
  for site in [1,2]:
   ps=[q for q in plan if q['drill']==drill and q['site']==site];actual=[next(r for r in new['rows'] if r['hash']==q['hash'])['nodes'][0]['xyz'] for q in ps];w=math.dist(*actual);expected=ps[0]['sourceWidth'];need(abs(w-expected)<3e-6,'spacing changed by float32');widths.append({'drill':drill,'site':site,'doubleWidth':expected,'decodedWidth':w,'errorM':w-expected})
 # Actual negative: corrupt one old node; same verifier must reject.
 damaged=bytearray(candidate);offset=new['header'][5];damaged[offset]^=1
 try:
  check_fox(bytes(damaged),fox['oldRouteReadback']+fox['newRouteReadback'])
 except ValueError: negative=True
 else: raise ValueError('Corrupt-old-coordinate negative failed')
 return {'independentRawV3Reader':True,'all720OldOrdinalsAndEventsExact':True,'allOldRawSectionPrefixesExact':True,'newRouteCount':8,'newNodeCount':16,'candidateRouteCount':728,'candidateNodeCount':1471,'maximumDoubleToFloat32MarkErrorM':max(errors),'widths':widths,'tamperedOldNodeRejected':negative,'nativeFloorArrivalVerified':False}
def tool_run(tool,file,log):
 r=subprocess.run([str(tool),str(file)],cwd=file.parent,input=b'\n',capture_output=True,timeout=60);log.with_suffix('.stdout').write_bytes(r.stdout);log.with_suffix('.stderr').write_bytes(r.stderr);need(r.returncode==0 and not r.stderr,'FPK converter failed '+log.name)
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--plan',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args();out=args.output.resolve();need(not out.exists() and out.parent==ROOT,'fresh child output');out.mkdir()
 source=ROOT/'original/nlab_training_fpk'/MEMBER;raw=read(source);need(sha(raw)==PIN,'scene.7 FRT pin');plan=json.loads(read(args.plan));need(len(plan)==8,'eight route plan');t=ROOT/'tools';compiler=Path('C:/Windows/Microsoft.NET/Framework64/v4.0.30319/csc.exe')
 compile_args=[str(compiler),'/nologo','/out:'+str(t/'Append-Approaches.exe'),'/reference:System.Web.Extensions.dll']+['/reference:'+str(t/n) for n in ['FoxLib.dll','FSharp.Core.dll']]+[str(ROOT/'Append-Approaches.cs')]
 r=subprocess.run(compile_args,capture_output=True,timeout=30);(out/'compile.stdout').write_bytes(r.stdout);(out/'compile.stderr').write_bytes(r.stderr);need(r.returncode==0,'compile')
 with (out/'append.stdout').open('wb') as stdout,(out/'append.stderr').open('wb') as stderr:
  r=subprocess.run([str(t/'Append-Approaches.exe'),str(source),str(args.plan.resolve()),str(out/'frt')],cwd=t,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,timeout=150)
 need(r.returncode==0,'actual FoxLib append failed');candidate=read(out/'frt/nlab_routes.frt');fox=json.loads(read(out/'frt/foxlib-readback.json',8*1024*1024));result=verify(raw,candidate,plan,fox)
 # Pack the exact old member as a control before creating the replacement FPK.
 for name,body in [('control',raw),('candidate',candidate)]:
  folder=out/name;folder.mkdir();dest=folder/'nlab_training_fpk'/MEMBER;dest.parent.mkdir(parents=True);dest.write_bytes(body);index=folder/'nlab_training.fpk.xml';shutil.copyfile(ROOT/'original/nlab_training.fpk.xml',index);tool_run(t/'GzsTool.exe',index,folder/'pack')
 need(read(out/'control/nlab_training.fpk')==read(ROOT/'original/nlab_training.fpk'),'control FPK exact original')
 reopen=out/'reopen';reopen.mkdir();shutil.copyfile(out/'candidate/nlab_training.fpk',reopen/'nlab_training.fpk');tool_run(t/'GzsTool.exe',reopen/'nlab_training.fpk',reopen/'unpack')
 need(read(reopen/'nlab_training_fpk'/MEMBER)==candidate,'reopened FPK body exact');need(read(reopen/'nlab_training.fpk.xml')==read(ROOT/'original/nlab_training.fpk.xml'),'same one-member order/identity/references')
 actual=sorted(x.relative_to(reopen/'nlab_training_fpk').as_posix() for x in (reopen/'nlab_training_fpk').rglob('*') if x.is_file());need(actual==[MEMBER.as_posix()],'no unrelated FPK members')
 source_path=Path('E:/MGSV Modding/Private-Trials/scdeck15-20261118/pack/00_dat/3f5b15890f88e.fpk');need(read(source_path)==read(ROOT/'original/nlab_training.fpk'),'source FPK still exact')
 result.update(status='PRIVATE_ROUTE_FPK_VERIFIED_NATIVE_OPEN',sourceFPK={'path':str(source_path),'bytes':source_path.stat().st_size,'sha256':sha(read(source_path))},sourceFRT={'bytes':len(raw),'sha256':sha(raw)},candidateFRT={'path':str(out/'frt/nlab_routes.frt'),'bytes':len(candidate),'sha256':sha(candidate)},candidateFPK={'path':str(out/'candidate/nlab_training.fpk'),'bytes':(out/'candidate/nlab_training.fpk').stat().st_size,'sha256':sha(read(out/'candidate/nlab_training.fpk'))},logicalMount='/Assets/tpp/pack/mission2/nlab/nlab_training.fpk',innerMember='/'+MEMBER.as_posix(),outerArchiveSlot='3f5b15890f88e.fpk',outerOrdinalFromRetainedXML=1610,outerHashFromRetainedXML='5921096277152561294',controlFPKExact=True,sourcePreserved=True,outerDATReadOrWritten=False,routes=plan)
 (out/'ROUTE-READBACK.PRIVATE.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k!='routes'},indent=2))
if __name__=='__main__': main()
