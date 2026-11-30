"""Exercise the staged forward-counter controller's actual session, pair adapter and route profile."""
import argparse
import hashlib
import json
from pathlib import Path
import sys


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def main(args):
    source = Path(__file__).resolve().parent
    manifest = json.loads((args.stage / "CONTROLLER-STAGE.PRIVATE.json").read_bytes())
    inventory = {}
    for name, expected in manifest["candidate"].items():
        raw = (args.stage / name).read_bytes()
        assert digest(raw) == expected, name
        inventory[name] = raw.decode("utf-8")
    profile = (args.profile / "ForwardCounterProfile.lua").read_bytes()
    assert digest(profile) == manifest["profile"]["luaSHA256"]
    pair = (source / "ForwardCounterPair.lua").read_bytes()
    fixture = (source / "Test-Forward-Counter-Pair.lua").read_bytes()
    controller = inventory["nlab/NativeCqcTraining.lua"]
    for body in (profile, pair):
        assert controller.count(body.decode("utf-8").replace("\r\n","\n")) == 1
    sys.path.insert(0, str(args.project.parent / "python-libs"))
    from lupa.lua51 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    load = lua.eval('function(t,n) return assert(loadstring(t,"@"..n))() end')
    session = load(inventory["nlab/CqcDrillSession.lua"], "Staged-session")
    adapter = load(pair, "Staged-pair")
    registry = load(profile, "Staged-profile")
    exercise = load(fixture, "Forward-counter-regression")
    cases = {}
    for name in ("ordinary", "animated_finish", "animated_entry", "delay", "missing_role_change",
                 "missing_repeat", "left_mark", "never_arrived", "already_on_mark", "wrong_way", "sideways_approach"):
        row = exercise(session, adapter, registry, name)
        cases[name] = [dict(row[i].items()) for i in (1,2)]
    result = {"verified": True, "runtime": lua.eval("_VERSION"), "stage": manifest["candidate"],
              "profileSHA256": digest(profile), "adapterSHA256": digest(pair), "fixtureSHA256": digest(fixture),
              "cases": cases, "nativeGameplay": False}
    args.output.mkdir(parents=True, exist_ok=False)
    path = args.output / "FORWARD-COUNTER-PAIR-REGRESSION.PRIVATE.json"
    path.write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
    print(f"{len(cases)} paired-station cases passed in Lua 5.1. {digest(path.read_bytes())}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("project","profile","stage","output"):
        parser.add_argument(name,type=Path)
    main(parser.parse_args())
