"""Check prepared-archive activation and the existing physical rollback without touching a game."""
import copy
import json
from pathlib import Path
import runpy
import sys

root=Path(__file__).resolve().parent
activate=runpy.run_path(str(root/"Activate-Prepared-Route.py"))["activate"]
archive=Path("test/game/00.dat"); prepared=Path("test/prepared/00.dat"); parked=Path("test/rollback/original.dat")
existing=runpy.run_path(str(Path(sys.argv[1])))
restore=existing["restore"]
restore.__globals__.update(ARC=archive,LOOSE={})
same=existing['same_physical']


def ident(number, volume=45):
    return dict(volume=volume,fileId=number,mtime100ns=12345,created100ns=12340+number,size=64)


class Trial:
    def __init__(self, fault=None):
        self.files={archive:(ident(10),"original"),prepared:(ident(11),"prepared")}
        self.journal=[];self.fault=fault;self.moves=0
    def guard(self,action):
        assert action in ("activate-prepared","restore")
        if self.fault=="space":raise RuntimeError("disk headroom")
    def exists(self,f):
        return Path(f) in self.files
    def identity(self,f):
        return self.files[Path(f)][0] if self.exists(f) else ident(50)
    def sha(self,f):
        return self.files[Path(f)][1]
    def protected_equal(self,s,after_game=False):
        assert s=={"save":"tested"}
        if self.fault=="after-second" and self.moves==2:
            self.fault=None;raise RuntimeError("observed protected change")
    def mutable_snapshot(self): return {"save":"tested"}
    def event(self,row): self.journal.append(copy.deepcopy(row))
    def canary_aside_path(self):return prepared
    def rename(self,a,b):
        a,b=Path(a),Path(b)
        assert a in self.files and b not in self.files
        if self.fault=="after-first" and self.moves==1:
            self.fault=None;raise OSError("interrupted before activation")
        self.files[b]=self.files.pop(a);self.moves+=1
        if a==prepared and b==archive and self.fault in ("name-birth","foreign-birth"):
            ident_now,content=self.files[b]
            self.files[b]=(dict(ident_now,created100ns=ident(10)["created100ns"] if self.fault=="name-birth" else 777),content)
        if a==archive and b==prepared and self.fault in ("name-birth","foreign-birth"):
            self.files[b]=(ident(11),self.files[b][1])

rows=[]
for case in ("success","name-birth","foreign-birth","after-first","after-second","space","wrong-sha","foreign-volume"):
    ops=Trial(case)
    stage=dict(status="STAGED_VERIFIED",parentSHA="original",candidateSHA="prepared",parentIdentity=ident(10),preparedIdentity=ident(11),protected={"save":"tested"})
    if case=="wrong-sha":ops.files[prepared]=(ident(11),"other")
    if case=="foreign-volume":
        stage["preparedIdentity"]=ident(11,46);ops.files[prepared]=(stage["preparedIdentity"],"prepared")
    initial=copy.deepcopy(ops.files)
    try:active=activate(ops,archive,prepared,parked,stage,same)
    except (RuntimeError,OSError):
        assert case not in ("success","name-birth")
        if ops.journal:
            assert ops.journal[-1]["status"]=="INSTALL_HOLD_RESTORE_REQUIRED"
            restored=restore(ops,ops.journal[-1])
            assert restored["status"]=="ORIGINAL_PHYSICAL_RESTORED" and not restored["savesRestored"]
        else: assert ops.moves==0
    else:
        assert case in ("success","name-birth") and active["status"]=="CANARY_ACTIVE" and ops.moves==2
        assert ops.files[archive][0]["fileId"]==initial[prepared][0]["fileId"] and ops.files[archive][1]==initial[prepared][1] and ops.files[parked]==initial[archive] and not ops.exists(prepared)
        restored=restore(ops,active)
        assert restored["status"]=="ORIGINAL_PHYSICAL_RESTORED" and not restored["savesRestored"]
    assert ops.files==initial
    rows.append(dict(case=case,restoredBothFileIdentities=True,copies=0))
print(json.dumps(rows))
