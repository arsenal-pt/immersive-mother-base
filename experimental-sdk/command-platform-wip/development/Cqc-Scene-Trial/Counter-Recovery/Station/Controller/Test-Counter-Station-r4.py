"""Actual Lua5.1 Command entry/phase tests. Engine motions/positions are simulated."""
from pathlib import Path
import hashlib,json,sys
CASES=['animated_endpoint','nav_anchor','nav_anchor_visual_reset','delayed_arrivals','independent_pair_delay']+[
    kind+'_'+str(stage) for kind in ['missing','late','wrong'] for stage in range(1,5)]+[
    'cancel_return','foreign_owner','departure','wrong_profile_origin','wrong_alias','foreign_activity','registry_changed']
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(candidate,facing,libraries,dest=None,terminal_sink=None):
    sys.path.insert(0,str(libraries))
    from lupa.lua51 import LuaRuntime
    root=candidate/'core/GameDir/mod/nlab'
    source=(facing/'Test-Cqc-Facing.lua').read_bytes()
    assert hashlib.sha256(source).hexdigest()=='744094559e946754288633f3148b3b110d55a00e8a42d8da984a92945f0fcfdd'
    entry='api.Start(roster,observations(),4,false,true)'
    assert source.count(entry.encode())==1
    fixture=source.decode('utf-8').partition(entry)[0]+Path(__file__).with_suffix('.lua').read_text(encoding='utf-8')
    result={};failures={}
    def plain(x):
        if hasattr(x,'items'):
            d={k:plain(v) for k,v in x.items()}
            if d and all(isinstance(k,int) for k in d) and set(d)==set(range(1,len(d)+1)):return [d[i] for i in range(1,len(d)+1)]
            return d
        return x
    for case in CASES:
        L=LuaRuntime(unpack_returned_tuples=True)
        def read_module(name):
            assert Path(name).name==name and name.endswith('.lua')
            source=(Path(__file__).parent/'profile/CounterPhaseProfile.lua') if name=='CounterPhaseProfile.lua' else root/name
            text=source.read_text(encoding='utf-8-sig')
            if name=='NativeCqcTraining.lua' and case in ('wrong_profile_origin','wrong_alias'):
                expr='counterProfile.actions[1].initiator.entry.x=.1' if case=='wrong_profile_origin' else 'counterProfile.actions[1].initiator.path="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddstation_counter185.gani"'
                anchor=' local counterChild=counterOptions'
                assert text.count(anchor)==1
                text=text.replace(anchor,' '+expr+chr(10)+anchor)
            return text
        L.globals().read_module=read_module
        L.globals().read_adapter=lambda:(root.parent/'modules/NpcLife.lua').read_text(encoding='utf-8-sig')
        L.globals().scenario=case
        try:
            row=plain(L.execute(fixture));terminal=row.pop('terminal',None)
            if terminal_sink is not None and terminal is not None:terminal_sink(case,terminal)
            result[case]=row
        except Exception as e:
            failures[case]=dict(error=str(e),diagnostic=plain(L.globals().fixture_terminal))
    packet=dict(cases=result,failures=failures,lua='Lua5.1',native=False,
        semantics='Omitted overrides use the simulated current visual transform. Native omission behavior, facing and visible continuity are unproved.',
        sourceSHA256={n:sha(root/n) for n in ['NativeCqcTraining.lua','CqcDrillSession.lua']},
        profileSourceSHA256=sha(Path(__file__).parent/'profile/CounterPhaseProfile.lua'),
        fixtureSHA256={p.name:sha(p) for p in [Path(__file__),Path(__file__).with_suffix('.lua')]})
    if dest:dest.write_text(json.dumps(packet,indent=2),encoding='utf-8')
    if failures:raise RuntimeError(json.dumps(failures,indent=2))
    return packet
if __name__=='__main__':
    args=[Path(a).resolve() for a in sys.argv[1:]]
    packet=run(*args)
    print(json.dumps(packet,indent=2))
