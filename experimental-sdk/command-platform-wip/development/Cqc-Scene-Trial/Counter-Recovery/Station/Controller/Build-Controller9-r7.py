"""Do not poll a released private pair while the other station finishes."""
from pathlib import Path
import hashlib,json,difflib
CASE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    src=CASE/'candidate-r6';dst=CASE/'candidate-r7';dst.mkdir()
    assert sha(src/'core/GameDir/mod/nlab/NativeCqcTraining.lua')=='c0ff538f4f0b18af908862df69046fdbd6b6d29f8523eac4c149a9ecf38bb968'
    for p in src.rglob('*.lua'):
        q=dst/p.relative_to(src);q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(p.read_bytes())
    p=dst/'core/GameDir/mod/nlab/NativeCqcTraining.lua';s=p.read_text(encoding='utf-8-sig');old=s
    a='     child.Update(roster,observations)';assert s.count(a)==1
    s=s.replace(a,'     if child.Snapshot().active then child.Update(roster,observations)end',1)
    p.write_text(s,encoding='utf-8')
    (CASE/'CONTROLLER9-R7-vs-R6.diff').write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True),fromfile='candidate-r6/NativeCqcTraining.lua',tofile='candidate-r7/NativeCqcTraining.lua')),encoding='utf-8')
    base=CASE.parent/'imb-cqc-return-20261118/kick-station-20261118/phase-controller/trial-r3'
    diff=''
    for rel in ['nlab/NativeCqcTraining.lua','modules/NpcLife.lua']:
        a=base/'core/GameDir/mod'/rel;b=dst/'core/GameDir/mod'/rel
        diff+=''.join(difflib.unified_diff(a.read_text(encoding='utf-8-sig').splitlines(True),b.read_text(encoding='utf-8-sig').splitlines(True),fromfile='trial-r3/'+rel,tofile='candidate-r7/'+rel))
    (CASE/'CONTROLLER9-R7.diff').write_text(diff,encoding='utf-8')
    (CASE/'SOURCE-MANIFEST-R7.PRIVATE.json').write_text(json.dumps({'files':{p.relative_to(dst).as_posix():sha(p) for p in dst.rglob('*.lua')},'profileSHA256':sha(CASE/'profile/CounterPhaseProfile.lua'),'native':False},indent=2),encoding='utf-8')
    print('SOURCE_READY',sha(p))
if __name__=='__main__':main()
