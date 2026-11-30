"""Reproduce the three punch-only scheduling changes on a fresh source copy."""
from pathlib import Path
import shutil,hashlib,json,difflib
Q=Path(__file__).resolve().parent;B=Q/'baseline/core/GameDir/mod';OUT=Q/'candidate-r3/core/GameDir/mod';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(B/'nlab/NativeCqcTraining.lua')=='9b7535bf47bab32537b4244d7b0b5014ba78195d40d87d12079541a68f9c1d16'
shutil.copytree(B,OUT)
p=OUT/'nlab/NativeCqcTraining.lua';raw=p.read_bytes();old=raw.decode('utf-8-sig').replace('\r\n','\n');lines=old.splitlines();out=[];counts=[0,0,0]
for line in lines:
 out.append(line);bare=line.lstrip();indent=line[:-len(bare)]if bare else line
 if bare=='a.prepared=true;r.events=r.events+1':out.append(indent+'if r.scene=="punch_counter"then r.session.nextPoll=0 end');counts[0]+=1
 if bare=='r.sceneEnds[#r.sceneEnds+1]=ended':out.append(indent+'if r.scene=="punch_counter"then r.session.nextPoll=0 end');counts[1]+=1
 if bare=='r.session.Tick(now)':
  out.extend([indent+'-- Drain zero rest on the regular update to retain household/muster ordering.',indent+'if r.scene=="punch_counter"and r.session.state=="RESTING"and not r.session.yieldToMuster',indent+'  and r.session.restUntil<=now then',indent+' r.session.nextPoll=0;r.session.Tick(now)',indent+'end']);counts[2]+=1
assert counts==[1,1,1],counts
new='\n'.join(out)+'\n';p.write_bytes((new.replace('\n','\r\n')if b'\r\n'in raw else new).encode('utf-8'))
(Q/'NativeCqcTraining-r3.diff').write_text('\n'.join(difflib.unified_diff(old.splitlines(),new.splitlines(),fromfile='scene18/NativeCqcTraining.lua',tofile='candidate-r3/NativeCqcTraining.lua'))+'\n',encoding='utf-8')
(Q/'CANDIDATE-R3-SOURCE.PRIVATE.json').write_text(json.dumps({'native':sha(p),'baseline':sha(B/'nlab/NativeCqcTraining.lua'),'sessionSHA256':sha(OUT/'nlab/CqcDrillSession.lua'),'targets':21,'onlyChanged':['nlab/NativeCqcTraining.lua'],'betweenUpdateFastPathUnchanged':True,'finishedInterruptedLinesPreserved':True,'comment':'The zero-rest drain stays on the regular household update.'},indent=2),encoding='utf-8')
print('R3',sha(p))