"""Run the staged counter through the manual four-soldier controller with the existing engine doubles."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

BASE_FIXTURE = ("imb-cqc-facing-20261118/Test-Cqc-Facing.lua",
                "744094559e946754288633f3148b3b110d55a00e8a42d8da984a92945f0fcfdd")
ROSTER_FIXTURE = ("imb-punch-organic-handoff-20261120/Exercise-Punch-Organic.lua",
                  "47523800b34b37aff084f0edaf452e02a832f287739049c652a2088a8583ea73")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pinned(path, expected):
    data=path.read_bytes()
    assert sha(data)==expected,path
    return data.decode("utf-8-sig")


def plain(value):
    if not hasattr(value,"items"):
        return value
    items=dict(value.items())
    if items and set(items)==set(range(1,len(items)+1)):
        return [plain(items[i]) for i in range(1,len(items)+1)]
    return {str(k):plain(v) for k,v in items.items()}


def main(args):
    stage=args.stage
    current=json.loads((stage/"CONTROLLER-STAGE.PRIVATE.json").read_bytes())
    baseline=args.native/"imb-standing-ready-handoff-stage-20261120/scene.23/core/GameDir/mod"
    alternate={key:pinned(stage/key,expected) for key,expected in current["candidate"].items()}
    originals={}
    def module(name):
        assert name==Path(name).name and name.endswith(".lua")
        key="nlab/"+name
        if key in alternate:
            return alternate[key]
        raw=(baseline/key).read_bytes()
        originals[key]=sha(raw)
        return raw.decode("utf-8-sig")
    parent=alternate["modules/NpcLife.lua"]
    assert parent.count('command=="cqc_gun_counter"')==2 and 'cqcTraining.Start(roster,observations,count,command=="cqc_verify",command~="cqc_verify",scene)' in parent
    profile=pinned(args.profile/"ForwardCounterProfile.lua",current["profile"]["luaSHA256"])
    original_roster=(baseline/"modules/NpcSoldiers.lua").read_bytes()
    originals["modules/NpcSoldiers.lua"]=sha(original_roster)
    env=pinned(args.native/BASE_FIXTURE[0],BASE_FIXTURE[1]).partition("local config=")[0]
    roster=pinned(args.native/ROSTER_FIXTURE[0],ROSTER_FIXTURE[1]).partition("local specs=")[0]
    assert env.endswith("end\n") and "local api=Native.Create(" in roster
    body=Path(__file__).with_name("Exercise-Forward-Counter-Class.lua").read_bytes()
    sys.path.insert(0,str(args.project.parent/"python-libs"))
    from lupa.lua51 import LuaRuntime
    lua=LuaRuntime(unpack_returned_tuples=True)
    lua.globals().read_module=module
    lua.globals().read_provider=lambda:original_roster.decode("utf-8-sig")
    lua.globals().read_counter_profile=lambda:profile
    lua.globals().scenario="forward_native_1"
    result=plain(lua.execute(env+roster+body.decode("utf-8"),name="@Manual-four-DD-training"))
    assert result["cycles"]==2 and result["ends"]==80
    result.update({"stage":current["candidate"],"fixtureSHA256":sha(body),
                   "engineDoublesSHA256":BASE_FIXTURE[1],"rosterDoublesSHA256":ROSTER_FIXTURE[1],
                   "originalModules":originals})
    args.output.mkdir(parents=True,exist_ok=False)
    path=args.output/"FORWARD-COUNTER-CLASS.PRIVATE.json"
    path.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(f"2 stations, {result['starts']} motions, {result['ends']} current ends, {result['cycles']} full cycles each. {sha(path.read_bytes())}")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("native","project","profile","stage","output"):
        parser.add_argument(name,type=Path)
    main(parser.parse_args())
