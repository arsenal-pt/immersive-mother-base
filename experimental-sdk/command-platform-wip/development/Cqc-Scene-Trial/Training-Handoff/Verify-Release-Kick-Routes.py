"""Verify the actual installer payload in the walked-route scenarios and keep its event histories."""
import hashlib
import json
from pathlib import Path
import re
import runpy
import sys


def verify(package, tools, routes, phases, facing, libraries, prior, expected, output):
    manifest=json.loads((package/"installer/package-manifest.json").read_bytes())
    assert manifest["version"]=="1.0.0-scene.13" and len(manifest["files"])==21
    for row in manifest["files"]:
        assert hashlib.sha256((package/row["source"]).read_bytes()).hexdigest()==row["sha256"]
    capture=runpy.run_path(str(tools/"Capture-Kick-Session-Fixtures.py"))
    cases={}
    def keep(name, packet):
        if name in capture["SCENARIOS"]:
            cases[name]=capture["to_json"](packet)
    summary=output/"RELEASE-KICK-ROUTES.PRIVATE.json"
    runner=runpy.run_path(str(tools/"Test-Walked-Training-Routes.py"))
    runner["main"](package,routes,phases,facing,libraries,summary,terminal_sink=keep)
    result=json.loads(summary.read_bytes())
    assert result==json.loads(expected.read_bytes()) and set(cases)==capture["SCENARIOS"]
    before=json.loads(prior.read_bytes())
    location_changes={}
    for name, row in result["scenarios"].items():
        old=before["scenarios"][name]
        if row["reason"]==old["reason"]:
            continue
        trim=lambda v: re.sub(r"NativeCqcTraining\.lua:\d+:", "NativeCqcTraining.lua:", v, count=1)
        assert trim(row["reason"])==trim(old["reason"])
        location_changes[name]={"scene12":old["reason"], "scene13":row["reason"]}
        old["reason"]=row["reason"]
    assert before==result and set(location_changes)=={"foreign_owner","departure","urgent_need"}
    fixture=output/"RELEASE-KICK-TERMINALS.PRIVATE.json"
    with fixture.open("x",encoding="utf8") as dest:
        json.dump(dict(version=manifest["version"],simulatedEngine=True,scenariosCompared=15,
                       diagnosticLineChanges=location_changes,cases=cases),dest,separators=(",",":"))
    review=runpy.run_path(str(Path(__file__).with_name("Verify-Kick-Event-Histories.py")))
    review["verify"](tools/"Review-Kick-Session.py",fixture,tools/"KICK-HANDOFF-MARKS.PRIVATE.json",
                     output/"RELEASE-KICK-EVENT-REVIEW.PRIVATE.json")


if __name__=="__main__":
    verify(*(Path(v).resolve() for v in sys.argv[1:]))
