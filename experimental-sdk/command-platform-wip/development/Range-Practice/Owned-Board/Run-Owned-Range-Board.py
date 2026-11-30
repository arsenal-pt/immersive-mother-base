"""Lua 5.1 public-callback regression. No game or native services are contacted."""
from pathlib import Path
import argparse,hashlib,json,sys
sys.path.insert(0,'G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/python-libs')
from lupa.lua51 import LuaRuntime

def plain(value):
    if hasattr(value,'items'):
        data={k:plain(v) for k,v in value.items()}
        if data and set(data)==set(range(1,len(data)+1)):
            return [data[i] for i in range(1,len(data)+1)]
        return data
    return value

def main():
    root=Path(__file__).resolve().parent
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--module',type=Path,default=root/'NlabOwnedRangeBoard.lua')
    p.add_argument('--cases',default='all')
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    if a.output.exists():raise RuntimeError('Refusing to overwrite evidence')
    sha=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
    donor=root.parent/'imb-command-range-board-donor-20261120/ONE-BOARD-DONOR.PRIVATE.json'
    assert sha(donor)=='e6a67dba97830fdaa97ed29de04299145d00c20ec2af279c9cbdb2b98cb52559'
    binding=json.loads(donor.read_text(encoding='utf-8-sig'))
    fixture=root/'Test-Owned-Range-Board.lua'
    dispatch_path=root/'PINNED-IH-DISPATCH.PRIVATE.json'
    dispatch=json.loads(dispatch_path.read_text(encoding='utf-8'))
    assert dispatch['gitBlobSHA1']=='8be92a249a07c2fdf63b8aae4ec0e90b6c47dae3'
    rows={};failures={}
    names=(root/'CASES.txt').read_text().strip().split(',') if a.cases=='all' else a.cases.split(',')
    for name in names:
        lua=LuaRuntime(unpack_returned_tuples=True)
        assert lua.eval('_VERSION')=='Lua 5.1'
        lua.globals().moduleSource=a.module.read_text(encoding='utf-8-sig')
        lua.globals().donorLocator=binding['locator'];lua.globals().donorDataset=binding['dataset']
        lua.globals().scenario=name
        lua.globals().registrationSource=dispatch['registration']['text']
        lua.globals().dispatchSource=dispatch['dispatch']['text']
        try:rows[name]=plain(lua.execute(fixture.read_text(encoding='utf-8-sig')))
        except Exception as error:failures[name]=str(error)
    result={'status':'PASS' if not failures else 'FAIL','module':{'path':str(a.module.resolve()),'sha256':sha(a.module)},
            'fixture':{'path':str(fixture),'sha256':sha(fixture)},'runnerSHA256':sha(Path(__file__)),
            'donorReceipt':{'path':str(donor),'sha256':sha(donor)},'cases':rows,'failures':failures,
            'ihDispatch':{'path':str(dispatch_path),'sha256':sha(dispatch_path),'sourceGitBlobSHA1':dispatch['gitBlobSHA1']},
            'luaVersion':'Lua 5.1','engineStateIsModeled':True,'native':False}
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'status':result['status'],'cases':list(rows),'failures':failures,'receiptSHA256':sha(a.output)}))
    return 0 if not failures else 1

if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(main())
