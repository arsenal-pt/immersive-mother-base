"""Run the three ordinary two-pair training commands against the audience release and compare their motion boundaries."""
from pathlib import Path
import hashlib
import json
import re
import runpy
import sys


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def write(path, value):
    with path.open("x",encoding="utf-8") as stream:
        json.dump(value,stream,separators=(",",":"))


def movement_boundaries(packet):
    # Lua includes source line numbers in negative-case errors. Compare the actual error text and all other evidence.
    if isinstance(packet,str):
        return re.sub(r"(NativeCqcTraining\.lua|NpcLifeCore\.lua|NpcLife\.lua):\d+:",r"\1:",packet)
    if isinstance(packet,list):
        return [movement_boundaries(v) for v in packet]
    if isinstance(packet,dict):
        return {k:movement_boundaries(v) for k,v in packet.items()}
    return packet


def run(package, prior, old_results, grounded, facing, libraries, kick_tools, punch_tools, continuous,
        routes, phases, opening, reply, returns, output):
    proof = json.loads((package/"AUDIENCE-MODULES.PRIVATE.json").read_bytes())
    parent_rows = json.loads((prior/"installer/package-manifest.json").read_bytes())["files"]
    assert len(parent_rows)==21 and len(proof["modules"])==4
    sources = {}
    for row in parent_rows:
        name, old = row["source"], row["sha256"]
        assert sha(prior/name) == old
        new = sha(package/name)
        change = proof["modules"].get(name)
        assert new == (change["after"] if change else old)
        if change: assert change["before"] == old
        sources[row["target"]] = new
    output.mkdir()
    kick_support = runpy.run_path(str(kick_tools/"Capture-Kick-Session-Fixtures.py"))
    as_json = kick_support["to_json"]
    kicks, punches = {}, {}
    def kick_terminal(label, last):
        if label in kick_support["SCENARIOS"]:
            assert label not in kicks
            kicks[label] = as_json(last)
    def punch_terminal(label, last):
        assert label not in punches
        punches[label] = as_json(last)
    def ground_terminal(label, last):
        if label == "animated_endpoint":
            write(output/"GROUNDED-TERMINAL.PRIVATE.json",last)
    counter = runpy.run_path(str(grounded/"Test-Counter-Station-r4.py"))
    counter_packet = counter["run"](package,facing,libraries,output/"GROUNDED-ROUTES.PRIVATE.json",ground_terminal)
    assert not counter_packet["failures"] and len(counter_packet["cases"]) == 24
    assert (output/"GROUNDED-TERMINAL.PRIVATE.json").is_file()
    for name in ("animated_endpoint","independent_pair_delay"):
        row = counter_packet["cases"][name]
        assert row["rounds"]==4 and row["cycles"]==2 and row["starts"]==row["ends"]==64 and row["cleanup"]
    kick = runpy.run_path(str(kick_tools/"Test-Walked-Training-Routes.py"))["main"]
    kick(package,routes,phases,facing,libraries,output/"RELEASE-KICK-ROUTES.PRIVATE.json",terminal_sink=kick_terminal)
    punch = runpy.run_path(str(punch_tools/"Test-Walked-Punch-Routes.py"))["main"]
    punch(package,routes,continuous,facing,opening,reply,returns,libraries,output/"RELEASE-PUNCH-ROUTES.PRIVATE.json",terminal_sink=punch_terminal)
    assert set(kicks)==kick_support["SCENARIOS"] and set(punches)=={"animated_root","translated_arrival","incompatible_spacing"}
    for name, cases in (("PUNCH",punches),("KICK",kicks)):
        filename = "RELEASE-"+name+"-ROUTES.PRIVATE.json"
        now = json.loads((output/filename).read_bytes())
        previous = json.loads((old_results/filename).read_bytes())
        assert movement_boundaries(now)==movement_boundaries(previous), name+" motion boundaries changed"
        write(output/("RELEASE-"+name+"-TERMINALS.PRIVATE.json"),dict(version="1.0.0-scene.14",simulatedEngine=True,cases=cases))
    summary = dict(passed=True,groundedCases=24,walkedKickCases=15,walkedPunchCases=3,sourceLuaSHA256=sources,
                   groundedTerminal=sha(output/"GROUNDED-TERMINAL.PRIVATE.json"), kickHistories=sha(output/"RELEASE-KICK-TERMINALS.PRIVATE.json"),
                   punchHistories=sha(output/"RELEASE-PUNCH-TERMINALS.PRIVATE.json"), nativeGameplay=False)
    write(output/"THREE-TRAINING-DRILLS.PRIVATE.json",summary)
    print("Preserved all three motion sequences and registered their terminal records")


if __name__=="__main__":
    run(*(Path(arg).resolve() for arg in sys.argv[1:]))
